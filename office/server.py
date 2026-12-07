# -*- coding: utf-8 -*-
"""교육 AI 사무실 화면 서버 — 부서 프로젝트와 따로 돈다. 이 프로그램이 멈춰도 부서 일은 그대로.
실행: python -m office.server            (사무실_실행.bat 도 같다)
  GET  /        사무실 페이지 (폭 720px 이하면 휴대폰 화면)
  GET  /state   부서별 지금 모습 JSON (페이지가 5초마다 가져간다)
  GET  /manifest.webmanifest, /icon-*.png   휴대폰 홈 화면에 추가할 때 쓰는 이름·아이콘
  POST /run     {"dept": "ncs"|"video"|"course", "file": 영상 파일 이름} 이 컴퓨터에 그 부서의 실행 창을 연다 — 이 컴퓨터(localhost) 화면에서만
이 컴퓨터(localhost)와, Tailscale 이 켜져 있으면 이 컴퓨터의 Tailscale 주소(100.x)에서도 연다 — 휴대폰으로 본다.
보낸 쪽은 이 컴퓨터·Tailscale 기기만, Host 는 이 두 주소만 받는다(같은 공유기의 다른 기기·다른 이름으로 가리키는 사이트를 막는다).
Tailscale 주소는 보기만 한다(실행 없음) — Tailscale 망의 다른 기기가 이 컴퓨터에 프로그램을 띄우지 못하게 (보안 검토 12/07).
POST 는 이 사무실 페이지(Origin)에서 JSON 으로 온 것만 받는다 — 다른 사이트가 몰래 실행시키는 것을 막는다."""
import ipaddress
import json
import os
import shutil
import subprocess
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from office import config, course, launch, ncs, video

HERE = Path(__file__).resolve().parent
PAGE = HERE / "office.html"
ICON_DIR = HERE / "icons"
ICONS = ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png", "favicon.png")
MANIFEST = dict(name="교육 AI 사무실", short_name="교육 사무실", start_url="/", display="standalone",
                theme_color="#252320", background_color="#252320",
                icons=[dict(src="/icon-192.png", sizes="192x192", type="image/png"),
                       dict(src="/icon-512.png", sizes="512x512", type="image/png"),
                       dict(src="/icon-maskable-512.png", sizes="512x512", type="image/png", purpose="maskable")])
PORT = 8780
READERS = {"ncs": ncs.snapshot, "video": video.snapshot, "course": course.snapshot}
TAILNET = ipaddress.ip_network("100.64.0.0/10")      # Tailscale 이 기기에 주는 주소 대역 (Tailscale 문서 '100.x addresses')


def peer_ok(ip: str) -> bool:
    """요청을 보낸 쪽이 이 컴퓨터이거나 Tailscale 기기인가"""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_loopback or a in TAILNET


def tailscale_ip():
    """이 컴퓨터의 Tailscale IPv4 — 'tailscale ip -4' 첫 줄. Tailscale 이 없거나 꺼져 있으면 None"""
    exe = shutil.which("tailscale") or shutil.which(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe"))
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=5)
        ip = r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else ""
        return ip if ipaddress.ip_address(ip) in TAILNET else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def state(depts: dict, can_run: bool = True) -> dict:
    out = {"at": datetime.now().strftime("%H:%M:%S"), "links": config.LINKS, "can_run": can_run}
    for key, d in depts.items():
        try:
            body = READERS[key](d["root"])
            error = ""
        except Exception as e:                       # 한 부서 파일이 깨져도 다른 책상은 보인다
            body, error = {}, f"{type(e).__name__}: {e}"
        out[key] = {"demo": d["demo"], "error": error, **body}
    return out


def make_server(depts: dict, port: int = PORT, runner=launch.run, bind: str = "127.0.0.1", ts_ip: str | None = None):
    """bind: 여는 주소(이 컴퓨터 또는 Tailscale 주소). ts_ip: 이 컴퓨터의 Tailscale 주소 — 있으면 그 주소로 들어온 화면도 받는다.
    실행(POST /run)은 이 컴퓨터 주소로 열고 이 컴퓨터에서 온 요청만 — Tailscale 주소로 연 서버는 보기만"""
    can_run = bind == "127.0.0.1"
    names = ("localhost", "127.0.0.1") + ((ts_ip,) if ts_ip else ())
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def _local(self):
            port_ = self.server.server_address[1]
            return peer_ok(self.client_address[0]) and self.headers.get("Host", "") in [f"{n}:{port_}" for n in names]

        def _from_this_pc(self):
            return ipaddress.ip_address(self.client_address[0]).is_loopback and self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")

        def do_GET(self):
            if not self._local():
                return self._send(403, "이 컴퓨터나 휴대폰(Tailscale)에서만 볼 수 있습니다".encode("utf-8"), "text/plain; charset=utf-8")
            path = self.path.split("?")[0]
            if path == "/":
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path == "/state":
                self._json(200, state(depts, can_run and self._from_this_pc()))
            elif path == "/manifest.webmanifest":
                self._send(200, json.dumps(MANIFEST, ensure_ascii=False).encode("utf-8"), "application/manifest+json; charset=utf-8")
            elif path.lstrip("/") in ICONS and (ICON_DIR / path.lstrip("/")).exists():
                self._send(200, (ICON_DIR / path.lstrip("/")).read_bytes(), "image/png")
            else:
                self._send(404, "없는 주소".encode("utf-8"), "text/plain; charset=utf-8")

        def do_POST(self):
            port_ = self.server.server_address[1]
            if not self._local() or self.headers.get("Origin", "") not in [f"http://{n}:{port_}" for n in names]:
                return self._json(403, {"ok": False, "text": "이 컴퓨터나 휴대폰(Tailscale)의 사무실 화면에서만 실행할 수 있습니다"})
            if not (can_run and self._from_this_pc()):
                return self._json(403, {"ok": False, "text": "휴대폰(Tailscale)에서는 보기만 합니다 — 실행은 이 컴퓨터의 사무실 화면에서"})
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

    return OneServer((bind, port), Handler)


class OneServer(ThreadingHTTPServer):
    """같은 주소·포트에 사무실이 둘 뜨지 않게 — Windows 는 SO_REUSEADDR 면 두 번째도 열린다"""
    allow_reuse_address = False


def main():
    depts = config.departments()
    url = f"http://localhost:{PORT}/"
    ts = tailscale_ip()
    try:
        srv = make_server(depts, ts_ip=ts)
    except OSError:
        print(f"사무실이 이미 켜져 있습니다: {url}")
        webbrowser.open(url)
        return
    for key, d in depts.items():
        print(f"{key}: {'더미' if d['demo'] else '실제'}: {d['root']}")
    print(f"사무실: {url}  (끄려면 Ctrl+C)")
    if ts:
        try:
            phone = make_server(depts, bind=ts, ts_ip=ts)
            threading.Thread(target=phone.serve_forever, daemon=True).start()
            print(f"휴대폰(Tailscale): http://{ts}:{PORT}/")
        except OSError as e:
            print(f"휴대폰(Tailscale) 주소 {ts}:{PORT} 를 열지 못했습니다. 이 컴퓨터에서만 봅니다 ({e})")
    else:
        print("Tailscale 이 없거나 꺼져 있습니다. 이 컴퓨터에서만 봅니다 (켠 뒤 사무실을 다시 켜면 휴대폰에서도 봄)")
    webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
