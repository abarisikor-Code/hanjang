"""4단계: 전자칠판 수업 모드, 교사용 지도안·발문, 짧은 복습 3문제, 세트 일괄 인쇄 검사."""

from __future__ import annotations

from pathlib import Path
import unittest

from worksheet_maker import arithmetic, classroom, subjects
from worksheet_maker.schema import Block, Worksheet

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


class ClassroomPackageTests(unittest.TestCase):
    def test_board_renders_slides_offline_and_escapes_xss(self):
        ws = Worksheet(
            subject="과학",
            unit="3학년",
            title="온도와 측정 <script>alert(1)</script>",
            goals=["온도계를 바르게 읽을 수 있어요."],
            blocks=[
                Block(type="concept", title="핵심", items=["온도: 차갑거나 따뜻한 정도"]),
                Block(
                    type="multiple_choice",
                    body="가장 알맞은 설명은?",
                    items=["보기 A", "<b>정답 보기</b>", "보기 C", "보기 D"],
                    answer="②",
                    solution="핵심 풀이 <img src=x onerror=alert(1)>",
                    figure={"kind": "thermometer", "min": 0, "max": 40, "step": 10, "value": 24, "show_reading": False},
                ),
            ],
        )
        html = classroom.render_board(ws)
        self.assertIn("아이와 함께 풀기", html)
        self.assertNotIn("fonts.googleapis.com", html)  # 오프라인 완결
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img src=x onerror=alert(1)>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertIn("is-correct", html)
        self.assertIn("<svg", html)

    def test_hints_do_not_reveal_the_solution(self):
        ws = Worksheet(title="힌트 확인", blocks=[
            Block(type="short_answer", body="몇 개인가요?", answer="비밀정답", solution="비밀풀이")
        ])
        board = classroom.render_board(ws)
        hint = board.split('data-panel="hint"', 1)[1].split("</div>", 1)[0]
        self.assertNotIn("비밀", hint)
        answer = board.split('data-panel="answer"', 1)[1]
        self.assertIn("비밀정답", answer)
        self.assertIn("비밀풀이", answer)

    def test_review_counts_individual_drill_rows(self):
        for size in (1, 2, 10, 30):
            ws = arithmetic.make(3, arithmetic.ADD, count=size, seed=21)["연습"]
            mini = classroom.exit_ticket_worksheet(ws)
            self.assertEqual(len(mini.blocks), min(size, 3))
            self.assertIn(f"짧은 복습 {len(mini.blocks)}문제", mini.title)
            for block in mini.blocks:
                numbers = block.body.split(" = ")[0].split(" + ")
                self.assertEqual(int(block.answer_text()), sum(map(int, numbers)))

    def test_teacher_guide_includes_answers_solutions_and_tips(self):
        ws = subjects.make("사회", 4, "지도 읽기와 거리 비교", count=4, seed=11)["연습"]
        html = classroom.render_teacher_guide(ws)
        self.assertIn("부모용 정답과 설명", html)
        self.assertIn("함께 생각하기", html)
        self.assertIn("기준이 되는 장소", html)
        self.assertIn("<svg", html)

    def test_exit_ticket_picks_three_questions_and_keeps_attached_table(self):
        ws = Worksheet(
            subject="과학",
            title="실험 정리",
            blocks=[
                Block(type="table", title="실험 표", rows=[["조건", "결과"], ["가", "10"], ["나", "20"]]),
                Block(type="short_answer", body="1번 문제", answer="10"),
                Block(type="short_answer", body="2번 문제", answer="20"),
                Block(type="short_answer", body="3번 문제", answer="30"),
                Block(type="short_answer", body="4번 문제", answer="40"),
                Block(type="short_answer", body="5번 문제", answer="50"),
            ],
        )
        mini = classroom.exit_ticket_worksheet(ws, count=3)
        q_bodies = [b.body for b in mini.blocks if b.type == "short_answer"]
        self.assertEqual(q_bodies, ["1번 문제", "3번 문제", "5번 문제"])
        self.assertTrue(any(b.type == "table" for b in mini.blocks))
        html = classroom.render_exit_ticket(ws)
        self.assertIn("짧은 복습 3문제", html)
        self.assertIn("answer-sheet", html)

    def test_bundle_combines_all_sheets_with_page_breaks(self):
        sheets = arithmetic.make(3, arithmetic.DIV, count=4, mode=arithmetic.MODES[1], seed=9,
                                 problem_format=arithmetic.FORMATS[1])
        html = classroom.render_bundle(sheets, show_answers=True)
        for label in ("쉬움", "보통", "어려움"):
            self.assertIn(label, html)
        self.assertIn("bundle-page", html)
        self.assertIn("전체 3장 한 번에 인쇄하기", html)

    def test_app_board_view_open_and_return(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(APP_PATH, default_timeout=30).run()
        app.button(key="home_math").click().run()
        app.radio(key="quick_subject").set_value("사회").run()
        next(b for b in app.button if "사회 문제와 정답 만들기" in b.label).click().run()
        self.assertFalse(app.exception)

        app.button(key="open_board_view").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["result_view"], "board")

        app.button(key="board_back").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["result_view"], "edit")


if __name__ == "__main__":
    unittest.main()
