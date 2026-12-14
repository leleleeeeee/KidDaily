"""每日任务、分页判分、打卡、历史与备份。

每天的页数和题型由家长设置编排（周中、周末各一套）：
每页可单独指定题型、难度和数量，题型/难度也可以设为随机。
语文页（识字或古诗抄写）由孩子写完确认，全部页面完成后才打卡。
每页独立审阅，本页全对才能进入下一页。
"""

import datetime as dt
import json
import os
import random
import sqlite3

from . import curriculum, kinds
from .generators import english, literacy, math_gen, pinyin, poem, sudoku

BACKUP_KEEP = 30

PRACTICE_PREFIX = "practice-"

CHINESE_ACTIVITIES = ("literacy", "poem")

# 这两种页面无法自动判分，由孩子写完确认
SELF_CHECK_KINDS = ("literacy", "poem")

# 题型元数据的单一来源在 kinds.py；这里保留别名供既有代码与测试引用
DEFAULT_ITEM_COUNTS = kinds.DEFAULT_COUNTS
MATH_COUNTS = kinds.MATH_COUNTS
MAX_PAGES = 10

DEFAULT_WEEKEND_PLAN = [
    {"kind": "math", "level": "2", "count": None},
    {"kind": "math", "level": "2", "count": None},
    {"kind": "sudoku", "level": "1", "count": None},
    {"kind": "sudoku", "level": "1", "count": None},
    {"kind": "chinese", "level": "auto", "count": None},
]


class PageNotFound(Exception):
    pass


class PageLocked(Exception):
    pass


def today(now=None):
    return (now or dt.datetime.now()).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- 设置

def get_setting(conn, key, default=None):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, key, value):
    conn.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )
    conn.commit()


def _plan_setting(conn, key, default):
    raw = get_setting(conn, key)
    if raw:
        try:
            value = json.loads(raw)
        except ValueError:
            value = None
        if isinstance(value, list) and value:
            return value
    return [dict(spec) for spec in default]


def _weekday_curriculum(conn):
    key = get_setting(conn, "weekday_curriculum", curriculum.DEFAULT_KEY)
    return key if key in curriculum.CURRICULA else curriculum.DEFAULT_KEY


def _day_theme(conn, day):
    if dt.date.fromisoformat(day).weekday() >= 5:
        return ""
    return curriculum.CURRICULA[_weekday_curriculum(conn)]["name"]


def get_parent_settings(conn):
    return {
        "weekday_curriculum": _weekday_curriculum(conn),
        "curricula": [
            {
                "key": key,
                "name": entry["name"],
                "total": len(entry["pool"]),
                "week_total": min(len(entry["pool"]), entry.get("week_size") or len(entry["pool"])),
                "per_day": curriculum.distribute(
                    min(len(entry["pool"]), entry.get("week_size") or len(entry["pool"]))
                ),
            }
            for key, entry in curriculum.CURRICULA.items()
        ],
        "weekend_plan": _plan_setting(conn, "weekend_plan", DEFAULT_WEEKEND_PLAN),
        "default_counts": DEFAULT_ITEM_COUNTS,
        "kind_meta": kinds.meta(),
        "math_max_level": math_gen.MAX_LEVEL,
        "sudoku_max_level": sudoku.MAX_LEVEL,
    }


def update_parent_settings(conn, weekday_curriculum=None, weekend_plan=None):
    if weekday_curriculum is not None:
        set_setting(conn, "weekday_curriculum", weekday_curriculum)
    if weekend_plan is not None:
        set_setting(conn, "weekend_plan", json.dumps(weekend_plan, ensure_ascii=False))


# ---------------------------------------------------------------- 每日任务

def ensure_day(conn, day):
    """当天内容不存在时生成；同一天重复调用不会换题。"""
    row = conn.execute("SELECT COUNT(*) AS c FROM pages WHERE day = ?", (day,)).fetchone()
    if row["c"]:
        _heal_literacy_pages(conn, day)
        return
    rng = random.Random("kiddaily:%s" % day)
    is_weekend = dt.date.fromisoformat(day).weekday() >= 5
    created = dt.datetime.now().isoformat(timespec="seconds")

    try:
        if is_weekend:
            plan = _plan_setting(conn, "weekend_plan", DEFAULT_WEEKEND_PLAN)
            for seq, spec in enumerate(plan, 1):
                kind, level, count = _resolve_spec(rng, spec)
                _create_page(conn, day, kind, seq, rng, level, count, created)
        else:
            key = _weekday_curriculum(conn)
            entry = curriculum.CURRICULA[key]
            items = curriculum.day_items(key, day)
            _create_page_with_items(conn, day, entry["kind"], 1, 1, items, created)
        conn.commit()
    except sqlite3.IntegrityError:
        # 并发请求下另一请求已生成，结果相同
        conn.rollback()


def _resolve_spec(rng, spec):
    """把一页的配置解析为 (页面类型, 难度, 数量)。"""
    if not isinstance(spec, dict):
        spec = {}
    kind = spec.get("kind")
    if kind not in ("math", "sudoku", "chinese", "pinyin", "english"):
        kind = rng.choice(("math", "sudoku", "chinese", "pinyin", "english"))
    level = spec.get("level") or "auto"
    count = spec.get("count")

    if kind == "pinyin":
        page_level = _random_level(rng, pinyin.MAX_LEVEL) if level == "auto" else _safe_level(level, pinyin.MAX_LEVEL)
        return "pinyin", page_level, _count_or_default(count, DEFAULT_ITEM_COUNTS["pinyin"], kinds.MAX_COUNTS["pinyin"])

    if kind == "english":
        page_level = _random_level(rng, english.MAX_LEVEL) if level == "auto" else _safe_level(level, english.MAX_LEVEL)
        return "english", page_level, _count_or_default(count, DEFAULT_ITEM_COUNTS["english"], kinds.MAX_COUNTS["english"])

    if kind == "chinese":
        activity = level if level in CHINESE_ACTIVITIES else rng.choice(CHINESE_ACTIVITIES)
        if activity == "poem":
            return "poem", 1, 1
        return "literacy", 1, _count_or_default(count, DEFAULT_ITEM_COUNTS["literacy"], kinds.MAX_COUNTS["chinese"])

    if kind == "math":
        if level == "auto":
            level = rng.randint(math_gen.MIN_LEVEL, math_gen.MAX_LEVEL)
        else:
            level = _safe_level(level, math_gen.MAX_LEVEL)
        return "math", level, _math_count(count)

    if level == "auto":
        level = rng.randint(1, sudoku.MAX_LEVEL)
    else:
        level = _safe_level(level, sudoku.MAX_LEVEL)
    return "sudoku", level, _count_or_default(count, DEFAULT_ITEM_COUNTS["sudoku"], kinds.MAX_COUNTS["sudoku"])


def _count_or_default(count, default, cap):
    """题量：空缺用默认值，否则钳制到 1..cap。无法解析时用默认值。"""
    if count is None or count == "":
        return default
    try:
        count = int(count)
    except (TypeError, ValueError):
        return default
    return max(1, min(cap, count))


def _math_count(count):
    """数学题量：最多 15 题，且必须是 3 的倍数。"""
    if not count:
        return DEFAULT_ITEM_COUNTS["math"]
    count = max(MATH_COUNTS[0], min(MATH_COUNTS[-1], int(count)))
    return min(MATH_COUNTS, key=lambda value: abs(value - count))


def _random_level(rng, maximum):
    return rng.randint(1, maximum)


def _safe_level(value, maximum):
    try:
        level = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(maximum, level))


def _create_page(conn, day, kind, seq, rng, level, count, created):
    cursor = conn.execute(
        "INSERT INTO pages(day, kind, seq, created_at) VALUES (?, ?, ?, ?)",
        (day, kind, seq, created),
    )
    page_id = cursor.lastrowid

    if kind == "math":
        used = set()
        for index in range(1, count + 1):
            prompt, answer = math_gen.generate(rng, level, used)
            used.add((prompt["a"], prompt["op"], prompt["b"]))
            _insert_question(conn, page_id, day, kind, index, level, prompt, answer, created)
    elif kind == "sudoku":
        size, _ = sudoku.level_info(level)
        for index in range(1, count + 1):
            puzzle, solution = sudoku.generate_puzzle(rng, level)
            _insert_question(
                conn, page_id, day, kind, index, level,
                {"size": size, "puzzle": puzzle},
                {"solution": solution},
                created,
            )
    elif kind == "poem":
        for index, (prompt, answer) in enumerate(poem.generate_items(rng, 1), 1):
            _insert_question(conn, page_id, day, kind, index, 1, prompt, answer, created)
    elif kind == "pinyin":
        for index, (prompt, answer) in enumerate(pinyin.generate_items(rng, level, count), 1):
            _insert_question(conn, page_id, day, kind, index, level, prompt, answer, created)
    elif kind == "english":
        for index, (prompt, answer) in enumerate(english.generate_items(rng, level, count), 1):
            _insert_question(conn, page_id, day, kind, index, level, prompt, answer, created)
    else:
        items = literacy.generate_items(rng, count, _literacy_weights(conn))
        for index, (prompt, answer) in enumerate(items, 1):
            _insert_question(conn, page_id, day, kind, index, 1, prompt, answer, created)
    return page_id


def _create_page_with_items(conn, day, kind, seq, level, items, created):
    cursor = conn.execute(
        "INSERT INTO pages(day, kind, seq, created_at) VALUES (?, ?, ?, ?)",
        (day, kind, seq, created),
    )
    page_id = cursor.lastrowid
    for index, (prompt, answer) in enumerate(items, 1):
        _insert_question(conn, page_id, day, kind, index, level, prompt, answer, created)
    return page_id


def _insert_question(conn, page_id, day, kind, seq, difficulty, prompt, answer, created):
    conn.execute(
        "INSERT INTO questions(page_id, day, kind, seq, difficulty, prompt, answer, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            page_id, day, kind, seq, difficulty,
            json.dumps(prompt, ensure_ascii=False),
            json.dumps(answer, ensure_ascii=False),
            created,
        ),
    )


def _heal_literacy_pages(conn, day):
    """把旧版本生成的识字页升级为当前字表：补齐组词、按当前配置调整字数。

    只处理未完成且没有任何作答记录的识字页，不影响数学/数独与打卡记录。
    """
    rng = random.Random("literacy-heal:%s" % day)
    created = dt.datetime.now().isoformat(timespec="seconds")
    pages = conn.execute(
        "SELECT * FROM pages WHERE day = ? AND kind = 'literacy' ORDER BY seq", (day,)
    ).fetchall()
    for page in pages:
        if _page_completed(conn, page["id"]):
            continue
        has_attempts = conn.execute(
            "SELECT 1 FROM attempts WHERE question_id IN "
            "(SELECT id FROM questions WHERE page_id = ?) LIMIT 1",
            (page["id"],),
        ).fetchone()
        if has_attempts:
            continue
        target = DEFAULT_ITEM_COUNTS["literacy"]
        rows = conn.execute("SELECT prompt FROM questions WHERE page_id = ?", (page["id"],)).fetchall()
        # 题面已带组词即当前格式，保留生成时的字数（尊重家长自定义）；
        # 只升级缺组词的旧格式页。
        if rows and all("words" in json.loads(r["prompt"]) for r in rows):
            continue
        # 写入前再确认一次，避免和「完成本页」的请求竞争
        guard = conn.execute(
            "SELECT 1 FROM page_completions WHERE page_id = ? "
            "UNION ALL SELECT 1 FROM attempts WHERE question_id IN "
            "(SELECT id FROM questions WHERE page_id = ?) LIMIT 1",
            (page["id"], page["id"]),
        ).fetchone()
        if guard:
            continue
        conn.execute("DELETE FROM questions WHERE page_id = ?", (page["id"],))
        items = literacy.generate_items(rng, target, _literacy_weights(conn))
        for index, (prompt, answer) in enumerate(items, 1):
            _insert_question(conn, page["id"], day, "literacy", index, 1, prompt, answer, created)
        conn.commit()


def _question_day(day_key):
    """把 daily 的 YYYY-MM-DD 或 practice- 的时间戳键解析回日期，失败返回 None。"""
    try:
        if day_key.startswith(PRACTICE_PREFIX):
            return dt.datetime.strptime(day_key[len(PRACTICE_PREFIX):][:8], "%Y%m%d").date()
        return dt.date.fromisoformat(day_key)
    except (TypeError, ValueError):
        return None


def _literacy_weights(conn, today=None):
    """识字间隔复习的抽样权重：最近没见过的字权重大，未见过的字最大。

    只读取现有题面（题目生成后即入库），不改变已有页内容；同一天内
    多次生成仍由调用方的种子决定，结果快照在 questions 表里。
    """
    today = today or dt.date.today()
    latest = {}
    for row in conn.execute("SELECT day, prompt FROM questions WHERE kind = 'literacy'"):
        char = json.loads(row["prompt"]).get("char")
        seen = _question_day(row["day"])
        if char and seen and (char not in latest or seen > latest[char]):
            latest[char] = seen
    weights = {}
    for char in literacy.CHAR_BANK:
        seen = latest.get(char)
        age = 35 if seen is None else max(0, (today - seen).days)
        weights[char] = 1.0 + min(age, 35) / 5.0
    return weights


def _is_solved(conn, question_id):
    row = conn.execute(
        "SELECT 1 FROM attempts WHERE question_id = ? AND is_correct = 1 LIMIT 1",
        (question_id,),
    ).fetchone()
    return row is not None


def _page_completed(conn, page_id):
    return conn.execute(
        "SELECT 1 FROM page_completions WHERE page_id = ?", (page_id,)
    ).fetchone() is not None


def _page_passed(conn, page_id):
    page = conn.execute("SELECT kind FROM pages WHERE id = ?", (page_id,)).fetchone()
    if not page:
        return False
    if page["kind"] in SELF_CHECK_KINDS:
        return _page_completed(conn, page_id)
    rows = conn.execute("SELECT id FROM questions WHERE page_id = ?", (page_id,)).fetchall()
    return bool(rows) and all(_is_solved(conn, row["id"]) for row in rows)


def _page_unlocked(conn, day, page):
    if day.startswith(PRACTICE_PREFIX):
        return True
    previous = conn.execute(
        "SELECT id FROM pages WHERE day = ? AND seq < ? ORDER BY seq",
        (day, page["seq"]),
    ).fetchall()
    return all(_page_passed(conn, row["id"]) for row in previous)


def _all_required_passed(conn, day):
    rows = conn.execute("SELECT id FROM pages WHERE day = ?", (day,)).fetchall()
    return bool(rows) and all(_page_passed(conn, row["id"]) for row in rows)


def _page_payload(conn, page):
    """把一页序列化成前端需要的结构（不含每天的任务状态）。"""
    questions = conn.execute(
        "SELECT * FROM questions WHERE page_id = ? ORDER BY seq", (page["id"],)
    ).fetchall()
    is_self_check = page["kind"] in SELF_CHECK_KINDS
    completed = is_self_check and _page_completed(conn, page["id"])
    items = []
    solved_count = 0
    for q in questions:
        if is_self_check:
            solved = completed
            wrong = 0
        else:
            solved = _is_solved(conn, q["id"])
            wrong = conn.execute(
                "SELECT COUNT(*) AS c FROM attempts WHERE question_id = ? AND is_correct = 0",
                (q["id"],),
            ).fetchone()["c"]
        if solved:
            solved_count += 1
        prompt = json.loads(q["prompt"])
        if q["kind"] == "literacy" and "words" not in prompt:
            prompt["words"] = literacy.WORDS.get(prompt.get("char"), [])
        item = {
            "id": q["id"],
            "kind": q["kind"],
            "seq": q["seq"],
            "prompt": prompt,
            "solved": solved,
            "wrong_count": wrong,
        }
        if solved and q["kind"] == "sudoku":
            item["solution"] = json.loads(q["answer"])["solution"]
        items.append(item)

    if is_self_check:
        passed = completed
    else:
        passed = bool(questions) and solved_count == len(questions)
    draft_row = conn.execute("SELECT answers FROM drafts WHERE page_id = ?", (page["id"],)).fetchone()
    return {
        "id": page["id"],
        "kind": page["kind"],
        "seq": page["seq"],
        "passed": passed,
        "items": items,
        "draft": json.loads(draft_row["answers"]) if draft_row else None,
    }


def get_today(conn, day):
    ensure_day(conn, day)
    pages = conn.execute("SELECT * FROM pages WHERE day = ? ORDER BY seq", (day,)).fetchall()
    checkin = get_checkin(conn, day)
    result_pages = []
    all_previous_passed = True
    for page in pages:
        payload = _page_payload(conn, page)
        payload["unlocked"] = all_previous_passed
        if not payload["passed"]:
            all_previous_passed = False
        result_pages.append(payload)

    passed_pages = len([p for p in result_pages if p["passed"]])
    current = None
    for page in result_pages:
        if page["unlocked"] and not page["passed"]:
            current = page["id"]
            break

    return {
        "date": day,
        "weekday": dt.date.fromisoformat(day).weekday(),
        "is_weekend": dt.date.fromisoformat(day).weekday() >= 5,
        "pages": result_pages,
        "current_page_id": current,
        "checkin": checkin,
        "theme": _day_theme(conn, day),
        "progress": {"passed_pages": passed_pages, "total_pages": len(result_pages)},
    }


# ---------------------------------------------------------------- 自由练习

def _new_practice_day():
    return PRACTICE_PREFIX + dt.datetime.now().strftime("%Y%m%d%H%M%S%f")


def _finish_practice_page(conn, page_id):
    conn.commit()
    _trim_practice_pages(conn)
    page = conn.execute("SELECT * FROM pages WHERE id = ?", (page_id,)).fetchone()
    return _page_payload(conn, page)


def create_practice_page(conn, kind, level="auto", count=None):
    """生成一页自由练习（不参与打卡），返回页面数据。"""
    rng = random.Random()
    spec = {"kind": kind, "level": level or "auto", "count": count}
    page_kind, page_level, page_count = _resolve_spec(rng, spec)
    created = dt.datetime.now().isoformat(timespec="seconds")
    page_id = _create_page(conn, _new_practice_day(), page_kind, 1, rng, page_level, page_count, created)
    return _finish_practice_page(conn, page_id)


REVIEW_KINDS = ("math", "sudoku", "pinyin", "english")


def create_review_page(conn, kind="auto", count=None):
    """把最近做错、且尚未做对的题组成一页复习（不参与打卡）。

    kind="auto" 时取最近错题所属的题型；也可以指定具体题型。
    没有符合条件的错题时抛 ValueError，由服务端转成提示。
    """
    rows = conn.execute(
        "SELECT q.kind, q.difficulty, q.prompt, q.answer, MAX(a.created_at) AS wrong_at "
        "FROM questions q JOIN attempts a ON a.question_id = q.id AND a.is_correct = 0 "
        "WHERE q.kind IN (?, ?, ?, ?) "
        "AND NOT EXISTS (SELECT 1 FROM attempts c WHERE c.question_id = q.id AND c.is_correct = 1) "
        "GROUP BY q.id ORDER BY wrong_at DESC, q.id DESC",
        REVIEW_KINDS,
    ).fetchall()
    if kind != "auto":
        rows = [row for row in rows if row["kind"] == kind]
    if not rows:
        raise ValueError("还没有错题可以复习")
    page_kind = rows[0]["kind"]
    limit = _count_or_default(count, DEFAULT_ITEM_COUNTS[page_kind], kinds.MAX_COUNTS[page_kind])
    items = []
    seen_prompts = set()
    for row in rows:
        if row["kind"] != page_kind or len(items) >= limit:
            continue
        if row["prompt"] in seen_prompts:
            continue
        seen_prompts.add(row["prompt"])
        items.append((json.loads(row["prompt"]), json.loads(row["answer"])))
    level = rows[0]["difficulty"] or 1
    created = dt.datetime.now().isoformat(timespec="seconds")
    page_id = _create_page_with_items(conn, _new_practice_day(), page_kind, 1, level, items, created)
    payload = _finish_practice_page(conn, page_id)
    payload["review"] = True
    return payload


def _trim_practice_pages(conn, keep=20):
    rows = conn.execute(
        "SELECT id FROM pages WHERE day LIKE ? ORDER BY id DESC LIMIT -1 OFFSET ?",
        (PRACTICE_PREFIX + "%", keep),
    ).fetchall()
    for row in rows:
        conn.execute("DELETE FROM pages WHERE id = ?", (row["id"],))
    if rows:
        conn.commit()


# ---------------------------------------------------------------- 判分与打卡

def _evaluate(question, raw):
    answer = json.loads(question["answer"])
    if question["kind"] == "math":
        if isinstance(raw, bool):
            return False
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return False
        return value == answer["value"]
    if question["kind"] == "sudoku":
        expected = answer["solution"]
        if not isinstance(raw, list) or len(raw) != len(expected):
            return False
        try:
            cells = [int(cell) for cell in raw]
        except (TypeError, ValueError):
            return False
        return cells == expected
    if question["kind"] == "literacy":
        return isinstance(raw, str) and raw == answer["value"]
    if question["kind"] in ("pinyin", "english"):
        return isinstance(raw, str) and raw == answer["value"]
    return False


def save_draft(conn, page_id, answers):
    """保存一页未提交的作答草稿，刷新或换设备后可续做。

    已通过的页面直接清掉草稿；草稿只是孩子自己输入的内容，不参与判分。
    """
    page = conn.execute("SELECT id FROM pages WHERE id = ?", (page_id,)).fetchone()
    if not page:
        raise PageNotFound()
    created = dt.datetime.now().isoformat(timespec="seconds")
    if _page_passed(conn, page_id):
        conn.execute("DELETE FROM drafts WHERE page_id = ?", (page_id,))
    else:
        conn.execute(
            "INSERT INTO drafts(page_id, answers, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(page_id) DO UPDATE SET answers = excluded.answers, updated_at = excluded.updated_at",
            (page_id, json.dumps(answers, ensure_ascii=False), created),
        )
    conn.commit()


def submit_page(conn, day, page_id, answers):
    is_practice = day.startswith(PRACTICE_PREFIX)
    if not is_practice:
        ensure_day(conn, day)
    page = conn.execute("SELECT * FROM pages WHERE id = ? AND day = ?", (page_id, day)).fetchone()
    if not page:
        raise PageNotFound()
    if not _page_unlocked(conn, day, page):
        raise PageLocked()

    questions = conn.execute(
        "SELECT * FROM questions WHERE page_id = ? ORDER BY seq", (page_id,)
    ).fetchall()
    created = dt.datetime.now().isoformat(timespec="seconds")
    results = []
    if page["kind"] in SELF_CHECK_KINDS:
        # 写字、抄诗无法自动判分：由孩子写完确认，记录本页完成
        conn.execute(
            "INSERT OR IGNORE INTO page_completions(page_id, completed_at) VALUES (?, ?)",
            (page_id, created),
        )
    else:
        for q in questions:
            if _is_solved(conn, q["id"]):
                results.append({"id": q["id"], "kind": q["kind"], "correct": True, "locked": True})
                continue
            key = str(q["id"])
            if key not in answers:
                results.append({"id": q["id"], "kind": q["kind"], "correct": False, "missing": True})
                continue
            raw = answers[key]
            correct = _evaluate(q, raw)
            conn.execute(
                "INSERT INTO attempts(question_id, answer, is_correct, created_at) VALUES (?, ?, ?, ?)",
                (q["id"], json.dumps(raw, ensure_ascii=False), 1 if correct else 0, created),
            )
            results.append({"id": q["id"], "kind": q["kind"], "correct": correct})
    # 提交即消耗草稿，避免已清空的错答在刷新后“复活”
    conn.execute("DELETE FROM drafts WHERE page_id = ?", (page_id,))
    conn.commit()

    page_passed = _page_passed(conn, page_id)
    if is_practice:
        return {"results": results, "page_passed": page_passed, "checkin": None, "next_page_id": None}
    newly_passed = False
    if page_passed and _all_required_passed(conn, day):
        newly_passed = _complete_checkin(conn, day)
    checkin = get_checkin(conn, day)
    checkin["newly_passed"] = newly_passed
    return {
        "results": results,
        "page_passed": page_passed,
        "checkin": checkin,
        "next_page_id": get_today(conn, day)["current_page_id"],
    }


def _complete_checkin(conn, day):
    existing = conn.execute("SELECT passed FROM checkins WHERE day = ?", (day,)).fetchone()
    if existing and existing["passed"]:
        return False
    wrong = conn.execute(
        "SELECT COUNT(*) AS c FROM attempts a "
        "JOIN questions q ON q.id = a.question_id "
        "WHERE q.day = ? AND a.is_correct = 0",
        (day,),
    ).fetchone()["c"]
    if wrong == 0:
        stars = 3
    elif wrong <= 2:
        stars = 2
    else:
        stars = 1
    conn.execute(
        "INSERT INTO checkins(day, passed, stars, wrong_count, completed_at) VALUES (?, 1, ?, ?, ?) "
        "ON CONFLICT(day) DO UPDATE SET passed = 1, stars = excluded.stars, "
        "wrong_count = excluded.wrong_count, completed_at = excluded.completed_at",
        (day, stars, wrong, dt.datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    return True


def get_checkin(conn, day):
    row = conn.execute("SELECT * FROM checkins WHERE day = ?", (day,)).fetchone()
    return {
        "passed": bool(row and row["passed"]),
        "stars": row["stars"] if row else 0,
        "streak": current_streak(conn, day),
    }


def current_streak(conn, day):
    """截至 day 的连续打卡天数；当天尚未打卡时从昨天往前数。"""
    cursor = dt.date.fromisoformat(day)
    row = conn.execute("SELECT passed FROM checkins WHERE day = ?", (day,)).fetchone()
    if not (row and row["passed"]):
        cursor -= dt.timedelta(days=1)
    count = 0
    while True:
        row = conn.execute("SELECT passed FROM checkins WHERE day = ?", (cursor.isoformat(),)).fetchone()
        if row and row["passed"]:
            count += 1
            cursor -= dt.timedelta(days=1)
        else:
            break
    return count


def get_history(conn, month, ref_day):
    rows = conn.execute(
        "SELECT day, passed, stars FROM checkins WHERE day LIKE ? ORDER BY day",
        (month + "-%",),
    ).fetchall()
    totals = conn.execute(
        "SELECT COUNT(*) AS c, COALESCE(SUM(stars), 0) AS s FROM checkins WHERE passed = 1"
    ).fetchone()
    days = {}
    for row in rows:
        days[row["day"]] = {"passed": bool(row["passed"]), "stars": row["stars"]}
    return {
        "month": month,
        "days": days,
        "streak": current_streak(conn, ref_day),
        "total_checkins": totals["c"],
        "total_stars": totals["s"],
    }


def get_parent_report(conn, ref_day):
    """家长周报（只读聚合）：本周打卡、各科正确率、识字覆盖。

    数据全部来自既有 attempts/questions/checkins，不新增记录。
    识字覆盖按题面出现过的字统计：见过不等于掌握，仅供陪学参考。
    """
    ref = dt.date.fromisoformat(ref_day)
    start = ref - dt.timedelta(days=ref.weekday())
    end = start + dt.timedelta(days=6)
    start_s, end_s = start.isoformat(), end.isoformat()

    passed = [
        row["day"] for row in conn.execute(
            "SELECT day FROM checkins WHERE day BETWEEN ? AND ? AND passed = 1 ORDER BY day",
            (start_s, end_s),
        )
    ]

    by_kind = {}
    for row in conn.execute(
        "SELECT q.kind AS kind, SUM(a.is_correct) AS correct, COUNT(*) AS total "
        "FROM attempts a JOIN questions q ON q.id = a.question_id "
        "WHERE q.day BETWEEN ? AND ? AND q.day NOT LIKE ? "
        "GROUP BY q.kind",
        (start_s, end_s, PRACTICE_PREFIX + "%"),
    ):
        total = row["total"] or 0
        correct = row["correct"] or 0
        by_kind[row["kind"]] = {
            "correct": correct,
            "total": total,
            "accuracy": (100 * correct // total) if total else None,
        }

    first_seen = {}
    week_seen = set()
    for row in conn.execute(
        "SELECT day, prompt FROM questions WHERE kind = 'literacy' AND day NOT LIKE ?",
        (PRACTICE_PREFIX + "%",),
    ):
        char = json.loads(row["prompt"]).get("char")
        if not char:
            continue
        if char not in first_seen or row["day"] < first_seen[char]:
            first_seen[char] = row["day"]
        if start_s <= row["day"] <= end_s:
            week_seen.add(char)
    literacy_report = {
        "week_distinct": len(week_seen),
        "week_new": sum(1 for char in week_seen if start_s <= first_seen[char] <= end_s),
        "total_distinct": len(first_seen),
        "bank_size": len(literacy.CHAR_BANK),
    }
    return {
        "week_start": start_s,
        "week_end": end_s,
        "passed_days": passed,
        "by_kind": by_kind,
        "literacy": literacy_report,
    }


def reset_day(conn, day):
    """清除当天内容与记录，并按当前难度重新生成。"""
    conn.execute("DELETE FROM attempts WHERE question_id IN (SELECT id FROM questions WHERE day = ?)", (day,))
    conn.execute("DELETE FROM pages WHERE day = ?", (day,))
    conn.execute("DELETE FROM checkins WHERE day = ?", (day,))
    conn.commit()
    ensure_day(conn, day)


def clear_history(conn):
    """清空全部做题记录（保留难度等设置），仅用于测试。"""
    conn.execute("DELETE FROM attempts")
    conn.execute("DELETE FROM page_completions")
    conn.execute("DELETE FROM pages")
    conn.execute("DELETE FROM checkins")
    conn.commit()


# ---------------------------------------------------------------- 备份

def backup_if_needed(conn, data_dir, day):
    """每天首次访问时备份一次数据库，保留最近 BACKUP_KEEP 份。"""
    backup_dir = os.path.join(data_dir, "backups")
    target = os.path.join(backup_dir, "kiddaily-%s.db" % day)
    if os.path.exists(target):
        return
    try:
        os.makedirs(backup_dir, exist_ok=True)
        dst = sqlite3.connect(target)
        try:
            conn.backup(dst)
        finally:
            dst.close()
        backups = sorted(
            name for name in os.listdir(backup_dir)
            if name.startswith("kiddaily-") and name.endswith(".db")
        )
        for name in backups[:-BACKUP_KEEP]:
            os.remove(os.path.join(backup_dir, name))
    except (OSError, sqlite3.Error) as exc:
        print("备份失败（不影响使用）: %s" % exc)
