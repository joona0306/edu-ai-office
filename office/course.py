# -*- coding: utf-8 -*-
"""교재 제작부 책상 — 강의 자료 프로젝트(uiux-frontend-course)의 파일을 읽기만 한다.

그 프로젝트 docs/작성자-공통지시.md 가 회차마다 만드는 것: README.md · examples/ · exercises/ · solutions/
- 단원 = 맨 위의 'NN-이름' 폴더, 회차 = 단원 안의 폴더
- 작업 기록 = git 커밋 (작성·독립 검토·반영). git 저장소가 아니면 작업기록.json (더미용)"""
import json
import re
import subprocess
from pathlib import Path

UNIT = re.compile(r"^\d\d-")
PARTS = ("README.md", "examples", "exercises", "solutions")


def session(path: Path) -> dict:
    have = [p for p in PARTS if (path / p).exists()]
    return {"name": path.name, "have": have, "complete": len(have) == len(PARTS)}


def units(root: Path) -> list:
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir() and UNIT.match(p.name)):
        sessions = [session(s) for s in sorted(p for p in d.iterdir() if p.is_dir())]
        out.append({
            "name": d.name,
            "sessions": len(sessions),
            "readme": sum(1 for s in sessions if "README.md" in s["have"]),
            "complete": sum(1 for s in sessions if s["complete"]),
        })
    return out


def commits(root: Path, n: int = 8) -> list:
    if (root / ".git").exists():
        try:
            r = subprocess.run(["git", "-C", str(root), "log", f"-{n}", "--format=%h%x1f%ad%x1f%s", "--date=format:%m/%d %H:%M"],
                               capture_output=True, text=True, encoding="utf-8", timeout=10)
        except (OSError, subprocess.SubprocessError):
            return []
        rows = [line.split("\x1f") for line in r.stdout.splitlines() if line.count("\x1f") == 2]
        return [{"hash": h, "at": at, "subject": s} for h, at, s in rows]
    try:
        data = json.loads((root / "작업기록.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [c for c in data if isinstance(c, dict)][:n]


def snapshot(root: Path) -> dict:
    us = units(root) if root.is_dir() else []
    return {
        "units": us,
        "sessions": sum(u["sessions"] for u in us),
        "readme": sum(u["readme"] for u in us),
        "complete": sum(u["complete"] for u in us),
        "commits": commits(root) if root.is_dir() else [],
    }
