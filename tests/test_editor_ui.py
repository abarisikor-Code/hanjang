"""1문항 집중 편집 화면(미리보기 선택·이전/다음·객관식 원클릭 정답·빈칸 추가)을 Streamlit AppTest로 검사한다."""
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest
from worksheet_maker.render import render
from worksheet_maker.schema import Block, Worksheet


class EditorUITests(unittest.TestCase):
    def open_result(self, ws: Worksheet):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        data = ws.model_dump()
        for i, b in enumerate(data["blocks"]):
            b["_id"] = f"blk{i}"
        app.session_state["ws"] = data
        app.session_state["open_id"] = None
        app.session_state["page"] = "result"
        app.session_state["result_view"] = "edit"
        app.run()
        self.assertFalse(app.exception)
        return app

    def test_single_question_focus_nav_and_mc_correct_button(self):
        ws = Worksheet(title="편집 시험", blocks=[
            Block(type="section", title="1. 개념"),
            Block(type="multiple_choice", body="2 + 3은?", items=["4", "5", "6"], answer="① 4"),
            Block(type="fill_blank", body="사과는 영어로 [[apple]]이에요.", answer="apple"),
        ])
        app = self.open_result(ws)
        # 처음 열면 소제목(0번)이 아니라 첫 문항(blk1 객관식)을 자동 선택한다
        self.assertEqual(app.session_state["open_id"], "blk1")
        # AI 빠른 수정 버튼이 팝오버 밖으로 바로 노출된다
        self.assertTrue(any("쉽게" in b.label for b in app.button))
        # 객관식 2번 보기('5')의 정답 지정 버튼 클릭 → 정답이 '② 5'로 즉시 변경
        btn_opt2 = next(b for b in app.button if b.key == "blk1_mcok_1")
        btn_opt2.click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["ws"]["blocks"][1]["answer"], "② 5")
        # '다음 ▶' 클릭 → blk2(빈칸 채우기)로 이동
        next(b for b in app.button if b.key == "nav_next").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["open_id"], "blk2")
        # '＋ 빈칸 넣기' 클릭 → 본문에 [[정답]] 추가
        next(b for b in app.button if b.key == "blk2_addblank").click().run()
        self.assertFalse(app.exception)
        self.assertIn("[[정답]]", app.session_state["ws"]["blocks"][2]["body"])

    def test_scenery_panel_toggles_and_changes_pictures(self):
        ws = Worksheet(title="숲속 이야기", subject="국어", scene="숲속", art=["토끼", "곰"],
                       blocks=[Block(type="short_answer", body="누구?", answer="곰")])
        app = self.open_result(ws)
        self.assertTrue(any("정답 힌트" in c.value and "곰" in c.value for c in app.caption))
        next(b for b in app.button if b.key == "scene_another").click().run()
        self.assertFalse(app.exception)
        changed = app.session_state["ws"]["art"]
        self.assertNotEqual(set(changed), {"토끼", "곰"})
        toggle = lambda: next(t for t in app.toggle if t.label == "첫 쪽에 주제 그림 넣기")
        toggle().set_value(False).run()
        self.assertEqual(app.session_state["ws"]["scene"], "")
        toggle().set_value(True).run()
        self.assertFalse(app.exception)
        self.assertEqual((app.session_state["ws"]["scene"], app.session_state["ws"]["art"]), ("숲속", changed))
        next(m for m in app.multiselect if m.label.startswith("그림")).set_value(["여우"]).run()
        next(b for b in app.selectbox if b.label == "배경").set_value("겨울").run()
        self.assertFalse(app.exception)
        self.assertEqual((app.session_state["ws"]["scene"], app.session_state["ws"]["art"]), ("겨울", ["여우"]))

    def test_edit_template_supports_click_selection(self):
        ws = Worksheet(title="클릭 선택", blocks=[Block(type="short_answer", body="1+1?", answer="2")])
        html = render(ws, edit=True)
        self.assertIn("ed-selected", html)
        self.assertIn('action: "select"', html)
        self.assertIn("✨ AI 바꾸기", html)


if __name__ == "__main__":
    unittest.main()
