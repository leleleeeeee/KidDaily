"""每日任务、判分、打卡、历史与备份。"""

import datetime as dt
import json
import os
import random
import sqlite3

from .generators import math_gen, sudoku

MATH_COUNT = 10
SUDOKU_COUNT = 2
BACKUP_KEEP = 30

DEFAULTS = {"math_level": "2", "sudoku_level": "1"}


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


def get_parent_settings(conn):
    return {
        "math_level": int(get_setting(conn, "math_level") or 2),
        "sudoku_level": int(get_setting(conn, "sudoku_level") or 1),
        "math_count": MATH_COUNT,
        "sudoku_count": SUDOKU_COUNT,
    }


def update_parent_settings(conn, math_level, sudoku_level):
    set_setting(conn, "math_level", math_level)
    set_setting(conn, "sudoku_level", sudoku_level)


# ---------------------------------------------------------------- 每日任务

def ensure_day(conn, day):
    """当天题目不存在时生成并入库；同一天重复调用不会换题。"""
    row = conn.execute("SELECT COUNT(*) AS c FROM questions WHERE day = ?", (day,)).fetchone()
    if row["c"]:
        return
    math_level = int(get_setting(conn, "math_level") or 2)
    sudoku_level = int(get_setting(conn, "sudoku_level") or 1)
    rng = random.Random("kiddaily:%s:%d:%d" % (day, math_level, sudoku_level))
    created = dt.datetime.now().isoformat(timespec="seconds")
    rows = []
    used = set()
    for seq in range(1, MATH_COUNT + 1):
        prompt, answer = math_gen.generate(rng, math_level, used)
        used.add((prompt["a"], prompt["op"], prompt["b"]))
        rows.append((day, "math", seq, math_level, json.dumps(prompt, ensure_ascii=False), json.dumps(answer)))
    for seq in range(1, SUDOKU_COUNT + 1):
        puzzle, solution = sudoku.generate_puzzle(rng, sudoku_level)
        prompt = {"size": sudoku.SIZE, "puzzle": puzzle}
        rows.append((day, "sudoku", seq, sudoku_level, json.dumps(prompt), json.dumps({"solution": solution})))
    try:
        conn.executemany(
            "INSERT INTO questions(day, kind, seq, difficulty, prompt, answer, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [item + (created,) for item in rows],
        )
        conn.commit()
    except sqlite3.IntegrityError:
        # 并发请求下另一请求已生成，结果相同
        conn.rollback()


def _is_solved(conn, question_id):
    row = conn.execute(
        "SELECT 1 FROM attempts WHERE question_id = ? AND is_correct = 1 LIMIT 1",
        (question_id,),
    ).fetchone()
    return row is not None


def get_today(conn, day):
    ensure_day(conn, day)
    questions = conn.execute("SELECT * FROM questions WHERE day = ? ORDER BY id", (day,)).fetchall()
    items = []
    solved_count = 0
    for q in questions:
        solved = _is_solved(conn, q["id"])
        wrong = conn.execute(
            "SELECT COUNT(*) AS c FROM attempts WHERE question_id = ? AND is_correct = 0",
            (q["id"],),
        ).fetchone()["c"]
        if solved:
            solved_count += 1
        item = {
            "id": q["id"],
            "kind": q["kind"],
            "seq": q["seq"],
            "difficulty": q["difficulty"],
            "prompt": json.loads(q["prompt"]),
            "solved": solved,
            "wrong_count": wrong,
        }
        if solved and q["kind"] == "sudoku":
            # 已完成的数独可以把终盘返回给前端展示（未完成时绝不返回）
            item["solution"] = json.loads(q["answer"])["solution"]
        items.append(item)
    return {
        "date": day,
        "questions": items,
        "checkin": get_checkin(conn, day),
        "progress": {"solved": solved_count, "total": len(items)},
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
    return False


def submit(conn, day, answers):
    ensure_day(conn, day)
    questions = conn.execute("SELECT * FROM questions WHERE day = ? ORDER BY id", (day,)).fetchall()
    created = dt.datetime.now().isoformat(timespec="seconds")
    results = []
    all_correct = True
    any_missing = False
    for q in questions:
        if _is_solved(conn, q["id"]):
            results.append({"id": q["id"], "kind": q["kind"], "correct": True, "locked": True})
            continue
        key = str(q["id"])
        if key not in answers:
            any_missing = True
            all_correct = False
            results.append({"id": q["id"], "kind": q["kind"], "correct": False, "missing": True})
            continue
        raw = answers[key]
        correct = _evaluate(q, raw)
        conn.execute(
            "INSERT INTO attempts(question_id, answer, is_correct, created_at) VALUES (?, ?, ?, ?)",
            (q["id"], json.dumps(raw, ensure_ascii=False), 1 if correct else 0, created),
        )
        results.append({"id": q["id"], "kind": q["kind"], "correct": correct})
        if not correct:
            all_correct = False
    conn.commit()

    newly_passed = False
    if all_correct and not any_missing:
        newly_passed = _complete_checkin(conn, day)
    checkin = get_checkin(conn, day)
    checkin["newly_passed"] = newly_passed
    return {"results": results, "all_correct": all_correct, "checkin": checkin}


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
    """清除当天题目与记录，并按当前难度重新生成。"""
    conn.execute("DELETE FROM attempts WHERE question_id IN (SELECT id FROM questions WHERE day = ?)", (day,))
    conn.execute("DELETE FROM questions WHERE day = ?", (day,))
    conn.execute("DELETE FROM checkins WHERE day = ?", (day,))
    conn.commit()
    ensure_day(conn, day)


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
