"""설계도 → 초안 → 필수 검토(프로그램 그림 검사 포함) 흐름을 가짜 AI 응답으로 확인한다."""
import json
import unittest
from unittest.mock import patch

from worksheet_maker import activity, llm
from worksheet_maker.schema import Worksheet

CLOCK = {"kind": "clock", "hour": 3, "minute": 30, "show_hands": True}


def plan_q(figure_kind="", level="적용", goal="시각을 읽는다"):
    return {"goal": goal, "qtype": "short_answer", "level": level, "context": "학교에서",
            "figure_kind": figure_kind, "figure_note": "3시 30분" if figure_kind else ""}


def draft(blocks):
    return Worksheet.model_validate({"title": "시각 읽기", "blocks": [
        {"type": "concept", "title": "시각", "items": ["긴바늘은 분을 나타내요."]}, *blocks]}).model_dump_json()


ONE_FIGURE = [{"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"},
              {"type": "short_answer", "body": "다음 시계는 몇 시 몇 분인가요?", "answer": "3시 30분", "figure": CLOCK}]
NO_FIGURE = [ONE_FIGURE[0], {**ONE_FIGURE[1], "body": "3시 30분에서 30분이 지나면 몇 시인가요?", "answer": "4시", "figure": None}]


class FakeAI:
    """스키마를 보고 어떤 단계의 호출인지 알아내 정해 둔 응답을 차례로 돌려준다."""

    def __init__(self, **outputs):
        self.outputs = {k: list(v) for k, v in outputs.items()}
        self.calls = []

    @staticmethod
    def stage(schema):
        props = schema.get("properties", {})
        if "issues" in props:
            return "review"
        if "block_edits" in props or "question_edits" in props:
            return "repair"
        items = props.get("questions", {}).get("items", {}).get("properties", {})
        if "figure_kind" in items:
            return "blueprint"
        return "worksheet"

    def __call__(self, client, model, prompt, files, schema):
        stage = self.stage(schema)
        self.calls.append((stage, prompt))
        return self.outputs[stage].pop(0)

    def stages(self):
        return [s for s, _ in self.calls]

    def prompt(self, stage, index=0):
        return [p for s, p in self.calls if s == stage][index]


def run(fake, *, kind="standard", n=2, grade=3, subject="수학"):
    with patch.object(llm, "_generate", side_effect=fake):
        raw, _ = llm._generate_for_request(None, llm.MODELS[0], "학습지 지시", request="", context=f"초등 {grade}학년 {subject}",
                                           n_questions=n, kind=kind, grade=grade, subject=subject)
    return json.loads(raw)


REVIEW_OK = '{"issues": []}'
NO_EDIT = json.dumps({"header": {}, "block_edits": []})


class BlueprintFlowTest(unittest.TestCase):
    def test_blueprint_called_before_draft_and_injected(self):
        fake = FakeAI(blueprint=[json.dumps({"questions": [plan_q(), plan_q("clock", "이유 설명", "긴바늘로 분을 읽는다")]})],
                      worksheet=[draft(ONE_FIGURE)], review=[REVIEW_OK])
        out = run(fake)
        self.assertEqual(fake.stages(), ["blueprint", "worksheet", "review"])
        self.assertIn("## 설계도", fake.prompt("worksheet"))
        self.assertIn("긴바늘로 분을 읽는다", fake.prompt("worksheet"))
        self.assertEqual(out["title"], "시각 읽기")

    def test_blueprint_failure_falls_back_to_plain_draft(self):
        fake = FakeAI(blueprint=["{}"], worksheet=[draft(ONE_FIGURE)], review=[REVIEW_OK])
        out = run(fake)
        self.assertEqual(fake.stages(), ["blueprint", "worksheet", "review"])
        self.assertNotIn("## 설계도", fake.prompt("worksheet"))
        self.assertEqual(out["title"], "시각 읽기")

    def test_blueprint_shortfall_retried_once_then_used(self):
        empty = json.dumps({"questions": [plan_q(), plan_q(level="이유 설명")]})
        fake = FakeAI(blueprint=[empty, empty], worksheet=[draft(ONE_FIGURE)], review=[REVIEW_OK])
        run(fake)
        self.assertEqual(fake.stages(), ["blueprint", "blueprint", "worksheet", "review"])
        self.assertIn("그림 문항 0/1", fake.prompt("blueprint", 1))
        self.assertIn("## 설계도", fake.prompt("worksheet"))

    def test_failed_retry_keeps_first_plan(self):
        empty = json.dumps({"questions": [plan_q(), plan_q(level="이유 설명")]})
        fake = FakeAI(blueprint=[empty, "{}"], worksheet=[draft(ONE_FIGURE)], review=[REVIEW_OK])
        run(fake)
        self.assertEqual(fake.stages(), ["blueprint", "blueprint", "worksheet", "review"])
        self.assertIn("## 설계도", fake.prompt("worksheet"))

    def test_blueprint_leaves_draft_room_for_a_full_request_and_fallback(self):
        left = []

        class Timed(FakeAI):
            def __call__(self, client, model, prompt, files, schema):
                if self.stage(schema) == "blueprint":
                    left.append(llm._remaining_time())
                return super().__call__(client, model, prompt, files, schema)
        fake = Timed(blueprint=[json.dumps({"questions": [plan_q(), plan_q("clock", "이유 설명")]})],
                     worksheet=[draft(ONE_FIGURE)], review=[REVIEW_OK])
        run(fake)
        self.assertLessEqual(left[0], llm.DRAFT_TIME_BUDGET - llm.GENERATION_REQUEST_TIMEOUT - 15 + 0.5)

    def test_blueprint_skipped_when_draft_time_is_short(self):
        fake = FakeAI(worksheet=[draft(ONE_FIGURE)], review=[REVIEW_OK])
        with patch.object(llm, "DRAFT_TIME_BUDGET", 70):
            run(fake)
        self.assertEqual(fake.stages(), ["worksheet", "review"])

    def test_drill_skips_blueprint(self):
        ws = Worksheet.model_validate({"title": "연습", "blocks": [{"type": "drill", "items": ["1 + 1 = [[2]]", "2 + 2 = [[4]]"]}]})
        fake = FakeAI(worksheet=[ws.model_dump_json()], review=[REVIEW_OK])
        run(fake, kind="drill")
        self.assertEqual(fake.stages(), ["worksheet", "review"])

    def test_planned_figure_missing_triggers_one_repair_then_dropped(self):
        fake = FakeAI(blueprint=[json.dumps({"questions": [plan_q(), plan_q("clock", "이유 설명")]})],
                      worksheet=[draft(NO_FIGURE)], review=[REVIEW_OK, REVIEW_OK], repair=[NO_EDIT])
        run(fake)
        self.assertEqual(fake.stages(), ["blueprint", "worksheet", "review", "repair", "review"])
        self.assertIn("clock", fake.prompt("repair"))
        self.assertEqual(llm.LAST_GENERATION_WARNINGS.get(), ())

    def test_program_figure_mismatch_enters_required_review(self):
        blocks = [{"type": "diagram", "diagram": {"kind": "groups", "groups": 5, "per_group": 1, "item": "circle"}},
                  {"type": "fill_blank", "body": "6은 2와 [[4]](으)로 가를 수 있어요.", "answer": "4"},
                  ONE_FIGURE[1]]
        fake = FakeAI(blueprint=[json.dumps({"questions": [plan_q("groups"), plan_q("clock", "이유 설명")]})],
                      worksheet=[draft(blocks)], review=[REVIEW_OK, REVIEW_OK], repair=[NO_EDIT])
        run(fake)
        self.assertIn("그림의 수(5)", fake.prompt("repair"))

    def test_ox_statements_in_body_are_repaired_before_program_checks(self):
        blocks = [{"type": "ox", "title": "", "body": "맞으면 O, 틀리면 X 하세요.\n(1) 겨울은 춥다.\n(2) 여름은 춥다.",
                   "items": [], "answer": "(1) O (2) X"},
                  {"type": "short_answer", "body": "가장 더운 계절은?", "answer": "여름"}]
        fake = FakeAI(blueprint=[json.dumps({"questions": [plan_q(), plan_q()]})],
                      worksheet=[draft(blocks)], review=[REVIEW_OK])
        out = run(fake, subject="국어")
        self.assertEqual(fake.stages(), ["blueprint", "worksheet", "review"])
        self.assertEqual(out["blocks"][1]["items"], ["(1) 겨울은 춥다.", "(2) 여름은 춥다."])

    def test_old_checkpoint_without_blueprint_resumes(self):
        ws = Worksheet.model_validate({"title": "확인", "kind": "test", "blocks": [
            {"type": "short_answer", "body": "2 + 3 = ?", "answer": "5"}]})
        checkpoint = dict(mode="worksheet", draft=ws.model_dump(), used=llm.MODELS[0], requested_model=llm.MODELS[0],
                          prompt="지시", request="", context="1학년", n_questions=1, kind="test",
                          task_type=None, subjects=None, attempt=0, phase="review", issues=[])
        with patch.object(llm, "_generate", side_effect=[REVIEW_OK]):
            raw, _ = llm._review_saved_draft(None, checkpoint)
        self.assertEqual(json.loads(raw)["title"], "확인")

    def test_activity_prompt_states_min_figures(self):
        text = activity.build_prompt(context="초등 5학년 과학", request="", n_questions=6, kind="inquiry",
                                     force_context=True, min_figures=2)
        self.assertIn("최소 2", text)


if __name__ == "__main__":
    unittest.main()
