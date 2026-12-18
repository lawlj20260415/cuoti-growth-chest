#!/usr/bin/env python3
"""智能增强模块：AI 举一反三出题 + SVG 分步动画讲解。

设计原则（与 K9 系统一致）：
- 只用 Python 标准库，零第三方依赖。
- 完全可选：未配置 AI 时，所有函数抛出 RuntimeError，由调用方回退到本地能力
  （题库抽题 generate_variants / 文字解析 question.analysis）。
- AI 接口沿用 ai.py 的 OpenAI 兼容配置（DeepSeek / 通义 / 智谱 / Kimi / Ollama）。
- 仅在用户主动点击时才调用网络，题目照片与学习数据默认不外传。

提示词设计借鉴开源项目 margrop/wrong-notebook（MIT），并针对小学—初中家庭场景简化。
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET

from core import get_settings, normalize_grade, stage_of

# ---------------------------------------------------------------- 难度分级
DIFFICULTY_LABELS = {
    "easy": "简单",
    "medium": "中等",
    "hard": "困难",
    "harder": "挑战",
}
DIFFICULTY_INSTRUCTIONS = {
    "easy": "让新题比原题更容易：用更小的数字、更直接的概念，适合刚掌握的孩子。",
    "medium": "让新题难度与原题相当，只是换数字、换情境。",
    "hard": "让新题比原题更难：组合多个知识点，或用更复杂的数字。",
    "harder": "让新题达到挑战级：需要多步推理和更深理解，适合拔高。",
}


def enabled() -> bool:
    """是否已配置可用的 AI 文本接口。"""
    s = get_settings()
    return s.get("ai_enabled") == "1" and bool(s.get("ai_api_key") and s.get("ai_base_url") and s.get("ai_model"))


def _post(messages: list[dict], temperature: float = 0.4, max_tokens: int = 4096,
          timeout: int = 180) -> str:
    """调用 OpenAI 兼容 chat/completions，返回文本内容。与 ai.py 保持一致的配置读取。"""
    import urllib.request
    import urllib.error

    s = get_settings()
    base = s.get("ai_base_url", "").rstrip("/")
    model = s.get("ai_model", "")
    if not model:
        raise RuntimeError("请先在设置中填写 AI 模型名称")
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + s.get("ai_api_key", ""),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"AI 服务返回 {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"AI 请求失败: {exc}") from exc
    try:
        return body["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("AI 返回格式异常")


def _extract_tag(text: str, tag: str) -> str:
    m = re.search(rf"<{tag}>([\s\S]*?)</{tag}>", text, re.I)
    return m.group(1).strip() if m else ""


# ---------------------------------------------------------------- 举一反三出题
SIMILAR_SYSTEM = """你是资深的小学/初中题目生成老师。你的任务是根据一道原题，举一反三生成变式题，帮孩子巩固薄弱环节。

变式技法（选用其一或组合）：条件替换 / 情境迁移 / 数据重构 / 图形变形 / 逆向思维 / 难度阶梯 / 生活应用 / 陷阱设计。

铁律：
1. 新题必须覆盖原题的核心知识点，解题逻辑一致。
2. 答案唯一、可验证，无知识性错误。
3. 只生成填空题或解答题，不要选择题选项；题干不要出现题号、分值。
4. 多小问用 ①②③ 编号，答案与解析按同一序号对应。
5. 面向小学生时语言简明、口语化。

严格按以下标签输出，不要用 Markdown 代码块，不要输出标签外任何文字：
<question_text>新题题干</question_text>
<answer_text>正确答案</answer_text>
<analysis>分步解析</analysis>"""


def generate_variant_ai(question: dict, difficulty: str = "medium", focus: str = "") -> dict:
    """基于一道错题，用 AI 生成一道同知识点的变式题。返回 standard question dict。"""
    if not enabled():
        raise RuntimeError("AI 未启用")
    grade = normalize_grade(question.get("grade", 6))
    tags = question.get("tags") or []
    if not isinstance(tags, list):
        tags = [tags]
    difficulty = difficulty if difficulty in DIFFICULTY_INSTRUCTIONS else "medium"
    user = (
        f"年级：{stage_of(grade)}{grade}年级\n"
        f"学科：{question.get('subject', '数学')}\n"
        f"原题：{question.get('stem', '')}\n"
        f"原题正确答案：{question.get('correct_answer', '')}\n"
        f"知识点：{'、'.join(tags) if tags else '（未标注，请自行判断）'}\n"
        f"难度要求：{DIFFICULTY_INSTRUCTIONS[difficulty]}\n"
        + (f"本次重点强化：{focus}\n" if focus else "")
        + "请生成一道变式题。"
    )
    text = _post(
        [{"role": "system", "content": SIMILAR_SYSTEM}, {"role": "user", "content": user}],
        temperature=0.7,
    )
    stem = _extract_tag(text, "question_text")
    answer = _extract_tag(text, "answer_text")
    analysis = _extract_tag(text, "analysis")
    if not stem or not answer:
        # 兼容模型直接输出 JSON 的情况
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            try:
                data = json.loads(m.group(0))
                stem = stem or data.get("question_text", "")
                answer = answer or data.get("answer_text", "")
                analysis = analysis or data.get("analysis", "")
            except Exception:
                pass
    if not stem or not answer:
        raise RuntimeError("AI 未按要求返回变式题，请重试")
    # 模型偶尔返回 JSON 数组/对象字段，统一转成字符串，避免 SQLite 绑定报错
    stem, answer, analysis = str(stem).strip(), str(answer).strip(), str(analysis or "").strip()
    return {
        "stem": stem,
        "answer": answer,
        "analysis": analysis,
        "subject": str(question.get("subject") or "数学"),
        "grade": grade,
        "difficulty": difficulty,
        "tags": [str(t) for t in tags],
        "source": "AI举一反三",
        "ai_generated": True,
    }


# ---------------------------------------------------------------- SVG 分步动画讲解
SVG_SYSTEM = """你是一位擅长用动画讲题的老师。请为题目制作一段 SVG 分步动画讲解，让学生看完就懂。

要求：
1. 分 3~5 步，每步 4~6 秒，总时长不超过 30 秒；动画只播一遍，所有动画元素用 fill="freeze"，最后停在完整解题结论。
2. 每步在画面底部字幕区显示该步讲解文字，进入下一步时替换。
3. 画面与讲解同步：逐步写出算式、高亮关键部分、画出辅助示意图。用线段图、数轴、表格或算式推导均可。
4. 用 SMIL 动画（<animate>、<set>、<animateTransform>），用 begin 属性按时间排列（如 begin="4s"）。需先隐藏的元素设 opacity="0" 再animate 显示。
5. 公式不要用 LaTeX，用普通文字和 Unicode 符号（x²、√2、×、÷、≤、≥、∠、△）。
6. 输出一个完整 <svg>：含 xmlns="http://www.w3.org/2000/svg" 和 viewBox="0 0 800 500"，第一个元素是白色背景 rect。文字用 <text>（font-family="sans-serif"，字号 18~24），正文黑色，高亮用红 #e53935、蓝 #1e88e5、绿 #43a047。
7. 语音讲解稿：在 <svg> 开头放 <metadata id="narration">，内容为 JSON 数组，每步一项 {"begin": 该步开始秒数, "text": "朗读讲解"}，begin 与字幕出现时间一致。讲解要口语化、比字幕完整，符号写成读法（如"x 的平方""根号 2"），不要写 < > & 字符。每秒约 4 个汉字。
8. 只用基本元素：line polyline polygon rect circle ellipse path text tspan g defs marker metadata 及上述动画元素。严禁 <image> <script> <foreignObject> 外部链接和事件属性。
9. 整个 SVG 控制在 12000 字符以内。

只输出 <svg_animation> 与 </svg_animation> 标签及其中的 SVG，不要 Markdown 代码块，不要其他文字。"""


SVG_NS = "http://www.w3.org/2000/svg"


def _local_name(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


def _extract_outer_svg(raw: str) -> str | None:
    """取出最外层 <svg>…</svg>，用配对计数支持嵌套 <svg>，并跳过 <svg_animation> 包裹标签。"""
    start = None
    depth = 0
    for m in re.finditer(r"<(/?)svg\b([^>]*)>", raw, re.I):
        closing = bool(m.group(1))
        self_closing = m.group(2).rstrip().endswith("/")
        if start is None:
            if closing:
                continue
            start = m.start()
            if self_closing:
                return raw[start:m.end()]
            depth = 1
            continue
        if closing:
            depth -= 1
            if depth <= 0:
                return raw[start:m.end()]
        elif not self_closing:
            depth += 1
    return None


def _detach_keep_text(parent, el, keep_text: bool = True) -> None:
    """把元素"拆壳"：保留其合法子元素并上提到父节点，保留尾随文字。

    keep_text=False 时连元素自身文本一并丢弃（用于 script/style/a 等危险标签）。
    """
    children = list(parent)
    try:
        idx = children.index(el)
    except ValueError:
        return
    prev = children[idx - 1] if idx > 0 else None
    promoted = list(el)
    tail = el.tail or ""
    text = (el.text or "") if keep_text else ""
    parent.remove(el)
    for offset, child in enumerate(promoted):
        parent.insert(idx + offset, child)
    if text:
        if prev is not None:
            prev.tail = (prev.tail or "") + text
        else:
            parent.text = (parent.text or "") + text
    if tail:
        anchor = promoted[-1] if promoted else prev
        if anchor is not None:
            anchor.tail = (anchor.tail or "") + tail
        else:
            parent.text = (parent.text or "") + tail


def _sanitize_svg(raw: str) -> str | None:
    """净化 AI 生成的 SVG：只保留白名单元素与属性，防脚本注入。

    用标准库 xml.etree 解析，丢弃危险标签/属性，再序列化。
    失败时返回 None。输出保证可被浏览器作为独立 SVG 文档渲染（带命名空间）。
    """
    raw = raw.strip()
    svg_text = _extract_outer_svg(raw)
    if not svg_text:
        return None
    # 先取出 narration 文本（解析时可能被转义），单独保留
    narration_match = re.search(
        r'<metadata[^>]*id=["\']narration["\'][^>]*>([\s\S]*?)</metadata>', svg_text, re.I)
    narration_raw = html.unescape(narration_match.group(1)) if narration_match else ""
    # AI 可能未按提示避开 & < >，直接解析会整体失败；先把讲解稿转义成合法 XML 文本
    if narration_match:
        safe_narration = html.escape(narration_raw, quote=False)
        svg_text = re.sub(
            r'(<metadata[^>]*id=["\']narration["\'][^>]*>)([\s\S]*?)(</metadata>)',
            lambda mv: mv.group(1) + safe_narration + mv.group(3),
            svg_text, count=1, flags=re.I,
        )
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return None
    if _local_name(root.tag).lower() != "svg":
        return None

    allowed_tags = {
        "svg", "g", "defs", "marker", "line", "polyline", "polygon", "rect",
        "circle", "ellipse", "path", "text", "tspan", "animate", "animateTransform",
        "animateMotion", "set", "metadata",
    }
    allowed_attrs = {
        "xmlns", "viewBox", "width", "height", "x", "y", "x1", "y1", "x2", "y2",
        "cx", "cy", "r", "rx", "ry", "points", "d", "fill", "stroke", "stroke-width",
        "stroke-linecap", "stroke-linejoin", "opacity", "transform", "font-family",
        "font-size", "font-weight", "text-anchor", "dominant-baseline", "id",
        "markerWidth", "markerHeight", "markerUnits", "refX", "refY", "orient",
        "viewBox", "begin", "dur", "from", "to", "values", "repeatCount", "fill",
        "attributeName", "type", "path", "keyTimes", "calcMode", "additive",
    }
    # 建立 父->子 映射，用于真正删除危险元素（含其文本）
    parent_map = {child: parent for parent in root.iter() for child in list(parent)}
    # 这些标签连同其文本一起丢弃（脚本、样式、外部资源、可点击链接）
    dangerous_tags = {"script", "style", "foreignObject", "image", "a", "iframe",
                      "object", "embed", "noscript"}
    to_remove = []
    for el in list(root.iter()):
        tag = el.tag.split("}")[-1] if "}" in el.tag else el.tag
        if tag not in allowed_tags:
            if el is root:
                return None
            to_remove.append(el)
            continue
        for attr in list(el.attrib):
            name = attr.split("}")[-1] if "}" in attr else attr
            lower = name.lower()
            if lower.startswith("on") or lower in ("href", "xlink:href") or name not in allowed_attrs:
                el.attrib.pop(attr, None)
    # 逆序处理：先拆内层再拆外层，保证嵌套的危险/未知标签都能被正确剥离
    for el in reversed(to_remove):
        parent = parent_map.get(el)
        if parent is None or el not in list(parent):
            continue
        _detach_keep_text(parent, el, keep_text=_local_name(el.tag) not in dangerous_tags)
    # 先移除树里已有的 narration metadata（避免与重新嵌入的重复），保留其尾随文字
    for el in list(root.iter()):
        if _local_name(el.tag) == "metadata" and el.attrib.get("id") == "narration":
            p = parent_map.get(el)
            if p is not None:
                _detach_keep_text(p, el, keep_text=False)
    # 根元素必须落在 SVG 命名空间：缺 xmlns 时浏览器按 <img> 加载会直接裂图
    if root.tag.startswith("{"):
        if root.tag.split("}")[0][1:] != SVG_NS:
            return None
    else:
        root.set("xmlns", SVG_NS)
    # 用树节点方式重新嵌入讲解稿，避免字符串拼接在自闭合根等情况下产出非法 XML
    narration = _sanitize_narration(narration_raw)
    if narration:
        ns = SVG_NS if root.tag.startswith("{") else ""
        meta_tag = f"{{{ns}}}metadata" if ns else "metadata"
        meta = ET.Element(meta_tag, {"id": "narration"})
        meta.text = json.dumps(narration, ensure_ascii=False)
        root.insert(0, meta)
    ET.register_namespace("", SVG_NS)
    out = ET.tostring(root, encoding="unicode")
    out = re.sub(r"ns\d+:", "", out)
    out = re.sub(r"\sxmlns:ns\d+=\"[^\"]*\"", "", out)
    if len(out) > 60000:
        return None
    # 最终自检：必须能重新解析，且根为 SVG 命名空间下的 svg，否则宁可判失败也不缓存坏图
    try:
        chk = ET.fromstring(out)
    except ET.ParseError:
        return None
    if chk.tag != f"{{{SVG_NS}}}svg":
        return None
    return out


def _parse_begin(value) -> float:
    """兼容 AI 常见的 begin 写法：4 / 4.0 / '4s' / '4秒' / '00:04'。"""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    s = str(value or "0").strip().lower()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:s|sec|秒)?", s)
    if m:
        return float(m.group(1))
    m = re.fullmatch(r"(\d+):(\d+(?:\.\d+)?)", s)
    if m:
        return int(m.group(1)) * 60 + float(m.group(2))
    raise ValueError(f"无法识别的时间点: {value!r}")


def _sanitize_narration(raw: str) -> list[dict]:
    """把 AI 返回的讲解稿规范成 [{begin:秒, text:...}]。"""
    if not raw:
        return []
    start, end = raw.find("["), raw.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(raw[start:end + 1])
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            begin = _parse_begin(item.get("begin", 0))
            text = str(item.get("text", "")).strip()
            text = re.sub(r"[<>&]", "", text)
            if text and 0 <= begin <= 300:
                out.append({"begin": round(begin, 2), "text": text[:300]})
        except Exception:
            continue
    out.sort(key=lambda x: x["begin"])
    return out[:20]


def generate_animation(question: dict) -> dict:
    """为一道题生成 SVG 分步动画讲解 + 内嵌语音稿。返回 {svg, narration, ok}。"""
    if not enabled():
        raise RuntimeError("AI 未启用")
    grade = normalize_grade(question.get("grade", 6))
    tags = question.get("tags") or []
    if not isinstance(tags, list):
        tags = [tags]
    user = (
        f"学科：{question.get('subject') or '数学'}，{stage_of(grade)}{grade}年级\n"
        f"题目：{question.get('stem', '')}\n"
        f"正确答案：{question.get('correct_answer', '')}\n"
        f"解析：{question.get('analysis', '')}\n"
        f"知识点：{'、'.join(tags) if tags else '（请自行判断）'}\n"
        "请制作 SVG 动画讲解。"
    )
    text = _post(
        [{"role": "system", "content": SVG_SYSTEM}, {"role": "user", "content": user}],
        temperature=0.4, max_tokens=6000, timeout=240,
    )
    m = re.search(r"<svg_animation>([\s\S]*?)</svg_animation>", text, re.I)
    raw_svg = m.group(1) if m else text
    # 提取 narration（在净化前，从原始文本里取）
    nm = re.search(
        r'<metadata[^>]*id=["\']narration["\'][^>]*>([\s\S]*?)</metadata>', raw_svg, re.I)
    narration_raw = html.unescape(nm.group(1)) if nm else ""
    svg = _sanitize_svg(raw_svg)
    if not svg:
        raise RuntimeError("AI 生成的动画格式无法解析，请重试")
    narration = _sanitize_narration(narration_raw)
    return {"svg": svg, "narration": narration, "ok": True}
