"""5단계: 스토리 기반 융합 미션 학습지 엔진 및 화면 연동 검사."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

from worksheet_maker import classroom, diagrams, inspect_ws, missions, render
from worksheet_maker.theme import Theme

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class FusionMissionEngineTests(unittest.TestCase):
    def test_all_missions_all_grades_all_modes_pass_inspection(self):
        th = Theme()
        for mid, name, grades, _subjects, _desc in missions.MISSIONS:
            for grade in grades:
                self.assertIn(name, missions.topics_for(grade))
                for mode in missions.MODES:
                    sheets = missions.make(mid, grade, "보통", mode, seed=55)
                    expected_len = 1 if mode == missions.MODES[0] else (3 if mode == missions.MODES[1] else 2)
                    self.assertEqual(len(sheets), expected_len)
                    for label, ws in sheets.items():
                        rep = inspect_ws.inspect_worksheet(ws, grade=grade)
                        self.assertTrue(
                            rep.ok,
                            f"{mid} {grade}학년 {mode}/{label} 점검 실패: {[f.message for f in rep.findings]}",
                        )
                        for b in ws.blocks:
                            if b.figure:
                                svg = diagrams.render_svg(b.figure)
                                self.assertIn("<svg", svg)
                        html = render.render(ws, level="elementary", theme=th)
                        self.assertIn(ws.title, html)

    def test_island_clue_chain_links_cylinder_to_water_budget_and_essay(self):
        ws = missions.make("island", 4, "보통", missions.MODES[0], seed=123)["미션"]
        short_qs = [b for b in ws.blocks if b.type == "short_answer"]
        essays = [b for b in ws.blocks if b.type == "essay"]
        self.assertEqual(len(short_qs), 3)
        self.assertEqual(len(essays), 1)
        # 미션 1: 지도 거리는 최소 2칸 이상
        dist_m = int(re.search(r"\d+", short_qs[0].answer).group())
        self.assertGreaterEqual(dist_m, 200)
        # 미션 2: 눈금실린더 단서 A
        cyl_val = int(short_qs[1].figure["value"])
        self.assertEqual(short_qs[1].answer, f"{cyl_val} mL")
        # 미션 3: 단서 A가 식수 계산 풀이에 실제로 이어져야 함
        self.assertIn(str(cyl_val), short_qs[2].solution)
        leftover = short_qs[2].answer
        # 최종 미션 예시 답안에 거리 + 남는 물 모두 포함
        self.assertIn(f"{dist_m} m", essays[0].answer)
        self.assertIn(leftover, essays[0].answer)

    def test_space_grade_appropriate_science_figure(self):
        # 4·5학년은 온도계, 6학년은 전기 회로
        ws4 = missions.make("space", 4, "보통", missions.MODES[0], seed=7)["미션"]
        ws6 = missions.make("space", 6, "보통", missions.MODES[0], seed=7)["미션"]
        figs4 = {b.figure.get("kind") for b in ws4.blocks if b.figure}
        figs6 = {b.figure.get("kind") for b in ws6.blocks if b.figure}
        self.assertIn("thermometer", figs4)
        self.assertNotIn("circuit", figs4)
        self.assertIn("circuit", figs6)
        self.assertNotIn("thermometer", figs6)
        # 3학년은 우주 기지 미션 제외
        with self.assertRaises(ValueError):
            missions.make("space", 3, "보통", missions.MODES[0], seed=7)

    def test_park_josa_and_eco_area_consistency(self):
        # 놀이공원 예시 답안에서 받침 조사('바이킹을', '회전목마를' 등)가 올바르게 붙는지
        for s in range(1, 20):
            ws = missions.make("park", 4, "보통", missions.MODES[0], seed=s)["미션"]
            essay_ans = next(b.answer for b in ws.blocks if b.type == "essay")
            self.assertNotIn("바이킹를", essay_ans)
            self.assertNotIn("물보트을", essay_ans)
            self.assertNotIn("범퍼카을", essay_ans)
            self.assertNotIn("회전목마을", essay_ans)
        # 환경 지킴이: 조사 구역과 제안 구역 일치
        ws_eco = missions.make("eco", 5, "보통", missions.MODES[0], seed=101)["미션"]
        essay_ans = next(b.answer for b in ws_eco.blocks if b.type == "essay")
        m = re.search(r"조사 결과 '([^']+)'에서", essay_ans)
        self.assertIsNotNone(m)
        self.assertIn(f"{m.group(1)} 근처에", essay_ans)

    def test_ab_mode_produces_distinct_dynamic_missions(self):
        sheets = missions.make("festival", 5, "보통", missions.MODES[2], seed=99)
        self.assertEqual(set(sheets.keys()), {"A형", "B형"})
        ans_a = [b.answer for b in sheets["A형"].blocks if b.answer]
        ans_b = [b.answer for b in sheets["B형"].blocks if b.answer]
        self.assertNotEqual(ans_a, ans_b)

    def test_mission_works_with_classroom_package(self):
        sheets = missions.make("island", 4, "보통", missions.MODES[1], seed=17)
        ws = sheets["보통"]
        board = classroom.render_board(ws)
        guide = classroom.render_teacher_guide(ws)
        ticket = classroom.render_exit_ticket(ws)
        bundle = classroom.render_bundle(sheets)
        self.assertIn("전자칠판 수업 화면", board)
        self.assertIn("교사용 수업 가이드", guide)
        self.assertIn("수업 마무리 3문제", ticket)
        self.assertIn("전체 3장 한 번에 인쇄하기", bundle)


class FusionMissionAppTests(unittest.TestCase):
    def test_app_create_mission_and_open_board(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(APP_PATH, default_timeout=30).run()
        app.button(key="home_math").click().run()
        app.radio(key="quick_subject").set_value("융합 미션").run()
        self.assertFalse(app.exception)

        next(b for b in app.button if "융합 미션 학습지 만들기" in b.label).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["page"], "result")
        self.assertIn("융합 미션", app.session_state["ws"]["title"])

        app.button(key="open_board_view").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["result_view"], "board")

        app.button(key="board_back").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["result_view"], "edit")


if __name__ == "__main__":
    unittest.main()
