import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from app import db
from app.config import Config
from app.generators import sudoku
from app.server import create_server


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        config = Config(
            data_dir=self.tmp.name,
            db_path=os.path.join(self.tmp.name, "test.db"),
            frontend_dir=os.path.join(os.path.dirname(__file__), "..", "..", "frontend"),
            parent_pin="2468",
            host="127.0.0.1",
            port=0,
        )
        db.init_db(config.db_path)
        self.httpd = create_server(config)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d" % self.port

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        self.tmp.cleanup()

    def _request(self, method, path, payload=None, headers=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def _solve_page(self, page):
        """像孩子一样从题面推导答案（不读取服务端存储的答案）。"""
        answers = {}
        for q in page["items"]:
            if q["kind"] == "math":
                prompt = q["prompt"]
                answers[str(q["id"])] = (
                    prompt["a"] + prompt["b"] if prompt["op"] == "+" else prompt["a"] - prompt["b"]
                )
            elif q["kind"] == "sudoku":
                answers[str(q["id"])] = sudoku.solve(q["prompt"]["puzzle"])
            elif q["prompt"].get("type") in ("read", "write"):
                # 周中主题页（跟读/书写）不需要答对，孩子点「读好了/写完了」即可
                answers[str(q["id"])] = "ok"
            # 识字页由孩子写完确认，无需答案
        return answers

    def test_today_and_full_checkin_flow(self):
        status, today = self._request("GET", "/api/today")
        self.assertEqual(status, 200)
        self.assertTrue(today["pages"])
        self.assertNotIn("solution", json.dumps(today))

        for page in today["pages"]:
            status, result = self._request(
                "POST", "/api/submit", {"page_id": page["id"], "answers": self._solve_page(page)}
            )
            self.assertEqual(status, 200)
            self.assertTrue(result["page_passed"], "page %s not passed" % page["id"])

        status, today = self._request("GET", "/api/today")
        self.assertTrue(today["checkin"]["passed"])
        self.assertIsNone(today["current_page_id"])

        status, history = self._request("GET", "/api/history")
        self.assertEqual(status, 200)
        self.assertEqual(history["total_checkins"], 1)

    def test_locked_page_rejected(self):
        status, today = self._request("GET", "/api/today")
        pages = today["pages"]
        if len(pages) > 1:
            status, _ = self._request("POST", "/api/submit", {"page_id": pages[1]["id"], "answers": {}})
            self.assertEqual(status, 409)

    def test_unknown_page_rejected(self):
        status, _ = self._request("POST", "/api/submit", {"page_id": 999999, "answers": {}})
        self.assertEqual(status, 404)

    def test_practice_api(self):
        status, data = self._request("POST", "/api/practice", {"kind": "math", "level": "1", "count": 3})
        self.assertEqual(status, 200)
        page = data["page"]
        self.assertEqual(page["kind"], "math")
        self.assertEqual(len(page["items"]), 3)
        answers = {}
        for q in page["items"]:
            prompt = q["prompt"]
            answers[str(q["id"])] = (
                prompt["a"] + prompt["b"] if prompt["op"] == "+" else prompt["a"] - prompt["b"]
            )
        status, result = self._request("POST", "/api/submit", {"page_id": page["id"], "answers": answers})
        self.assertEqual(status, 200)
        self.assertTrue(result["page_passed"])
        self.assertIsNone(result["checkin"])

        status, _ = self._request("POST", "/api/practice", {"kind": "bad"})
        self.assertEqual(status, 400)

    def test_parent_pin(self):
        status, _ = self._request("GET", "/api/parent/settings", headers={"X-Parent-Pin": "0000"})
        self.assertEqual(status, 403)
        status, data = self._request("GET", "/api/parent/settings", headers={"X-Parent-Pin": "2468"})
        self.assertEqual(status, 200)
        self.assertIn(data["weekday_curriculum"], [entry["key"] for entry in data["curricula"]])
        self.assertEqual(len(data["weekend_plan"]), 5)

        plan = [{"kind": "math", "level": "1", "count": 6}]
        status, data = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekend_plan": plan, "weekday_curriculum": "phonetic"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["weekend_plan"], plan)
        self.assertEqual(data["weekday_curriculum"], "phonetic")

        status, _ = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekday_curriculum": "unknown"},
        )
        self.assertEqual(status, 400)

        status, _ = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekend_plan": [{"kind": "math", "level": "99", "count": 4}]},
        )
        self.assertEqual(status, 400)

        status, _ = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekend_plan": []},
        )
        self.assertEqual(status, 400)

        status, _ = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekend_plan": [{"kind": "math", "level": "2", "count": 4}]},
        )
        self.assertEqual(status, 400)

        status, _ = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekend_plan": [{"kind": "pinyin", "level": "7", "count": 6}]},
        )
        self.assertEqual(status, 400)

        status, _ = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "weekend_plan": [{"kind": "pinyin", "level": "1", "count": 16}]},
        )
        self.assertEqual(status, 400)

    def test_static_files(self):
        for path, needle in (("/", "KidDaily"), ("/app.js", "KidDaily"), ("/style.css", "keypad")):
            with urllib.request.urlopen(self.base + path) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(needle, resp.read().decode("utf-8"))

    def test_html_is_not_cached_and_assets_are_versioned(self):
        with urllib.request.urlopen(self.base + "/") as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.headers.get("Cache-Control"), "no-store, must-revalidate")
        self.assertNotIn("__ASSET_VERSION__", html)
        self.assertIn("app.js?v=", html)

    def test_version_endpoint_matches_html(self):
        status, data = self._request("GET", "/api/version")
        self.assertEqual(status, 200)
        self.assertTrue(data["version"])
        with urllib.request.urlopen(self.base + "/") as resp:
            html = resp.read().decode("utf-8")
        self.assertIn('name="app-version" content="%s"' % data["version"], html)

    def test_assets_support_etag(self):
        with urllib.request.urlopen(self.base + "/app.js") as resp:
            etag = resp.headers.get("ETag")
            self.assertTrue(etag)
            self.assertEqual(resp.headers.get("Cache-Control"), "no-cache")
        req = urllib.request.Request(self.base + "/app.js", headers={"If-None-Match": etag})
        try:
            urllib.request.urlopen(req)
            self.fail("应当返回 304")
        except urllib.error.HTTPError as exc:
            try:
                self.assertEqual(exc.code, 304)
            finally:
                exc.close()

    def test_meta_endpoint(self):
        status, data = self._request("GET", "/api/meta")
        self.assertEqual(status, 200)
        by_kind = {entry["kind"]: entry for entry in data["kinds"]}
        self.assertEqual(by_kind["math"]["tiers"], [9, 12, 15])
        self.assertEqual(by_kind["pinyin"]["auto_label"], "随机题型")

    def test_bad_month_rejected(self):
        status, _ = self._request("GET", "/api/history?month=2026-13")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
