"""설계도(문항마다 목표·형식·수준·그림 계획)의 규칙·검사·지시문을 API 없이 확인한다."""
import unittest

from worksheet_maker import blueprint, diagrams
from worksheet_maker.schema import Worksheet


def q(qtype="short_answer", level="이해", figure_kind="", note=""):
    return {"goal": "덧셈을 한다", "qtype": qtype, "level": level, "context": "가게에서",
            "figure_kind": figure_kind, "figure_note": note}


def ws(blocks):
    return Worksheet.model_validate({"title": "설계도 시험", "blocks": blocks})


class MinFiguresTest(unittest.TestCase):
    def test_min_figures_rules(self):
        cases = [((1, "국어", "standard", 8), 2), ((4, "수학", "test", 10), 3), ((5, "과학", "standard", 8), 2),
                 ((6, "국어", "test", 8), 1), ((6, "영어", "standard", 3), 0), ((3, "수학", "drill", 12), 0)]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assertEqual(blueprint.min_figures(*args), expected)


class SchemaAndParseTest(unittest.TestCase):
    def test_schema_figure_kinds_match_diagrams(self):
        props = blueprint.response_schema()["properties"]["questions"]["items"]["properties"]
        self.assertEqual(props["figure_kind"]["enum"], [""] + list(diagrams.KINDS))
        self.assertEqual(props["level"]["enum"], list(blueprint.LEVELS))

    def test_parse_counts_and_shortfalls(self):
        with self.assertRaises(ValueError):
            blueprint.parse({"questions": [q()]}, 2, 0)
        plan = [q(level="적용", figure_kind="clock"), q(level="이유 설명"), q(), q()]
        _, why = blueprint.parse({"questions": plan}, 4, 2)
        self.assertIn("그림 문항 1/2", " ".join(why))
        _, why = blueprint.parse({"questions": [q(level="기억") for _ in range(4)]}, 4, 0, kind="standard")
        self.assertIn("수준 부족", why)
        many = [q("multiple_choice", "적용"), q("multiple_choice", "이유 설명")] + [q("multiple_choice") for _ in range(3)] + [q()]
        _, why = blueprint.parse({"questions": many}, 6, 0)
        self.assertIn("형식 편중", why)
        good = [q("short_answer", "적용", "clock"), q("multiple_choice", "이유 설명", "array"), q("ox"), q("essay")]
        questions, why = blueprint.parse({"questions": good}, 4, 2, kind="standard")
        self.assertEqual((len(questions), why), (4, []))

    def test_short_worksheet_is_not_format_biased(self):
        _, why = blueprint.parse({"questions": [q(), q()]}, 2, 0)
        self.assertNotIn("형식 편중", why)

    def test_parse_drops_unknown_figure_kind(self):
        questions, why = blueprint.parse({"questions": [q(figure_kind="hologram")]}, 1, 1)
        self.assertEqual(questions[0]["figure_kind"], "")
        self.assertIn("그림 문항 0/1", " ".join(why))


class InstructionAndPromptTest(unittest.TestCase):
    def test_instruction_lists_every_question_and_figure(self):
        text = blueprint.instruction([q(figure_kind="clock", note="3시 30분, 바늘 숨김"), q(), q("essay")])
        self.assertIn("## 설계도", text)
        for i in (1, 2, 3):
            self.assertIn(f"{i}.", text)
        self.assertIn("clock", text)
        self.assertIn("3시 30분, 바늘 숨김", text)
        self.assertEqual(text.count("그림 없음"), 2)

    def test_prompt_mentions_count_minimum_and_no_answers(self):
        text = blueprint.build_prompt(context="초등 3학년 수학", request="", kind="standard", n=8, minimum=3)
        self.assertIn("8개", text)
        self.assertIn("최소 3개", text)
        self.assertIn("figure_kind", text)
        self.assertIn("HTML", text)


class ComplianceTest(unittest.TestCase):
    PLAN = [q(), q(figure_kind="clock")]

    def test_planned_figure_missing_is_a_figure_issue(self):
        found = blueprint.compliance_issues(ws([
            {"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"},
            {"type": "short_answer", "body": "몇 시인가요?", "answer": "3시"},
        ]), self.PLAN, 1)
        self.assertEqual([(i["category"], i["question"]) for i in found], [("figure", 2)])

    def test_planned_figure_satisfied_by_diagram_block_before(self):
        found = blueprint.compliance_issues(ws([
            {"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"},
            {"type": "diagram", "diagram": {"kind": "number_line", "start": 0, "end": 10, "step": 1}},
            {"type": "short_answer", "body": "다음 수직선을 보고 답하세요.", "answer": "3"},
        ]), self.PLAN, 1)
        self.assertEqual(found, [])

    def test_one_diagram_shared_by_following_questions_counts_for_each(self):
        found = blueprint.compliance_issues(ws([
            {"type": "diagram", "diagram": {"kind": "number_line", "start": 0, "end": 10, "step": 1}},
            {"type": "short_answer", "body": "다음 수직선에서 3은 어디인가요?", "answer": "3"},
            {"type": "text", "body": "같은 수직선을 보고 답하세요."},
            {"type": "short_answer", "body": "5보다 2 큰 수는?", "answer": "7"},
        ]), [q(figure_kind="number_line"), q(figure_kind="number_line")], 1)
        self.assertEqual(found, [])

    def test_shared_diagram_stops_at_a_new_section(self):
        found = blueprint.compliance_issues(ws([
            {"type": "diagram", "diagram": {"kind": "number_line", "start": 0, "end": 10, "step": 1}},
            {"type": "short_answer", "body": "다음 수직선에서 3은 어디인가요?", "answer": "3"},
            {"type": "section", "title": "새 활동"},
            {"type": "short_answer", "body": "몇 시인가요?", "answer": "3시"},
        ]), [q(figure_kind="number_line"), q(figure_kind="clock")], 1)
        self.assertEqual([i["question"] for i in found], [2])

    def test_shared_diagram_counts_toward_minimum_without_plan(self):
        found = blueprint.compliance_issues(ws([
            {"type": "diagram", "diagram": {"kind": "number_line", "start": 0, "end": 10, "step": 1}},
            {"type": "short_answer", "body": "다음 수직선에서 3은 어디인가요?", "answer": "3"},
            {"type": "short_answer", "body": "5보다 2 큰 수는?", "answer": "7"},
        ]), None, 2)
        self.assertEqual(found, [])

    def test_decorative_scene_does_not_satisfy_plan_or_minimum(self):
        deco = {"kind": "scene", "emojis": ["🥚", "🧪"], "labels": ["달걀", "식초"], "counts": [1, 1]}
        blocks = [{"type": "short_answer", "body": "식초에 달걀 껍데기를 넣으면 어떻게 되나요?", "answer": "기포가 생긴다", "figure": deco}]
        found = blueprint.compliance_issues(ws(blocks), [q(figure_kind="scene")], 1)
        self.assertEqual([i["question"] for i in found], [1])
        self.assertIn("장식", found[0]["evidence"])
        self.assertEqual(len(blueprint.compliance_issues(ws(blocks), None, 1)), 1)

    def test_shortfall_without_plan(self):
        one = [{"type": "short_answer", "body": "몇 시인가요?", "answer": "3시", "figure": {"kind": "clock", "hour": 3, "minute": 0}},
               {"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"}]
        found = blueprint.compliance_issues(ws(one), None, 2)
        self.assertEqual([(i["category"], i["question"]) for i in found], [("figure", 0)])
        two = [one[0], {**one[1], "figure": {"kind": "array", "rows": 1, "cols": 2}}]
        self.assertEqual(blueprint.compliance_issues(ws(two), None, 2), [])


class FigureGuidanceTest(unittest.TestCase):
    def test_prompt_forbids_decorative_and_leaking_figures(self):
        text = blueprint.build_prompt(context="초등 3학년 수학", request="", kind="standard", n=4, minimum=1)
        self.assertIn("장식", text)
        self.assertIn("이름표", text)
        self.assertIn("같은 수씩", text)
        self.assertIn("나누기 전", text)  # 나눗셈 묶음 그림이 몫을 보여 주지 않게
        self.assertIn("이름표의 수", text)  # '물건 13개' 카드에 10개를 그리지 않게

    def test_kind_descriptions_say_when_to_use_groups_and_scene(self):
        self.assertIn("같은 수씩", diagrams.KINDS["groups"][1])
        self.assertIn("정답", diagrams.KINDS["scene"][1])


if __name__ == "__main__":
    unittest.main()
