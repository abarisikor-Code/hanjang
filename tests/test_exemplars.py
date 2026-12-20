"""4단계 남은 작업: 유형별 좋은 예시 4종과 프롬프트 규칙 정리 검증 (AI 호출 없음)."""

from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from worksheet_maker import activity, curriculum, exemplars, kinds, llm, quality, schema, verify
from worksheet_maker.schema import Worksheet


class ExemplarDataTests(unittest.TestCase):
    def test_all_active_kinds_have_valid_exemplars(self):
        for kind in kinds.ACTIVE_KINDS:
            with self.subTest(kind=kind):
                data = exemplars.load(kind)
                self.assertIsInstance(data, dict)
                text = exemplars.for_prompt(kind)
                self.assertIn("## 좋은 구성 예시", text)
                self.assertIn("절대 따라 쓰지 말고", text)

    def test_worksheet_exemplars_pass_program_checks_with_zero_issues(self):
        for kind in ("standard", "test", "drill"):
            with self.subTest(kind=kind):
                data = exemplars.load(kind)
                ws = Worksheet.model_validate(data)
                self.assertEqual(ws.kind, kind)
                fixes = verify.check(ws, reduce=(kind == "test"))
                self.assertEqual(fixes, [], f"{kind} 예시 검산 오류: {fixes}")
                self.assertEqual(verify.figure_issues(ws), [])
                self.assertEqual(verify.missing_sources(ws), [])
                for b in ws.blocks:
                    if b.figure:
                        self.assertFalse(quality.is_decorative(b.figure, b))

    def test_inquiry_exemplar_converts_and_passes_activity_checks(self):
        plan = exemplars.load("inquiry")
        ws = activity.to_worksheet(plan, n_questions=4, kind="inquiry")
        self.assertIsNotNone(ws)
        self.assertEqual(activity.context_issues(ws), [])
        self.assertEqual(verify.figure_issues(ws), [])
        self.assertEqual(verify.missing_sources(ws), [])
        figs = [b.figure for b in ws.blocks if b.figure]
        self.assertTrue(any(f.get("kind") == "bar_chart" for f in figs))

    def test_prompt_serialization_uses_figure_json_not_figure_dict(self):
        standard_text = exemplars.for_prompt("standard")
        self.assertIn("figure_json", standard_text)
        self.assertNotIn('"figure":', standard_text)
        test_text = exemplars.for_prompt("test")
        self.assertIn("figure_json", test_text)
        self.assertNotIn('"figure":', test_text)


class PromptCleanupTests(unittest.TestCase):
    def capture(self, generate, **kwargs):
        raw = json.dumps({"title": "시험 학습지", "blocks": []})
        with patch("google.genai.Client"), patch.object(llm, "_generate_for_request", return_value=(raw, "시험 모델")) as call:
            generate(api_key="시험용", **kwargs)
        return call.call_args.args[2]

    def test_contradictory_decorative_scene_rule_is_removed(self):
        old_phrase = "장면이나 등장인물을 떠올리게 하면 좋은 곳"
        prompts = [
            self.capture(llm.generate_for_standards, grade=3, subject="과학", standards=curriculum.find(["4과01-03"])),
            self.capture(llm.generate_from_outline, title="온도 재기", subject="과학"),
            self.capture(llm.generate_integrated, grade=4, picks={"수학": curriculum.find(["4수01-04"]),
                         "사회": curriculum.find(["4사05-02"])}, candidates={}, theme="", task_type="project"),
        ]
        for p in prompts:
            self.assertNotIn(old_phrase, p)
            self.assertIn("장식용 scene은 넣지 않는다", p)

    def test_drill_prompt_skips_figure_rules_and_diagrams_guide(self):
        p = self.capture(llm.generate_for_standards, grade=2, subject="수학",
                         standards=curriculum.find(["2수01-06"]), kind="drill")
        self.assertNotIn("diagram_json 형식", p)
        self.assertNotIn(llm._SUBJECT_FIGURE_RULE, p)
        self.assertIn("## 좋은 구성 예시", p)
        self.assertIn("두 자리 수 × 한 자리 수 연습", p)
        self.assertLess(len(schema.component_guide("drill")), len(schema.component_guide()) // 2)

    def test_standard_and_test_prompts_include_matching_exemplar(self):
        p_std = self.capture(llm.generate_for_standards, grade=3, subject="수학",
                             standards=curriculum.find(["4수01-03"]), kind="standard")
        self.assertIn("시계 바늘로 시각 읽기", p_std)
        p_test = self.capture(llm.generate_for_standards, grade=3, subject="수학",
                              standards=curriculum.find(["4수01-03"]), kind="test")
        self.assertIn("각도 배운 내용 확인하기", p_test)
        self.assertNotIn("시계 바늘로 시각 읽기", p_test)

    def test_activity_prompt_includes_inquiry_exemplar_only_for_inquiry(self):
        p_inq = activity.build_prompt(context="초등 4학년 사회", request="", n_questions=6, kind="inquiry")
        self.assertIn("## 좋은 구성 예시", p_inq)
        self.assertIn("학급 문고 책장 고르기", p_inq)
        p_std = activity.build_prompt(context="초등 4학년 사회", request="시장", n_questions=6, kind="standard")
        self.assertNotIn("## 좋은 구성 예시", p_std)

    def test_integrated_prompt_includes_exemplar_only_for_separate(self):
        picks = {"수학": curriculum.find(["4수01-04"]), "사회": curriculum.find(["4사05-02"])}
        p_proj = self.capture(llm.generate_integrated, grade=4, picks=picks, candidates={}, task_type="project")
        self.assertNotIn("## 좋은 구성 예시", p_proj)
        p_sep = self.capture(llm.generate_integrated, grade=4, picks=picks, candidates={}, task_type="separate", kind="test")
        self.assertIn("## 좋은 구성 예시", p_sep)
        self.assertIn("각도 배운 내용 확인하기", p_sep)


class VerifyPolishTests(unittest.TestCase):
    def test_repair_ox_normalizes_single_item_wrong_number(self):
        b = schema.Block(type="ox", items=["결과가 원인보다 먼저 일어날 수 있다."], answer="(2) X")
        self.assertTrue(verify.repair_ox(b))
        self.assertEqual(b.answer, "(1) X")

        b2 = schema.Block(type="ox", items=["가", "나"], answer="(1) O (2) X")
        self.assertFalse(verify.repair_ox(b2))
        self.assertEqual(b2.answer, "(1) O (2) X")

    def test_answer_shown_catches_english_drill_first_letter_leak(self):
        ws_leak = Worksheet.model_validate({
            "title": "알파벳 연습",
            "blocks": [{"type": "drill", "title": "알맞은 알파벳을 써 보세요.",
                        "items": ["사과 (apple)의 첫 글자는 [[a]]예요.", "공 (ball)의 첫 글자는 [[b]]예요."]}],
        })
        found = verify.answer_shown(ws_leak)
        self.assertEqual(len(found), 1)
        self.assertIn("'a'", found[0][1])

        # 대소문자 바꾸기와 일반 문장 관사 빈칸은 오탐하지 않는다
        ws_ok = Worksheet.model_validate({
            "title": "영어 연습",
            "blocks": [
                {"type": "drill", "title": "대문자의 소문자를 써 보세요.", "items": ["D → [[d]]", "B → [[b]]"]},
                {"type": "drill", "title": "알맞은 말을 써 보세요.", "items": ["I am [[a]] student."]},
            ],
        })
        self.assertEqual(verify.answer_shown(ws_ok), [])


if __name__ == "__main__":
    unittest.main()
