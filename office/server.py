# -*- coding: utf-8 -*-
"""교육 AI 사무실 화면 서버 — 부서 프로젝트와 따로 돈다. 이 프로그램이 멈춰도 부서 일은 그대로.
실행: python -m office.server            (사무실_실행.bat 도 같다)
  GET  /        사무실 페이지
  GET  /state   부서별 지금 모습 JSON (페이지가 5초마다 가져간다)
  POST /run     {"dept": "ncs"|"video"|"course", "file": 영상 파일 이름} 그 부서의 실행 창을 연다
이 컴퓨터(localhost)에서만 연다. POST 는 이 사무실 페이지(Origin)에서 JSON 으로 온 것만 받는다 — 다른 사이트가 몰래 실행시키는 것을 막는다."""
import json
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from office import config, course, launch, ncs, video

PAGE = Path(__file__).resolve().parent / "office.html"
PORT = 8780
READERS = {"ncs": ncs.snapshot, "video": video.snapshot, "course": course.snapshot}


def state(depts: dict) -> dict:
    out = {"at": datetime.now().strftime("%H:%M:%S"), "tutor": config.TUTOR_URL}
    for key, d in depts.items():
        try:
            body = READERS[key](d["root"])
            error = ""
        except Exception as e:                       # 한 부서 파일이 깨져도 다른 책상은 보인다
            body, error = {}, f"{type(e).__name__}: {e}"
        out[key] = {"demo": d["demo"], "error": error, **body}
    return out


def make_server(depts: dict, port: int = PORT, runner=launch.run):
    names = ("localhost", "127.0.0.1")
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def _local(self):
            port_ = self.server.server_address[1]
            return self.client_address[0] == "127.0.0.1" and self.headers.get("Host", "") in [f"{n}:{port_}" for n in names]

        def do_GET(self):
            if not self._local():
                return self._send(403, "이 컴퓨터에서만 볼 수 있습니다".encode("utf-8"), "text/plain; charset=utf-8")
            path = self.path.split("?")[0]
            if path == "/":
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path == "/state":
                self._json(200, state(depts))
            else:
                self._send(404, "없는 주소".encode("utf-8"), "text/plain; charset=utf-8")

        def do_POST(self):
            port_ = self.server.server_address[1]
            if not self._local() or self.headers.get("Origin", "") not in [f"http://{n}:{port_}" for n in names]:
                return self._json(403, {"ok": False, "text": "이 컴퓨터의 사무실 화면에서만 실행할 수 있습니다"})
            if self.path.split("?")[0] != "/run" or not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._json(404, {"ok": False, "text": "없는 주소"})
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 2000)) or b"{}")
                dept, file = str(body.get("dept", "")), str(body.get("file", ""))
            except (ValueError, AttributeError):
                return self._json(400, {"ok": False, "text": "요청 모양이 틀렸습니다"})
            if dept not in depts:
                return self._json(400, {"ok": False, "text": "없는 부서"})
            if depts[dept]["demo"]:
                return self._json(400, {"ok": False, "text": "더미 화면에서는 실행하지 않습니다 — .env 에 부서 폴더를 적으면 실행됩니다"})
            try:
                with lock:
                    text = runner(dept, depts[dept]["root"], file)
            except ValueError as e:
                return self._json(400, {"ok": False, "text": str(e)})
            except OSError as e:
                return self._json(500, {"ok": False, "text": f"창을 열지 못했습니다: {e}"})
            return self._json(200, {"ok": True, "text": text})

        def _json(self, code, d):
            self._send(code, json.dumps(d, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _send(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    return OneServer(("127.0.0.1", port), Handler)


class OneServer(ThreadingHTTPServer):
    """같은 포트에 사무실이 둘 뜨지 않게 — Windows 는 SO_REUSEADDR 면 두 번째도 열린다"""
    allow_reuse_address = False


def main():
    depts = config.departments()
    url = f"http://localhost:{PORT}/"
    try:
        srv = make_server(depts)
    except OSError:
        print(f"사무실이 이미 켜져 있습니다: {url}")
        webbrowser.open(url)
        return
    for key, d in depts.items():
        print(f"{key}: {'더미' if d['demo'] else '실제'}: {d['root']}")
    print(f"사무실: {url}  (끄려면 Ctrl+C)")
    webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
