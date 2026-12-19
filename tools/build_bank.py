#!/usr/bin/env python3
"""把上游题库包裁剪为 K9 本地题库。

用法：python tools/build_bank.py
输入：data/banks/ 或项目根目录 banks/ 下的上游 JSON 包
输出：data/banks/local_bank.json（1-9 年级全学科）
      data/banks/grade6_bank.json（兼容旧版本的六年级子集）
"""
from __future__ import annotations

import ast
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
from latex_text import latex_to_text

SUBJECT_MAP = {
    "math": "数学", "chinese": "语文", "english": "英语", "science": "科学",
    "physics": "物理", "chemistry": "化学", "biology": "生物",
    "history": "历史", "geography": "地理", "politics": "道德与法治",
}

SOURCES = [
    "taxonomy-primary-math.json", "taxonomy-primary-chinese.json",
    "taxonomy-primary-english.json", "taxonomy-primary-science.json",
    "cmath-primary-math.json",
    "ai-math-thinking-primary-math-calculation.json",
    "ai-math-thinking-primary-math-combinatorics.json",
    "ai-math-thinking-primary-math-counting.json",
    "ai-math-thinking-primary-math-number-theory.json",
    "taxonomy-junior-high-math.json", "taxonomy-junior-high-chinese.json",
    "taxonomy-junior-high-english.json", "taxonomy-junior-high-physics.json",
    "taxonomy-junior-high-chemistry.json", "taxonomy-junior-high-biology.json",
    "taxonomy-junior-high-history.json", "taxonomy-junior-high-geography.json",
    "taxonomy-junior-high-politics.json",
]

OUTPUT_DIR = ROOT / "data" / "banks"
PACKAGED_BANK_DIR = ROOT / "banks"
BANK_DIR = (OUTPUT_DIR if any((OUTPUT_DIR / n).exists() for n in SOURCES)
            else PACKAGED_BANK_DIR)


def as_list(value):
    """把上游字段统一转成字符串列表；字典选项展开为 "A. 内容" 形式。"""
    if value is None or value == "" or value == "None":
        return []
    if isinstance(value, list):
        items = []
        for x in value:
            items.extend(_expand(x))
        return items
    if isinstance(value, dict):
        return _expand(value)
    if isinstance(value, str):
        return _expand(value)
    return [str(value)]


def _expand(value):
    """将单条选项值展开；dict 或 dict 字符串按选项字母排序展开。"""
    if isinstance(value, dict):
        return [f"{k}. {v}" for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))]
    if isinstance(value, (list, tuple)):
        out = []
        for x in value:
            out.extend(_expand(x))
        return out
    if isinstance(value, str):
        text = value.strip()
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, (dict, list, tuple)):
                return _expand(parsed)
        except (ValueError, SyntaxError):
            pass
        return [value] if value else []
    return [str(value)]


def parse_grade(q, meta, filename):
    raw = str(q.get("grade", "")).strip()
    if raw.isdigit() and 1 <= int(raw) <= 9:
        return int(raw)
    grades = meta.get("grades") or []
    if grades and isinstance(grades, list):
        try:
            return int(grades[0])
        except (ValueError, TypeError):
            pass
    if "junior" in filename:
        return 7
    if "primary" in filename:
        return 6
    return None


def main():
    out, seen = [], set()
    sources_used = []
    for filename in SOURCES:
        path = BANK_DIR / filename
        if not path.exists() or path.stat().st_size < 1000:
            print(f"跳过: {filename}")
            continue
        pack = json.loads(path.read_text(encoding="utf-8"))
        meta = pack.get("meta", {})
        sources_used.append(filename)
        for q in pack.get("questions", []):
            grade = parse_grade(q, meta, filename)
            subject = SUBJECT_MAP.get(
                str(q.get("subjectKey") or meta.get("subjectKey") or meta.get("subject") or ""),
                "数学" if "math" in filename else "",
            )
            if not grade or not subject:
                continue
            # 清洗 LaTeX：上游数学题大量使用 \frac/\sqrt 等源码，打印时会露出代码
            text = latex_to_text(q.get("text", "")).strip()
            answer = latex_to_text(q.get("answer", "")).strip()
            analysis = latex_to_text(q.get("analysis", "")).strip()
            options = [latex_to_text(o) for o in as_list(q.get("options"))]
            if not text or not answer:
                continue
            key = (subject, grade, text)
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "id": f"{meta.get('id', 'bank')}-{q.get('id', str(len(out)))}",
                "subject": subject,
                "grade": grade,
                "type": str(q.get("questionType", "fill_blank")),
                "text": text,
                "options": options,
                "answer": answer,
                "analysis": analysis,
                "tags": as_list(q.get("knowledgePoints")),
                "source": str(q.get("source", meta.get("title", ""))),
                "license": meta.get("license", ""),
                "sourceUrl": meta.get("sourceUrl", ""),
            })

    # 上游开放题库没有小学“道德与法治”分科包，补充一套自建基础题，保证各年级均可组卷
    moral_seed = {
        1: [("过马路时应该看什么？", "红绿灯", "生活习惯与安全"),
            ("下面哪种做法更安全？", "不跟陌生人走", "生活习惯与安全"),
            ("见到老师应该说：", "老师好", "生活习惯与安全"),
            ("垃圾分类时，废电池应放进：", "有害垃圾桶", "生活习惯与安全"),
            ("上下楼梯应该靠哪边走？", "右侧", "生活习惯与安全")],
        2: [("发现火灾应拨打的电话是：", "119", "生活习惯与安全"),
            ("自己的事情应该：", "自己做", "生活习惯与安全"),
            ("同学遇到困难时我们应该：", "主动帮助", "道德与责任"),
            ("在公共场所应该：", "排队守秩序", "生活习惯与安全"),
            ("不诚实的行为是：", "撒谎", "道德与责任")],
        3: [("答应别人的事做不到时应该：", "说明原因并道歉", "道德与责任"),
            ("下面属于集体活动的是：", "班级大扫除", "道德与责任"),
            ("看到有人乱扔垃圾应该：", "提醒并捡起", "道德与责任"),
            ("与同学发生矛盾时应该：", "冷静沟通", "道德与责任"),
            ("父母的生日我们应该：", "记住并表达祝福", "道德与责任")],
        4: [("诚信的意思是：", "诚实、守信用", "道德与责任"),
            ("班级规则的作用是：", "保障大家共同学习生活", "道德与责任"),
            ("下面哪种行为是负责任的表现？", "按时完成值日", "道德与责任"),
            ("网络交往时应该：", "保护个人信息", "生活习惯与安全"),
            ("尊重他人意味着：", "认真倾听别人说话", "道德与责任")],
        5: [("我国的基本法律是：", "宪法", "法律基础"),
            ("未成年人受到保护的正确做法是：", "依法受到特殊保护", "法律基础"),
            ("遇到校园欺凌应该：", "及时告诉老师或家长", "生活习惯与安全"),
            ("消费者权益受到侵害时可以：", "依法维权", "法律基础"),
            ("公共财物应该：", "爱护使用", "道德与责任")],
        6: [("公民的基本权利和义务由谁规定？", "宪法", "法律基础"),
            ("违法行为应当承担：", "相应法律责任", "法律基础"),
            ("维护民族团结我们应该：", "互相尊重、互帮互助", "国情与责任"),
            ("参加选举是公民的：", "权利", "法律基础"),
            ("节约资源、保护环境是：", "每个人的责任", "国情与责任")],
    }
    for g, items in moral_seed.items():
        for i, (stem, answer, tag) in enumerate(items, 1):
            out.append({
                "id": f"local-moral-g{g}-q{i}", "subject": "道德与法治", "grade": g,
                "type": "fill_blank", "text": stem, "options": [], "answer": answer,
                "analysis": f"考查{tag}：牢记基本规则并落实到日常行动中。",
                "tags": [tag], "source": "自建·小学道德与法治基础题",
                "license": "CC0-1.0（个人与家庭使用）", "sourceUrl": "",
            })

    out.sort(key=lambda q: (q["grade"], q["subject"], q["id"]))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "local_bank.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    grade6 = [q for q in out if q["grade"] == 6]
    (OUTPUT_DIR / "grade6_bank.json").write_text(
        json.dumps(grade6, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    by_grade = Counter(q["grade"] for q in out)
    by_subject = Counter(q["subject"] for q in out)
    print(f"已生成 local_bank.json: {len(out)} 题，来源包 {len(sources_used)} 个")
    print("年级分布:", dict(sorted(by_grade.items())))
    print("学科分布:", dict(by_subject))


if __name__ == "__main__":
    main()
