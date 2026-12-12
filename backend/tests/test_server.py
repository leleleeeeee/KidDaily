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

    def test_today_and_full_checkin_flow(self):
        status, today = self._request("GET", "/api/today")
        self.assertEqual(status, 200)
        self.assertEqual(len(today["questions"]), 12)
        self.assertNotIn("solution", json.dumps(today))

        answers = {}
        for q in today["questions"]:
            if q["kind"] == "math":
                prompt = q["prompt"]
                answers[str(q["id"])] = (
                    prompt["a"] + prompt["b"] if prompt["op"] == "+" else prompt["a"] - prompt["b"]
                )
            else:
                answers[str(q["id"])] = sudoku.solve(q["prompt"]["puzzle"])

        status, result = self._request("POST", "/api/submit", {"answers": answers})
        self.assertEqual(status, 200)
        self.assertTrue(result["all_correct"])
        self.assertTrue(result["checkin"]["newly_passed"])
        self.assertEqual(result["checkin"]["stars"], 3)

        status, history = self._request("GET", "/api/history")
        self.assertEqual(status, 200)
        self.assertEqual(history["total_checkins"], 1)

    def test_parent_pin(self):
        status, _ = self._request("GET", "/api/parent/settings", headers={"X-Parent-Pin": "0000"})
        self.assertEqual(status, 403)
        status, data = self._request("GET", "/api/parent/settings", headers={"X-Parent-Pin": "2468"})
        self.assertEqual(status, 200)
        self.assertEqual(data["math_level"], 2)
        self.assertEqual(data["sudoku_level"], 1)

        status, data = self._request(
            "POST", "/api/parent/settings",
            {"pin": "2468", "math_level": 1, "sudoku_level": 3},
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["math_level"], 1)
        self.assertEqual(data["sudoku_level"], 3)

    def test_static_files(self):
        for path, needle in (("/", "KidDaily"), ("/app.js", "KidDaily"), ("/style.css", "keypad")):
            with urllib.request.urlopen(self.base + path) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(needle, resp.read().decode("utf-8"))

    def test_bad_month_rejected(self):
        status, _ = self._request("GET", "/api/history?month=2026-13")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
