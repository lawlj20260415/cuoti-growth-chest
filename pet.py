#!/usr/bin/env python3
"""宠物小窝 2.0：宠物养成激励系统。

设计原则：
- 宠物永远不死、永不惩罚：做错题也给少量奖励与安慰语；
- 所有学习行为（录入错题、复习作答、每日签到）都直接转化为宠物成长；
- 激励闭环：学习 → 经验/星光币 → 喂食玩耍 → 宠物进化 → 成就徽章。

仅使用 Python 标准库，数据保存在 data/study.db 的 pet 表中。
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

# 从 core 延迟导入，避免循环依赖（core 在函数调用时已完全加载）

# ---------------------------------------------------------------- 宠物定义
SPECIES = {
    "cat":     {"name": "小猫咪", "emoji": "🐱"},
    "dog":     {"name": "小狗勾", "emoji": "🐶"},
    "rabbit":  {"name": "小兔子", "emoji": "🐰"},
    "bear":    {"name": "小熊熊", "emoji": "🐻"},
    "panda":   {"name": "小熊猫", "emoji": "🐼"},
    "fox":     {"name": "小狐狸", "emoji": "🦊"},
    "penguin": {"name": "小企鹅", "emoji": "🐧"},
    "dino":    {"name": "小恐龙", "emoji": "🦕"},
}

# 经验阶段：<20 蛋，<200 幼年，<600 成长，>=600 完全体
STAGES = [
    {"key": "egg",     "name": "小蛋蛋", "min_exp": 0},
    {"key": "baby",    "name": "幼年期", "min_exp": 20},
    {"key": "teen",    "name": "成长期", "min_exp": 200},
    {"key": "master",  "name": "完全体", "min_exp": 600},
]

def level_of(exp: int) -> int:
    return min(30, exp // 80 + 1)

def stage_of(exp: int) -> dict:
    cur = STAGES[0]
    for s in STAGES:
        if exp >= s["min_exp"]:
            cur = s
    return cur

# ---------------------------------------------------------------- 商店
SHOP = [
    {"id": "biscuit",  "name": "小鱼饼干", "emoji": "🍪", "price": 10,  "exp": 20,  "mood": 5,  "kind": "food"},
    {"id": "feast",    "name": "美味大餐", "emoji": "🍱", "price": 25,  "exp": 60,  "mood": 8,  "kind": "food"},
    {"id": "cake",     "name": "成长蛋糕", "emoji": "🎂", "price": 50,  "exp": 150, "mood": 15, "kind": "food"},
    {"id": "yarn",     "name": "毛线球",   "emoji": "🧶", "price": 15,  "exp": 5,   "mood": 20, "kind": "toy"},
    {"id": "ball",     "name": "小皮球",   "emoji": "⚽", "price": 30,  "exp": 10,  "mood": 40, "kind": "toy"},
    {"id": "hat_top",  "name": "帅气礼帽", "emoji": "🎩", "price": 80,  "exp": 0,   "mood": 10, "kind": "hat", "hat": "🎩"},
    {"id": "scarf",    "name": "暖暖围巾", "emoji": "🧣", "price": 80,  "exp": 0,   "mood": 10, "kind": "hat", "hat": "🧣"},
    {"id": "crown",    "name": "荣耀皇冠", "emoji": "👑", "price": 200, "exp": 0,   "mood": 20, "kind": "hat", "hat": "👑"},
]

ACHIEVEMENTS = [
    {"key": "first_feed",  "name": "初次喂食",   "desc": "给宠物买第一份食物或玩具"},
    {"key": "hatch",       "name": "破壳而出",   "desc": "宠物经验达到 20，成功孵化"},
    {"key": "wk_2",        "name": "连续两周",   "desc": "连续 2 周都有学习"},
    {"key": "wk_4",        "name": "满月坚持",   "desc": "连续 4 周都有学习"},
    {"key": "wk_12",       "name": "学期伙伴",   "desc": "连续 12 周都有学习"},
    {"key": "correct_10",  "name": "小试牛刀",   "desc": "累计答对 10 道复习题"},
    {"key": "correct_50",  "name": "渐入佳境",   "desc": "累计答对 50 道复习题"},
    {"key": "correct_200", "name": "题海高手",   "desc": "累计答对 200 道复习题"},
    {"key": "coins_500",   "name": "小小富翁",   "desc": "累计获得 500 星光币"},
    {"key": "level_5",     "name": "五级小伙伴", "desc": "宠物达到 5 级"},
    {"key": "level_10",    "name": "十级伙伴",   "desc": "宠物达到 10 级"},
    {"key": "master_10",   "name": "十题全通",   "desc": "错题本里有 10 道题已掌握"},
]

# 宠物台词（按心情档位），随机播报
PHRASES_HAPPY = [
    "哇！主人今天超棒的！", "跟你一起学习真开心～", "我们又变强了一点点！",
    "嘿嘿，我最喜欢主人啦！", "今天也要加油鸭～",
]
PHRASES_NORMAL = [
    "主人，来复习几道题吧～", "我想快快长大，帮我攒点经验嘛！",
    "休息的时候也别忘了我哦～", "今天学什么新知识呀？",
]
PHRASES_LOW = [
    "主人好久没来看我了，好想你……", "我有点无聊了，做几道题陪我玩玩嘛～",
    "再不理我，我要长草啦～", "呜……复习题在等我，我也在等你。",
]
PHRASES_WRONG = [
    "没关系没关系，错题才是宝贝！", "再试一次，我相信你！",
    "弄懂它，下次就赢啦！", "错了也没关系，我陪你～",
]
PHRASES_HATCH = "哇！！我孵化啦！以后请多关照，一起变强吧！"


# ---------------------------------------------------------------- 数据层

def _ensure_table(conn) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS pet (
            id INTEGER PRIMARY KEY CHECK (id=1),
            species TEXT NOT NULL DEFAULT '',
            name TEXT NOT NULL DEFAULT '',
            exp INTEGER NOT NULL DEFAULT 0,
            coins INTEGER NOT NULL DEFAULT 30,
            total_coins INTEGER NOT NULL DEFAULT 30,
            mood INTEGER NOT NULL DEFAULT 80,
            hat TEXT NOT NULL DEFAULT '',
            last_active TEXT NOT NULL DEFAULT '',
            last_checkin TEXT NOT NULL DEFAULT '',
            streak INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS pet_achievements (
            key TEXT PRIMARY KEY,
            unlocked_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS pet_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            delta_coins INTEGER NOT NULL DEFAULT 0,
            delta_exp INTEGER NOT NULL DEFAULT 0
        );
        """
    )
    conn.execute("INSERT OR IGNORE INTO pet(id) VALUES(1)")


def _conn():
    from core import connect
    return connect()


def _now() -> str:
    from core import now_str
    return now_str()


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _week_key(dt: datetime | None = None) -> str:
    """ISO 周标识，如 2026-W51。打卡与任务按周计算，适配每周使用节奏。"""
    dt = dt or datetime.now()
    return f"{dt.isocalendar()[0]}-W{dt.isocalendar()[1]:02d}"


def _week_start(dt: datetime | None = None) -> str:
    """本周周一的日期字符串。"""
    dt = dt or datetime.now()
    monday = dt - timedelta(days=dt.weekday())
    return monday.strftime("%Y-%m-%d")


def _log(conn, kind: str, detail: str = "", dc: int = 0, de: int = 0) -> None:
    conn.execute(
        "INSERT INTO pet_log(created_at, kind, detail, delta_coins, delta_exp) VALUES(?,?,?,?,?)",
        (_now(), kind, detail, dc, de),
    )


def _row(conn) -> dict:
    r = conn.execute("SELECT * FROM pet WHERE id=1").fetchone()
    return dict(r)


def _save(conn, p: dict) -> None:
    conn.execute(
        """UPDATE pet SET species=?, name=?, exp=?, coins=?, total_coins=?, mood=?,
           hat=?, last_active=?, last_checkin=?, streak=? WHERE id=1""",
        (p["species"], p["name"], p["exp"], p["coins"], p["total_coins"], p["mood"],
         p["hat"], p["last_active"], p["last_checkin"], p["streak"]),
    )


def _mood_decay(p: dict) -> dict:
    """按闲置周数缓慢降低心情，下限 20（永不惩罚到 0）。

    节奏按周设计：错题不是天天有，孩子每周来一两次是完全正常的，
    1~3 周不来宠物只是有点想你，不会给任何负面反馈。
    """
    if not p["last_active"]:
        return p
    try:
        last = datetime.strptime(p["last_active"][:10], "%Y-%m-%d")
        idle_weeks = (datetime.now() - last).days // 7
    except ValueError:
        return p
    if idle_weeks > 0:
        p["mood"] = max(20, p["mood"] - idle_weeks * 12)
    return p


def _bump_achievement(conn, key: str) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO pet_achievements(key, unlocked_at) VALUES(?,?)",
        (key, _now()),
    )
    return cur.rowcount > 0


def _check_achievements(conn, p: dict) -> list[str]:
    """根据当前状态解锁成就，返回本次新解锁的 key 列表。"""
    from core import connect  # noqa: F401
    newly = []
    if p["exp"] >= 20 and _bump_achievement(conn, "hatch"):
        newly.append("hatch")
    for k, th in (("wk_2", 2), ("wk_4", 4), ("wk_12", 12)):
        if p["streak"] >= th and _bump_achievement(conn, k):
            newly.append(k)
    for k, th in (("level_5", 5), ("level_10", 10)):
        if level_of(p["exp"]) >= th and _bump_achievement(conn, k):
            newly.append(k)
    if p["total_coins"] >= 500 and _bump_achievement(conn, "coins_500"):
        newly.append("coins_500")
    # 累计答对数
    row = conn.execute(
        "SELECT COUNT(*) c FROM practice_records WHERE correct=1"
    ).fetchone()
    if row["c"] >= 10 and _bump_achievement(conn, "correct_10"):
        newly.append("correct_10")
    if row["c"] >= 50 and _bump_achievement(conn, "correct_50"):
        newly.append("correct_50")
    if row["c"] >= 200 and _bump_achievement(conn, "correct_200"):
        newly.append("correct_200")
    mrow = conn.execute(
        "SELECT COUNT(*) c FROM questions WHERE mastery>=0.8"
    ).fetchone()
    if mrow["c"] >= 10 and _bump_achievement(conn, "master_10"):
        newly.append("master_10")
    return newly


def _daily_checkin(conn, p: dict) -> tuple[dict, str, int]:
    """每周首次学习：连续周 streak 与周奖励。

    错题不是天天有，所以打卡按周计算：只要本周来过一次（录入或复习都算），
    连续周数就 +1 并发周奖励；同周内再来只加经验不重复发奖。
    """
    this_week = _week_key()
    if p["last_checkin"] and _week_key(datetime.strptime(p["last_checkin"], "%Y-%m-%d")) == this_week:
        return p, "", 0
    if p["last_checkin"]:
        try:
            last_week = _week_key(datetime.strptime(p["last_checkin"], "%Y-%m-%d"))
        except ValueError:
            last_week = ""
        # 上一周：连续；更早：重新计数
        prev = datetime.now() - timedelta(days=7)
        if last_week == _week_key(prev):
            p["streak"] += 1
            msg = f"连续 {p['streak']} 周坚持学习！奖励 {min(15 + p['streak'] * 5, 40)} 星光币 ⭐"
        else:
            p["streak"] = 1
            msg = "新的一周开始学习啦！奖励 20 星光币 ⭐"
    else:
        p["streak"] = 1
        msg = "新的一周开始学习啦！奖励 20 星光币 ⭐"
    bonus = min(15 + p["streak"] * 5, 40)
    p["coins"] += bonus
    p["total_coins"] += bonus
    p["last_checkin"] = _today()
    _log(conn, "checkin", msg, dc=bonus)
    return p, msg, bonus


# ---------------------------------------------------------------- 对外 API

def get_pet() -> dict:
    """返回宠物完整状态（含心情衰减、阶段、成就、商店、台词）。"""
    with _conn() as conn:
        _ensure_table(conn)
        p = _row(conn)
        if p["species"]:
            p = _mood_decay(p)
            _save(conn, p)
        unlocked = [r["key"] for r in conn.execute(
            "SELECT key FROM pet_achievements")]
    return _build_state(p, unlocked)


def _build_state(p: dict, unlocked: list[str]) -> dict:
    exp = p["exp"]
    lvl = level_of(exp)
    stage = stage_of(exp)
    species = SPECIES.get(p["species"], {"name": "", "emoji": ""})
    mood = p["mood"]
    if mood >= 65:
        phrase = random.choice(PHRASES_HAPPY)
    elif mood >= 35:
        phrase = random.choice(PHRASES_NORMAL)
    else:
        phrase = random.choice(PHRASES_LOW)
    checked_this_week = False
    if p["last_checkin"]:
        try:
            checked_this_week = _week_key(datetime.strptime(p["last_checkin"], "%Y-%m-%d")) == _week_key()
        except ValueError:
            checked_this_week = False
    exp_min = stage["min_exp"]
    next_stage = next((s for s in STAGES if s["min_exp"] > exp), None)
    progress = 1.0 if not next_stage else (exp - exp_min) / (next_stage["min_exp"] - exp_min)
    return {
        "adopted": bool(p["species"]),
        "species": p["species"], "species_name": species["name"],
        "emoji": species["emoji"] if stage["key"] != "egg" else "🥚",
        "name": p["name"],
        "exp": exp, "level": lvl,
        "stage": stage["name"], "stage_key": stage["key"],
        "next_stage_exp": next_stage["min_exp"] if next_stage else None,
        "stage_progress": round(min(1.0, progress), 3),
        "coins": p["coins"], "total_coins": p["total_coins"],
        "mood": mood, "hat": p["hat"],
        "streak": p["streak"], "last_checkin": p["last_checkin"],
        "checked_in_this_week": checked_this_week,
        "phrase": phrase,
        "unlocked": unlocked,
        "shop": SHOP, "achievements": ACHIEVEMENTS,
        "species_list": [{"key": k, "name": v["name"], "emoji": v["emoji"]}
                         for k, v in SPECIES.items()],
    }


def adopt(species: str, name: str) -> dict:
    if species not in SPECIES:
        raise ValueError("请选择一种宠物")
    name = (name or "").strip()[:12]
    if not name:
        raise ValueError("给宠物起个名字吧")
    with _conn() as conn:
        _ensure_table(conn)
        p = _row(conn)
        if p["species"]:
            raise ValueError("已经有宠物啦，一只就够啦～")
        p["species"] = species
        p["name"] = name
        p["last_active"] = _now()
        _save(conn, p)
        _log(conn, "adopt", f"领养了{name}")
    return get_pet()


def switch_species(species: str, name: str | None = None) -> dict:
    """中途更换宠物形象（可同时改名）；经验、星光币、连周、成就全部保留。"""
    if species not in SPECIES:
        raise ValueError("请选择一种宠物")
    with _conn() as conn:
        _ensure_table(conn)
        p = _row(conn)
        if not p["species"]:
            raise ValueError("请先领养一只宠物")
        old = p["name"]
        p["species"] = species
        if name is not None:
            new_name = (name or "").strip()[:12]
            if not new_name:
                raise ValueError("名字不能为空")
            p["name"] = new_name
        p["last_active"] = _now()
        _save(conn, p)
        _log(conn, "switch", f"{old} 变成了 {SPECIES[species]['name']}")
    return get_pet()


def _apply_checkin(p: dict, conn) -> tuple[dict, list[str], str]:
    p, msg, _bonus = _daily_checkin(conn, p)
    new_ach = _check_achievements(conn, p)
    return p, new_ach, msg


def award_question() -> dict | None:
    """录入一道新错题的奖励：+3 经验 +3 币。"""
    try:
        with _conn() as conn:
            _ensure_table(conn)
            p = _row(conn)
            if not p["species"]:
                return None
            before_stage = stage_of(p["exp"])["key"]
            p["exp"] += 3
            p["coins"] += 3
            p["total_coins"] += 3
            p["mood"] = min(100, p["mood"] + 2)
            p["last_active"] = _now()
            _log(conn, "question", "录入错题", dc=3, de=3)
            p, new_ach, checkin_msg = _apply_checkin(p, conn)
            _save(conn, p)
            return {
                "exp": 3, "coins": 3, "level": level_of(p["exp"]),
                "hatched": before_stage == "egg" and stage_of(p["exp"])["key"] != "egg",
                "new_achievements": new_ach, "checkin": checkin_msg,
                "pet": _build_state(p, [r["key"] for r in conn.execute(
                    "SELECT key FROM pet_achievements")]),
            }
    except Exception:
        return None


def award_practice(correct: bool) -> dict | None:
    """复习作答的奖励：答对 +8 经验 +6 币；答错 +2 经验 +2 币。"""
    try:
        with _conn() as conn:
            _ensure_table(conn)
            p = _row(conn)
            if not p["species"]:
                return None
            before_stage = stage_of(p["exp"])["key"]
            if correct:
                de, dc = 8, 6
                p["mood"] = min(100, p["mood"] + 4)
                phrase = random.choice(PHRASES_HAPPY)
            else:
                de, dc = 2, 2
                p["mood"] = min(100, p["mood"] + 2)
                phrase = random.choice(PHRASES_WRONG)
            p["exp"] += de
            p["coins"] += dc
            p["total_coins"] += dc
            p["last_active"] = _now()
            _log(conn, "practice", "答对" if correct else "答错", dc=dc, de=de)
            p, new_ach, checkin_msg = _apply_checkin(p, conn)
            _save(conn, p)
            return {
                "exp": de, "coins": dc, "level": level_of(p["exp"]),
                "phrase": phrase,
                "hatched": before_stage == "egg" and stage_of(p["exp"])["key"] != "egg",
                "new_achievements": new_ach, "checkin": checkin_msg,
                "pet": _build_state(p, [r["key"] for r in conn.execute(
                    "SELECT key FROM pet_achievements")]),
            }
    except Exception:
        return None


def buy(item_id: str) -> dict:
    """用星光币购买商店物品（食物/玩具/装扮）。"""
    item = next((i for i in SHOP if i["id"] == item_id), None)
    if not item:
        raise ValueError("商品不存在")
    with _conn() as conn:
        _ensure_table(conn)
        p = _row(conn)
        if not p["species"]:
            raise ValueError("请先领养一只宠物")
        if p["coins"] < item["price"]:
            raise ValueError(f"星光币不够啦，还差 {item['price'] - p['coins']} 枚（去做几道复习题就能赚到～）")
        p["coins"] -= item["price"]
        p["exp"] += item["exp"]
        p["mood"] = min(100, p["mood"] + item["mood"])
        if item["kind"] == "hat":
            p["hat"] = item["hat"]
        p["last_active"] = _now()
        _log(conn, "buy", item["name"], dc=-item["price"], de=item["exp"])
        new_ach = []
        if item["kind"] in ("food", "toy") and _bump_achievement(conn, "first_feed"):
            new_ach.append("first_feed")
        p, new_ach2, checkin_msg = _apply_checkin(p, conn)
        new_ach += new_ach2
        _save(conn, p)
        return {
            "ok": True, "item": item["name"], "emoji": item["emoji"],
            "new_achievements": new_ach, "checkin": checkin_msg,
            "level": level_of(p["exp"]),
            "hatched": stage_of(p["exp"])["key"] != "egg" and p["exp"] - item["exp"] < 20 <= p["exp"],
            "pet": _build_state(p, [r["key"] for r in conn.execute(
                "SELECT key FROM pet_achievements")]),
        }


def week_quest() -> dict:
    """本周任务：复习到期错题、录入新错题、本周练习次数（周目标制）。"""
    week_start = _week_start()
    today = datetime.now().strftime("%Y-%m-%d")
    with _conn() as conn:
        _ensure_table(conn)
        due_total = conn.execute(
            "SELECT COUNT(*) c FROM questions WHERE next_review!='' AND next_review<=?",
            (today,)
        ).fetchone()["c"]
        due_done = conn.execute(
            """SELECT COUNT(DISTINCT p.question_id) c FROM practice_records p
               JOIN questions q ON q.id=p.question_id
               WHERE p.created_at>=? AND q.next_review!='' AND q.next_review<=?""",
            (week_start + " 00:00:00", today)
        ).fetchone()["c"]
        new_this_week = conn.execute(
            "SELECT COUNT(*) c FROM questions WHERE created_at>=?",
            (week_start + " 00:00:00",)
        ).fetchone()["c"]
        practice_this_week = conn.execute(
            "SELECT COUNT(*) c FROM practice_records WHERE created_at>=?",
            (week_start + " 00:00:00",)
        ).fetchone()["c"]
    return {
        "week_start": week_start,
        "due_total": due_total, "due_done": due_done,
        "new_week": new_this_week, "new_goal": 5,
        "practice_week": practice_this_week, "practice_goal": 10,
    }
