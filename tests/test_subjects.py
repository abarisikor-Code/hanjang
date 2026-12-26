"""3단계: 국어·영어·사회·과학 전문 문제 엔진(subjects.py) 및 앱 UI 통합 검사."""

from __future__ import annotations

from pathlib import Path
import unittest

from worksheet_maker import diagrams, inspect_ws, subjects, verify
from worksheet_maker.render import render

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class SubjectEngineTests(unittest.TestCase):
    def test_everyday_math_by_grade(self):
        for grade, topics in subjects.TOPICS["수학"].items():
            for topic in topics:
                sheets = subjects.make("수학", grade, topic, 12, mode=subjects.MODES[1], seed=72)
                for ws in sheets.values():
                    self.assertEqual(len(ws.blocks), 12)
                    self.assertTrue(inspect_ws.inspect_worksheet(ws, grade=grade).ok)
                    for b in ws.blocks:
                        self.assertTrue(b.answer_text() and b.solution)
                        if grade == 1:
                            self.assertIn(b.figure["minute"], (0, 30))
                        if topic == "동전과 지폐 세기":
                            values = [int(x.split("원")[0]) for x in b.figure["labels"]]
                            total = sum(n*v for n, v in zip(b.figure["counts"], values))
                            self.assertEqual(b.answer, f"{total}원")
                        if topic == "자료의 평균":
                            self.assertEqual(sum(b.figure["values"]), 4 * int(b.answer[:-1]))
                        if topic == "백분율 구하기":
                            total, read = [int(x.split("쪽")[0]) for x in b.body.split() if "쪽" in x]
                            self.assertEqual(int(b.answer[:-1])*total, 100*read)

    def test_repeated_figures_are_checked_with_the_question(self):
        for subject, topic in (("사회", "방위와 위치"), ("과학", "측정 도구 읽기")):
            ws = subjects.make(subject, 3, topic, 12, seed=67)["연습"]
            self.assertEqual(len({repr(b.figure) for b in ws.blocks}), 12)
            self.assertTrue(inspect_ws.inspect_worksheet(ws, grade=3).ok)
            ws.blocks[1] = ws.blocks[0].model_copy(deep=True)
            issues = inspect_ws.inspect_worksheet(ws, grade=3).findings
            self.assertTrue(any(f.category == "duplicate" for f in issues))

    def test_all_subjects_grades_topics_and_modes_pass_quality_check(self):
        for subj in subjects.SUBJECTS:
            for grade in subjects.GRADES[subj]:
                for topic in subjects.TOPICS[subj][grade]:
                    for mode in subjects.MODES:
                        with self.subTest(subject=subj, grade=grade, topic=topic, mode=mode):
                            sheets = subjects.make(subj, grade, topic, count=5, mode=mode, seed=23)
                            self.assertTrue(sheets)
                            for label, ws in sheets.items():
                                self.assertEqual(ws.subject, subj)
                                self.assertTrue(ws.blocks)
                                rep = inspect_ws.inspect_worksheet(ws, grade=grade)
                                self.assertTrue(rep.ok, f"{subj} {grade} {topic} {label}: {[f.message for f in rep.findings]}")
                                for b in ws.blocks:
                                    self.assertTrue(b.answer_text().strip())
                                    self.assertTrue(b.solution.strip())
                                    if b.figure:
                                        self.assertIn("<svg", str(diagrams.render_svg(b.figure)))

    def test_social_map_distance_excludes_start_and_timeline_has_unique_events(self):
        ws_map = subjects.make("사회", 4, "지도 읽기와 거리 비교", count=9, seed=19)["연습"]
        for b in ws_map.blocks:
            if "가장 가까운" in b.body or "가장 먼" in b.body:
                start = b.body.split("**")[1]
                self.assertNotIn(start, b.items)
        ws_hist = subjects.make("사회", 5, "역사 연표 읽기", count=8, seed=19)["연습"]
        asked_years = [b.body.split("**")[1] for b in ws_hist.blocks]
        self.assertEqual(len(asked_years), len(set(asked_years)))

    def test_english_no_answer_leak_and_dialogue_hidden(self):
        for grade in (3, 5):
            for topic in subjects.TOPICS["영어"][grade]:
                ws = subjects.make("영어", grade, topic, count=6, seed=7)["연습"]
                self.assertEqual(verify.answer_shown(ws), [])
                if topic == "대화·문장 완성":
                    for b in ws.blocks:
                        self.assertEqual(b.figure.get("hide"), [2])

    def test_replace_blocks_changes_only_selected_question(self):
        for subj, grade, topic in [
            ("국어", 4, "맞춤법 고르기"),
            ("영어", 4, "그림과 낱말 연결"),
            ("사회", 4, "방위와 위치"),
            ("과학", 4, "측정 도구 읽기"),
        ]:
            with self.subTest(subject=subj, topic=topic):
                ws = subjects.make(subj, grade, topic, count=4, seed=5)["연습"]
                new_ws = subjects.replace_blocks(ws, [1], subject=subj, grade=grade, topic=topic, seed=88)
                self.assertEqual(new_ws.blocks[0].model_dump(), ws.blocks[0].model_dump())
                self.assertEqual(new_ws.blocks[2].model_dump(), ws.blocks[2].model_dump())
                self.assertNotEqual(new_ws.blocks[1].model_dump(), ws.blocks[1].model_dump())
                self.assertTrue(inspect_ws.inspect_worksheet(new_ws, grade=grade).ok)

    def test_invalid_inputs_raise_value_error(self):
        with self.assertRaises(ValueError):
            subjects.make("영어", 1, "그림과 낱말 연결")  # 영어는 3학년부터
        with self.assertRaises(ValueError):
            subjects.make("과학", 3, "전기 회로 판단")  # 전기 회로는 6학년

    def test_app_quick_create_and_replace_non_math_subject(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(APP_PATH, default_timeout=30).run()
        app.button(key="home_math").click().run()
        app.radio(key="quick_subject").set_value("과학").run()
        next(b for b in app.button if "과학 문제와 정답 만들기" in b.label).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["ws"]["subject"], "과학")
        self.assertTrue(app.session_state["ws"]["blocks"][0]["figure"])

        # 완성 화면 점검표에서 1번 문항만 AI 키 없이 교체
        orig_q1 = dict(app.session_state["ws"]["blocks"][0])
        orig_q2 = dict(app.session_state["ws"]["blocks"][1])
        ms = next(m for m in app.multiselect if "교체할 문항" in m.label)
        ms.select(1).run()
        next(b for b in app.button if "바로 바꾸기" in b.label).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["ws"]["blocks"][1]["body"], orig_q2["body"])
        self.assertEqual(app.session_state["ws"]["blocks"][1]["answer"], orig_q2["answer"])
        self.assertNotEqual(
            (app.session_state["ws"]["blocks"][0]["body"], app.session_state["ws"]["blocks"][0]["figure"], app.session_state["ws"]["blocks"][0]["answer"]),
            (orig_q1["body"], orig_q1["figure"], orig_q1["answer"]),
        )
        # HTML 렌더링 정상 확인
        html = render(subjects.make("사회", 4, "지도 읽기와 거리 비교", count=4, seed=1)["연습"], show_answers=True)
        self.assertIn("answer-sheet", html)


if __name__ == "__main__":
    unittest.main()
