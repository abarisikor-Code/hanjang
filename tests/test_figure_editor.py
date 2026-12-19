"""완성 화면 '내용 고치기'에서 문항 안 그림을 넣고 빼기 (실제 Streamlit 화면 흐름)."""
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from http_compat import patch_send
from worksheet_maker import llm
from worksheet_maker.schema import Block, Worksheet


class FigureEditorTests(unittest.TestCase):
    def setUp(self):
        self.network = patch_send(side_effect=AssertionError('실제 통신 금지'))
        self.send = self.network.start()
        self.addCleanup(self.network.stop)

    def result_page(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=30).run()
        app.session_state['page'] = 'f3'
        app.session_state['grade'] = 3
        app.session_state['fusion_subjects'] = ['국어', '수학']
        app.session_state['n_questions'] = 1
        app.session_state['w_api_key'] = 'offline-local-fake-key'
        app.run()
        ws = Worksheet(title='그림 문항', blocks=[
            Block(type='short_answer', body='위 시계는 몇 시 몇 분인가요?', answer='3시 30분',
                  figure={'kind': 'clock', 'hour': 3, 'minute': 30})])
        result = llm.AnalyzeResult(worksheet=ws, theme=None, model_used=llm.MODELS[0])
        with patch.object(llm, 'generate_integrated', return_value=result):
            next(b for b in app.button if b.label.startswith('✨ 융합 과제 만들기')).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['page'], 'result')
        return app

    def test_figure_editor_shows_and_removes_figure(self):
        app = self.result_page()
        bid = app.session_state['ws']['blocks'][0]['_id']
        on = app.checkbox(key=f'{bid}_fig_on')
        self.assertTrue(on.value)
        self.assertEqual(app.selectbox(key=f'{bid}_fig_kind').value, 'clock')
        on.uncheck().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['ws']['blocks'][0]['figure'], {})

    def test_figure_editor_adds_figure(self):
        app = self.result_page()
        bid = app.session_state['ws']['blocks'][0]['_id']
        app.checkbox(key=f'{bid}_fig_on').uncheck().run()
        app.checkbox(key=f'{bid}_fig_on').check().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.session_state['ws']['blocks'][0]['figure'].get('kind'))

    def test_question_types_have_figure_field_but_inline_editor_skips_it(self):
        import importlib.util
        from worksheet_maker.schema import QUESTION_TYPES
        src = (Path(__file__).resolve().parents[1] / 'app.py').read_text(encoding='utf-8')
        self.assertIn('"figure"', src.split('_INLINE_SKIP =')[1].splitlines()[0])
        fields = src.split('FIELDS: dict[str, list[tuple[str, str]]] = {')[1].split('\n}')[0]
        for t in QUESTION_TYPES:
            line = next(ln for ln in fields.splitlines() if ln.strip().startswith(f'"{t}"'))
            self.assertIn('("figure",', line, t)


if __name__ == '__main__':
    unittest.main()
