"""고정 품질 시험 요청(tools/eval_cases.json)을 실제로 생성해 결과와 점수를 저장한다.

    .venv/bin/python tools/run_eval.py --out eval_runs/baseline [--only E01,E04] [--model gemini-3.5-flash-lite]

- 키는 .env의 GEMINI_API_KEY_AUDIT만 쓴다. 앱 키(GEMINI_API_KEY)는 쓰지 않는다 — 선생님이 그날 앱을 못 쓰게 되므로.
- 한도(429)·키 오류가 나면 더 부르지 않고 그때까지의 결과를 저장한 뒤 멈춘다.
- 결과 폴더: <id>.json(학습지·점수·경고), <id>.html(정답 쪽 포함), summary.csv, teacher_scores.csv(교사 채점표).
  키·프롬프트 원문은 저장하지 않는다. 앱 설정과 같게 추가 정답 검토(review_worksheet)는 돌리지 않는다.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import dotenv_values  # noqa: E402

from worksheet_maker import curriculum, diagnostics, fusion, kinds, llm, quality, render  # noqa: E402
from worksheet_maker.schema import Worksheet  # noqa: E402

KEY_NAME = "GEMINI_API_KEY_AUDIT"
SUMMARY_FIELDS = ["id", "grade", "subject", "kind", "status", "model_used", "fallback", "seconds", "questions", "with_figure",
                  "figure_ratio", "question_types", "program_issues", "figure_mismatch", "empty_answers", "repeated_openings", "warnings",
                  "minimum_figures", "planned_figures", "decorative_figures"]
RUBRIC_FIELDS = ["id", "정확성", "수준", "문항다양성", "그림문항일치", "완성도", "메모"]


class StopRun(Exception):
    """더 부르면 안 되는 오류(한도·키). exit_code로 종료한다. result가 있으면 저장한 뒤 멈춘다."""

    def __init__(self, message: str, exit_code: int, result: dict | None = None):
        super().__init__(message)
        self.exit_code = exit_code
        self.result = result


def _call(name: str, kwargs: dict):
    return getattr(llm, name)(**kwargs)


def _request(case: dict, api_key: str, model: str) -> tuple[str, dict]:
    common = {"api_key": api_key, "grade": case["grade"], "difficulty": "standard",
              "n_questions": case["n_questions"], "extra": case.get("extra", ""), "model": model, "kind": case["kind"]}
    if case["subject"] == "융합":
        return "generate_integrated", {
            **common,
            "picks": {s: curriculum.find(c) for s, c in case["picks"].items()},
            "candidates": {s: curriculum.standards(case["grade"], s) for s in case["picks"]},
            "task_type": case["task_type"], "theme": "",
        }
    return "generate_for_standards", {
        **common, "subject": case["subject"], "standards": curriculum.find(case["codes"]),
        "unit_name": "", "mix": "separate",
    }


def _sdk_cause(e: BaseException) -> BaseException | None:
    """AnalyzeError(·ReviewInterrupted) 사슬 끝의 SDK 예외."""
    seen = set()
    while isinstance(e, llm.AnalyzeError) and e.__cause__ is not None and id(e) not in seen:
        seen.add(id(e))
        e = e.__cause__
    return None if isinstance(e, llm.AnalyzeError) else e


def _stop_reason(e: Exception) -> StopRun | None:
    """한도·키 오류만 멈춘다. 오류 글 속 숫자(예: 문항의 '429 + 371')로 판단하지 않고,
    SDK 예외의 분류나 llm이 쓰는 안내 문장의 첫 줄만 본다."""
    cause = _sdk_cause(e)
    kind = llm._kind(cause) if cause is not None else ""
    first = str(e).splitlines()[0] if str(e) else ""
    if kind == "quota" or first == llm._MESSAGES["quota"]:
        return StopRun(f"하루 사용 한도(429)에 걸려 멈췄어요: {first}", 2)
    if kind == "key" or first == llm._MESSAGES["key"]:
        return StopRun(f"키 오류로 멈췄어요: {first}", 1)
    return None


def run_case(case: dict, *, api_key: str, model: str, generate=None) -> dict:
    """시험 요청 하나를 생성한다. 한도·키 오류는 StopRun으로 올린다."""
    generate = generate or _call
    llm.LAST_GENERATION_WARNINGS.set(())
    llm.LAST_GENERATION_NOTES.set(())
    name, kwargs = _request(case, api_key, model)
    out = {"id": case["id"], "status": "ok", "model_used": "", "seconds": 0.0, "warnings": [], "notes": [],
           "error": "", "worksheet": None, "report": None, "diagnostics": []}
    started = time.perf_counter()
    result, stop = None, None
    try:  # 진단 기록(개수·단계·모델만)을 함께 남겨 설계도가 그림을 몇 개 정했는지 본다
        with diagnostics.capture("0") as report, llm.generation_budget():
            out["diagnostics"] = report["events"]
            result = generate(name, kwargs)
    except llm.ReviewInterrupted as e:  # 앱의 '경고 표시와 함께 보관한 초안 바로 열기'와 같게 연다
        out["status"], out["error"] = "pending_review", str(e)
        stop = _stop_reason(e)  # 검토·수정 중 한도에 걸려도 초안은 남기고 멈춘다
        try:
            result = llm.open_saved_draft(checkpoint=e.checkpoint, grade=case["grade"])
        except (llm.AnalyzeError, KeyError, ValueError):
            result = None
    except llm.AnalyzeError as e:
        stop = _stop_reason(e)
        if stop is not None:
            raise stop from e
        out["status"], out["error"] = "failed", str(e)
    out["seconds"] = round(time.perf_counter() - started, 1)
    if result is not None and result.worksheet is not None:
        out["model_used"] = result.model_used
        out["worksheet"] = result.worksheet.model_dump()
        out["report"] = quality.measure(result.worksheet).as_dict()
        out["warnings"] = list(llm.LAST_GENERATION_WARNINGS.get())
        out["notes"] = list(llm.LAST_GENERATION_NOTES.get())
    if stop is not None:
        stop.result = out
        raise stop
    return out


def _save_case(out_dir: Path, case: dict, res: dict) -> None:
    (out_dir / f"{case['id']}.json").write_text(json.dumps({"case": case, **res}, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
    if res["worksheet"] is not None:
        ws = Worksheet.model_validate(res["worksheet"])
        html = render.render(ws, level=render.grade_level(case["grade"]), show_answers=True)
        (out_dir / f"{case['id']}.html").write_text(html, encoding="utf-8")


def _generated_kind(case: dict) -> str:
    """앱이 실제로 만드는 유형. 융합 프로젝트·이야기·탐구는 inquiry 배치, 예전 note/game은 바뀐 유형."""
    if case["subject"] == "융합":
        return fusion.effective_kind(case["task_type"], case["kind"])
    return kinds.for_generation(case["kind"])


def _summary_row(case: dict, res: dict, requested_model: str) -> dict:
    used = res["model_used"]
    row = {"id": case["id"], "grade": case["grade"], "subject": case["subject"], "kind": _generated_kind(case),
           "status": res["status"], "model_used": used, "seconds": res["seconds"],
           "fallback": "yes" if used and used != requested_model else "",  # 고른 모델 대신 다른 모델이 만듦
           "warnings": len(res["warnings"])}
    plan = [e for e in res.get("diagnostics", []) if e.get("event") == "blueprint"]
    if plan:  # 설계도를 다시 짠 경우 마지막 것
        row["minimum_figures"] = plan[-1].get("minimum_figures", "")
        row["planned_figures"] = plan[-1].get("planned_figures", "")
    row.update(res["report"] or {})
    return row


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:  # 엑셀에서 한글이 깨지지 않게 BOM
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _upsert(rows: list[dict], row: dict) -> None:
    """같은 id 행은 새 행으로 바꾸고, 없으면 붙인 뒤 id 차례로 둔다."""
    rows[:] = [r for r in rows if r.get("id") != row["id"]] + [row]
    rows.sort(key=lambda r: r.get("id", ""))


def _read_key() -> str:
    return (dotenv_values(ROOT / ".env").get(KEY_NAME) or os.environ.get(KEY_NAME) or "").strip()


def main(argv: list[str] | None = None, *, api_key: str | None = None, generate=None, sleep=time.sleep) -> int:
    p = argparse.ArgumentParser(description="한장 품질 시험 요청을 생성해 점수를 저장합니다.")
    p.add_argument("--cases", default=str(ROOT / "tools" / "eval_cases.json"))
    p.add_argument("--out", required=True)
    p.add_argument("--only", default="", help="쉼표로 구분한 id (예: E01,E04)")
    p.add_argument("--model", default=llm.GENERATION_MODELS[0])
    p.add_argument("--sleep", type=float, default=5.0, help="요청 사이 쉬는 초")
    p.add_argument("--blueprint-model", default="", help="설계도 단계만 이 모델을 쓴다 (기본: --model과 같음)")
    args = p.parse_args(argv)

    key = _read_key() if api_key is None else api_key.strip()
    if not key:
        print(f".env에 {KEY_NAME}가 없어요. 앱 키(GEMINI_API_KEY)는 쓰지 않으니 점검용 키를 넣어 주세요.")
        return 1
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        cases = [c for c in cases if c["id"] in wanted]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 일부만 다시 돌려도(--only) 다른 요청의 결과를 지우지 않게 기존 표를 읽어 id로 합친다
    rows = _read_csv(out_dir / "summary.csv")
    rubric = _read_csv(out_dir / "teacher_scores.csv")
    code = 0

    def keep(case: dict, res: dict) -> None:
        _save_case(out_dir, case, res)
        _upsert(rows, _summary_row(case, res, args.model))
        if res["worksheet"] is not None and not any(r.get("id") == case["id"] for r in rubric):
            _upsert(rubric, {"id": case["id"]})
        _write_csv(out_dir / "summary.csv", SUMMARY_FIELDS, rows)  # 중간에 멈춰도 결과가 남게 매번 쓴다

    llm.BLUEPRINT_MODEL = args.blueprint_model or None
    try:
        for n, case in enumerate(cases):
            if n:
                sleep(args.sleep)
            print(f"[{case['id']}] {case['grade']}학년 {case['subject']} {_generated_kind(case)} 만드는 중…", flush=True)
            try:
                res = run_case(case, api_key=key, model=args.model, generate=generate)
            except StopRun as e:
                if e.result is not None:
                    keep(case, e.result)
                print(str(e))
                code = e.exit_code
                break
            keep(case, res)
            print(f"  → {res['status']}, {res['seconds']}초", flush=True)
    finally:  # 예상하지 못한 오류로 멈춰도 결과표와 채점표는 남긴다
        llm.BLUEPRINT_MODEL = None
        _write_csv(out_dir / "summary.csv", SUMMARY_FIELDS, rows)
        _write_csv(out_dir / "teacher_scores.csv", RUBRIC_FIELDS, rubric)
        print(f"결과: {out_dir} (표에 {len(rows)}개 / 이번 요청 {len(cases)}개)")
    return code


if __name__ == "__main__":
    sys.exit(main())
