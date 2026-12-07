# -*- coding: utf-8 -*-
"""부서 폴더 위치 — 개인 PC 의 .env 에서 읽는다. 없거나 폴더가 없으면 저장소 안 더미(demo-data/)를 본다.

.env 는 저장소에 올리지 않는다 (.gitignore). 실제 훈련생 자료는 각 부서 프로젝트 폴더에만 있다."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo-data"
LINKS = {  # 화면에서 새 탭으로 여는 곳
    "tutor": "https://github.com/joona0306/uiux-tutor",                          # 훈련생용 AI 튜터 설치 안내
    "ncs": "https://green-formative.vercel.app/",                                 # 평가부 — GREEN FORMATIVE
    "video": "https://www.youtube.com/channel/UCQ0Ml2ONogSxgStCBTFHlXw",          # 영상부 — 유튜브 채널 '앤디'
}

# 부서 키 → .env 이름 (없거나 폴더가 없으면 demo-data/<부서 키>)
DEPTS = {"ncs": "NCS_DIR", "video": "VIDEO_DIR", "course": "COURSE_DIR"}


def load_env(path: Path) -> dict:
    """KEY=VALUE 줄만 읽는다. # 줄·빈 줄은 건너뛰고, 값 앞뒤 따옴표는 뗀다"""
    env = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return env
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip('"').strip("'")
    return env


def departments(env: dict | None = None) -> dict:
    """부서마다 {"root": 폴더, "demo": 더미인가}"""
    env = load_env(ROOT / ".env") if env is None else env
    out = {}
    for key, name in DEPTS.items():
        value = env.get(name, "")
        real = Path(value) if value else None
        if real is not None and real.is_dir():
            out[key] = {"root": real, "demo": False}
        else:
            out[key] = {"root": DEMO / key, "demo": True}
    return out
