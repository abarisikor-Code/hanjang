"""2026-12-20 선생님 채점에서 낮은 점수를 받은 학습지(E03 2학년 국어, E04·E08 수학)를 다시 읽고 찾은 실수.
AI 첫 검토가 놓쳐 수정 1회 뒤에도 남았던 것을 프로그램이 첫 검토부터 지적하게 한다."""

import unittest

from worksheet_maker import content_review, diagrams, verify
from worksheet_maker.schema import Worksheet


def ws(blocks):
    return Worksheet.model_validate({"title": "점검", "blocks": blocks})


EXAMPLE = {"type": "text", "title": "풀이 예시", "body": "다람쥐가 아침에 숲으로 갔어요. 낮에는 도토리를 주웠고, 저녁에는 집으로 돌아왔지요."}


class ExampleIsNotSourceTests(unittest.TestCase):
    """E03: '다음 이야기를 듣고' 문항에 이야기가 없는데, 앞의 풀이 예시 글을 자료로 잘못 셌다."""

    def test_story_question_without_story_is_flagged_even_after_example(self):
        found = verify.missing_sources(ws([EXAMPLE, {"type": "multiple_choice", "body": "다음 이야기를 듣고, 가장 먼저 일어난 일을 골라 보세요.",
                                                     "items": ["집으로 돌아간다", "도토리를 줍는다"], "answer": "②"}]))
        self.assertEqual([n for n, _ in found], [1])

    def test_real_reading_block_still_counts(self):
        story = {"type": "reading", "title": "이야기", "body": "토끼가 아침에 밭에 갔어요. 당근을 캐고 집에 왔어요."}
        self.assertEqual(verify.missing_sources(ws([EXAMPLE, story, {"type": "short_answer", "body": "위 이야기에서 토끼가 먼저 한 일은 무엇인가요?",
                                                                    "answer": "밭에 갔어요"}])), [])


class ExampleLeakTests(unittest.TestCase):
    """E08: 풀이 예시 '삼십오만은 350000으로 써요' 뒤 1번 '350000을 읽어 써 보세요'(답 삼십오만)."""

    def test_example_showing_question_answer_is_flagged(self):
        example = {"type": "text", "title": "풀이 예시", "body": "240000은 '이십사만'이라고 읽고, 삼십오만은 350000으로 써요."}
        found = verify.example_leaks(ws([example, {"type": "short_answer", "body": "350000을 한글로 읽어 써 보세요.", "answer": "삼십오만"}]))
        self.assertEqual([n for n, _ in found], [1])
        self.assertIn("풀이 예시", found[0][1])

    def test_different_numbers_are_not_flagged(self):
        example = {"type": "text", "title": "풀이 예시", "body": "240000은 '이십사만'이라고 읽어요."}
        self.assertEqual(verify.example_leaks(ws([example, {"type": "short_answer", "body": "350000을 한글로 읽어 써 보세요.",
                                                            "answer": "삼십오만"}])), [])

    def test_short_answer_word_alone_is_not_flagged(self):  # 답 '5'가 예시 어딘가에 있어도 우연일 수 있다
        example = {"type": "text", "title": "풀이 예시", "body": "30000은 10000이 3개예요. 5학년 형도 이렇게 셌어요."}
        self.assertEqual(verify.example_leaks(ws([example, {"type": "short_answer", "body": "50000은 10000이 몇 개인가요?", "answer": "5"}])), [])


class PlaceValueWordTests(unittest.TestCase):
    """E08: '만의 자리 숫자가 35', '다섯 자리 수…십만 자리부터', '62300과 59800의 십만 자리'."""

    def found(self, **q):
        return verify.place_value_issues(ws([{"type": "short_answer", "answer": "", **q}]))

    def test_digit_with_two_numerals_is_flagged(self):
        self.assertTrue(self.found(body="350000을 읽어 보세요.", answer="삼십오만", solution="만의 자리 숫자가 35이므로 삼십오만이라고 읽어요."))

    def test_place_above_stated_digit_count_is_flagged(self):
        self.assertTrue(self.found(body="자릿수가 같은 두 다섯 자리 수의 크기를 비교하는 방법을 설명해 보세요.",
                                   answer="가장 높은 자리인 십만 자리부터 차례대로 비교합니다."))

    def test_place_above_every_number_is_flagged(self):
        self.assertTrue(self.found(body="가 마을은 62300명, 나 마을은 59800명입니다. 더 많은 마을은?", answer="가 마을",
                                   solution="두 수의 십만, 만 자리를 비교하면 62300이 더 큽니다."))

    def test_correct_wording_is_not_flagged(self):
        self.assertFalse(self.found(body="482531에서 숫자 8이 나타내는 수는?", answer="80000", solution="8은 만의 자리 숫자이므로 80000이에요."))
        self.assertFalse(self.found(body="734200과 743200 중 더 큰 수는?", answer="743200",
                                    solution="십만의 자리 숫자는 7로 같고 만의 자리 숫자가 3과 4이므로 743200이 커요."))
        self.assertFalse(self.found(body="432를 올림하여 천의 자리까지 나타내세요.", answer="1000"))
        self.assertFalse(self.found(body="여섯 자리 수의 가장 높은 자리는 무엇인가요?", answer="십만의 자리"))

    def test_program_issues_include_place_and_leak_checks_for_math(self):
        sheet = ws([{"type": "text", "title": "풀이 예시", "body": "삼십오만은 350000으로 써요."},
                    {"type": "short_answer", "body": "350000을 읽어 보세요.", "answer": "삼십오만", "solution": "만의 자리 숫자가 35예요."}])
        cats = [i["category"] for i in content_review.program_issues(sheet, "수학")]
        self.assertIn("leakage", cats)
        self.assertIn("answer", cats)


class ReadingToNumberChoiceTests(unittest.TestCase):
    """E08 재생성: '‘오십만 삼천이백’을 바르게 나타낸 것을 골라 보세요' — 정답을 500320(③)으로 잘못 골랐다."""

    def block(self, body, answer="③ 500320"):
        sheet = ws([{"type": "multiple_choice", "body": body, "items": ["50320", "503200", "500320"], "answer": answer,
                     "solution": "오십만은 500000이고 삼천은 3000, 이백은 200이므로 500320이에요."}])
        notes = verify.check_number_words(sheet)
        return sheet.blocks[0], notes

    def test_wrong_choice_is_corrected_with_solution(self):
        b, notes = self.block("‘오십만 삼천이백’을 바르게 나타낸 것을 골라 보세요.")
        self.assertEqual(b.answer, "② 503200")
        self.assertIn("503,200", b.solution)
        self.assertTrue(notes)

    def test_right_choice_is_kept(self):
        b, notes = self.block("'오십만 삼천이백'을 수로 바르게 쓴 것을 골라 보세요.", answer="② 503200")
        self.assertEqual((b.answer, notes), ("② 503200", []))

    def test_negative_question_is_skipped(self):
        b, notes = self.block("'오십만 삼천이백'을 잘못 나타낸 것을 골라 보세요.")
        self.assertEqual(notes, [])


class StandardRuleTests(unittest.TestCase):
    def test_story_questions_need_their_own_reading(self):
        from worksheet_maker import kinds
        rule = kinds.RULES["standard"]
        self.assertIn("풀이 예시의 글", rule)
        self.assertIn("reading", rule)


class BaseTenRegroupTests(unittest.TestCase):
    """E04: '백 모형 3개, 십 모형 9개, 일 모형 14개' — 받아올림 전 모습인데 일 모형이 9개로 잘렸다."""

    def test_ones_and_tens_up_to_18_are_kept(self):
        spec = diagrams.normalize({"kind": "base_ten", "hundreds": 3, "tens": 9, "ones": 14})
        self.assertEqual(spec["ones"], 14)
        spec = diagrams.normalize({"kind": "base_ten", "hundreds": 3, "tens": 18, "ones": 99})
        self.assertEqual((spec["tens"], spec["ones"]), (18, 18))
        self.assertIn("<svg", str(diagrams.render_svg(spec)))


if __name__ == "__main__":
    unittest.main()
