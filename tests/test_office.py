# -*- coding: utf-8 -*-
"""사무실 시험 — 실제 부서 폴더 대신 tools/make_demo.py 가 만드는 더미 모양으로 시험한다."""
import http.client
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import make_demo  # noqa: E402
from office import config, course, launch, ncs, server, video  # noqa: E402


@pytest.fixture
def demo(tmp_path):
    make_demo.ncs(tmp_path / "ncs")
    make_demo.video(tmp_path / "video")
    make_demo.course(tmp_path / "course")
    return tmp_path


# 설정 ---------------------------------------------------------------------------

def test_env_missing_or_wrong_folder_shows_demo(tmp_path):
    d = config.departments({"NCS_DIR": str(tmp_path / "없음"), "VIDEO_DIR": str(tmp_path)})
    assert d["ncs"]["demo"] and d["ncs"]["root"] == config.DEMO / "ncs"
    assert d["video"] == {"root": tmp_path, "demo": False}
    assert d["course"]["demo"]


def test_load_env_reads_key_value_lines(tmp_path):
    p = tmp_path / ".env"
    p.write_text('# 주석\nNCS_DIR="C:\\a b"\n\nVIDEO_DIR=C:\\v\n', encoding="utf-8")
    assert config.load_env(p) == {"NCS_DIR": "C:\\a b", "VIDEO_DIR": "C:\\v"}


# 평가부 -------------------------------------------------------------------------

def test_read_result_scores_and_unable(tmp_path):
    md = tmp_path / "a.md"
    md.write_text("# NCS 평가\n\n1.1 평가불가, [증거 없음] x\n\n2.2 30, [직접 증거] y\n\n2.3 25, [직접 증거] z\n\n종합평가: 요약\n\n피드백: f\n", encoding="utf-8")
    assert ncs.read_result(md) == {"items": 3, "unable": 1, "avg": 27.5, "summary": "요약"}


def test_ncs_snapshot_joins_submissions_and_results(demo):
    s = ncs.snapshot(demo / "ncs")
    assert (s["submitted"], s["done"], s["waiting"], s["excel"]) == (7, 4, 3, 1)
    by = {u["name"]: u for u in s["units"]}
    assert by["UI 디자인"]["folder"] == "UI-디자인" and by["UI 디자인"]["excel"]
    assert [x["name"] for x in by["UI 구현"]["students"] if x["status"] == "대기"] == ["정새봄", "한여름"]


def test_ncs_empty_folder(tmp_path):
    assert ncs.snapshot(tmp_path)["units"] == []


# 영상부 -------------------------------------------------------------------------

def test_video_stages_follow_files(demo):
    s = video.snapshot(demo / "video")
    stages = {x["slug"]: x["stage"] for x in s["lectures"]}
    assert stages == {"20260112-JavaScript-변수": "원본 받음", "20260109-반응형": "받아쓰기 끝", "20260108-CSS-grid": "렌더 끝",
                      "20260107-CSS-flex": "업로드 끝", "20260106-CSS-기초": "정리됨", "20260105-HTML-기초": "정리됨"}
    assert (s["total"], s["working"], s["finished"]) == (6, 4, 2)
    assert s["videos"] == ["20260112-JavaScript-변수.mp4"]


def test_video_partial_upload_is_uploading(demo):
    out = demo / "video" / "output" / "20260108-CSS-grid"
    (out / "youtube.json").write_text(json.dumps({"main": {"id": "X"}}), encoding="utf-8")
    assert video.stage(demo / "video", "20260108-CSS-grid") == "업로드 중"


# 교재 제작부 ---------------------------------------------------------------------

def test_course_counts_sessions_and_reads_log(demo):
    s = course.snapshot(demo / "course")
    assert (s["sessions"], s["readme"], s["complete"]) == (7, 7, 4)
    assert [u["name"] for u in s["units"]] == ["00-web", "01-javascript", "03-react-basic"]
    assert s["commits"][0]["hash"] == "a1b2c3d"


# 실행 ---------------------------------------------------------------------------

def test_launch_ncs_opens_menu_bat(tmp_path):
    (tmp_path / "평가_실행.bat").write_text("", encoding="utf-8")
    opened = []
    launch.run("ncs", tmp_path, start=opened.append)
    assert opened == [str(tmp_path / "평가_실행.bat")]


def test_launch_video_only_files_in_videos(tmp_path, monkeypatch):
    monkeypatch.setattr(launch.shutil, "which", lambda name: "claude.cmd")
    (tmp_path / "videos").mkdir()
    (tmp_path / "videos" / "a.mp4").write_bytes(b"")
    (tmp_path / "videos" / "b&c.mp4").write_bytes(b"")
    spawned = []
    launch.run("video", tmp_path, "a.mp4", spawn=lambda args, cwd: spawned.append((args, cwd)))
    assert spawned == [(["claude.cmd", "/lecture-edit videos/a.mp4"], tmp_path)]
    for bad in ("../x.mp4", "없음.mp4", "b&c.mp4"):
        with pytest.raises(ValueError):
            launch.run("video", tmp_path, bad, spawn=lambda *a: None)


# 서버 ---------------------------------------------------------------------------

@pytest.fixture
def office(demo):
    depts = {"ncs": {"root": demo / "ncs", "demo": False}, "video": {"root": demo / "video", "demo": True},
             "course": {"root": demo / "course", "demo": False}}
    calls = []
    srv = server.make_server(depts, port=0, runner=lambda dept, root, file: calls.append((dept, file)) or "열었습니다")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], calls
    srv.shutdown()
    srv.server_close()


def request(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    h = {"Host": f"localhost:{port}", **(headers or {})}
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


def test_page_and_state(office):
    port, _ = office
    status, page = request(port, "GET", "/")
    assert status == 200 and "교육 AI 사무실".encode() in page
    status, body = request(port, "GET", "/state")
    s = json.loads(body)
    assert status == 200 and s["ncs"]["done"] == 4 and s["video"]["demo"] and s["course"]["sessions"] == 7


def test_other_host_is_refused(office):
    port, _ = office
    assert request(port, "GET", "/state", headers={"Host": f"evil.example:{port}"})[0] == 403


def test_run_needs_office_origin_and_json(office):
    port, calls = office
    ok = {"Origin": f"http://localhost:{port}", "Content-Type": "application/json"}
    assert request(port, "POST", "/run", {"dept": "ncs"}, {"Content-Type": "application/json"})[0] == 403
    assert request(port, "POST", "/run", {"dept": "ncs"}, {**ok, "Origin": "http://evil.example"})[0] == 403
    assert request(port, "POST", "/run", {"dept": "ncs"}, {**ok, "Content-Type": "text/plain"})[0] == 404
    assert request(port, "POST", "/run", {"dept": "video", "file": "a.mp4"}, ok)[0] == 400       # 더미 부서는 실행 안 함
    assert request(port, "POST", "/run", {"dept": "없음"}, ok)[0] == 400
    status, body = request(port, "POST", "/run", {"dept": "course"}, ok)
    assert status == 200 and json.loads(body) == {"ok": True, "text": "열었습니다"}
    assert calls == [("course", "")]


def test_broken_desk_does_not_hide_others(demo, monkeypatch):
    monkeypatch.setitem(server.READERS, "video", lambda root: 1 / 0)
    depts = {k: {"root": demo / k, "demo": True} for k in ("ncs", "video", "course")}
    s = server.state(depts)
    assert s["video"]["error"].startswith("ZeroDivisionError") and s["ncs"]["done"] == 4


# 휴대폰(Tailscale) ---------------------------------------------------------------

def test_peer_ok_only_this_pc_and_tailnet():
    assert server.peer_ok("127.0.0.1") and server.peer_ok("100.122.25.19")
    assert not server.peer_ok("192.168.0.10") and not server.peer_ok("8.8.8.8") and not server.peer_ok("x")


def test_tailscale_address_is_accepted_as_host(demo):
    depts = {k: {"root": demo / k, "demo": False} for k in ("ncs", "video", "course")}
    srv = server.make_server(depts, port=0, runner=lambda *a: "열었습니다", ts_ip="100.100.1.1")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        status, body = request(port, "GET", "/state", headers={"Host": f"100.100.1.1:{port}"})
        assert status == 200 and json.loads(body)["can_run"] is False                 # Tailscale 주소로 들어온 화면은 보기만
        ok = {"Host": f"100.100.1.1:{port}", "Origin": f"http://100.100.1.1:{port}", "Content-Type": "application/json"}
        assert request(port, "POST", "/run", {"dept": "course"}, ok)[0] == 403
        assert json.loads(request(port, "GET", "/state")[1])["can_run"] is True        # 이 컴퓨터(localhost)는 실행 가능
        assert request(port, "GET", "/state", headers={"Host": f"100.100.9.9:{port}"})[0] == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_links_manifest_and_icons(office):
    port, _ = office
    s = json.loads(request(port, "GET", "/state")[1])
    assert s["links"]["ncs"] == "https://green-formative.vercel.app/" and s["links"]["video"].startswith("https://www.youtube.com/channel/")
    status, body = request(port, "GET", "/manifest.webmanifest")
    assert status == 200 and json.loads(body)["start_url"] == "/"
    status, body = request(port, "GET", "/icon-192.png")
    assert status == 200 and body.startswith(b"\x89PNG")
    assert request(port, "GET", "/make.py")[0] == 404



def test_server_on_tailscale_address_never_runs(demo):
    """Tailscale 주소로 연 서버(bind 가 이 컴퓨터 주소가 아님)는 이 컴퓨터에서 온 요청이라도 실행하지 않는다"""
    depts = {k: {"root": demo / k, "demo": False} for k in ("ncs", "video", "course")}
    calls = []
    srv = server.make_server(depts, port=0, runner=lambda *a: calls.append(a) or "x", bind="127.0.0.2", ts_ip="127.0.0.2")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        c = http.client.HTTPConnection("127.0.0.2", port, timeout=5)
        c.request("POST", "/run", body=json.dumps({"dept": "course"}),
                  headers={"Host": f"localhost:{port}", "Origin": f"http://localhost:{port}", "Content-Type": "application/json"})
        r = c.getresponse()
        r.read()
        c.close()
        assert r.status == 403 and calls == []
    finally:
        srv.shutdown()
        srv.server_close()
