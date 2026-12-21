"""만드는 동안 화면 가운데에 띄우는 큰 진행 카드."""
import unittest
from unittest.mock import patch

from worksheet_maker import progress_card
import test_generation_pages as pages


class ProgressCardTests(unittest.TestCase):
    def test_step_follows_real_messages(self):
        for message, step in (
            ("1단계 · 초안 만들기 · 기본 요청 중… (전체 14초째에 시작)", 0),
            ("문항마다 확인할 내용과 그림을 먼저 설계하는 중…", 0),
            ("2단계 · 내용 검토 · 기본 요청 중…", 1),
            ("보관한 초안의 자료·문항·정답을 검토하는 중…", 1),
            ("검토에서 찾은 문제를 자료·문항·정답까지 함께 고치는 중…", 2),
            ("검토 후 수정 · 기본 요청 중…", 2),
        ):
            self.assertEqual(progress_card.step_of(message, 0), step, message)
        self.assertEqual(progress_card.step_of("알 수 없는 말", 1), 1)

    def test_html_marks_current_step_and_escapes(self):
        out = progress_card.html("만드는 중", "<b>요청</b>", 1, "안내")
        self.assertIn('class="on" aria-current="step"', out)
        self.assertEqual(out.count('class="done"'), 1)
        self.assertNotIn("<b>요청</b>", out)
        self.assertNotIn("\n", out)  # 줄이 비면 마크다운이 HTML을 끊는다


class ProgressCardFlowTests(pages.GenerationPageTests):
    def test_generation_shows_card(self):
        app = self.ready()

        def make(**_):
            pages.llm._notify("2단계 · 내용 검토 · 기본 요청 중…")
            return self.result()

        with patch.object(pages.llm, "generate_integrated", side_effect=make), \
             patch.object(progress_card, "html", wraps=progress_card.html) as card:
            self.submit(app)
        self.assertEqual([c.args[2] for c in card.call_args_list][:2], [0, 1])
        self.assertEqual(app.session_state["page"], "result")
        self.assertFalse(any("hj-wait" in m.value and "role=" in m.value for m in app.markdown))


# 가져온 기반 클래스의 검사를 이 파일에서 되풀이하지 않는다
for _name in [n for n in dir(pages.GenerationPageTests) if n.startswith("test_")]:
    setattr(ProgressCardFlowTests, _name, None)


def load_tests(loader, _tests, _pattern):
    suite = unittest.TestSuite(loader.loadTestsFromTestCase(ProgressCardTests))
    suite.addTest(ProgressCardFlowTests("test_generation_shows_card"))
    return suite


if __name__ == "__main__":
    unittest.main()
