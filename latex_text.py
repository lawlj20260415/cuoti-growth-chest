r"""把 LaTeX 数学片段转成可直接阅读的纯文本。

设计目标：
- 仅使用 Python 标准库，保持整目录绿色可迁移；
- 转换结果适合打印在试卷上（不用渲染引擎也能读懂）；
- 对不含 LaTeX 的普通中文文本保持原样。

示例：
    \frac{1}{2}          -> 1/2
    \sqrt{x^2+1}         -> √(x²+1)
    100-99+\cdots+2-1    -> 100-99+…+2-1
    $S_n$                -> Sₙ
"""
from __future__ import annotations

import re

# 无需参数的命令 -> 可读符号
_SYMBOLS = {
    "times": "×", "div": "÷", "cdot": "·", "odot": "⊙", "ast": "∗",
    "star": "★", "bigstar": "★", "pm": "±", "mp": "∓",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥",
    "ne": "≠", "neq": "≠", "approx": "≈", "sim": "∼", "simeq": "≃",
    "equiv": "≡", "propto": "∝",
    "in": "∈", "notin": "∉", "ni": "∋",
    "subset": "⊂", "subseteq": "⊆", "supset": "⊃", "supseteq": "⊇",
    "cap": "∩", "cup": "∪", "setminus": "∖",
    "varnothing": "∅", "emptyset": "∅", "infty": "∞",
    "to": "→", "rightarrow": "→", "longrightarrow": "→",
    "leftarrow": "←", "longleftarrow": "←",
    "leftrightarrow": "↔", "Longleftrightarrow": "⇔",
    "Rightarrow": "⇒", "Leftarrow": "⇐", "implies": "⇒",
    "iff": "⇔", "uparrow": "↑", "downarrow": "↓",
    "sum": "∑", "prod": "∏", "int": "∫", "iint": "∬",
    "sqrt": "",  # 有参数，单独处理；此处仅防止落到未知分支
    "pi": "π", "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ",
    "epsilon": "ε", "theta": "θ", "lambda": "λ", "mu": "μ",
    "sigma": "σ", "phi": "φ", "omega": "ω", "Delta": "Δ",
    "angle": "∠", "triangle": "△", "square": "□", "Box": "□",
    "diamond": "◇", "blacklozenge": "◆", "blacksquare": "■",
    "bigcirc": "○", "bullet": "•",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉",
    "mid": "∣", "nmid": "∤", "parallel": "∥",
    "ldots": "…", "cdots": "…", "dots": "…", "vdots": "⋮", "ddots": "⋱",
    "circ": "°", "degree": "°", "prime": "′",
    "gcd": "gcd", "lcm": "lcm", "min": "min", "max": "max",
    "log": "log", "ln": "ln", "sin": "sin", "cos": "cos", "tan": "tan",
    "quad": " ", "qquad": "  ", ",": " ", ";": "; ", ":": ": ",
    "left": "", "right": "", "bigl": "", "bigr": "", "Bigl": "", "Bigr": "",
    "big": "", "Big": "", "bigg": "", "Bigg": "",
    "hline": "", "displaystyle": "", "limits": "", "nolimits": "",
}

# 带一个花括号参数的命令 -> 只取参数内容
_UNWRAP = {
    "text": True, "textrm": True, "textsf": True, "textbf": True,
    "mathrm": True, "mathit": True, "mathbf": True, "mathsf": True,
    "operatorname": True, "boxed": True, "underline": True,
    "overline": True, "phantom": True, "hphantom": True, "vphantom": True,
    "boldsymbol": True, "mathcal": True,
}

# 带两个花括号参数的命令
_TWO_ARGS = {"frac": "/", "dfrac": "/", "tfrac": "/", "cfrac": "/"}

_SUP_DIGITS = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")
_SUB_DIGITS = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")
_SUP_LETTERS = str.maketrans(
    "abcdefghijklmnopqrstuvwxyz",
    "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖ qʳˢᵗᵘᵛʷˣʸᶻ".replace(" ", ""),
)
_SUB_LETTERS = str.maketrans(
    "aehijklmnoprstuvx",
    "ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ",
)

_TOKEN_RE = re.compile(r"\\([a-zA-Z]+|.)")
_NEEDS_PAREN = re.compile(r"[+\-×÷·∗=()/ ]")


def _script(token: str, kind: str) -> str:
    """把上标/下标转成 Unicode；复杂表达式保留 ^(...) / _(...) 形式。"""
    token = token.strip()
    if not token:
        return ""
    # 度数符号等本身已含“上”含义的标记，避免重复加括号
    if token in ("°", "\\circ", "∘"):
        return "°"
    if kind == "^":
        if re.fullmatch(r"[0-9+\-=()]+", token):
            return token.translate(_SUP_DIGITS)
        if re.fullmatch(r"[a-zA-Z]+", token):
            return token.translate(_SUP_LETTERS)
        return f"^({token})"
    if re.fullmatch(r"[0-9+\-=()]+", token):
        return token.translate(_SUB_DIGITS)
    if re.fullmatch(r"[a-zA-Z]+", token):
        return token.translate(_SUB_LETTERS)
    return f"_({token})"


def _group(s: str, i: int):
    """读出一个参数：花括号组，或单个字符（支持 \\frac12 这类简写）。

    返回（解析后内容, 结束后的下标）。
    """
    if i >= len(s):
        return "", i
    if s[i] == "{":
        content, j = _parse(s, i + 1, stop="}")
        return content, min(j + 1, len(s))
    if s[i] == "\\":
        m = _TOKEN_RE.match(s, i)
        if m:
            return latex_to_text(m.group(0)), m.end()
    # 单字符参数
    return s[i], i + 1


def _token(s: str, i: int):
    """读出上标/下标后面的一个单位（花括号组、命令或单字符）。"""
    if i >= len(s):
        return "", i
    if s[i] == "{":
        return _group(s, i)
    if s[i] == "\\":
        m = _TOKEN_RE.match(s, i)
        if m:
            return latex_to_text(m.group(0)), m.end()
    return s[i], i + 1


def _ratio(a: str, b: str) -> str:
    """分数：单字符直接 a/b，表达式加括号避免歧义。"""
    def wrap(x):
        x = x.strip()
        if not x:
            return x
        if len(x) == 1 or not _NEEDS_PAREN.search(x):
            return x
        return f"({x})"
    return f"{wrap(a)}/{wrap(b)}"


def _parse(s: str, i: int = 0, stop: str | None = None):
    out: list[str] = []
    n = len(s)
    while i < n:
        c = s[i]
        if stop and c == stop:
            return "".join(out), i
        if c == "\\":
            m = _TOKEN_RE.match(s, i)
            if not m:
                out.append("\\")
                i += 1
                continue
            cmd = m.group(1)
            i = m.end()
            if cmd in _TWO_ARGS:
                a, i = _group(s, i)
                b, i = _group(s, i)
                frac = _ratio(a, b)
                # 带分数：紧邻的整数 + 真分数（如 1\frac12 -> 1又1/2）
                tail = "".join(out)
                m_int = re.search(r"(\d+)$", tail)
                if (m_int and a.isdigit() and b.isdigit()
                        and int(a) < int(b)):
                    out.append("又" + frac)
                else:
                    out.append(frac)
            elif cmd == "sqrt":
                degree = ""
                if i < n and s[i] == "[":
                    j = s.find("]", i)
                    if 0 < j - i <= 8:
                        degree = s[i + 1:j].strip()
                        i = j + 1
                arg, i = _group(s, i)
                arg = arg.strip()
                if len(arg) != 1 or _NEEDS_PAREN.search(arg):
                    arg = f"({arg})"
                out.append(f"{degree}√{arg}" if degree else f"√{arg}")
            elif cmd in _UNWRAP:
                arg, i = _group(s, i)
                out.append(arg)
            elif cmd == "binom":
                a, i = _group(s, i)
                b, i = _group(s, i)
                out.append(f"C({a},{b})")
            elif cmd == "pmod":
                arg, i = _group(s, i)
                out.append(f"(mod {arg})")
            elif cmd == "bmod":
                out.append(" mod ")
            elif cmd == "not":
                out.append("¬")
            elif cmd == "tag":
                _, i = _group(s, i)
            elif cmd in ("begin", "end"):
                if i < n and s[i] == "{":
                    _, i = _group(s, i)
            elif cmd in _SYMBOLS:
                out.append(_SYMBOLS[cmd])
            else:
                # 未知命令：去掉反斜杠，保留可读名字，避免代码痕迹残留
                out.append(cmd)
            continue
        if c == "{":
            content, i = _group(s, i)
            out.append(content)
            continue
        if c in "^_":
            token, i = _token(s, i + 1)
            out.append(_script(token, c))
            continue
        if c == "&":
            out.append(" ")
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out), i


def latex_to_text(text) -> str:
    """把含 LaTeX 的字符串转成可读文本；普通文本原样返回。"""
    if text is None:
        return ""
    s = str(text)
    if not s:
        return ""
    # 快速路径：绝大多数文本不含 LaTeX，直接返回
    if "\\" not in s and "$" not in s and "^" not in s and "{" not in s:
        return s
    # 保护转义的美元符号
    s = s.replace("\\$", "\x00")
    # 保护填空线（连续 2 个及以上下划线），避免被当作下标
    fillers: list[str] = []
    def _keep_filler(m):
        fillers.append(m.group(0))
        return f"\x01{len(fillers) - 1}\x02"
    s = re.sub(r"_{2,}", _keep_filler, s)
    # 行内公式定界符
    s = s.replace("$$", " ").replace("$", " ")
    # \left. / \right. 中的点是无义定界符
    s = re.sub(r"\\(?:left|right)\s*\.", " ", s)
    # 公式换行
    s = s.replace("\\\\", " ")
    result, _ = _parse(s)
    # 还原填空线
    for i, f in enumerate(fillers):
        result = result.replace(f"\x01{i}\x02", f)
    result = result.replace("\x00", "$")
    result = re.sub(r"[ \t]{2,}", " ", result)
    result = re.sub(r" +\n", "\n", result)
    return result.strip()
