import math
import re
import unittest
from fractions import Fraction

from worksheet_maker import arithmetic as m, verify, recovery
from worksheet_maker.theme import Theme
from worksheet_maker.render import render


class ArithmeticTests(unittest.TestCase):
    def test_all_grades_and_answers(self):
        for grade, topics in m.TOPICS.items():
            for topic in topics:
                for condition in m.options(grade, topic) or [None]:
                    with self.subTest(grade=grade, topic=topic, condition=condition):
                        sheets = m.make(grade, topic, 30, mode=m.MODES[1], condition=condition, seed=17)
                        self.assertEqual(tuple(sheets), m.LEVELS)
                        for ws in sheets.values():
                            rows = [line for b in ws.blocks for line in b.items]
                            self.assertEqual(len(set(rows)), 30)
                            for item in rows:
                                if topic in (m.FACTOR, m.MULTIPLE):
                                    a, b, n, result = map(int, re.findall(r"\d+", item))
                                    valid = [v for v in (a,b) if (n % v if topic == m.FACTOR else v % n) == 0]
                                    self.assertEqual(valid, [result])
                                    continue
                                expr, answer = item.split(" = ")
                                nums = re.findall(r"\[\[(.*?)\]\]", answer)
                                if topic in (m.GCD, m.LCM):
                                    a, b = map(int, re.findall(r"\d+", expr))
                                    correct = math.gcd(a,b) if topic == m.GCD else math.lcm(a,b)
                                    self.assertEqual(nums, [str(correct)])
                                    continue
                                a, op, b = expr.split()
                                if topic == m.DIV and condition == "나머지 있음":
                                    self.assertEqual(tuple(map(int, nums)), divmod(int(a), int(b)))
                                    self.assertNotEqual(nums[-1], "0")
                                    continue
                                self.assertEqual(Fraction(nums[0]), verify.calc(expr))
                                self.assertGreater(Fraction(nums[0]), 0)
                                if grade == 4 and "/" in expr:
                                    self.assertEqual(len({v.split("/")[1] for v in (a,b,nums[0])}), 1)
                                if topic in (m.ADD, m.SUB):
                                    # 숫자 자리 합의 차이는 올림·내림 1회마다 9이다.
                                    digit_sum = lambda n: sum(map(int, n))
                                    delta = digit_sum(a) + (1 if op == "+" else -1)*digit_sum(b) - digit_sum(nums[0])
                                    self.assertEqual(abs(delta), condition*9)
                            self.assertFalse(verify.check(ws, reduce=grade>=5))

    def test_first_grade_defaults(self):
        for topic in m.TOPICS[1]:
            for sheet in m.make(1, topic, 30, mode=m.MODES[1], seed=2).values():
                for block in sheet.blocks:
                    for row in block.items:
                        a, b, c = map(int, re.findall(r"\d+", row))
                        self.assertLess(max(a,b,c), 100)
                        self.assertEqual(a%10 + (b%10 if topic == m.ADD else -(b%10)), c%10)

    def test_exam_max_size(self):
        for grade, topics in m.TOPICS.items():
            for topic in topics:
                for difficulty in m.LEVELS:
                    for condition in m.options(grade, topic) or [None]:
                        with self.subTest(g=grade, t=topic, d=difficulty, c=condition):
                            pair = m.make(grade, topic, 30, difficulty, m.MODES[2], condition, seed=73)
                            self.assertEqual(tuple(pair), ("A형", "B형"))
                            self.assertEqual(len({b.body for ws in pair.values() for b in ws.blocks}), 60)
                            for ws in pair.values():
                                self.assertEqual(ws.kind, "test")
                                self.assertEqual(len(ws.blocks), 30)
                                self.assertTrue(all(b.answer_text() for b in ws.blocks))

    def test_invalid(self):
        for args in [(4,m.FD), (1,m.MUL), (3,m.FA), (2,m.DIV), (3,m.ADD,31)]:
            with self.assertRaises(ValueError):
                m.make(*args)

    def test_recovery(self):
        ws = m.make(4, m.FA, seed=1)["연습"]
        raw = recovery.snapshot(ws, Theme(), "elementary", "꼬리말", True, warnings=["재확인"], per_page=False, manual=True)
        saved, warnings, pages, manual = recovery.restore(raw)
        self.assertEqual(saved.worksheet, ws)
        self.assertEqual(saved.footer, "꼬리말")
        self.assertEqual(warnings, ["재확인"])
        self.assertFalse(pages)
        self.assertTrue(manual)
        self.assertIn("answer-sheet", render(ws, show_answers=True))
        with self.assertRaises(ValueError):
            recovery.restore('{}')


class MathScreenTests(unittest.TestCase):
    def test_switch_edit_and_remake_without_key(self):
        from pathlib import Path
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.button(key="home_math").click().run()
        next(r for r in app.radio if r.label == "만들 학습지").set_value(m.MODES[2]).run()
        next(b for b in app.button if "문제와 정답 만들기" in b.label).click().run()
        self.assertFalse(app.exception)
        state = app.session_state
        self.assertTrue(state["manual_answers"])
        self.assertEqual(state["ws"]["kind"], "test")
        state["ws"]["blocks"][0]["answer"] = "편집 확인"
        app.button(key="math_B형").click().run()
        self.assertNotEqual(state["ws"]["blocks"][0]["answer"], "편집 확인")
        app.button(key="math_A형").click().run()
        self.assertEqual(state["ws"]["blocks"][0]["answer"], "편집 확인")
        next(b for b in app.button if "같은 조건으로 숫자 바꾸기" in b.label).click().run()
        self.assertFalse(app.exception)
        self.assertNotEqual(state["ws"]["blocks"][0]["answer"], "편집 확인")
