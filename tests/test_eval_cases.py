"""tools/eval_cases.json(고정 품질 시험 요청)과 tools/run_eval.py 검사. 실제 API는 부르지 않는다."""

import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from worksheet_maker import curriculum, fusion, kinds, llm
from worksheet_maker.schema import Worksheet

CASES = Path(__file__).resolve().parent.parent / "tools" / "eval_cases.json"


def load():
    return json.loads(CASES.read_text(encoding="utf-8"))


class EvalCasesTest(unittest.TestCase):
    def test_twenty_unique_ids(self):
        ids = [c["id"] for c in load()]
        self.assertEqual(ids, [f"E{n:02d}" for n in range(1, 21)])

    def test_codes_exist(self):
        for c in load():
            codes = [x for v in c["picks"].values() for x in v] if c["subject"] == "융합" else c["codes"]
            with self.subTest(c["id"]):
                self.assertTrue(codes)
                self.assertEqual(len(curriculum.find(codes)), len(codes))

    def test_kind_task_type_and_count(self):
        for c in load():
            with self.subTest(c["id"]):
                self.assertIn(c["kind"], kinds.ACTIVE_KINDS)
                self.assertTrue(1 <= c["n_questions"] <= 30)
                self.assertIn(c["grade"], range(1, 7))
                if c["subject"] == "융합":
                    self.assertIn(c["task_type"], fusion.TASK_TYPES)
                    self.assertGreaterEqual(len(c["picks"]), 2)


def _load_run_eval():
    spec = importlib.util.spec_from_file_location("run_eval", CASES.parent / "run_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _result(n=2, model="gemini-3.5-flash-lite"):
    ws = Worksheet.model_validate({"title": "시험 학습지", "blocks": [
        {"type": "short_answer", "body": f"{k} + 1 = ?", "answer": str(k + 1)} for k in range(n)]})
    return llm.AnalyzeResult(worksheet=ws, theme=None, model_used=model)


def _rows(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _case(case_id):
    return next(c for c in load() if c["id"] == case_id)


class RunEvalTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load_run_eval()
        self.calls = []

    def fake(self, outcomes):
        """outcomes: 결과 또는 예외를 차례로 돌려주는 가짜 생성 함수"""
        seq = list(outcomes)

        def generate(name, kwargs):
            self.calls.append((name, kwargs))
            out = seq.pop(0)
            if isinstance(out, Exception):
                raise out
            return out
        return generate

    def test_single_case_calls_generate_for_standards(self):
        r = self.mod.run_case(_case("E01"), api_key="k", model="m", generate=self.fake([_result()]))
        name, kw = self.calls[0]
        self.assertEqual(name, "generate_for_standards")
        self.assertEqual([s.code for s in kw["standards"]], ["2수01-04"])
        self.assertEqual((kw["api_key"], kw["model"], kw["subject"], kw["kind"], kw["n_questions"], kw["grade"]),
                         ("k", "m", "수학", "standard", 8, 1))
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["report"]["questions"], 2)

    def test_fusion_case_calls_generate_integrated(self):
        self.mod.run_case(_case("E19"), api_key="k", model="m", generate=self.fake([_result()]))
        name, kw = self.calls[0]
        self.assertEqual(name, "generate_integrated")
        self.assertEqual(set(kw["picks"]), {"수학", "사회"})
        self.assertEqual([s.code for s in kw["picks"]["사회"]], ["4사05-02"])
        self.assertTrue(kw["candidates"]["수학"])
        self.assertEqual(kw["task_type"], "project")

    def test_blueprint_model_flag_sets_override(self):
        seen = []

        def generate(name, kwargs):
            seen.append(llm.BLUEPRINT_MODEL)
            return _result()
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d, "--only", "E01", "--blueprint-model", "gemini-3.6-flash"],
                                 api_key="k", sleep=lambda s: None, generate=generate)
        self.assertEqual(code, 0)
        self.assertEqual(seen, ["gemini-3.6-flash"])
        self.assertIsNone(llm.BLUEPRINT_MODEL)

    def test_planned_figures_from_diagnostics_reach_summary(self):
        from worksheet_maker import diagnostics

        def generate(name, kwargs):
            diagnostics.emit('blueprint', planned_figures=3, minimum_figures=2, blueprint_failed=0)
            return _result()
        with tempfile.TemporaryDirectory() as d:
            self.mod.main(["--out", d, "--only", "E01"], api_key="k", sleep=lambda s: None, generate=generate)
            rows = _rows(Path(d) / "summary.csv")
            saved = json.loads((Path(d) / "E01.json").read_text(encoding="utf-8"))
        self.assertEqual((rows[0]["planned_figures"], rows[0]["minimum_figures"]), ("3", "2"))
        self.assertEqual(rows[0]["decorative_figures"], "0")
        self.assertTrue(any(e["event"] == "blueprint" for e in saved["diagnostics"]))

    def test_other_failure_is_recorded_and_run_continues(self):
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d, "--only", "E01,E02"], api_key="k", sleep=lambda s: None,
                                 generate=self.fake([llm.AnalyzeError("AI 응답 형식이 올바르지 않아요."), _result()]))
            rows = _rows(Path(d) / "summary.csv")
        self.assertEqual(code, 0)
        self.assertEqual([(r["id"], r["status"]) for r in rows], [("E01", "failed"), ("E02", "ok")])

    def test_review_interrupted_opens_saved_draft(self):
        checkpoint = {"mode": "worksheet", "kind": "standard", "n_questions": 1,
                      "draft": {"worksheet": {"title": "초안", "blocks": [
                          {"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"}]}}}
        r = self.mod.run_case(_case("E01"), api_key="k", model="m",
                              generate=self.fake([llm.ReviewInterrupted("검토가 멈췄어요", checkpoint)]))
        self.assertEqual(r["status"], "pending_review")
        self.assertEqual(r["report"]["questions"], 1)
        self.assertTrue(r["warnings"])

    def test_quota_stops_and_keeps_partial_results(self):
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d, "--only", "E01,E02,E03"], api_key="k-secret-value", sleep=lambda s: None,
                                 generate=self.fake([_result(), llm.AnalyzeError(llm._MESSAGES["quota"] + "\n\n확인 기록: 1단계 · 초안 — m: 사용 한도 초과 (429), 0.2초")]))
            out = Path(d)
            rows = _rows(out / "summary.csv")
            names = sorted(p.name for p in out.iterdir())
            texts = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
        self.assertEqual(code, 2)
        self.assertEqual(len(self.calls), 2)  # E03은 부르지 않는다
        self.assertEqual([r["id"] for r in rows], ["E01"])
        self.assertEqual(names, ["E01.html", "E01.json", "summary.csv", "teacher_scores.csv"])
        self.assertNotIn("k-secret-value", texts)

    def test_review_interrupted_by_quota_stops_after_saving(self):
        checkpoint = {"mode": "worksheet", "kind": "standard", "n_questions": 1,
                      "draft": {"worksheet": {"title": "초안", "blocks": [
                          {"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"}]}}}
        quota = llm.AnalyzeError(llm._MESSAGES["quota"] + "\n\n확인 기록: 2단계 · 내용 검토 — m: 사용 한도 초과 (429), 0.1초")
        interrupted = llm.ReviewInterrupted(str(quota), checkpoint)
        interrupted.__cause__ = quota
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d, "--only", "E01,E02"], api_key="k", sleep=lambda s: None,
                                 generate=self.fake([interrupted, _result()]))
            rows = _rows(Path(d) / "summary.csv")
        self.assertEqual(code, 2)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual([(r["id"], r["status"]) for r in rows], [("E01", "pending_review")])

    def test_number_429_in_failure_text_is_not_quota(self):
        broken = llm.AnalyzeError("AI 응답을 학습지로 읽지 못했어요.\ninput_value='429 + 371 = [[800]]' column 429")
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d, "--only", "E01,E02"], api_key="k", sleep=lambda s: None,
                                 generate=self.fake([broken, _result()]))
        self.assertEqual(code, 0)
        self.assertEqual(len(self.calls), 2)

    def test_sdk_quota_cause_stops(self):
        class SdkError(Exception):
            status_code = 429
        err = llm.AnalyzeError("Gemini 호출을 마치지 못했어요.")
        err.__cause__ = SdkError("RESOURCE_EXHAUSTED")
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d, "--only", "E01,E02"], api_key="k", sleep=lambda s: None,
                                 generate=self.fake([err, _result()]))
        self.assertEqual(code, 2)
        self.assertEqual(len(self.calls), 1)

    def test_summary_kind_is_what_the_app_generates(self):
        # 융합 프로젝트·이야기는 앱에서 inquiry 배치로 만들어지므로 결과표에도 inquiry로 적는다
        with tempfile.TemporaryDirectory() as d:
            self.mod.main(["--out", d, "--only", "E01,E19"], api_key="k", sleep=lambda s: None,
                          generate=self.fake([_result(), _result()]))
            rows = _rows(Path(d) / "summary.csv")
        self.assertEqual([(r["id"], r["kind"]) for r in rows], [("E01", "standard"), ("E19", "inquiry")])

    def test_unexpected_error_still_writes_score_sheet(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                self.mod.main(["--out", d, "--only", "E01,E02"], api_key="k", sleep=lambda s: None,
                              generate=self.fake([_result(), RuntimeError("예상하지 못한 오류")]))
            scores = _rows(Path(d) / "teacher_scores.csv")
        self.assertEqual([r["id"] for r in scores], ["E01"])

    def test_fallback_model_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            self.mod.main(["--out", d, "--only", "E01,E02", "--model", "gemini-3.5-flash-lite"], api_key="k",
                          sleep=lambda s: None,
                          generate=self.fake([_result(), _result(model="gemini-3.6-flash")]))
            rows = _rows(Path(d) / "summary.csv")
        self.assertEqual([(r["id"], r["fallback"]) for r in rows], [("E01", ""), ("E02", "yes")])

    def test_only_run_keeps_rows_of_other_cases(self):
        with tempfile.TemporaryDirectory() as d:
            self.mod.main(["--out", d, "--only", "E01"], api_key="k", sleep=lambda s: None, generate=self.fake([_result(1)]))
            self.mod.main(["--out", d, "--only", "E02"], api_key="k", sleep=lambda s: None, generate=self.fake([_result(3)]))
            self.mod.main(["--out", d, "--only", "E02"], api_key="k", sleep=lambda s: None, generate=self.fake([_result(2)]))
            rows = _rows(Path(d) / "summary.csv")
            rubric = _rows(Path(d) / "teacher_scores.csv")
        self.assertEqual([(r["id"], r["questions"]) for r in rows], [("E01", "1"), ("E02", "2")])
        self.assertEqual([r["id"] for r in rubric], ["E01", "E02"])

    def test_failed_case_keeps_full_error_message(self):
        with tempfile.TemporaryDirectory() as d:
            self.mod.main(["--out", d, "--only", "E01"], api_key="k", sleep=lambda s: None,
                          generate=self.fake([llm.AnalyzeError("설계를 마치지 못했어요.\n확인 기록: 1단계 — 응답 형식 오류")]))
            saved = json.loads((Path(d) / "E01.json").read_text(encoding="utf-8"))
        self.assertIn("확인 기록: 1단계", saved["error"])

    def test_summary_has_figure_mismatch_column(self):
        with tempfile.TemporaryDirectory() as d:
            self.mod.main(["--out", d, "--only", "E01"], api_key="k", sleep=lambda s: None, generate=self.fake([_result()]))
            rows = _rows(Path(d) / "summary.csv")
        self.assertEqual(rows[0]["figure_mismatch"], "0")

    def test_missing_key_exits_without_calls(self):
        with tempfile.TemporaryDirectory() as d:
            code = self.mod.main(["--out", d], api_key="", sleep=lambda s: None, generate=self.fake([]))
        self.assertEqual(code, 1)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
