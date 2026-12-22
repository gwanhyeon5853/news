"""뉴스 레이더 로컬 웹서버.

실행:  python3 server.py --open
그 다음 브라우저에서 http://localhost:8787 을 엽니다.
이 컴퓨터(127.0.0.1)에서만 접속할 수 있습니다.
"""

import argparse
import json
import mimetypes
import os
import socket
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import config
import news
from ai import AIService

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(ROOT, "static")
DATA = os.path.join(ROOT, "data")

STORE = news.NewsStore(DATA)
AI = AIService(DATA, STORE)

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


class Handler(BaseHTTPRequestHandler):
    server_version = "NewsRadar/2.0"

    def log_message(self, fmt, *args):  # 접속 로그는 생략
        pass

    # ── 보안: 이 컴퓨터에서 연 페이지만 허용 ──
    def _host_ok(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in ("localhost", "127.0.0.1", "::1")

    def _api_ok(self):
        # 다른 웹사이트가 몰래 이 서버를 호출하지 못하도록 사용자 지정 헤더를 요구
        return self._host_ok() and self.headers.get("X-Requested-With") == "newsradar"

    def _send(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 100_000:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def _stream(self, gen):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            for ev in gen:
                self.wfile.write(("data: " + json.dumps(ev, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # 사용자가 창을 닫거나 중지를 누름
        except Exception as e:
            try:
                msg = {"type": "error", "text": "서버 오류: %s" % str(e)[:200]}
                self.wfile.write(("data: " + json.dumps(msg, ensure_ascii=False) + "\n\n").encode("utf-8"))
            except Exception:
                pass
        finally:
            gen.close()  # 진행 중인 AI 요청도 함께 닫힘

    # ── GET ──
    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "forbidden"}, 403)
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/api/ping":
            return self._json({"ok": True, "app": "newsradar"})
        if u.path == "/api/news":
            try:
                since = float(q.get("since", ["0"])[0] or 0)
            except ValueError:
                since = 0
            return self._json(STORE.snapshot(since))
        if u.path == "/api/ai/status":
            return self._json(self._status())
        if u.path == "/api/naver":
            # 사용자가 '네이버 검색' 탭을 열 때만 호출. 다른 사이트가 몰래 부르지 못하게 헤더 확인
            if not self._api_ok():
                return self._json({"error": "forbidden"}, 403)
            try:
                return self._json(STORE.naver_live(q.get("cat", [""])[0]))
            except news.NaverError as e:
                return self._json({"error": str(e)}, 400)
            except Exception as e:
                return self._json({"error": "네이버 검색 오류: %s" % str(e)[:120]}, 502)
        return self._static(u.path)

    def _status(self):
        st = AI.status()
        cid, secret = STORE.naver_keys()
        st["naver"] = dict(STORE.naver_status(), keys=bool(cid and secret), id_hint=(cid[:4] + "…") if cid else "")
        return st

    def _static(self, path):
        if path in ("/", "/index.html"):
            path = "/index.html"
        elif path.startswith("/static/"):
            path = path[len("/static"):]
        full = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not full.startswith(STATIC + os.sep) or not os.path.isfile(full):
            return self._send(404, "찾을 수 없습니다".encode("utf-8"), "text/plain; charset=utf-8")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype)

    # ── POST ──
    def do_POST(self):
        if not self._api_ok():
            return self._json({"error": "forbidden"}, 403)
        path = urlparse(self.path).path
        body = self._body()
        if path == "/api/refresh":
            STORE.refresh_now()
            return self._json({"ok": True})
        if path == "/api/ai/key":
            AI.save_key(body.get("key", ""))
            return self._json(self._status())
        if path == "/api/naver/key":
            cid, secret = str(body.get("id", "")).strip(), str(body.get("secret", "")).strip()
            config.update(naver_id=cid, naver_secret=secret)
            STORE.test_naver()  # 저장하자마자 실제로 한 번 불러와 확인
            return self._json(self._status())
        hours = body.get("hours") or 12
        try:
            hours = max(1, min(48, int(hours)))
        except (TypeError, ValueError):
            hours = 12
        tag = body.get("tag") or ""
        if tag and tag not in news.ALL_TAGS:
            tag = ""
        if path == "/api/ai/brief":
            return self._stream(AI.brief(tag, hours, force=bool(body.get("force")),
                                         cached_only=bool(body.get("cached_only"))))
        if path == "/api/ai/analyze":
            return self._stream(AI.analyze(str(body.get("id", "")), force=bool(body.get("force"))))
        if path == "/api/ai/ask":
            return self._stream(AI.ask(body.get("question", ""), tag, hours))
        return self._json({"error": "not found"}, 404)


def already_running(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % port, timeout=1) as r:
            return json.loads(r.read()).get("app") == "newsradar"
    except Exception:
        return False


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def main():
    ap = argparse.ArgumentParser(description="뉴스 레이더")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--open", action="store_true", help="실행 후 브라우저 열기")
    args = ap.parse_args()

    port = args.port
    if already_running(port):
        print("이미 실행 중입니다 → http://localhost:%d" % port)
        if args.open:
            webbrowser.open("http://localhost:%d" % port)
        return
    while not port_free(port):
        port += 1

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    url = "http://localhost:%d" % port
    print("=" * 52)
    print("  뉴스 레이더 실행 중 →  %s" % url)
    print("  AI 기능: %s" % ("사용 가능" if AI.status()["available"] else "API 키 필요 (화면의 ⚙ 설정)"))
    print("  끄려면 이 창에서 Ctrl+C 또는 창 닫기")
    print("=" * 52)
    STORE.start()
    if args.open:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n종료합니다.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    sys.exit(main())
