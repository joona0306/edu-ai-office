# -*- coding: utf-8 -*-
"""저장소에 올리는 더미 데이터를 만든다 — 이름·링크·강의 모두 지어낸 것. 실제 훈련생 자료는 쓰지 않는다.
실행: python tools/make_demo.py   (demo-data/ 를 지우고 다시 만든다)"""
import json
import shutil
from pathlib import Path

import openpyxl

DEMO = Path(__file__).resolve().parent.parent / "demo-data"

STUDENTS = ["김하늘", "이바다", "박구름", "최별빛", "정새봄", "한여름"]   # 가명

UNITS = {  # 평가기준 파일 이름 → 능력단위 명칭 (NCS 공개 명칭)
    "UI-디자인": "UI 디자인",
    "UI-구현": "UI 구현",
}

RESULTS = {  # (폴더, 가명) → 결과 (지어낸 평가)
    ("UI-디자인", "김하늘"): ([("1.1", 80), ("1.2", 75), ("2.1", 85), ("2.2", 90)], "콘셉트와 무드보드가 대표 화면까지 이어진다."),
    ("UI-디자인", "이바다"): ([("1.1", 70), ("1.2", None), ("2.1", 65), ("2.2", 72)], "화면은 갖췄으나 무드보드 근거가 없다."),
    ("UI-디자인", "박구름"): ([("1.1", 88), ("1.2", 82), ("2.1", 90), ("2.2", 86)], "그리드와 색 체계가 일관되다."),
    ("UI-구현", "최별빛"): ([("1.1", 78), ("1.2", 80), ("2.1", 74)], "반응형 구간이 모두 동작한다."),
}


def ncs(root: Path):
    (root / "평가기준").mkdir(parents=True)
    for stem, name in UNITS.items():
        (root / "평가기준" / f"{stem}.md").write_text(
            f"# {name}\n\n## 능력단위 정보\n\n- **구분**: NCS\n- **능력단위 명칭**: {name}\n", encoding="utf-8")
    (root / "제출목록").mkdir()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "제출목록"
    ws.append(["훈련생명", "능력단위", "Figma 링크", "GitHub 링크", "배포 URL", "노션 링크"])
    for i, s in enumerate(STUDENTS):
        unit = "UI 디자인" if i < 4 else "UI 구현"
        ws.append([s, unit, "https://www.figma.com/design/EXAMPLE", f"https://github.com/example/student-{i + 1}", "", ""])
    ws.append(["최별빛", "UI 구현", "", "https://github.com/example/student-4b", "", ""])
    wb.save(root / "제출목록" / "제출목록.xlsx")
    for (folder, student), (items, summary) in RESULTS.items():
        d = root / "평가결과" / folder
        d.mkdir(parents=True, exist_ok=True)
        lines = ["# NCS 평가", "", f"평가 기준 문서: {folder}.md", ""]
        for no, score in items:
            lines += [f"{no} {'평가불가' if score is None else score}, [직접 증거] (더미) 제출 화면에서 확인한 내용", ""]
        lines += [f"종합평가: {summary}", "", "피드백: (더미) 다음 과제에서 보완할 점", ""]
        (d / f"{student}.md").write_text("\n".join(lines), encoding="utf-8")
    (root / "평가결과" / "UI-디자인" / "UI 디자인_평가도구.xlsx").write_bytes(b"")   # 평가서류가 만들어졌다는 표시만


LECTURES = [  # slug, 단계, 제목
    ("20260105-HTML-기초", "정리됨", "HTML 기초 — 문서 구조와 태그"),
    ("20260106-CSS-기초", "정리됨", "CSS 기초 — 선택자와 박스 모델"),
    ("20260107-CSS-flex", "업로드 끝", "CSS flex — 한 줄 배치"),
    ("20260108-CSS-grid", "렌더 끝", "CSS grid — 격자 배치"),
    ("20260109-반응형", "받아쓰기 끝", "반응형 웹 — 미디어 쿼리"),
]


def video(root: Path):
    for slug, stage, title in LECTURES:
        w = root / "work" / slug
        w.mkdir(parents=True)
        edit = {"slug": slug, "package": {"title": title}, "chapters": [{"t": 0, "title": "시작"}] * 6,
                "shorts": [{"id": f"s{i}"} for i in range(3)]}
        (w / "edit.json").write_text(json.dumps(edit, ensure_ascii=False, indent=1), encoding="utf-8")
        if stage == "정리됨":
            continue
        (w / "transcript.json").write_text('{"duration": 0, "segments": []}', encoding="utf-8")
        if stage == "받아쓰기 끝":
            continue
        out = root / "output" / slug
        (out / "shorts").mkdir(parents=True)
        (out / f"{slug}.mp4").write_bytes(b"")
        for i in range(3):
            (out / "shorts" / f"s{i}.txt").write_text("■ 제목\n(더미)\n", encoding="utf-8")
        if stage == "업로드 끝":
            yt = {"main": {"id": "DEMO0001"}, **{f"s{i}": {"id": f"DEMO000{i + 2}"} for i in range(3)}}
            (out / "youtube.json").write_text(json.dumps(yt, indent=1), encoding="utf-8")
    (root / "videos").mkdir()
    (root / "videos" / "20260112-JavaScript-변수.mp4").write_bytes(b"")     # 받은 원본(빈 파일)


COURSE = {  # 단원 → 회차: 갖춘 것
    "00-web": {"w12-position": 4, "w13-grid": 4, "w14-responsive": 3},
    "01-javascript": {"day01-variables": 4, "day02-conditions-loops": 4, "day03-functions": 2},
    "03-react-basic": {"day11-react-start": 1},
}


def course(root: Path):
    parts = ["README.md", "examples", "exercises", "solutions"]
    for unit, sessions in COURSE.items():
        for name, n in sessions.items():
            d = root / unit / name
            d.mkdir(parents=True)
            for p in parts[:n]:
                if p.endswith(".md"):
                    (d / p).write_text(f"# {name} (더미)\n", encoding="utf-8")
                else:
                    (d / p).mkdir()
                    (d / p / ".gitkeep").write_text("", encoding="utf-8")
    log = [
        {"hash": "a1b2c3d", "at": "01/09 17:20", "subject": "fix: day03-functions 독립 검토 지적 반영"},
        {"hash": "b2c3d4e", "at": "01/09 15:02", "subject": "feat: day03-functions 회차 README·예제 작성"},
        {"hash": "c3d4e5f", "at": "01/08 18:41", "subject": "fix: w14-responsive 코드 실행 확인에서 찾은 문제 수정"},
        {"hash": "d4e5f6a", "at": "01/08 11:10", "subject": "feat: w14-responsive 회차 작성"},
    ]
    (root / "작업기록.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    if DEMO.exists():
        shutil.rmtree(DEMO)
    ncs(DEMO / "ncs")
    video(DEMO / "video")
    course(DEMO / "course")
    print(f"더미 데이터를 만들었습니다: {DEMO}")


if __name__ == "__main__":
    main()
