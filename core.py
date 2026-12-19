#!/usr/bin/env python3
"""错题成长舱核心逻辑：本地数据库、错因分析、薄弱点、练习与组卷、备份。

仅使用 Python 标准库，数据全部保存在程序目录下的 data/ 中。
"""
from __future__ import annotations

import ast
import html
import json
import math
import re
import shutil
import sqlite3
import sys
from contextlib import contextmanager
import tempfile
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from latex_text import latex_to_text

DATA = ROOT / "data"
DB_PATH = DATA / "study.db"
IMAGE_DIR = DATA / "images"
PAPER_DIR = DATA / "papers"
BANK_PATH = DATA / "banks" / "local_bank.json"
LEGACY_BANK_PATH = DATA / "banks" / "grade6_bank.json"
# 发布包中的内置题库放在项目根目录 banks/；data/banks/ 保留给用户自定义覆盖。
PACKAGED_BANK_PATH = ROOT / "banks" / "local_bank.json"
PACKAGED_LEGACY_BANK_PATH = ROOT / "banks" / "grade6_bank.json"
BACKUP_DIR = DATA / "backups"
MANIFEST_VERSION = 2

STAGE_SUBJECTS = {
    "小学": ["语文", "数学", "英语", "科学", "道德与法治"],
    "初中": ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "地理", "道德与法治"],
}
SUBJECTS = sorted({s for v in STAGE_SUBJECTS.values() for s in v})


def stage_of(grade) -> str:
    try:
        return "小学" if int(grade) <= 6 else "初中"
    except (TypeError, ValueError):
        return "小学"


def subjects_for(grade) -> list[str]:
    return STAGE_SUBJECTS[stage_of(grade)]


def normalize_grade(value, default: int = 6) -> int:
    try:
        g = int(str(value).strip())
        return g if 1 <= g <= 9 else default
    except (TypeError, ValueError):
        return default


# K9 知识点关键词：(起始年级, 结束年级, 关键词列表)，离线兜底识别，AI 可用时由模型覆写
KEYWORD_TAGS = {
    "数学": {
        "20以内加减法": (1, 2, ["20以内", "十几加", "退位减", "凑十"]),
        "100以内数的认识": (1, 2, ["100以内", "两位数", "数位", "个位", "十位"]),
        "认识图形": (1, 2, ["长方形", "正方形", "三角形", "圆形", "图形"]),
        "人民币与时间": (1, 2, ["元", "角", "分", "钟表", "几点", "时间"]),
        "表内乘除法": (2, 4, ["乘法口诀", "表内乘", "乘法", "乘号", "×", "除法", "÷", "平均分"]),
        "万以内加减法": (2, 4, ["万以内", "三位数", "进位加", "退位减"]),
        "分数初步认识": (3, 5, ["几分之几", "分数", "平均分"]),
        "小数初步认识": (3, 5, ["小数点", "一位小数", "两位小数", "小数"]),
        "周长与面积": (3, 4, ["周长", "面积", "长乘宽", "边长"]),
        "质量与长度单位": (3, 4, ["千克", "克", "吨", "米", "厘米", "毫米"]),
        "分数四则运算": (5, 6, ["分数", "分母", "分子", "通分", "约分"]),
        "比和比例": (5, 6, ["比例", "比值", "比例尺", "成正比例", "成反比例"]),
        "百分数与利率": (5, 6, ["百分数", "利率", "折扣", "成数", "税率", "利息"]),
        "圆的面积与周长": (5, 6, ["圆", "半径", "直径", "圆周率", "周长", "扇形"]),
        "圆柱与圆锥": (6, 6, ["圆柱", "圆锥", "体积", "底面", "侧面积"]),
        "简易方程": (5, 6, ["方程", "未知数", "解方程", "等式"]),
        "行程问题": (4, 6, ["速度", "路程", "相遇", "追及", "每小时"]),
        "工程问题": (5, 6, ["工程", "工作效率", "合作完成"]),
        "负数": (6, 6, ["负数", "零下", "气温", "盈亏"]),
        "统计与概率": (4, 9, ["统计图", "平均数", "概率", "可能性", "条形", "折线"]),
        "有理数运算": (7, 7, ["有理数", "绝对值", "相反数", "乘方"]),
        "整式与因式分解": (7, 8, ["整式", "单项式", "多项式", "因式分解", "合并同类项"]),
        "一次方程与方程组": (7, 7, "一元一次方程 方程组 消元 代入 解方程".split()),
        "不等式": (7, 9, "不等式 解集 一元一次不等式".split()),
        "函数与图像": (8, 9, ["函数", "图像", "自变量", "坐标系", "一次函数", "反比例函数"]),
        "二次函数": (9, 9, ["二次函数", "抛物线", "顶点", "对称轴"]),
        "一元二次方程": (9, 9, ["一元二次方程", "根的判别式", "配方法", "求根公式"]),
        "三角形与全等": (7, 9, ["三角形", "全等", "内角和", "外角", "判定"]),
        "四边形": (8, 9, ["平行四边形", "矩形", "菱形", "正方形", "梯形"]),
        "圆几何": (9, 9, ["圆周角", "切线", "弦", "弧", "圆心角"]),
        "相似与勾股": (8, 9, ["相似", "勾股定理", "比例线段", "锐角三角函数"]),
    },
    "语文": {
        "汉语拼音": (1, 2, ["拼音", "声母", "韵母", "声调", "读音"]),
        "识字写字": (1, 4, ["字词", "生字", "组词", "笔顺", "错别字", "看拼音写词语"]),
        "词语运用": (3, 9, ["成语", "词语", "近义词", "反义词", "搭配", "词义"]),
        "句子与病句": (3, 9, ["病句", "修改", "标点", "关联词", "句式", "修辞"]),
        "古诗文积累": (3, 9, ["古诗", "文言文", "诗句", "默写", "古文", "译文"]),
        "阅读理解": (3, 9, ["阅读", "短文", "段落", "概括", "中心思想", "赏析"]),
        "习作表达": (1, 9, ["作文", "习作", "写作", "开头", "结尾", "构思"]),
        "名著与文学常识": (7, 9, ["名著", "作者", "文学常识", "人物", "情节"]),
    },
    "英语": {
        "字母与发音": (1, 3, ["字母", "发音", "音标", "元音", "辅音"]),
        "基础词汇": (3, 9, ["单词", "词汇", "拼写", "词义", "英译汉", "汉译英"]),
        "基础句型": (3, 6, ["句型", "对话", "问答", "选择合适的句子", "情景交际"]),
        "时态": (5, 9, ["时态", "现在进行时", "一般过去时", "将来时", "一般现在时", "现在完成时"]),
        "语法": (5, 9, ["语法", "名词", "动词", "形容词", "介词", "冠词", "从句", "情态动词", "非谓语"]),
        "比较级与最高级": (6, 9, ["比较级", "最高级", "than", "形容词比较"]),
        "完形与阅读": (7, 9, ["完形填空", "reading", "阅读", "passage", "短文"]),
        "书面表达": (7, 9, ["书面表达", "作文", "写信", "英语写作"]),
    },
    "科学": {
        "观察与探究": (1, 6, ["观察", "实验", "记录", "比较", "分类"]),
        "物质变化": (3, 9, ["物理变化", "化学变化", "溶解", "燃烧", "物质"]),
        "地球与宇宙": (3, 9, ["地球", "太阳", "月球", "季节", "昼夜", "天体"]),
        "生命科学": (3, 9, ["植物", "动物", "细胞", "生态", "遗传", "人体"]),
        "能量与运动": (3, 9, ["力", "能量", "运动", "电", "磁", "声音", "光"]),
    },
    "道德与法治": {
        "生活习惯与安全": (1, 6, ["安全", "规则", "习惯", "交通", "卫生", "礼貌"]),
        "道德与责任": (3, 9, ["诚信", "责任", "友善", "集体", "家庭", "社会公德"]),
        "法律基础": (7, 9, ["法律", "宪法", "权利", "义务", "违法", "犯罪"]),
        "国情与责任": (8, 9, ["国情", "国家", "民族", "文化", "公民"]),
    },
    "物理": {
        "声光热": (8, 9, ["声音", "音调", "光", "反射", "折射", "温度", "熔化", "沸腾"]),
        "力学": (8, 9, ["力", "重力", "摩擦力", "压强", "浮力", "牛顿", "杠杆"]),
        "电学": (9, 9, ["电流", "电压", "电阻", "电路", "欧姆定律", "电功率"]),
        "磁与能量": (9, 9, ["磁场", "电磁", "发电机", "电动机", "能量守恒"]),
        "实验探究": (8, 9, ["实验", "测量", "误差", "探究", "数据"]),
    },
    "化学": {
        "物质构成": (9, 9, ["分子", "原子", "元素", "离子", "化学式"]),
        "化学反应": (9, 9, ["化学反应", "方程式", "质量守恒", "化合", "分解"]),
        "溶液与酸碱盐": (9, 9, ["溶液", "溶解度", "酸", "碱", "盐", "pH"]),
        "金属与材料": (9, 9, ["金属", "合金", "铁", "铜", "氧化"]),
        "化学实验": (9, 9, ["实验", "仪器", "制取", "收集", "检验"]),
    },
    "生物": {
        "细胞与生命": (7, 7, ["细胞", "显微镜", "组织", "器官", "生命活动"]),
        "植物生理": (7, 8, ["光合作用", "呼吸作用", "蒸腾", "根", "叶"]),
        "人体生理": (7, 8, ["消化", "呼吸", "循环", "神经", "激素", "人体"]),
        "生殖与遗传": (8, 8, ["遗传", "变异", "生殖", "基因", "染色体"]),
        "生态与环境": (7, 9, ["生态", "食物链", "环境", "生物圈", "保护"]),
    },
    "历史": {
        "中国古代史": (7, 8, ["夏", "商", "周", "秦", "汉", "唐", "宋", "明", "清", "古代"]),
        "中国近现代史": (8, 9, ["鸦片战争", "洋务", "辛亥革命", "五四", "抗日", "新中国成立", "改革开放"]),
        "世界古代史": (7, 8, ["希腊", "罗马", "中世纪", "文艺复兴", "古代文明"]),
        "世界近现代史": (9, 9, ["工业革命", "法国大革命", "世界大战", "冷战", "全球化"]),
        "历史材料分析": (7, 9, ["材料", "史料", "背景", "影响", "评价"]),
    },
    "地理": {
        "地球与地图": (7, 7, ["地球", "经纬", "地图", "比例尺", "等高线", "板块"]),
        "气候与自然": (7, 8, ["气候", "气温", "降水", "季风", "自然带"]),
        "中国地理": (8, 8, ["中国", "省级", "地形", "河流", "长江", "黄河"]),
        "世界地理": (7, 8, ["世界", "洲", "大洋", "国家", "地区"]),
        "区域与人地关系": (9, 9, ["区域", "农业", "工业", "城市", "可持续发展"]),
    },
}


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_dirs() -> None:
    for d in (DATA, IMAGE_DIR, PAPER_DIR, BACKUP_DIR):
        d.mkdir(parents=True, exist_ok=True)


@contextmanager
def connect():
    """数据库连接上下文：退出时提交并真正关闭连接。

    sqlite3 自带的 ``with conn`` 只管理事务、不会关闭连接；长期运行的服务
    若累积未关闭连接，会锁住 study.db，导致换机搬移目录或恢复备份失败。
    """
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    ensure_dirs()
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                subject TEXT NOT NULL DEFAULT '数学',
                grade INTEGER NOT NULL DEFAULT 6,
                source TEXT NOT NULL DEFAULT '',
                stem TEXT NOT NULL,
                student_answer TEXT NOT NULL DEFAULT '',
                correct_answer TEXT NOT NULL DEFAULT '',
                analysis TEXT NOT NULL DEFAULT '',
                error_type TEXT NOT NULL DEFAULT '',
                difficulty INTEGER NOT NULL DEFAULT 3,
                image_path TEXT NOT NULL DEFAULT '',
                mastery REAL NOT NULL DEFAULT 0.2,
                review_round INTEGER NOT NULL DEFAULT 0,
                next_review TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS question_tags (
                question_id INTEGER NOT NULL,
                tag TEXT NOT NULL,
                PRIMARY KEY (question_id, tag),
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS practice_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER,
                created_at TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT '练习',
                correct INTEGER NOT NULL DEFAULT 0,
                answer TEXT NOT NULL DEFAULT '',
                score REAL NOT NULL DEFAULT 0,
                detail TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                title TEXT NOT NULL,
                subject TEXT NOT NULL,
                config TEXT NOT NULL DEFAULT '{}',
                items TEXT NOT NULL DEFAULT '[]'
            );
            CREATE TABLE IF NOT EXISTS ai_variants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                difficulty TEXT NOT NULL DEFAULT 'medium',
                stem TEXT NOT NULL,
                answer TEXT NOT NULL DEFAULT '',
                analysis TEXT NOT NULL DEFAULT '',
                tags TEXT NOT NULL DEFAULT '[]',
                student_answer TEXT NOT NULL DEFAULT '',
                correct INTEGER NOT NULL DEFAULT -1,
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS animations (
                question_id INTEGER PRIMARY KEY,
                created_at TEXT NOT NULL,
                svg TEXT NOT NULL,
                narration TEXT NOT NULL DEFAULT '[]',
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_variants_q ON ai_variants(question_id);
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_questions_subject ON questions(subject);
            CREATE INDEX IF NOT EXISTS idx_questions_next ON questions(next_review);
            CREATE INDEX IF NOT EXISTS idx_practice_time ON practice_records(created_at);
            """
        )
        defaults = {
            "student_name": "孩子",
            "grade": "6",
            "ai_base_url": "",
            "ai_api_key": "",
            "ai_model": "",
            "ai_vision_model": "",
            "ai_enabled": "0",
        }
        for k, v in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", (k, v)
            )
        # 宠物系统表（2.0）
        try:
            import pet as pet_mod
            pet_mod._ensure_table(conn)
        except Exception:
            pass


def get_settings() -> dict:
    with connect() as conn:
        return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}


def set_settings(values: dict) -> dict:
    with connect() as conn:
        for k, v in values.items():
            if k in {
                "student_name", "grade", "ai_base_url", "ai_api_key",
                "ai_model", "ai_vision_model", "ai_enabled",
            }:
                conn.execute(
                    "INSERT INTO settings(key,value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, str(v)),
                )
    return get_settings()


# ---------------------------------------------------------------- 分析与标签

def detect_tags(stem: str, subject: str, grade: int | None = None) -> list[str]:
    """离线知识点识别：按年级范围与关键词命中次数排序，返回最多 3 个。"""
    table = KEYWORD_TAGS.get(subject, {})
    scores = []
    for tag, (lo, hi, words) in table.items():
        if grade is not None and not (lo <= int(grade) <= hi):
            continue
        hits = sum(1 for w in words if w in stem)
        if hits:
            scores.append((hits, tag))
    scores.sort(key=lambda x: (-x[0], x[1]))
    return [tag for _, tag in scores[:3]]


def infer_error_type(student: str, correct: str, analysis: str = "",
                     subject: str = "数学") -> str:
    s = (student or "").strip()
    c = (correct or "").strip()
    if not s:
        return "未作答"
    if not c:
        return "待补充正确答案"
    if s.replace(" ", "") == c.replace(" ", ""):
        return "答案一致（需复核）"
    sn, cn = _to_number(s), _to_number(c)
    if subject not in ("数学", "物理", "化学"):
        return "知识点掌握不牢或审题偏差"
    if sn is not None and cn is not None:
        if sn > 0 and cn > 0:
            ratio = max(sn, cn) / min(sn, cn)
            if abs(ratio - 10) < 1e-9 or abs(ratio - 100) < 1e-9:
                return "单位换算或小数点错误"
        if sn == -cn:
            return "符号方向错误"
        return "计算过程错误"
    if "因为" in analysis and "所以" in analysis:
        return "解题思路错误"
    return "概念或审题错误"


def _to_number(text: str):
    m = re.search(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
    if not m:
        return None
    try:
        return float(m.group())
    except ValueError:
        return None


def next_interval(round_index: int) -> int:
    return [1, 2, 4, 7, 15, 30][min(round_index, 5)]


def apply_answer_state(mastery: float, correct: bool, round_index: int):
    """返回更新后的掌握度、复习轮次与下次复习日期。"""
    if correct:
        mastery = min(1.0, mastery + 0.25)
        round_index += 1
    else:
        mastery = max(0.0, mastery - 0.30)
        round_index = 0
    nxt = (datetime.now() + timedelta(days=next_interval(round_index))).strftime("%Y-%m-%d")
    return round(mastery, 3), round_index, nxt


def status_of(mastery: float) -> str:
    if mastery >= 0.8:
        return "已掌握"
    if mastery >= 0.4:
        return "复习中"
    return "待巩固"


# ---------------------------------------------------------------- 错题 CRUD

def _escape_like(text: str) -> str:
    """转义 SQL LIKE 通配符，防止用户输入中的 % 和 _ 被当作通配符。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_questions(filters: dict | None = None) -> list[dict]:
    filters = filters or {}
    where, args = [], []
    if filters.get("subject"):
        where.append("q.subject=?")
        args.append(filters["subject"])
    if filters.get("grade"):
        where.append("q.grade=?")
        args.append(normalize_grade(filters["grade"]))
    if filters.get("status"):
        if filters["status"] == "已掌握":
            where.append("q.mastery>=0.8")
        elif filters["status"] == "复习中":
            where.append("q.mastery>=0.4 AND q.mastery<0.8")
        elif filters["status"] == "待巩固":
            where.append("q.mastery<0.4")
    if filters.get("q"):
        where.append("(q.stem LIKE ? ESCAPE '\\' OR q.source LIKE ? ESCAPE '\\')")
        kw = f"%{_escape_like(filters['q'])}%"
        args.extend([kw, kw])
    sql = "SELECT q.* FROM questions q"
    if filters.get("tag"):
        # JOIN 中的占位符位于 WHERE 之前，参数必须排在最前，否则会与学科/年级条件错绑
        sql += " JOIN question_tags t ON t.question_id=q.id AND t.tag=?"
        args.insert(0, filters["tag"])
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY q.id DESC LIMIT ?"
    args.append(int(filters.get("limit", 300)))
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(sql, args)]
        for row in rows:
            row["tags"] = [
                r["tag"] for r in conn.execute(
                    "SELECT tag FROM question_tags WHERE question_id=? ORDER BY tag", (row["id"],)
                )
            ]
            row["status"] = status_of(row["mastery"])
    return rows


def get_question(qid: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["tags"] = [
            r["tag"] for r in conn.execute(
                "SELECT tag FROM question_tags WHERE question_id=? ORDER BY tag", (qid,)
            )
        ]
        item["status"] = status_of(item["mastery"])
        item["history"] = [
            dict(r) for r in conn.execute(
                "SELECT created_at, kind, correct, answer FROM practice_records "
                "WHERE question_id=? ORDER BY id DESC LIMIT 20", (qid,)
            )
        ]
        return item


def save_question(data: dict) -> int:
    allowed = [
        "subject", "grade", "source", "stem", "student_answer", "correct_answer",
        "analysis", "error_type", "difficulty", "image_path", "note",
    ]
    row = {k: data.get(k, "") for k in allowed}
    if not str(row["stem"]).strip():
        raise ValueError("题目原文不能为空")
    row["subject"] = row["subject"] or "数学"
    row["grade"] = normalize_grade(row["grade"])
    row["difficulty"] = max(1, min(5, int(row["difficulty"] or 3)))
    tags = data.get("tags") or detect_tags(row["stem"], row["subject"], row["grade"])
    if not row["error_type"]:
        row["error_type"] = infer_error_type(
            row["student_answer"], row["correct_answer"], row["analysis"], row["subject"]
        )
    ts = now_str()
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO questions
               (created_at, updated_at, subject, grade, source, stem, student_answer,
                correct_answer, analysis, error_type, difficulty, image_path, note)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (ts, ts, row["subject"], row["grade"], row["source"], row["stem"],
             row["student_answer"], row["correct_answer"], row["analysis"],
             row["error_type"], row["difficulty"], row["image_path"], row["note"]),
        )
        qid = cur.lastrowid
        for tag in dict.fromkeys(tags):
            if str(tag).strip():
                conn.execute(
                    "INSERT OR IGNORE INTO question_tags(question_id,tag) VALUES(?,?)",
                    (qid, str(tag).strip()),
                )
    # 事务已提交，宠物奖励使用独立连接，避免嵌套写锁
    pet_award = None
    try:
        import pet as pet_mod
        pet_award = pet_mod.award_question()
    except Exception:
        pet_award = None
    if pet_award is not None:
        return {"id": qid, "pet": pet_award}
    return qid


def update_question(qid: int, data: dict) -> bool:
    allowed = [
        "subject", "grade", "source", "stem", "student_answer", "correct_answer",
        "analysis", "error_type", "difficulty", "note", "mastery",
    ]
    sets, args = [], []
    for k in allowed:
        if k in data:
            if k == "grade":
                args.append(normalize_grade(data[k]))
            elif k == "mastery":
                args.append(max(0.0, min(1.0, float(data[k]))))
            elif k == "difficulty":
                args.append(max(1, min(5, int(data[k] or 3))))
            else:
                args.append(data[k])
            sets.append(f"{k}=?")
    if not sets:
        return False
    sets.append("updated_at=?")
    args.append(now_str())
    args.append(qid)
    with connect() as conn:
        cur = conn.execute(f"UPDATE questions SET {','.join(sets)} WHERE id=?", args)
        if cur.rowcount == 0:
            return False
        if "tags" in data:
            conn.execute("DELETE FROM question_tags WHERE question_id=?", (qid,))
            for tag in data["tags"]:
                if str(tag).strip():
                    conn.execute(
                        "INSERT OR IGNORE INTO question_tags(question_id,tag) VALUES(?,?)",
                        (qid, str(tag).strip()),
                    )
    return True


def delete_question(qid: int) -> bool:
    with connect() as conn:
        row = conn.execute("SELECT image_path FROM questions WHERE id=?", (qid,)).fetchone()
        if not row:
            return False
        conn.execute("DELETE FROM practice_records WHERE question_id=?", (qid,))
        conn.execute("DELETE FROM question_tags WHERE question_id=?", (qid,))
        conn.execute("DELETE FROM questions WHERE id=?", (qid,))
        img = row["image_path"]
        if img and img.startswith("images/"):
            target = DATA / img
            if target.exists():
                target.unlink()
    return True


def record_practice(qid: int, correct: bool, answer: str = "",
                    kind: str = "练习", detail: str = "") -> dict:
    with connect() as conn:
        row = conn.execute(
            "SELECT mastery, review_round FROM questions WHERE id=?", (qid,)
        ).fetchone()
        if not row:
            raise ValueError("题目不存在")
        mastery, round_index, nxt = apply_answer_state(
            row["mastery"], correct, row["review_round"]
        )
        conn.execute(
            "UPDATE questions SET mastery=?, review_round=?, next_review=?, updated_at=? WHERE id=?",
            (mastery, round_index, nxt, now_str(), qid),
        )
        conn.execute(
            "INSERT INTO practice_records(question_id,created_at,kind,correct,answer,detail) "
            "VALUES(?,?,?,?,?,?)",
            (qid, now_str(), kind, 1 if correct else 0, answer, detail),
        )
        result = {"mastery": mastery, "next_review": nxt, "status": status_of(mastery)}
    # 事务已提交，宠物奖励使用独立连接，避免嵌套写锁
    try:
        import pet as pet_mod
        award = pet_mod.award_practice(bool(correct))
        if award:
            result["pet"] = award
    except Exception:
        pass
    return result


# ---------------------------------------------------------------- 统计与推荐

def overview(grade: int | None = None, subject: str | None = None) -> dict:
    where, args = [], []
    if grade:
        where.append("grade=?")
        args.append(normalize_grade(grade))
    if subject:
        where.append("subject=?")
        args.append(subject)
    clause = " WHERE " + " AND ".join(where) if where else ""
    today = datetime.now().strftime("%Y-%m-%d")
    with connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) c FROM questions{clause}", args).fetchone()["c"]
        mastered = conn.execute(
            f"SELECT COUNT(*) c FROM questions{clause}{' AND' if clause else ' WHERE'} mastery>=0.8", args
        ).fetchone()["c"]
        reviewing = conn.execute(
            f"SELECT COUNT(*) c FROM questions{clause}{' AND' if clause else ' WHERE'} mastery>=0.4 AND mastery<0.8", args
        ).fetchone()["c"]
        if where:
            practice = conn.execute(
                """SELECT COUNT(*) c FROM practice_records p JOIN questions q ON q.id=p.question_id
                   WHERE """ + " AND ".join(f"q.{w}" for w in where), args
            ).fetchone()["c"]
            correct = conn.execute(
                """SELECT COUNT(*) c FROM practice_records p JOIN questions q ON q.id=p.question_id
                   WHERE p.correct=1 AND """ + " AND ".join(f"q.{w}" for w in where), args
            ).fetchone()["c"]
        else:
            practice = conn.execute("SELECT COUNT(*) c FROM practice_records").fetchone()["c"]
            correct = conn.execute("SELECT COUNT(*) c FROM practice_records WHERE correct=1").fetchone()["c"]
        due_sql = f"SELECT COUNT(*) c FROM questions WHERE next_review!='' AND next_review<=?{clause.replace(' WHERE ', ' AND ')}"
        due = conn.execute(due_sql, [today] + args).fetchone()["c"]
        by_subject = [
            dict(r) for r in conn.execute(
                "SELECT subject, COUNT(*) count, ROUND(AVG(mastery),3) avg_mastery "
                f"FROM questions{clause} GROUP BY subject ORDER BY count DESC", args
            )
        ]
        by_grade = [
            dict(r) for r in conn.execute(
                "SELECT grade, COUNT(*) count, ROUND(AVG(mastery),3) avg_mastery "
                f"FROM questions{clause} GROUP BY grade ORDER BY grade", args
            )
        ]
        recent = [
            dict(r) for r in conn.execute(
                f"SELECT substr(created_at,1,10) day, COUNT(*) count FROM questions{clause} "
                "GROUP BY day ORDER BY day DESC LIMIT 30", args
            )
        ]
        repeated = [
            dict(r) for r in conn.execute(
                """SELECT q.id, q.grade, substr(q.stem,1,42) stem, COUNT(*) wrong_times
                   FROM practice_records p JOIN questions q ON q.id=p.question_id
                   WHERE p.correct=0""" + ("" if not where else " AND " + " AND ".join(f"q.{w}" for w in where)) +
                " GROUP BY q.id HAVING wrong_times>=2 ORDER BY wrong_times DESC LIMIT 10", args
            )
        ]
    return {
        "total": total, "mastered": mastered, "reviewing": reviewing,
        "due": due, "practice": practice,
        "accuracy": round(correct / practice, 4) if practice else 0,
        "by_subject": by_subject, "by_grade": by_grade, "recent": recent, "repeated": repeated,
    }


def weak_points(subject: str | None = None, grade: int | None = None,
                limit: int = 10) -> list[dict]:
    cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    cond, args = [], []
    if subject:
        cond.append("q.subject=?")
        args.append(subject)
    if grade:
        cond.append("q.grade=?")
        args.append(normalize_grade(grade))
    clause = (" WHERE " + " AND ".join(cond)) if cond else ""
    with connect() as conn:
        rows = conn.execute(
            f"""SELECT q.id, q.mastery, q.subject, q.grade, t.tag
                FROM question_tags t JOIN questions q ON q.id=t.question_id{clause}""", args
        ).fetchall()
        recent = conn.execute(
            """SELECT q.grade, q.subject, t.tag,
                      SUM(CASE WHEN p.correct=1 THEN 1 ELSE 0 END) ok, COUNT(*) total
               FROM practice_records p
               JOIN question_tags t ON t.question_id=p.question_id
               JOIN questions q ON q.id=p.question_id
               WHERE p.created_at>=?""" + ("" if not cond else " AND " + " AND ".join(cond)) +
            " GROUP BY q.grade, q.subject, t.tag", [cutoff] + args
        ).fetchall()
    rates = {
        (r["grade"], r["subject"], r["tag"]): (r["ok"] / r["total"] if r["total"] else None)
        for r in recent
    }
    bucket: dict[tuple[int, str, str], list[float]] = defaultdict(list)
    for r in rows:
        bucket[(r["grade"], r["subject"], r["tag"])].append(r["mastery"])
    result = []
    for (g, sub, tag), values in bucket.items():
        unresolved = sum(1 for v in values if v < 0.8)
        rate = rates.get((g, sub, tag))
        priority = unresolved * 2 + (1 - rate) * 5 if rate is not None else unresolved * 2 + 1
        result.append({
            "grade": g, "subject": sub, "tag": tag, "total": len(values),
            "unresolved": unresolved,
            "accuracy": round(rate, 3) if rate is not None else None,
            "priority": round(priority, 2),
        })
    result.sort(key=lambda x: (-x["priority"], x["tag"]))
    return result[:limit]


def due_questions(limit: int = 20, grade: int | None = None) -> list[dict]:
    today = datetime.now().strftime("%Y-%m-%d")
    sql = "SELECT * FROM questions WHERE next_review!='' AND next_review<=?"
    args = [today]
    if grade:
        sql += " AND grade=?"
        args.append(normalize_grade(grade))
    sql += " ORDER BY next_review, id LIMIT ?"
    args.append(limit)
    with connect() as conn:
        rows = conn.execute(sql, args).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- 题库与练习

_bank_cache: list[dict] | None = None
_bank_mtime: float = 0
_bank_key: str = ""
_bank_path: Path | None = None


def bank_candidates() -> list[Path]:
    """题库候选路径：用户自定义优先，内置题库兜底。"""
    candidates = [
        BANK_PATH, PACKAGED_BANK_PATH,
        LEGACY_BANK_PATH, PACKAGED_LEGACY_BANK_PATH,
    ]
    result: list[Path] = []
    seen: set[str] = set()
    for path in candidates:
        marker = str(path.resolve()) if path.exists() else str(path)
        if marker in seen:
            continue
        seen.add(marker)
        result.append(path)
    return result


def current_bank_path() -> Path | None:
    """返回本次实际加载的题库文件，便于诊断。"""
    return _bank_path


def load_bank() -> list[dict]:
    global _bank_cache, _bank_mtime, _bank_key, _bank_path
    for path in bank_candidates():
        if not path.exists():
            continue
        try:
            mtime = path.stat().st_mtime
            key = f"{path.resolve()}|{mtime}"
            if _bank_cache is not None and key == _bank_key:
                return _bank_cache
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError("题库根节点必须是题目数组")
            _bank_cache = data
            _bank_mtime = mtime
            _bank_key = key
            _bank_path = path
            return _bank_cache
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"[题库] 跳过损坏文件 {path}: {exc}", file=sys.stderr)
            continue
    _bank_cache = None
    _bank_key = ""
    _bank_path = None
    return []


def search_bank(subject: str, grade: int | None = None, tags: list[str] | None = None,
                limit: int = 10, exclude_ids: set[str] | None = None) -> list[dict]:
    tags = [t for t in (tags or []) if t]
    pool = [q for q in load_bank() if q.get("subject") == subject]
    if grade:
        g = normalize_grade(grade)
        pool = [q for q in pool if normalize_grade(q.get("grade"), 0) == g]
    if tags:
        scored = []
        for q in pool:
            hit = len(set(q.get("tags", [])) & set(tags))
            if hit:
                scored.append((hit, q))
        scored.sort(key=lambda x: -x[0])
        pool = [q for _, q in scored]
    if exclude_ids:
        pool = [q for q in pool if q["id"] not in exclude_ids]
    return pool[:limit]


def generate_variants(qid: int | None = None, subject: str = "数学",
                      grade: int | None = None, tags: list[str] | None = None,
                      count: int = 3) -> list[dict]:
    if qid:
        q = get_question(qid)
        if q:
            subject, grade = q["subject"], q["grade"]
            tags = tags or q["tags"]
    picked = search_bank(subject, grade, tags, limit=count * 3)
    if len(picked) < count:
        picked += search_bank(subject, grade, [], limit=count * 3,
                              exclude_ids={p["id"] for p in picked})
    if len(picked) < count:
        picked += search_bank(subject, None, [], limit=count * 3,
                              exclude_ids={p["id"] for p in picked})
    return picked[:count]


# ---------------------------------------------------------------- 组卷与打印

def create_paper(config: dict) -> int:
    subject = config.get("subject", "数学")
    grade = normalize_grade(config.get("grade", 6))
    tags = [str(t).strip() for t in (config.get("tags") or []) if str(t).strip()]
    count = max(1, min(int(config.get("count", 10)), 50))
    source = config.get("source", "混合")
    include_answer = bool(config.get("include_answer", False))
    label = f"{'小学' if grade <= 6 else '初中'}{grade}年级"
    title = config.get("title") or f"{label}{subject}专项练习卷"
    items = []

    def wrong_items(need: int) -> list[dict]:
        if need <= 0:
            return []
        pool = list_questions({"subject": subject, "grade": grade, "limit": 1000})
        if tags:
            pool = [q for q in pool if set(q["tags"]) & set(tags)]
        pool.sort(key=lambda q: q["mastery"])
        return [{
            "origin": "wrong", "question_id": q["id"], "text": q["stem"],
            "options": [], "answer": q["correct_answer"], "analysis": q["analysis"],
            "tags": q["tags"], "type": "解答",
        } for q in pool[:need]]

    def bank_item(q: dict) -> dict:
        return {
            "origin": "bank", "bank_id": q["id"], "text": q["text"],
            "grade": q.get("grade"), "options": q.get("options", []),
            "answer": q.get("answer", ""), "analysis": q.get("analysis", ""),
            "tags": q.get("tags", []), "type": q.get("type", "填空"),
        }

    if source == "错题":
        # 只使用错题：未指定知识点时取本年级本学科全部错题，绝不混入题库题
        items = wrong_items(count)
    else:
        if source == "混合":
            items = wrong_items(count // 2)
        remain = count - len(items)
        if remain > 0:
            for q in search_bank(subject, grade, tags, limit=remain + 10)[:remain]:
                items.append(bank_item(q))
        if len(items) < count:
            # 本年级题库不足时，用同学科其他年级题目补足，卷面标注来源年级
            used = {i.get("bank_id", "") for i in items}
            for q in search_bank(subject, None, [], limit=count,
                                 exclude_ids=used)[:count - len(items)]:
                items.append(bank_item(q))

    stored_config = {
        "subject": subject, "grade": grade, "tags": tags, "count": count,
        "source": source, "include_answer": include_answer,
    }
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO papers(created_at,title,subject,config,items) VALUES(?,?,?,?,?)",
            (now_str(), title, subject, json.dumps(stored_config, ensure_ascii=False),
             json.dumps(items, ensure_ascii=False)),
        )
        return cur.lastrowid


def list_papers() -> list[dict]:
    with connect() as conn:
        return [
            {"id": r["id"], "created_at": r["created_at"], "title": r["title"],
             "subject": r["subject"],
             "grade": json.loads(r["config"]).get("grade"),
             "count": len(json.loads(r["items"]))}
            for r in conn.execute("SELECT * FROM papers ORDER BY id DESC LIMIT 100")
        ]


def get_paper(pid: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM papers WHERE id=?", (pid,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["config"] = json.loads(item["config"])
        item["items"] = json.loads(item["items"])
        return item


def delete_paper(pid: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM papers WHERE id=?", (pid,))
        return cur.rowcount > 0


PRINT_CSS = """
@page { size: A4; margin: 18mm 16mm; }
* { box-sizing: border-box; }
body { font-family: "Microsoft YaHei", SimSun, sans-serif; color: #111; font-size: 14px; line-height: 1.7; }
.paper-head { text-align: center; border-bottom: 2px solid #222; padding-bottom: 8px; margin-bottom: 10px; }
.paper-head h1 { font-size: 22px; margin: 0 0 6px; letter-spacing: 2px; }
.meta { display: flex; justify-content: space-between; font-size: 13px; }
.q { margin: 14px 0 22px; break-inside: avoid; }
.q-title { font-weight: 600; }
.q-options { margin: 4px 0 0 2em; display: grid; grid-template-columns: 1fr 1fr; gap: 2px 18px; }
.q-space { border-bottom: 1px dashed #bbb; height: 34px; margin-top: 6px; }
.answers { page-break-before: always; }
.answers h2 { font-size: 18px; border-bottom: 1px solid #333; padding-bottom: 4px; }
.answer-item { margin: 8px 0; }
.tag { color: #666; font-size: 12px; font-weight: normal; }
@media print { .no-print { display: none; } .q-space { height: 42px; } }
.no-print { position: fixed; top: 8px; right: 8px; }
.no-print button { padding: 8px 14px; font-size: 14px; cursor: pointer; }
"""


TYPE_LABELS = {
    "single_choice": "单选题", "multiple_choice": "多选题", "choice": "选择题",
    "fill_blank": "填空题", "solution": "解答题", "true_false": "判断题",
    "short_answer": "简答题", "other": "其他",
}


def normalize_options(opts) -> list[str]:
    """兜底清洗选项：解析字典字符串 / 去除选项自带的字母前缀，返回纯文本。"""
    result = []
    for opt in opts or []:
        if isinstance(opt, dict):
            for k in sorted(opt, key=lambda x: str(x)):
                result.append(str(opt[k]).strip())
            continue
        s = str(opt).strip()
        if not s:
            continue
        if s.startswith("{") and s.endswith("}"):
            try:
                parsed = ast.literal_eval(s)
                if isinstance(parsed, dict):
                    for k in sorted(parsed, key=lambda x: str(x)):
                        result.append(str(parsed[k]).strip())
                    continue
            except (ValueError, SyntaxError):
                pass
        s = re.sub(r"^[A-Za-z][\.\、\:\)）]\s*", "", s)
        result.append(s)
    return [s for s in result if s]


def render_paper_html(paper: dict, include_answers: bool | None = None) -> str:
    show_answers = paper["config"].get("include_answer", False) if include_answers is None else include_answers
    parts = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<title>", html.escape(paper["title"]), "</title><style>", PRINT_CSS, "</style></head><body>",
        "<div class='no-print'><button onclick='window.print()'>打印 / 另存为 PDF</button></div>",
        "<div class='paper-head'><h1>", html.escape(paper["title"]), "</h1>",
        "<div class='meta'><span>姓名：____________</span><span>日期：____月____日</span>",
        "<span>用时：______ 分钟</span><span>得分：______</span></div></div>",
    ]
    for idx, item in enumerate(paper["items"], 1):
        parts.append("<div class='q'>")
        stem = latex_to_text(item["text"])
        parts.append(f"<div class='q-title'>{idx}. {html.escape(stem)}</div>")
        opts = normalize_options(item.get("options"))
        if opts:
            parts.append("<div class='q-options'>")
            for j, opt in enumerate(opts):
                label = chr(65 + j) if j < 26 else str(j + 1)
                parts.append(f"<div>{label}. {html.escape(latex_to_text(opt))}</div>")
            parts.append("</div>")
        parts.append("<div class='q-space'></div></div>")
    if show_answers:
        parts.append("<div class='answers'><h2>参考答案与解析</h2>")
        for idx, item in enumerate(paper["items"], 1):
            answer = latex_to_text(item.get("answer", ""))
            parts.append(
                f"<div class='answer-item'><b>{idx}.</b> 答案：{html.escape(answer)}"
            )
            if item.get("analysis"):
                parts.append(f"<br>解析：{html.escape(latex_to_text(item['analysis']))}")
            parts.append("</div>")
        parts.append("</div>")
    parts.append("</body></html>")
    return "".join(parts)


# ---------------------------------------------------------------- 备份与恢复

def export_backup() -> str:
    ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = BACKUP_DIR / f"错题成长舱_备份_{stamp}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        with connect() as conn:
            dest = sqlite3.connect(tmp_path / "study.db")
            conn.backup(dest)
            dest.close()
        manifest = {
            "version": MANIFEST_VERSION,
            "created_at": now_str(),
            "app": "错题成长舱",
            "counts": {
                "questions": len(list_questions({"limit": 100000})),
                "papers": len(list_papers()),
            },
        }
        (tmp_path / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(tmp_path / "study.db", "study.db")
            zf.write(tmp_path / "manifest.json", "manifest.json")
            for folder in ("images", "papers"):
                src = DATA / folder
                if src.exists():
                    for f in src.rglob("*"):
                        if f.is_file():
                            zf.write(f, f"{folder}/{f.relative_to(src).as_posix()}")
    # 只保留最近 20 份备份，防止 backups 目录无限增长
    try:
        backups = sorted(BACKUP_DIR.glob("错题成长舱_备份_*.zip"))
        for old in backups[:-20]:
            old.unlink(missing_ok=True)
    except OSError:
        pass
    return str(target.relative_to(ROOT)).replace("\\", "/")


def import_backup(zip_path: Path) -> dict:
    if not zip_path.exists() or zipfile.is_zipfile(zip_path) is False:
        raise ValueError("不是有效的备份压缩包")
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        if "study.db" not in names:
            raise ValueError("备份中缺少 study.db")
        manifest = {}
        if "manifest.json" in names:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            zf.extractall(tmp)
            tmp_path = Path(tmp)
            # 校验数据库可读性
            test = sqlite3.connect(tmp_path / "study.db")
            test.execute("SELECT COUNT(*) FROM questions").fetchone()
            test.close()
            ensure_dirs()
            backup_existing = DATA / f"study.db.before-import-{datetime.now():%Y%m%d%H%M%S}"
            if DB_PATH.exists():
                shutil.copy2(DB_PATH, backup_existing)
            # 清除旧库可能残留的 WAL/SHM，避免覆盖主库后出现新旧日志混用
            for suffix in ("-wal", "-shm", "-journal"):
                Path(str(DB_PATH) + suffix).unlink(missing_ok=True)
            shutil.copy2(tmp_path / "study.db", DB_PATH)
            # 兼容旧版备份：恢复后补齐升级新增的表（ai_variants / animations），
            # 否则旧库恢复后调用 AI 变式题与动画接口会报 "no such table"
            init_db()
            # 只替换备份包中确实存在的目录；备份缺失时保留现有 images/papers，
            # 避免恢复一个不含图片的旧备份导致照片永久丢失
            for folder in ("images", "papers"):
                src = tmp_path / folder
                if src.exists():
                    dest = DATA / folder
                    if dest.exists():
                        trash = DATA / f"{folder}.before-import-{datetime.now():%Y%m%d%H%M%S}"
                        shutil.move(str(dest), str(trash))
                    shutil.copytree(src, dest)
    return {"ok": True, "manifest": manifest, "rollback": str(backup_existing.name)}


# ---------------------------------------------------------------- AI 增强：变式题与动画
def save_variant(question_id: int, data: dict) -> int:
    """保存一道 AI 生成的变式题，返回 id。"""
    tags = data.get("tags") or []
    if not isinstance(tags, list):
        tags = [tags]
    difficulty = str(data.get("difficulty") or "medium")[:20]
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO ai_variants(question_id, created_at, difficulty, stem, answer, analysis, tags) "
            "VALUES(?,?,?,?,?,?,?)",
            (question_id, now_str(), difficulty,
             str(data.get("stem") or ""), str(data.get("answer") or ""),
             str(data.get("analysis") or ""),
             json.dumps([str(t) for t in tags], ensure_ascii=False)),
        )
        vid = cur.lastrowid
        # 每题只保留最近 20 条，避免反复出题把数据库与每一份备份无限撑大
        conn.execute(
            "DELETE FROM ai_variants WHERE question_id=? AND id NOT IN "
            "(SELECT id FROM ai_variants WHERE question_id=? ORDER BY id DESC LIMIT 20)",
            (question_id, question_id),
        )
        return vid


def list_variants(question_id: int, limit: int = 20) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM ai_variants WHERE question_id=? ORDER BY id DESC LIMIT ?",
            (question_id, limit),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["tags"] = json.loads(d.get("tags") or "[]")
        except Exception:
            d["tags"] = []
        out.append(d)
    return out


def grade_variant(variant_id: int, correct: bool, answer: str = "") -> dict:
    """给孩子在变式题上的作答打分，并回写。"""
    with connect() as conn:
        conn.execute(
            "UPDATE ai_variants SET correct=?, student_answer=? WHERE id=?",
            (1 if correct else 0, answer, variant_id),
        )
        row = conn.execute("SELECT * FROM ai_variants WHERE id=?", (variant_id,)).fetchone()
    return dict(row) if row else {}


def save_animation(question_id: int, svg: str, narration: list[dict]) -> None:
    """缓存一道题的动画讲解。"""
    with connect() as conn:
        conn.execute(
            "INSERT INTO animations(question_id, created_at, svg, narration) VALUES(?,?,?,?) "
            "ON CONFLICT(question_id) DO UPDATE SET "
            "created_at=excluded.created_at, svg=excluded.svg, narration=excluded.narration",
            (question_id, now_str(), svg, json.dumps(narration or [], ensure_ascii=False)),
        )


def get_animation(question_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM animations WHERE question_id=?", (question_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["narration"] = json.loads(d.get("narration") or "[]")
    except Exception:
        d["narration"] = []
    return d


def delete_animation(question_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM animations WHERE question_id=?", (question_id,))
        return cur.rowcount > 0
