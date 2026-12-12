import json
import os
import tempfile
import unittest

from app import db, service

WEEKEND = "2026-12-12"  # 周六
WEEKDAY = "2026-12-14"  # 周一


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        db.init_db(self.db_path)
        self.conn = db.connect(self.db_path)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def _pages(self, day):
        return self.conn.execute("SELECT * FROM pages WHERE day = ? ORDER BY seq", (day,)).fetchall()

    def _page_answers(self, page_id):
        answers = {}
        rows = self.conn.execute("SELECT * FROM questions WHERE page_id = ? ORDER BY seq", (page_id,))
        for q in rows:
            answer = json.loads(q["answer"])
            if q["kind"] == "math":
                answers[str(q["id"])] = answer["value"]
            elif q["kind"] == "sudoku":
                answers[str(q["id"])] = answer["solution"]
            else:
                answers[str(q["id"])] = answer["value"]
        return answers

    def _pass_pages(self, day, pages):
        for page in pages:
            service.submit_page(self.conn, day, page["id"], self._page_answers(page["id"]))

    def test_weekend_plan(self):
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        self.assertEqual(
            [p["kind"] for p in pages],
            ["math", "math", "sudoku", "sudoku", "literacy"],
        )
        self.assertEqual([bool(p["bonus"]) for p in pages], [False] * 5)
        counts = dict(self.conn.execute("SELECT kind, COUNT(*) FROM questions GROUP BY kind").fetchall())
        self.assertEqual(counts["math"], 12)
        self.assertEqual(counts["sudoku"], 2)
        self.assertEqual(counts["literacy"], 8)

    def test_weekday_plan_is_single_page(self):
        service.ensure_day(self.conn, WEEKDAY)
        pages = self._pages(WEEKDAY)
        self.assertEqual(len(pages), 1)
        self.assertIn(pages[0]["kind"], ("math", "sudoku", "literacy", "poem"))
        self.assertEqual(pages[0]["bonus"], 0)

    def test_ensure_day_is_stable(self):
        service.ensure_day(self.conn, WEEKEND)
        first = [tuple(r) for r in self.conn.execute(
            "SELECT id, kind, seq, prompt, answer FROM questions ORDER BY id")]
        service.ensure_day(self.conn, WEEKEND)
        second = [tuple(r) for r in self.conn.execute(
            "SELECT id, kind, seq, prompt, answer FROM questions ORDER BY id")]
        self.assertEqual(first, second)

    def test_pages_unlock_in_order(self):
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        self.assertEqual(service.get_today(self.conn, WEEKEND)["current_page_id"], pages[0]["id"])

        with self.assertRaises(service.PageLocked):
            service.submit_page(self.conn, WEEKEND, pages[1]["id"], self._page_answers(pages[1]["id"]))

        service.submit_page(self.conn, WEEKEND, pages[0]["id"], self._page_answers(pages[0]["id"]))
        today = service.get_today(self.conn, WEEKEND)
        self.assertTrue(today["pages"][0]["passed"])
        self.assertEqual(today["current_page_id"], pages[1]["id"])

    def test_wrong_answer_keeps_page_locked(self):
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        answers = self._page_answers(page["id"])
        first_id = list(answers)[0]
        answers[first_id] = 999
        result = service.submit_page(self.conn, WEEKEND, page["id"], answers)
        self.assertFalse(result["page_passed"])
        self.assertEqual(service.get_today(self.conn, WEEKEND)["current_page_id"], page["id"])

    def test_checkin_after_all_pages(self):
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        self._pass_pages(WEEKEND, pages[:-1])
        self.assertFalse(service.get_checkin(self.conn, WEEKEND)["passed"])

        last = pages[-1]
        result = service.submit_page(self.conn, WEEKEND, last["id"], {})
        self.assertTrue(result["page_passed"])
        self.assertTrue(result["checkin"]["newly_passed"])
        self.assertTrue(result["checkin"]["passed"])
        self.assertIsNone(service.get_today(self.conn, WEEKEND)["current_page_id"])

    def test_wrong_answer_reduces_stars(self):
        service.ensure_day(self.conn, WEEKDAY)
        page = self._pages(WEEKDAY)[0]
        answers = self._page_answers(page["id"])
        first_id = list(answers)[0]
        wrong = dict(answers)
        wrong[first_id] = "???"
        service.submit_page(self.conn, WEEKDAY, page["id"], wrong)
        result = service.submit_page(self.conn, WEEKDAY, page["id"], {first_id: answers[first_id]})
        self.assertTrue(result["checkin"]["passed"])
        self.assertEqual(result["checkin"]["stars"], 2)

    def test_streak_and_history(self):
        service.ensure_day(self.conn, WEEKDAY)
        page = self._pages(WEEKDAY)[0]
        service.submit_page(self.conn, WEEKDAY, page["id"], self._page_answers(page["id"]))
        self.assertEqual(service.current_streak(self.conn, WEEKDAY), 1)
        self.assertEqual(service.current_streak(self.conn, "2026-12-15"), 1)
        history = service.get_history(self.conn, "2026-12", WEEKDAY)
        self.assertTrue(history["days"][WEEKDAY]["passed"])
        self.assertEqual(history["total_checkins"], 1)

    def test_reset_day_regenerates(self):
        service.ensure_day(self.conn, WEEKEND)
        old_ids = {r["id"] for r in self.conn.execute("SELECT id FROM pages")}
        service.reset_day(self.conn, WEEKEND)
        new_ids = {r["id"] for r in self.conn.execute("SELECT id FROM pages")}
        self.assertEqual(len(new_ids), 5)
        self.assertNotEqual(old_ids, new_ids)

    def test_old_literacy_page_is_healed(self):
        service.ensure_day(self.conn, WEEKEND)
        page = [p for p in self._pages(WEEKEND) if p["kind"] == "literacy"][0]
        rows = self.conn.execute(
            "SELECT id FROM questions WHERE page_id = ? ORDER BY seq", (page["id"],)
        ).fetchall()
        for row in rows[2:]:
            self.conn.execute("DELETE FROM questions WHERE id = ?", (row["id"],))
        self.conn.execute(
            "UPDATE questions SET prompt = ? WHERE page_id = ?",
            (json.dumps({"char": "人"}), page["id"]),
        )
        self.conn.commit()

        today = service.get_today(self.conn, WEEKEND)
        healed = [p for p in today["pages"] if p["kind"] == "literacy"][0]
        self.assertEqual(len(healed["items"]), service.LITERACY_PER_PAGE)
        for item in healed["items"]:
            self.assertIn("words", item["prompt"])
            self.assertGreaterEqual(len(item["prompt"]["words"]), 2)

    def test_clear_history_keeps_settings(self):
        service.update_parent_settings(self.conn, 3, 2)
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        service.submit_page(self.conn, WEEKEND, page["id"], self._page_answers(page["id"]))
        service.clear_history(self.conn)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM checkins").fetchone()[0], 0)
        settings = service.get_parent_settings(self.conn)
        self.assertEqual(settings["math_level"], 3)
        self.assertEqual(settings["sudoku_level"], 2)

    def test_chinese_activity_can_be_poem(self):
        service.set_setting(self.conn, "chinese_activity", "poem")
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        self.assertEqual(pages[-1]["kind"], "poem")
        for page in pages[:-1]:
            service.submit_page(self.conn, WEEKEND, page["id"], self._page_answers(page["id"]))
        self.assertFalse(service.get_checkin(self.conn, WEEKEND)["passed"])
        result = service.submit_page(self.conn, WEEKEND, pages[-1]["id"], {})
        self.assertTrue(result["page_passed"])
        self.assertTrue(result["checkin"]["passed"])

    def test_settings_round_trip(self):
        service.update_parent_settings(self.conn, 3, 2, "poem", {"math_per_page": 4, "literacy_per_page": 6})
        settings = service.get_parent_settings(self.conn)
        self.assertEqual(settings["math_level"], 3)
        self.assertEqual(settings["sudoku_level"], 2)
        self.assertEqual(settings["chinese_activity"], "poem")
        self.assertEqual(settings["math_per_page"], 4)
        self.assertEqual(settings["literacy_per_page"], 6)

    def test_custom_counts(self):
        service.update_parent_settings(
            self.conn, 2, 1, "literacy",
            {"math_per_page": 4, "weekend_math_pages": 1,
             "sudoku_per_page": 2, "weekend_sudoku_pages": 1,
             "literacy_per_page": 6},
        )
        service.ensure_day(self.conn, WEEKEND)
        counts = dict(self.conn.execute("SELECT kind, COUNT(*) FROM questions GROUP BY kind").fetchall())
        self.assertEqual(counts["math"], 4)
        self.assertEqual(counts["sudoku"], 2)
        self.assertEqual(counts["literacy"], 6)
        self.assertEqual(len(self._pages(WEEKEND)), 3)


if __name__ == "__main__":
    unittest.main()
