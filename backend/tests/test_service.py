import json
import os
import tempfile
import unittest

from app import db, service


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        db.init_db(self.db_path)
        self.conn = db.connect(self.db_path)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def _correct_answers(self, day):
        service.ensure_day(self.conn, day)
        answers = {}
        rows = self.conn.execute("SELECT * FROM questions WHERE day = ? ORDER BY id", (day,)).fetchall()
        for q in rows:
            answer = json.loads(q["answer"])
            if q["kind"] == "math":
                answers[str(q["id"])] = answer["value"]
            else:
                answers[str(q["id"])] = answer["solution"]
        return answers

    def test_ensure_day_is_stable(self):
        day = "2026-12-12"
        service.ensure_day(self.conn, day)
        first = [tuple(r) for r in self.conn.execute(
            "SELECT id, kind, seq, prompt, answer FROM questions ORDER BY id")]
        service.ensure_day(self.conn, day)
        second = [tuple(r) for r in self.conn.execute(
            "SELECT id, kind, seq, prompt, answer FROM questions ORDER BY id")]
        self.assertEqual(first, second)

    def test_day_contains_expected_counts(self):
        service.ensure_day(self.conn, "2026-12-12")
        counts = dict(self.conn.execute("SELECT kind, COUNT(*) FROM questions GROUP BY kind").fetchall())
        self.assertEqual(counts["math"], service.MATH_COUNT)
        self.assertEqual(counts["sudoku"], service.SUDOKU_COUNT)

    def test_checkin_requires_all_correct(self):
        day = "2026-12-12"
        answers = self._correct_answers(day)
        first_id = list(answers)[0]
        wrong = dict(answers)
        wrong[first_id] = 999
        result = service.submit(self.conn, day, wrong)
        self.assertFalse(result["all_correct"])
        self.assertFalse(result["checkin"]["passed"])
        self.assertFalse(result["checkin"]["newly_passed"])

        result = service.submit(self.conn, day, {first_id: answers[first_id]})
        self.assertTrue(result["all_correct"])
        self.assertTrue(result["checkin"]["newly_passed"])
        self.assertTrue(result["checkin"]["passed"])
        self.assertEqual(result["checkin"]["stars"], 2)

    def test_resubmit_does_not_downgrade(self):
        day = "2026-12-12"
        answers = self._correct_answers(day)
        result = service.submit(self.conn, day, answers)
        self.assertEqual(result["checkin"]["stars"], 3)
        result = service.submit(self.conn, day, answers)
        self.assertFalse(result["checkin"]["newly_passed"])
        self.assertEqual(result["checkin"]["stars"], 3)

    def test_streak(self):
        for day in ("2026-12-10", "2026-12-11", "2026-12-12"):
            service.submit(self.conn, day, self._correct_answers(day))
        self.assertEqual(service.current_streak(self.conn, "2026-12-12"), 3)
        # 今天还没做时，从昨天往前数
        self.assertEqual(service.current_streak(self.conn, "2026-12-13"), 3)

    def test_history(self):
        day = "2026-12-12"
        service.submit(self.conn, day, self._correct_answers(day))
        history = service.get_history(self.conn, "2026-12", day)
        self.assertTrue(history["days"][day]["passed"])
        self.assertEqual(history["total_checkins"], 1)
        self.assertEqual(history["total_stars"], 3)

    def test_reset_day_regenerates_questions(self):
        day = "2026-12-12"
        service.ensure_day(self.conn, day)
        old_ids = {r["id"] for r in self.conn.execute("SELECT id FROM questions")}
        service.reset_day(self.conn, day)
        new_ids = {r["id"] for r in self.conn.execute("SELECT id FROM questions")}
        self.assertEqual(len(new_ids), service.MATH_COUNT + service.SUDOKU_COUNT)
        self.assertNotEqual(old_ids, new_ids)

    def test_settings_round_trip(self):
        service.update_parent_settings(self.conn, 3, 2)
        settings = service.get_parent_settings(self.conn)
        self.assertEqual(settings["math_level"], 3)
        self.assertEqual(settings["sudoku_level"], 2)


if __name__ == "__main__":
    unittest.main()
