"""每日任务、分页判分、打卡、历史与备份。

每天按日期生成若干页：
- 周末（周六、周日）：3 页数学（每页 5 题）+ 2 页数独（每页 1 盘），
  全部通过后打卡，打卡后解锁一页「认字识字」加餐。
- 周中：随机 1 页（数学 / 数独 / 识字），通过即打卡。
每页独立审阅，本页全对才能进入下一页。
"""

import datetime as dt
import json
import os
import random
import sqlite3

from .generators import literacy, math_gen, poem, sudoku

MATH_PER_PAGE = 6
SUDOKU_PER_PAGE = 1
LITERACY_PER_PAGE = 8
WEEKEND_MATH_PAGES = 2
WEEKEND_SUDOKU_PAGES = 2
BACKUP_KEEP = 30

WEEKDAY_CATEGORIES = ("math", "sudoku", "chinese")
CHINESE_ACTIVITIES = ("literacy", "poem")

# 这两种页面无法自动判分，由孩子写完确认
SELF_CHECK_KINDS = ("literacy", "poem")

COUNT_KEYS = ("math_per_page", "weekend_math_pages", "sudoku_per_page", "weekend_sudoku_pages", "literacy_per_page")

DEFAULTS = {
    "math_level": "2",
    "sudoku_level": "1",
    "chinese_activity": "literacy",
    "math_per_page": str(MATH_PER_PAGE),
    "weekend_math_pages": str(WEEKEND_MATH_PAGES),
    "sudoku_per_page": str(SUDOKU_PER_PAGE),
    "weekend_sudoku_pages": str(WEEKEND_SUDOKU_PAGES),
    "literacy_per_page": str(LITERACY_PER_PAGE),
}


class PageNotFound(Exception):
    pass


class PageLocked(Exception):
    pass


def today(now=None):
    return (now or dt.datetime.now()).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- 设置

def get_setting(conn, key):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row:
        return row["value"]
    return DEFAULTS.get(key)


def set_setting(conn, key, value):
    conn.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )
    conn.commit()


def _int_setting(conn, key):
    try:
        return int(get_setting(conn, key))
    except (TypeError, ValueError):
        return int(DEFAULTS[key])


def get_parent_settings(conn):
    settings = {
        "math_level": int(get_setting(conn, "math_level") or 2),
        "sudoku_level": int(get_setting(conn, "sudoku_level") or 1),
        "chinese_activity": get_setting(conn, "chinese_activity") or "literacy",
    }
    for key in COUNT_KEYS:
        settings[key] = _int_setting(conn, key)
    return settings


def update_parent_settings(conn, math_level, sudoku_level, chinese_activity=None, counts=None):
    set_setting(conn, "math_level", math_level)
    set_setting(conn, "sudoku_level", sudoku_level)
    if chinese_activity is not None:
        set_setting(conn, "chinese_activity", chinese_activity)
    for key, value in (counts or {}).items():
        if key in COUNT_KEYS:
            set_setting(conn, key, value)


# ---------------------------------------------------------------- 每日任务

def ensure_day(conn, day):
    """当天内容不存在时生成；同一天重复调用不会换题。"""
    row = conn.execute("SELECT COUNT(*) AS c FROM pages WHERE day = ?", (day,)).fetchone()
    if row["c"]:
        _heal_literacy_pages(conn, day)
        return
    math_level = int(get_setting(conn, "math_level") or 2)
    sudoku_level = int(get_setting(conn, "sudoku_level") or 1)
    rng = random.Random("kiddaily:%s:%d:%d" % (day, math_level, sudoku_level))
    is_weekend = dt.date.fromisoformat(day).weekday() >= 5
    created = dt.datetime.now().isoformat(timespec="seconds")

    if is_weekend:
        kinds = (
            ["math"] * _int_setting(conn, "weekend_math_pages")
            + ["sudoku"] * _int_setting(conn, "weekend_sudoku_pages")
            + [_resolve_chinese(conn, rng)]
        )
    else:
        category = rng.choice(WEEKDAY_CATEGORIES)
        kinds = [_resolve_chinese(conn, rng) if category == "chinese" else category]

    try:
        for seq, kind in enumerate(kinds, 1):
            _create_page(conn, day, kind, seq, rng, math_level, sudoku_level, created)
        conn.commit()
    except sqlite3.IntegrityError:
        # 并发请求下另一请求已生成，结果相同
        conn.rollback()


def _resolve_chinese(conn, rng):
    """按家长设置决定语文页的类型：识字、古诗抄写或随机。"""
    activity = get_setting(conn, "chinese_activity") or "literacy"
    if activity == "random":
        return rng.choice(CHINESE_ACTIVITIES)
    return activity if activity in CHINESE_ACTIVITIES else "literacy"


def _create_page(conn, day, kind, seq, rng, math_level, sudoku_level, created):
    cursor = conn.execute(
        "INSERT INTO pages(day, kind, seq, bonus, created_at) VALUES (?, ?, ?, 0, ?)",
        (day, kind, seq, created),
    )
    page_id = cursor.lastrowid

    if kind == "math":
        used = set()
        for index in range(1, _int_setting(conn, "math_per_page") + 1):
            prompt, answer = math_gen.generate(rng, math_level, used)
            used.add((prompt["a"], prompt["op"], prompt["b"]))
            _insert_question(conn, page_id, day, kind, index, math_level, prompt, answer, created)
    elif kind == "sudoku":
        for index in range(1, _int_setting(conn, "sudoku_per_page") + 1):
            puzzle, solution = sudoku.generate_puzzle(rng, sudoku_level)
            _insert_question(
                conn, page_id, day, kind, index, sudoku_level,
                {"size": sudoku.SIZE, "puzzle": puzzle},
                {"solution": solution},
                created,
            )
    elif kind == "poem":
        for index, (prompt, answer) in enumerate(poem.generate_items(rng, 1), 1):
            _insert_question(conn, page_id, day, kind, index, 1, prompt, answer, created)
    else:
        for index, (prompt, answer) in enumerate(
            literacy.generate_items(rng, _int_setting(conn, "literacy_per_page")), 1
        ):
            _insert_question(conn, page_id, day, kind, index, 1, prompt, answer, created)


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
        target = _int_setting(conn, "literacy_per_page")
        rows = conn.execute("SELECT prompt FROM questions WHERE page_id = ?", (page["id"],)).fetchall()
        if len(rows) == target and all("words" in json.loads(r["prompt"]) for r in rows):
            continue
        conn.execute("DELETE FROM questions WHERE page_id = ?", (page["id"],))
        for index, (prompt, answer) in enumerate(literacy.generate_items(rng, target), 1):
            _insert_question(conn, page["id"], day, "literacy", index, 1, prompt, answer, created)
        conn.commit()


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
    previous = conn.execute(
        "SELECT id FROM pages WHERE day = ? AND seq < ? ORDER BY seq",
        (day, page["seq"]),
    ).fetchall()
    return all(_page_passed(conn, row["id"]) for row in previous)


def _all_required_passed(conn, day):
    rows = conn.execute("SELECT id FROM pages WHERE day = ?", (day,)).fetchall()
    return bool(rows) and all(_page_passed(conn, row["id"]) for row in rows)


def get_today(conn, day):
    ensure_day(conn, day)
    pages = conn.execute("SELECT * FROM pages WHERE day = ? ORDER BY seq", (day,)).fetchall()
    checkin = get_checkin(conn, day)
    result_pages = []
    all_previous_passed = True
    for page in pages:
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
        unlocked = all_previous_passed
        if not passed:
            all_previous_passed = False

        result_pages.append({
            "id": page["id"],
            "kind": page["kind"],
            "seq": page["seq"],
            "passed": passed,
            "unlocked": unlocked,
            "items": items,
        })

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
        "progress": {"passed_pages": passed_pages, "total_pages": len(result_pages)},
    }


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
        if not isinstance(raw, list) or len(raw) != sudoku.CELLS:
            return False
        try:
            cells = [int(cell) for cell in raw]
        except (TypeError, ValueError):
            return False
        return cells == answer["solution"]
    if question["kind"] == "literacy":
        return isinstance(raw, str) and raw == answer["value"]
    return False


def submit_page(conn, day, page_id, answers):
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
    conn.commit()

    page_passed = _page_passed(conn, page_id)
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
