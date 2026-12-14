#!/usr/bin/env python3
"""可选 AI 能力：OpenAI 兼容接口（支持 DeepSeek / 通义 / 智谱 / Kimi / 本地 Ollama 等）。

未配置 API Key 时，程序完全离线运行，识别结果由 core.py 的规则引擎给出。
题目照片与学习数据默认不上传；只有用户显式点击 AI 按钮时才会发起请求。
"""
from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from core import get_settings, stage_of

SYSTEM_ANALYZE = """你是中小学家庭作业辅导老师。请从作业照片中识别题目并分析。
只输出 JSON，不要输出其他文字，字段如下：
{
 "stem": "题目原文（保留题号与小问）",
 "subject": "学科名称",
 "grade": "年级数字1-9",
 "student_answer": "照片中学生的作答，没有则为空",
 "correct_answer": "正确答案，无法确定则为空",
 "analysis": "面向小学生的分步讲解，简明、口语化",
 "error_type": "错因：计算错误/概念错误/审题错误/单位换算错误/未作答/思路错误",
 "tags": ["知识点1", "知识点2"],
 "difficulty": 1到5的整数
}
不要虚构照片中不存在的内容。"""


def enabled() -> bool:
    s = get_settings()
    return s.get("ai_enabled") == "1" and bool(s.get("ai_api_key") and s.get("ai_base_url"))


def _endpoint() -> str:
    base = get_settings().get("ai_base_url", "").rstrip("/")
    return base + "/chat/completions"


def _post(payload: dict, timeout: int = 180) -> str:
    s = get_settings()
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        _endpoint(),
        data=data,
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
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"AI 服务返回 {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"AI 请求失败: {exc}") from exc
    try:
        return body["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"AI 返回格式异常: {str(body)[:400]}") from exc


def _json_from(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        text = m.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise RuntimeError("AI 没有返回 JSON 对象")
    return json.loads(text[start:end + 1])


def analyze_image(image_path: Path, subject_hint: str = "", grade: int = 6) -> dict:
    """把题目照片交给视觉模型识别。仅当用户主动点击时调用。"""
    s = get_settings()
    model = s.get("ai_vision_model") or s.get("ai_model")
    if not model:
        raise RuntimeError("请先填写 AI 模型名称（视觉识别需支持图片输入）")
    suffix = image_path.suffix.lower() or ".jpg"
    mime = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png" if suffix == ".png" else "image/webp"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    stage = stage_of(grade)
    hint = f"这张图大概率是{stage}{grade}年级{subject_hint}作业。" if subject_hint else f"这张图来自{stage}{grade}年级。"
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_ANALYZE},
            {"role": "user", "content": [
                {"type": "text", "text": hint + "请识别并分析这张作业照片。"},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
            ]},
        ],
    }
    return _json_from(_post(payload))


def explain(question: dict, focus: str = "") -> str:
    """针对一道错题生成讲解；失败时由调用方回退到本地解析。"""
    s = get_settings()
    model = s.get("ai_model")
    if not model:
        raise RuntimeError("请先填写 AI 模型名称")
    payload = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": (
                "你是耐心的中小学辅导老师。用不超过 400 字讲解这道题："
                "先说考查什么，再分步讲怎么想，最后点出容易错的地方。不要空泛表扬。"
            )},
            {"role": "user", "content": json.dumps({
                "年级": question.get("grade"),
                "学科": question.get("subject"), "题干": question.get("stem"),
                "学生答案": question.get("student_answer"),
                "正确答案": question.get("correct_answer"),
                "已有解析": question.get("analysis"),
                "错因": question.get("error_type"),
                "重点讲解知识点": focus,
            }, ensure_ascii=False)},
        ],
    }
    return _post(payload).strip()


def test_connection() -> dict:
    s = get_settings()
    model = s.get("ai_model")
    if not model:
        raise RuntimeError("请先填写 AI 模型名称")
    result = _post({
        "model": model,
        "messages": [{"role": "user", "content": "只回复：连接成功"}],
        "max_tokens": 32,
    }, timeout=30)
    return {"ok": True, "reply": result[:100]}
