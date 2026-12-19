"""quality.measure: API 없이 학습지를 숫자로 재는 품질 지표."""

import unittest

from worksheet_maker.quality import has_figure, measure
from worksheet_maker.schema import Worksheet


def ws(blocks):
    return Worksheet.model_validate({"title": "t", "blocks": blocks})


class MeasureTest(unittest.TestCase):
    def test_counts_figure_before_question(self):
        r = measure(ws([
            {"type": "diagram", "diagram": {"kind": "array", "rows": 3, "cols": 4}},
            {"type": "short_answer", "body": "모두 몇 개인가요?", "answer": "12"},
            {"type": "short_answer", "body": "3 × 5 = ?", "answer": "15"},
        ]))
        self.assertEqual((r.questions, r.with_figure), (2, 1))
        self.assertEqual(r.figure_ratio, 0.5)

    def test_has_figure_by_index(self):
        w = ws([
            {"type": "diagram", "diagram": {"kind": "array", "rows": 3, "cols": 4}},
            {"type": "short_answer", "body": "가", "answer": "12"},
            {"type": "short_answer", "body": "나", "answer": "15"},
        ])
        self.assertTrue(has_figure(w, 1))
        self.assertFalse(has_figure(w, 2))
        self.assertFalse(has_figure(w, 0))  # 문항이 아닌 블록

    def test_question_types_and_empty_answers(self):
        r = measure(ws([
            {"type": "short_answer", "body": "가", "answer": ""},
            {"type": "multiple_choice", "body": "나", "items": ["1", "2"], "answer": "1"},
            {"type": "drawing", "body": "그려 보세요."},  # 그리기는 정답이 없어도 빈 정답으로 세지 않는다
        ]))
        self.assertEqual(r.question_types, 3)
        self.assertEqual(r.empty_answers, 1)

    def test_repeated_openings(self):
        # 문항 글 앞 8글자가 같은 문항이 3개 → 처음 것을 뺀 2개를 반복으로 센다
        body = "다음 계산을 해 보세요. "
        r = measure(ws([{"type": "short_answer", "body": body + str(n), "answer": "1"} for n in range(3)]))
        self.assertEqual(r.repeated_openings, 2)

    def test_blanks_ignored_in_openings(self):
        # 빈칸 표시 [[ ]] 안의 정답이 달라도 같은 문장 틀이면 반복이다
        r = measure(ws([
            {"type": "fill_blank", "body": "3 + 4 = [[7]]"},
            {"type": "fill_blank", "body": "3 + 4 = [[8]]"},
        ]))
        self.assertEqual(r.repeated_openings, 1)

    def test_program_issues_counted_without_changing_input(self):
        w = ws([{"type": "short_answer", "body": "위 대화에서 민수가 한 말은 무엇인가요?", "answer": "안녕"}])
        before = w.model_dump()
        r = measure(w)
        self.assertGreaterEqual(r.program_issues, 1)  # 대화가 없는데 '위 대화'를 가리킴
        self.assertEqual(w.model_dump(), before)

    def test_empty_worksheet_has_zero_ratio(self):
        r = measure(ws([]))
        self.assertEqual((r.questions, r.figure_ratio, r.repeated_openings), (0, 0.0, 0))


if __name__ == "__main__":
    unittest.main()


class Phase4MeasureTest(unittest.TestCase):
    def test_drill_items_count_as_questions(self):
        r = measure(ws([
            {"type": "concept", "title": "개념", "items": ["덧셈"]},
            {"type": "drill", "items": [f"{k} + 1 = [[{k + 1}]]" for k in range(6)]},
            {"type": "drill", "items": [f"{k} + 2 = [[{k + 2}]]" for k in range(6)]},
        ]))
        self.assertEqual(r.questions, 12)

    def test_report_has_figure_mismatch(self):
        r = measure(ws([{"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"}]))
        self.assertEqual(r.as_dict()["figure_mismatch"], 0)
