"""HTTP 服务：JSON API + 静态文件，仅用标准库。"""

import datetime as dt
import hmac
import json
import os
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import curriculum, db, kinds, service
from .generators import english, math_gen, pinyin, sudoku

MAX_BODY = 1_000_000

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


def create_server(config):
    class Handler(BaseHTTPRequestHandler):
        server_version = "KidDaily/0.1"
        protocol_version = "HTTP/1.1"
        cfg = config

        def log_message(self, fmt, *args):
            print("%s - %s" % (self.address_string(), fmt % args))

        def do_GET(self):
            self.handle_request("GET")

        def do_POST(self):
            self.handle_request("POST")

        # -------------------------------------------------- 响应工具

        def send_json(self, payload, status=200):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BODY:
                return None
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return None
            return data if isinstance(data, dict) else None

        def check_pin(self, pin):
            if pin is None:
                return False
            return hmac.compare_digest(str(pin), str(self.cfg.parent_pin))

        # -------------------------------------------------- 路由

        def handle_request(self, method):
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)
            try:
                if path.startswith("/api/"):
                    self.handle_api(method, path, query)
                elif method == "GET":
                    self.serve_static(path)
                else:
                    self.send_json({"error": "not found"}, 404)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                traceback.print_exc()
                try:
                    self.send_json({"error": "服务器出错了"}, 500)
                except Exception:
                    pass

        def handle_api(self, method, path, query):
            cfg = self.cfg
            conn = db.connect(cfg.db_path)
            try:
                if method == "GET" and path == "/api/health":
                    return self.send_json({"ok": True})

                if method == "GET" and path == "/api/version":
                    version = _asset_version(os.path.realpath(cfg.frontend_dir))
                    return self.send_json({"version": version})

                if method == "GET" and path == "/api/meta":
                    # 题型选项的单一来源，前端据此渲染，不需要家长密码
                    return self.send_json(kinds.meta())

                if method == "GET" and path == "/api/today":
                    day = service.today()
                    service.backup_if_needed(conn, cfg.data_dir, day)
                    return self.send_json(service.get_today(conn, day))

                if method == "POST" and path == "/api/practice":
                    data = self.read_json() or {}
                    kind = data.get("kind")
                    if kind not in ("math", "sudoku", "chinese", "pinyin", "english", "review"):
                        return self.send_json({"error": "题型不对"}, 400)
                    level = data.get("level", "auto")
                    if not isinstance(level, str):
                        level = str(level)
                    count = data.get("count")
                    if count is not None and (
                        isinstance(count, bool) or not isinstance(count, int) or not (1 <= count <= 20)
                    ):
                        return self.send_json({"error": "数量不对"}, 400)
                    try:
                        if kind == "review":
                            page = service.create_review_page(conn, "auto", count)
                        else:
                            page = service.create_practice_page(conn, kind, level, count)
                    except ValueError as exc:
                        return self.send_json({"error": str(exc)}, 400)
                    return self.send_json({"page": page})

                if method == "POST" and path == "/api/submit":
                    data = self.read_json()
                    if data is None:
                        return self.send_json({"error": "请求格式不对"}, 400)
                    page_id = data.get("page_id")
                    answers = data.get("answers")
                    if isinstance(page_id, bool) or not isinstance(page_id, int):
                        return self.send_json({"error": "缺少页码"}, 400)
                    if not isinstance(answers, dict):
                        return self.send_json({"error": "缺少答案"}, 400)
                    page_row = conn.execute("SELECT day FROM pages WHERE id = ?", (page_id,)).fetchone()
                    if not page_row:
                        return self.send_json({"error": "这一页不存在"}, 404)
                    try:
                        result = service.submit_page(conn, page_row["day"], page_id, answers)
                    except service.PageNotFound:
                        return self.send_json({"error": "这一页不存在"}, 404)
                    except service.PageLocked:
                        return self.send_json({"error": "先完成前面的页面"}, 409)
                    return self.send_json(result)

                if method == "POST" and path == "/api/draft":
                    data = self.read_json()
                    if data is None:
                        return self.send_json({"error": "请求格式不对"}, 400)
                    page_id = data.get("page_id")
                    answers = data.get("answers")
                    if isinstance(page_id, bool) or not isinstance(page_id, int):
                        return self.send_json({"error": "缺少页码"}, 400)
                    if not isinstance(answers, dict):
                        return self.send_json({"error": "缺少答案"}, 400)
                    try:
                        service.save_draft(conn, page_id, answers)
                    except service.PageNotFound:
                        return self.send_json({"error": "这一页不存在"}, 404)
                    return self.send_json({"ok": True})

                if method == "GET" and path == "/api/history":
                    month = (query.get("month") or [service.today()[:7]])[0]
                    if not _valid_month(month):
                        return self.send_json({"error": "月份格式应为 YYYY-MM"}, 400)
                    return self.send_json(service.get_history(conn, month, service.today()))

                if method == "GET" and path == "/api/parent/settings":
                    if not self.check_pin(self.headers.get("X-Parent-Pin")):
                        return self.send_json({"error": "密码不对"}, 403)
                    return self.send_json(service.get_parent_settings(conn))

                if method == "GET" and path == "/api/parent/report":
                    if not self.check_pin(self.headers.get("X-Parent-Pin")):
                        return self.send_json({"error": "密码不对"}, 403)
                    return self.send_json(service.get_parent_report(conn, service.today()))

                if method == "POST" and path == "/api/parent/settings":
                    data = self.read_json() or {}
                    if not self.check_pin(data.get("pin")):
                        return self.send_json({"error": "密码不对"}, 403)
                    weekday = None
                    weekend = None
                    if "weekday_curriculum" in data:
                        weekday = data.get("weekday_curriculum")
                        if weekday not in curriculum.CURRICULA:
                            return self.send_json({"error": "周中主题不对"}, 400)
                    if "weekend_plan" in data:
                        weekend = _valid_plan(data.get("weekend_plan"))
                        if weekend is None:
                            return self.send_json({"error": "周末安排格式不对"}, 400)
                    service.update_parent_settings(conn, weekday, weekend)
                    return self.send_json(service.get_parent_settings(conn))

                if method == "POST" and path == "/api/parent/reset-today":
                    data = self.read_json() or {}
                    if not self.check_pin(data.get("pin")):
                        return self.send_json({"error": "密码不对"}, 403)
                    service.reset_day(conn, service.today())
                    return self.send_json({"ok": True})

                return self.send_json({"error": "not found"}, 404)
            finally:
                conn.close()

        # -------------------------------------------------- 静态文件

        def serve_static(self, path):
            if path == "/":
                path = "/index.html"
            rel = urllib.parse.unquote(path).lstrip("/")
            base = os.path.realpath(self.cfg.frontend_dir)
            full = os.path.realpath(os.path.join(base, rel))
            if full != base and not full.startswith(base + os.sep):
                return self.send_json({"error": "not found"}, 404)
            if not os.path.isfile(full):
                return self.send_json({"error": "not found"}, 404)
            ext = os.path.splitext(full)[1].lower()
            with open(full, "rb") as fh:
                body = fh.read()
            is_html = ext == ".html"
            if is_html:
                # 版本号随资源文件变化，HTML 本身不缓存，避免 iPad 拿到旧前端
                body = body.replace(b"__ASSET_VERSION__", _asset_version(base).encode("ascii"))

            stat = os.stat(full)
            etag = '"%x-%x"' % (int(stat.st_mtime), stat.st_size)
            if not is_html and self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.end_headers()
                return

            self.send_response(200)
            self.send_header("Content-Type", MIME.get(ext, "application/octet-stream"))
            self.send_header("Content-Length", str(len(body)))
            if is_html:
                self.send_header("Cache-Control", "no-store, must-revalidate")
            else:
                self.send_header("Cache-Control", "no-cache")
                self.send_header("ETag", etag)
            self.end_headers()
            self.wfile.write(body)

    return ThreadingHTTPServer((config.host, config.port), Handler)


def _valid_month(value):
    try:
        dt.datetime.strptime(value, "%Y-%m")
    except (TypeError, ValueError):
        return False
    return True


def _asset_version(frontend_dir):
    latest = 0
    for name in ("app.js", "style.css", "hanzi-data.js"):
        try:
            latest = max(latest, int(os.path.getmtime(os.path.join(frontend_dir, name))))
        except OSError:
            pass
    return dt.datetime.fromtimestamp(latest).strftime("%Y%m%d%H%M%S")


def _level(value, maximum):
    if isinstance(value, bool):
        return None
    try:
        level = int(value)
    except (TypeError, ValueError):
        return None
    return level if 1 <= level <= maximum else None


def _valid_plan(value):
    """校验并规范化一整套页面编排。"""
    if not isinstance(value, list) or not (1 <= len(value) <= service.MAX_PAGES):
        return None
    plan = []
    for item in value:
        if not isinstance(item, dict):
            return None
        kind = item.get("kind", "auto")
        if kind not in ("auto", "math", "sudoku", "chinese", "pinyin", "english"):
            return None
        level = item.get("level", "auto")
        if not isinstance(level, str):
            level = str(level)
        if level != "auto":
            if kind == "math":
                if _level(level, kinds.MAX_LEVELS["math"]) is None:
                    return None
            elif kind == "sudoku":
                if _level(level, kinds.MAX_LEVELS["sudoku"]) is None:
                    return None
            elif kind == "chinese":
                if level not in ("literacy", "poem"):
                    return None
            elif kind == "pinyin":
                if _level(level, kinds.MAX_LEVELS["pinyin"]) is None:
                    return None
            elif kind == "english":
                if _level(level, kinds.MAX_LEVELS["english"]) is None:
                    return None
            else:
                return None
        count = item.get("count")
        if count is not None:
            if isinstance(count, bool) or not isinstance(count, int) or not (1 <= count <= 20):
                return None
            if kind == "math" and count not in kinds.MATH_COUNTS:
                return None
            if kind in kinds.MAX_COUNTS and count > kinds.MAX_COUNTS[kind]:
                return None
        plan.append({"kind": kind, "level": level, "count": count})
    return plan
