# -*- coding: utf-8 -*-
"""평가부 책상 — 능력단위 평가 프로젝트(ncs-competency-valuation-basis)의 파일을 읽기만 한다.

읽는 것 (그 프로젝트 README·코드 기준)
- 제출목록/제출목록.xlsx 첫 시트: 훈련생명 · 능력단위 · 링크들
- 평가기준/*.md 의 '**능력단위 명칭**: …' 줄 → 결과 폴더 이름(파일 이름) — evaluate/runner.py 가 평가결과/<문서 파일 이름>/ 에 쓴다
- 평가결과/<폴더>/<훈련생>.md: '1.1 30, [직접 증거] …' 줄들 + '종합평가:' · '피드백:'
- 평가결과/<폴더>/*_평가도구.xlsx: Excel 평가서류"""
import re
from pathlib import Path

ITEM = re.compile(r"^(\d+\.\d+)\s+(평가불가|\d+)\s*,")
UNIT_NAME = re.compile(r"\*\*능력단위 명칭\*\*\s*:\s*(.+)")


def unit_folders(root: Path) -> dict:
    """능력단위 명칭 → 평가결과 폴더 이름"""
    names = {}
    for doc in sorted((root / "평가기준").glob("*.md")):
        try:
            text = doc.read_text(encoding="utf-8")
        except OSError:
            continue
        m = UNIT_NAME.search(text)
        if m:
            names[m.group(1).strip()] = doc.stem
    return names


def submissions(root: Path) -> list:
    """제출목록 첫 시트의 (훈련생명, 능력단위) — 머리줄·빈 줄 빼고"""
    path = root / "제출목록" / "제출목록.xlsx"
    if not path.exists():
        return []
    import warnings

    import openpyxl

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")              # 데이터 유효성 확장 경고 — 읽는 값과 관계없다 (읽을 때 나온다)
        wb = openpyxl.load_workbook(path, read_only=True)
        try:
            rows = list(wb.worksheets[0].iter_rows(values_only=True))
        finally:
            wb.close()
    out = []
    for row in rows[1:]:
        student = str(row[0] or "").strip() if row else ""
        unit = str(row[1] or "").strip() if row and len(row) > 1 else ""
        if student and unit:
            out.append((student, unit))
    return out


def read_result(path: Path) -> dict:
    """평가 결과 한 장 — 항목 점수, 평균, 평가불가 수, 종합평가"""
    items, summary = [], ""
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ITEM.match(line.strip())
        if m:
            items.append((m.group(1), None if m.group(2) == "평가불가" else int(m.group(2))))
        elif line.startswith("종합평가:"):
            summary = line[len("종합평가:"):].strip()
    scores = [s for _, s in items if s is not None]
    return {
        "items": len(items),
        "unable": sum(1 for _, s in items if s is None),
        "avg": round(sum(scores) / len(scores), 1) if scores else None,
        "summary": summary,
    }


def snapshot(root: Path) -> dict:
    folders = unit_folders(root)
    results = root / "평가결과"
    units = {}                                   # 폴더 이름 → 책상에 보일 능력단위

    def unit(folder, name):
        return units.setdefault(folder, {"folder": folder, "name": name, "students": {}, "excel": False})

    for student, name in submissions(root):
        folder = folders.get(name, name)
        unit(folder, name)["students"].setdefault(student, {"name": student, "status": "대기"})
    if results.is_dir():
        for d in sorted(p for p in results.iterdir() if p.is_dir()):
            u = unit(d.name, next((n for n, f in folders.items() if f == d.name), d.name))
            u["excel"] = any(d.glob("*_평가도구.xlsx"))
            for md in sorted(d.glob("*.md")):
                s = u["students"].setdefault(md.stem, {"name": md.stem})
                s.update(status="평가 완료", **read_result(md))
    out = []
    for u in units.values():
        students = list(u["students"].values())
        out.append({**u, "students": students,
                    "done": sum(1 for s in students if s["status"] == "평가 완료"),
                    "waiting": sum(1 for s in students if s["status"] == "대기")})
    out.sort(key=lambda u: (-u["waiting"], u["name"]))
    return {
        "units": out,
        "submitted": sum(len(u["students"]) for u in out),
        "done": sum(u["done"] for u in out),
        "waiting": sum(u["waiting"] for u in out),
        "excel": sum(1 for u in out if u["excel"]),
    }
