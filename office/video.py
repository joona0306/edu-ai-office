# -*- coding: utf-8 -*-
"""영상부 책상 — 강의 영상 편집 프로젝트(video-editing)의 파일을 읽기만 한다.

강의 하나(<slug>)가 어디까지 왔는지는 그 프로젝트 README 의 순서대로 생기는 파일로 본다
- videos/<slug>.mp4                원본 받음
- work/<slug>/transcript.json      받아쓰기 끝 (scripts/transcribe.py)
- output/<slug>/<slug>.mp4 또는 parts/   렌더 끝 (render_main.py · split_parts.py)
- output/<slug>/youtube.json       올린 영상 id (youtube_upload.py)
- 업로드 뒤 정리하면 work/<slug>/edit.json 만 남는다 (README 8단계)"""
import json
from pathlib import Path

STAGES = ("원본 받음", "받아쓰기 끝", "렌더 끝", "업로드 중", "업로드 끝", "정리됨")


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def stage(root: Path, slug: str) -> str:
    out = root / "output" / slug
    yt = _json(out / "youtube.json")
    if isinstance(yt, dict) and yt:
        jobs = len(list((out / "shorts").glob("*.txt"))) + (len(list((out / "parts").glob("p*.txt"))) or 1)
        uploaded = sum(1 for v in yt.values() if isinstance(v, dict) and v.get("id"))
        return "업로드 끝" if uploaded >= jobs else "업로드 중"
    if (out / f"{slug}.mp4").exists() or any((out / "parts").glob("p*.mp4")):
        return "렌더 끝"
    if (root / "work" / slug / "transcript.json").exists():
        return "받아쓰기 끝"
    if (root / "videos" / f"{slug}.mp4").exists():
        return "원본 받음"
    return "정리됨"


def lecture(root: Path, slug: str) -> dict:
    edit = _json(root / "work" / slug / "edit.json") or {}
    package = edit.get("package") if isinstance(edit.get("package"), dict) else {}
    return {
        "slug": slug,
        "title": package.get("title") or slug,
        "stage": stage(root, slug),
        "chapters": len(edit.get("chapters") or []),
        "shorts": len(edit.get("shorts") or []),
        "parts": len(edit.get("parts") or []),
    }


def snapshot(root: Path, limit: int = 30) -> dict:
    slugs = set()
    for sub in ("work", "output"):
        d = root / sub
        if d.is_dir():
            slugs |= {p.name for p in d.iterdir() if p.is_dir()}
    videos = sorted(p.name for p in (root / "videos").glob("*.mp4")) if (root / "videos").is_dir() else []
    slugs |= {Path(v).stem for v in videos}
    lectures = [lecture(root, s) for s in sorted(slugs, reverse=True)]
    working = [x for x in lectures if x["stage"] != "정리됨"]
    return {
        "lectures": lectures[:limit],
        "total": len(lectures),
        "working": len(working),
        "finished": len(lectures) - len(working),
        "videos": videos,
    }
