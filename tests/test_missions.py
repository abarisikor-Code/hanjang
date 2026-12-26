"""5단계: 스토리 기반 융합 미션 학습지 엔진 및 화면 연동 검사."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

from worksheet_maker import classroom, diagrams, inspect_ws, missions, render
from worksheet_maker.theme import Theme

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class FusionMissionEngineTests(unittest.TestCase):
    def test_review_keeps_water_measurement_before_calculation(self):
        ws = missions.make("island", 3, seed=11)["미션"]
        mini = classroom.exit_ticket_worksheet(ws)
        questions = [mini.blocks[i] for i in inspect_ws.question_block_map(mini).values()]
        self.assertEqual(len(questions), 3)
        self.assertEqual(questions[1].figure["kind"], "cylinder")
        self.assertIn("미션 2에서 구한", questions[2].body)
        ws.blocks[inspect_ws.question_block_map(ws)[2]].figure = {}
        self.assertTrue(any(f.category == "source" for f in inspect_ws.inspect_worksheet(ws, grade=3).findings))

    def test_family_activities_counts_and_answers(self):
        for n in (2, 3, 4):
            for count in range(n+1, min(12, 3*n+1)+1):
                config = dict(theme="공룡 화석 탐험", destination="박물관", supply="수첩",
                              activities=missions.ACTIVITIES[:n], count=count, people=4)
                ws = missions.make(missions.CUSTOM, 4, design=config, seed=42)["미션"]
                qmap = inspect_ws.question_block_map(ws)
                self.assertEqual(len(qmap), count)
                self.assertIn("공룡 화석 탐험", ws.title)
                self.assertTrue(inspect_ws.inspect_worksheet(ws, grade=4).ok)
                price, people, budget = next(b.rows[1][1:] for b in ws.blocks if b.type == "table")
                left = int(budget[:-1]) - int(price[:-1])*int(people[:-1])
                self.assertIn(f"남은 돈 {left}원", ws.blocks[-1].answer)
                self.assertEqual(len(ws.blocks[-2].rows), n+1)

    def test_invalid_family_options(self):
        for config in (dict(theme=" "), dict(activities=missions.ACTIVITIES[:1]), dict(count=13),
                       dict(people=7), dict(destination="쉼터"), dict(activities=missions.ACTIVITIES[:2], count=8)):
            with self.assertRaises(ValueError):
                missions.make("custom", 4, design=config)

    def test_clue_replacement_preserves_unrelated_questions(self):
        seeds = (19, 28, 301, 42)
        for topic in ("island", "custom"):
            ws = missions.make(topic, 4, seeds=seeds)["미션"]
            opts = dict(topic=topic, grade=4, difficulty="보통", mode=missions.MODES[0], active="미션", seeds=seeds)
            changed, new_seeds = missions.replace_clues(ws, [2], **opts)
            self.assertEqual(changed, missions.make(topic, 4, seeds=new_seeds)["미션"])
            qmap = inspect_ws.question_block_map(ws)
            self.assertNotEqual(ws.blocks[qmap[2]], changed.blocks[qmap[2]])
            self.assertEqual(ws.blocks[qmap[1]], changed.blocks[qmap[1]])
            self.assertEqual(ws.blocks[qmap[4]], changed.blocks[qmap[4]])
            if topic == "island":
                self.assertEqual(missions.linked_questions(ws, topic, [2])[1], [2, 3])
            ws.blocks[qmap[2]].body = "직접 고친 문제"
            with self.assertRaisesRegex(ValueError, "직접 고친"):
                missions.replace_clues(ws, [2], **opts)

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
        self.assertIn("아이와 함께 풀기", board)
        self.assertIn("부모용 정답과 설명", guide)
        self.assertIn("짧은 복습 3문제", ticket)
        self.assertIn("전체 3장 한 번에 인쇄하기", bundle)


class FusionMissionAppTests(unittest.TestCase):
    def test_family_mission_can_change_a_clue_in_the_app(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(APP_PATH, default_timeout=30).run()
        app.button(key="home_math").click().run()
        app.radio(key="quick_subject").set_value("융합 미션").run()
        app.selectbox(key="mission_topic_3").select(missions.CUSTOM).run()
        next(t for t in app.text_input if "아이와 해" in t.label).set_value("공룡 화석 탐험").run()
        next(b for b in app.button if "융합 미션 학습지 만들기" in b.label).click().run()
        self.assertFalse(app.exception)
        self.assertIn("공룡", app.session_state["ws"]["title"])
        original = app.session_state["ws"]["_seeds"]
        next(s for s in app.multiselect if "교체할" in s.label).set_value([2]).run()
        next(b for b in app.button if "단서 바꾸기" in b.label).click().run()
        self.assertFalse(app.exception)
        updated = app.session_state["ws"]["_seeds"]
        self.assertEqual([i for i in range(4) if original[i] != updated[i]], [1])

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
