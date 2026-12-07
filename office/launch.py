# -*- coding: utf-8 -*-
"""부서 실행 — 각 프로젝트에 이미 있는 실행 방법을 새 창으로 연다. 사무실은 그 뒤 일에 끼지 않는다.

- 평가부: 평가_실행.bat (번호 메뉴) — 더블클릭과 같다
- 영상부: 그 폴더에서 Claude Code 를 열고 /lecture-edit videos/<파일> (README 첫 줄의 방법)
- 교재 제작부: 그 폴더에서 Claude Code 를 연다 — 무엇을 쓸지는 앤디가 말한다 (docs/작성자-공통지시.md)"""
import os
import re
import shutil
import subprocess
from pathlib import Path

SAFE_FILE = re.compile(r"[^\\/:*?\"<>|&^%!]+\.mp4")      # Windows 파일 이름 + cmd 가 특별히 읽는 글자(& ^ % !) 없이


def _new_console(args: list, cwd: Path):
    subprocess.Popen(args, cwd=str(cwd), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def run(dept: str, root: Path, file: str = "", start=os.startfile, spawn=_new_console) -> str:
    """새 창을 열고 앤디에게 보일 글을 돌려준다. 할 수 없으면 ValueError(까닭)"""
    if dept == "ncs":
        bat = root / "평가_실행.bat"
        if not bat.exists():
            raise ValueError("평가_실행.bat 이 없습니다")
        start(str(bat))
        return "평가 메뉴 창을 열었습니다 — 능력단위·훈련생을 번호로 고르세요"
    claude = shutil.which("claude")
    if not claude:
        raise ValueError("claude 명령을 찾지 못했습니다 — Claude Code 설치를 확인하세요")
    if dept == "video":
        videos = {p.name for p in (root / "videos").glob("*.mp4")}
        if file not in videos or not SAFE_FILE.fullmatch(file):
            raise ValueError("videos 폴더에 있는 영상 파일을 고르세요 (이름에 & ^ % ! 가 없어야 합니다)")
        spawn([claude, f"/lecture-edit videos/{file}"], root)
        return f"Claude Code 창에서 {file} 편집을 시작했습니다 — 확인할 것은 그 창에서 묻습니다"
    if dept == "course":
        spawn([claude], root)
        return "교재 폴더에서 Claude Code 창을 열었습니다 — 쓸 회차를 말해 주세요"
    raise ValueError("없는 부서")
