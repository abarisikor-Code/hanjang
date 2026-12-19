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

    def result_page(self, figure=None):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=30).run()
        app.session_state['page'] = 'f3'
        app.session_state['grade'] = 3
        app.session_state['fusion_subjects'] = ['국어', '수학']
        app.session_state['n_questions'] = 1
        app.session_state['w_api_key'] = 'offline-local-fake-key'
        app.run()
        ws = Worksheet(title='그림 문항', blocks=[
            Block(type='short_answer', body='위 시계는 몇 시 몇 분인가요?', answer='3시 30분',
                  figure=figure or {'kind': 'clock', 'hour': 3, 'minute': 30})])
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

    def test_dialogue_texts_use_one_line_each(self):
        app = self.result_page({'kind': 'dialogue', 'names': ['민수'], 'texts': ['안녕']})
        bid = app.session_state['ws']['blocks'][0]['_id']
        area = app.text_area(key=f'{bid}_fig_dialogue_texts')
        self.assertEqual(area.value, '안녕')
        area.input('안녕, 친구야\n잘 가').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['ws']['blocks'][0]['figure']['texts'], ['안녕, 친구야', '잘 가'])

    def test_circuit_parts_shown_in_korean(self):
        app = self.result_page({'kind': 'circuit', 'parts': ['battery', 'switch_on', 'bulb']})
        bid = app.session_state['ws']['blocks'][0]['_id']
        box = app.text_input(key=f'{bid}_fig_circuit_parts')
        self.assertEqual(box.value, '전지, 닫힌 스위치, 전구')
        box.input('전지, 전구').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['ws']['blocks'][0]['figure']['parts'], ['battery', 'bulb'])

    def test_every_new_kind_can_be_chosen(self):
        app = self.result_page()
        bid = app.session_state['ws']['blocks'][0]['_id']
        for kind in ('thermometer', 'cylinder', 'balance', 'circuit', 'cycle', 'compass', 'map_grid', 'timeline',
                     'dialogue', 'comic'):
            with self.subTest(kind=kind):
                app.selectbox(key=f'{bid}_fig_kind').select(kind).run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['ws']['blocks'][0]['figure'].get('kind'), kind)

    def test_opening_result_page_keeps_new_figures(self):
        from worksheet_maker import diagrams
        specs = [
            {'kind': 'cycle', 'labels': ['알', '애벌레', '번데기', '어른벌레'], 'emojis': ['🥚', '🐛', '', '🦋']},
            {'kind': 'dialogue', 'texts': ['How are you?', '', 'Good.'], 'names': ['', 'Amy', ''], 'hide': [2]},
            {'kind': 'thermometer', 'value': 36.5, 'min': 30, 'max': 40, 'step': 1},
            {'kind': 'comic', 'emojis': ['🧒', '', '🐶'], 'texts': ['가', '나', '다']},
            {'kind': 'timeline', 'events': ['가', '나'], 'whens': ['1,000년 전', '지금']},
        ]
        for spec in specs:
            with self.subTest(kind=spec['kind']):
                want = diagrams.normalize(spec)
                app = self.result_page(spec)
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['ws']['blocks'][0]['figure'], want)

    def test_changing_a_number_or_checkbox_still_applies(self):
        app = self.result_page({'kind': 'thermometer', 'value': 25, 'show_reading': False})
        bid = app.session_state['ws']['blocks'][0]['_id']
        app.checkbox(key=f'{bid}_fig_thermometer_show_reading').check().run()
        self.assertTrue(app.session_state['ws']['blocks'][0]['figure']['show_reading'])
        app.number_input(key=f'{bid}_fig_thermometer_max').set_value(50).run()
        self.assertEqual(app.session_state['ws']['blocks'][0]['figure']['max'], 50)
        app.selectbox(key=f'{bid}_fig_kind').select('balance').run()
        app.selectbox(key=f'{bid}_fig_balance_tilt').select('left').run()
        self.assertEqual(app.session_state['ws']['blocks'][0]['figure']['tilt'], 'left')

    def test_last_blank_bubble_survives_other_edits(self):
        app = self.result_page({'kind': 'dialogue', 'texts': ['비가 오면?', ''], 'names': ['민수', '지아'], 'hide': [2]})
        bid = app.session_state['ws']['blocks'][0]['_id']
        app.text_input(key=f'{bid}_fig_dialogue_names').input('민수, 지아야').run()
        fig = app.session_state['ws']['blocks'][0]['figure']
        self.assertEqual((fig['texts'], fig['names'], fig['hide']), (['비가 오면?', ''], ['민수', '지아야'], [2]))


if __name__ == '__main__':
    unittest.main()
