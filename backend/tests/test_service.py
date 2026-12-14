import json
import os
import random
import tempfile
import unittest

from app import curriculum, db, service
from app.generators import math_gen, pinyin, sudoku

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

    def _pass_page(self, day, page_id):
        service.submit_page(self.conn, day, page_id, self._page_answers(page_id))

    def _pass_all_but_last(self, day):
        pages = self._pages(day)
        for page in pages[:-1]:
            self._pass_page(day, page["id"])
        return pages

    def test_default_weekend_plan(self):
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        self.assertEqual(len(pages), 5)
        self.assertEqual([p["kind"] for p in pages[:4]], ["math", "math", "sudoku", "sudoku"])
        self.assertIn(pages[4]["kind"], ("literacy", "poem"))
        counts = dict(self.conn.execute("SELECT kind, COUNT(*) FROM questions GROUP BY kind").fetchall())
        self.assertEqual(counts["math"], 24)
        self.assertEqual(counts["sudoku"], 4)

    def test_default_weekday_plan(self):
        service.ensure_day(self.conn, WEEKDAY)  # 周一
        pages = self._pages(WEEKDAY)
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["kind"], "pinyin")
        self.assertEqual(service.get_today(self.conn, WEEKDAY)["theme"], "拼音韵母")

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

        self._pass_page(WEEKEND, pages[0]["id"])
        today = service.get_today(self.conn, WEEKEND)
        self.assertTrue(today["pages"][0]["passed"])
        self.assertEqual(today["current_page_id"], pages[1]["id"])

    def test_wrong_answer_keeps_page_locked(self):
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]  # 默认编排第一页是数学
        answers = self._page_answers(page["id"])
        first_id = list(answers)[0]
        answers[first_id] = 999
        result = service.submit_page(self.conn, WEEKEND, page["id"], answers)
        self.assertFalse(result["page_passed"])
        self.assertEqual(service.get_today(self.conn, WEEKEND)["current_page_id"], page["id"])

    def test_checkin_after_all_pages(self):
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pass_all_but_last(WEEKEND)
        self.assertFalse(service.get_checkin(self.conn, WEEKEND)["passed"])

        last = pages[-1]
        result = service.submit_page(self.conn, WEEKEND, last["id"], {})
        self.assertTrue(result["page_passed"])
        self.assertTrue(result["checkin"]["newly_passed"])
        self.assertTrue(result["checkin"]["passed"])
        self.assertIsNone(service.get_today(self.conn, WEEKEND)["current_page_id"])

    def test_self_check_page_requires_confirmation(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "chinese", "level": "literacy", "count": 4}]
        )
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        self.assertFalse(service.get_today(self.conn, WEEKEND)["pages"][0]["passed"])
        result = service.submit_page(self.conn, WEEKEND, page["id"], {})
        self.assertTrue(result["page_passed"])
        self.assertTrue(result["checkin"]["passed"])

    def test_wrong_answer_reduces_stars(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "math", "level": "2", "count": 6}]
        )
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        answers = self._page_answers(page["id"])
        first_id = list(answers)[0]
        wrong = dict(answers)
        wrong[first_id] = 999
        service.submit_page(self.conn, WEEKEND, page["id"], wrong)
        result = service.submit_page(self.conn, WEEKEND, page["id"], {first_id: answers[first_id]})
        self.assertTrue(result["checkin"]["passed"])
        self.assertEqual(result["checkin"]["stars"], 2)

    def test_streak_and_history(self):
        service.ensure_day(self.conn, WEEKDAY)
        page = self._pages(WEEKDAY)[0]
        self._pass_page(WEEKDAY, page["id"])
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

    def test_custom_plan(self):
        service.update_parent_settings(self.conn, weekend_plan=[
            {"kind": "math", "level": "1", "count": 3},
            {"kind": "sudoku", "level": "1", "count": 2},
            {"kind": "chinese", "level": "literacy", "count": 6},
        ])
        service.ensure_day(self.conn, WEEKEND)
        counts = dict(self.conn.execute("SELECT kind, COUNT(*) FROM questions GROUP BY kind").fetchall())
        self.assertEqual(counts["math"], 3)
        self.assertEqual(counts["sudoku"], 2)
        self.assertEqual(counts["literacy"], 6)
        self.assertEqual(len(self._pages(WEEKEND)), 3)

    def test_math_count_limits(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "math", "level": "1", "count": 15}]
        )
        service.ensure_day(self.conn, WEEKEND)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0], 15)

        # 旧数据里的非法数量会规整到 3 的倍数
        rng = random.Random(1)
        kind, _, count = service._resolve_spec(rng, {"kind": "math", "level": "1", "count": 4})
        self.assertEqual(kind, "math")
        self.assertIn(count, service.MATH_COUNTS)
        self.assertEqual(count, 3)

    def test_out_of_range_spec_is_clamped(self):
        # 历史配置里的越界难度/题量统一钳制，不静默变成别的难度
        rng = random.Random(1)
        kind, level, count = service._resolve_spec(rng, {"kind": "sudoku", "level": "99", "count": 9})
        self.assertEqual((kind, level, count), ("sudoku", sudoku.MAX_LEVEL, 3))
        kind, level, _ = service._resolve_spec(rng, {"kind": "math", "level": "99", "count": 12})
        self.assertEqual(kind, "math")
        self.assertEqual(level, math_gen.MAX_LEVEL)

    def test_meta_is_single_source(self):
        from app import kinds
        meta = kinds.meta()
        by_kind = {entry["kind"]: entry for entry in meta["kinds"]}
        self.assertEqual(sorted(by_kind), ["chinese", "english", "math", "pinyin", "sudoku"])
        self.assertEqual(by_kind["math"]["tiers"], [9, 12, 15])
        self.assertEqual(by_kind["sudoku"]["tiers"], [1, 2, 3])
        self.assertEqual([lvl["value"] for lvl in by_kind["sudoku"]["levels"]], ["1", "2", "3"])
        self.assertEqual(by_kind["math"]["default_count"], service.DEFAULT_ITEM_COUNTS["math"])
        # 家长设置回传同一份 meta，前端只消费这一份
        settings = service.get_parent_settings(self.conn)
        self.assertEqual(settings["kind_meta"]["kinds"][0]["kind"], "math")
        self.assertEqual(len(settings["curricula"][0]["per_day"]), 5)

    def test_draft_save_and_clear_on_submit(self):
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        first_q = self.conn.execute(
            "SELECT id FROM questions WHERE page_id = ? ORDER BY seq LIMIT 1", (page["id"],)
        ).fetchone()["id"]
        service.save_draft(self.conn, page["id"], {str(first_q): "7"})
        today = service.get_today(self.conn, WEEKEND)
        self.assertEqual(today["pages"][0]["draft"], {str(first_q): "7"})

        with self.assertRaises(service.PageNotFound):
            service.save_draft(self.conn, 999999, {})

        self._pass_page(WEEKEND, page["id"])
        today = service.get_today(self.conn, WEEKEND)
        self.assertIsNone(today["pages"][0]["draft"])

    def test_review_page_uses_recent_wrong(self):
        # 没有错题时明确报错
        with self.assertRaises(ValueError):
            service.create_review_page(self.conn)

        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]  # 数学页
        answers = self._page_answers(page["id"])
        first_id = list(answers)[0]
        wrong_prompt = json.loads(
            self.conn.execute("SELECT prompt FROM questions WHERE id = ?", (int(first_id),)).fetchone()["prompt"]
        )
        answers[first_id] = 999
        service.submit_page(self.conn, WEEKEND, page["id"], answers)

        review = service.create_review_page(self.conn)
        self.assertTrue(review["review"])
        self.assertEqual(review["kind"], "math")
        prompts = [q["prompt"] for q in review["items"]]
        self.assertIn(wrong_prompt, prompts)

        # 把错题做对后，它不再进入复习页
        service.submit_page(self.conn, WEEKEND, page["id"], {first_id: self._page_answers(page["id"])[first_id]})
        with self.assertRaises(ValueError):
            service.create_review_page(self.conn, "math")

    def test_literacy_weights_favor_unseen(self):
        page = service.create_practice_page(self.conn, "chinese", "literacy", 4)
        seen = {q["prompt"]["char"] for q in page["items"]}
        weights = service._literacy_weights(self.conn)
        unseen = next(c for c in weights if c not in seen)
        for char in seen:
            self.assertLess(weights[char], weights[unseen])

        # 生成器层面：权重极低的字不应被抽中，权重极高的字应入选
        from app.generators import literacy as literacy_gen
        favored = literacy_gen.CHAR_BANK[0]
        skewed = {c: 0.0001 for c in literacy_gen.CHAR_BANK}
        skewed[favored] = 1000.0
        items = literacy_gen.generate_items(random.Random(3), 4, skewed)
        self.assertIn(favored, [p["char"] for p, _ in items])

    def test_parent_report(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "chinese", "level": "literacy", "count": 4}]
        )
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        service.submit_page(self.conn, WEEKEND, page["id"], {})

        report = service.get_parent_report(self.conn, WEEKEND)
        self.assertIn(WEEKEND, report["passed_days"])
        self.assertEqual(report["literacy"]["week_distinct"], 4)
        self.assertEqual(report["literacy"]["week_new"], 4)
        self.assertEqual(report["literacy"]["total_distinct"], 4)

        # 另一天做数学答错一题，周报应统计到该科目的正确率
        service.ensure_day(self.conn, WEEKDAY)
        weekday_page = self._pages(WEEKDAY)[0]
        self._pass_page(WEEKDAY, weekday_page["id"])
        report = service.get_parent_report(self.conn, WEEKDAY)
        self.assertIn(WEEKDAY, report["passed_days"])
        self.assertGreaterEqual(report["by_kind"]["pinyin"]["total"], 1)
        self.assertEqual(report["by_kind"]["pinyin"]["accuracy"], 100)

    def test_practice_page(self):
        page = service.create_practice_page(self.conn, "math", "1", 6)
        self.assertEqual(page["kind"], "math")
        self.assertEqual(len(page["items"]), 6)
        # 练习页不进入当天的任务
        today = service.get_today(self.conn, WEEKEND)
        self.assertNotIn(page["id"], [p["id"] for p in today["pages"]])

        day = self.conn.execute("SELECT day FROM pages WHERE id = ?", (page["id"],)).fetchone()["day"]
        answers = {}
        for q in self.conn.execute("SELECT * FROM questions WHERE page_id = ?", (page["id"],)):
            answers[str(q["id"])] = json.loads(q["answer"])["value"]
        result = service.submit_page(self.conn, day, page["id"], answers)
        self.assertTrue(result["page_passed"])
        self.assertIsNone(result["checkin"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM checkins").fetchone()[0], 0)

    def test_language_pages(self):
        service.update_parent_settings(self.conn, weekend_plan=[
            {"kind": "pinyin", "level": "1", "count": 4},
            {"kind": "english", "level": "2", "count": 4},
        ])
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        self.assertEqual([p["kind"] for p in pages], ["pinyin", "english"])
        counts = dict(self.conn.execute("SELECT kind, COUNT(*) FROM questions GROUP BY kind").fetchall())
        self.assertEqual(counts["pinyin"], 4)
        self.assertEqual(counts["english"], 4)

    def test_curriculum_covers_week(self):
        days = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]
        seen = []
        for day in days:
            items = curriculum.day_items("pinyin_final", day)
            seen.extend(
                prompt["text"] for prompt, _ in items if prompt["type"] == "read"
            )
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(sorted(seen), sorted(item[0] for item in pinyin.FINALS))

    def test_curriculum_is_stable_within_week(self):
        first = curriculum.day_items("english_letter", "2026-12-14")
        second = curriculum.day_items("english_letter", "2026-12-14")
        self.assertEqual(first, second)
        other_week = curriculum.day_items("english_letter", "2026-12-21")
        self.assertNotEqual(first, other_week)

    def test_plan_round_trip(self):
        plan = [{"kind": "sudoku", "level": "3", "count": 1}]
        service.update_parent_settings(self.conn, weekday_curriculum="phonetic", weekend_plan=plan)
        settings = service.get_parent_settings(self.conn)
        self.assertEqual(settings["weekend_plan"], plan)
        self.assertEqual(settings["weekday_curriculum"], "phonetic")

    def test_old_literacy_page_is_healed(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "chinese", "level": "literacy", "count": 8}]
        )
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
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

        healed = service.get_today(self.conn, WEEKEND)["pages"][0]
        self.assertEqual(len(healed["items"]), service.DEFAULT_ITEM_COUNTS["literacy"])
        for item in healed["items"]:
            self.assertIn("words", item["prompt"])
            self.assertGreaterEqual(len(item["prompt"]["words"]), 2)

    def test_checkin_is_not_overwritten(self):
        service.ensure_day(self.conn, WEEKEND)
        pages = self._pages(WEEKEND)
        for page in pages[:-1]:
            self._pass_page(WEEKEND, page["id"])
        last = pages[-1]
        first = service.submit_page(self.conn, WEEKEND, last["id"], {})
        self.assertTrue(first["checkin"]["newly_passed"])
        stars = first["checkin"]["stars"]

        # 再次访问、再次提交都不应改变已完成记录
        service.ensure_day(self.conn, WEEKEND)
        service.get_today(self.conn, WEEKEND)
        again = service.submit_page(self.conn, WEEKEND, last["id"], {})
        self.assertFalse(again["checkin"]["newly_passed"])
        self.assertEqual(again["checkin"]["stars"], stars)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM checkins").fetchone()[0], 1)

    def test_completed_literacy_page_is_not_healed(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "chinese", "level": "literacy", "count": 8}]
        )
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        service.submit_page(self.conn, WEEKEND, page["id"], {})

        # 人为制造“旧数据”：已完成的页面不应被自动改写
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
        self.assertEqual(len(today["pages"][0]["items"]), 2)
        self.assertTrue(today["pages"][0]["passed"])

    def test_clear_history_keeps_settings(self):
        service.update_parent_settings(
            self.conn, weekend_plan=[{"kind": "math", "level": "1", "count": 4}]
        )
        service.ensure_day(self.conn, WEEKEND)
        page = self._pages(WEEKEND)[0]
        self._pass_page(WEEKEND, page["id"])
        service.clear_history(self.conn)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM checkins").fetchone()[0], 0)
        settings = service.get_parent_settings(self.conn)
        self.assertEqual(settings["weekend_plan"][0]["kind"], "math")


if __name__ == "__main__":
    unittest.main()
