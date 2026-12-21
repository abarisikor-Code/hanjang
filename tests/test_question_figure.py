"""문항 안 그림(figure): 한 문항만 보는 그림을 그 문항 안에 그린다."""

import json
import unittest

from worksheet_maker import diagrams, saved
from worksheet_maker.render import render
from worksheet_maker.schema import Block, Worksheet
from worksheet_maker.theme import Theme


def ws(blocks):
    return Worksheet.model_validate({"title": "그림 문항", "blocks": blocks})


CLOCK = {"kind": "clock", "hour": 3, "minute": 30}
BARS = {"kind": "bar_chart", "labels": ["사과", "배"], "values": [3, 5], "unit": "명"}


class FigureFieldTest(unittest.TestCase):
    def test_figure_json_from_ai(self):
        b = Block(type="short_answer", body="몇 시 몇 분인가요?", figure_json=json.dumps(CLOCK))
        self.assertEqual(b.figure["kind"], "clock")
        self.assertEqual((b.figure["hour"], b.figure["minute"]), (3, 30))

    def test_bad_figure_is_dropped_without_error(self):
        self.assertEqual(Block(type="short_answer", figure_json="엉망").figure, {})
        self.assertEqual(Block(type="short_answer", figure={"kind": "unknown"}).figure, {})

    def test_out_of_range_figure_is_clamped(self):
        b = Block(type="short_answer", figure={"kind": "array", "rows": 999, "cols": 2})
        self.assertLessEqual(b.figure["rows"], 15)

    def test_ai_schema_has_figure_json(self):
        from worksheet_maker.schema import response_schema
        item = response_schema()["properties"]["blocks"]["items"]
        self.assertIn("figure_json", item["properties"])
        self.assertIn("figure_json", item["required"])  # 선택 칸이면 가벼운 모델이 빼먹는다

    def test_old_saved_file_without_figure_opens(self):
        data = {"app": "hanjang", "version": 4, "level": "elementary", "footer": "", "show_answers": False,
                "theme": Theme().model_dump(),
                "worksheet": {"title": "예전", "blocks": [{"type": "short_answer", "body": "1 + 1 = ?", "answer": "2"}]}}
        s = saved.unpack("old.json", json.dumps(data, ensure_ascii=False).encode())
        self.assertEqual(s.worksheet.blocks[0].figure, {})
        self.assertEqual(s.worksheet.blocks[0].body, "1 + 1 = ?")

    def test_pack_is_version_6_and_keeps_figure(self):
        w = ws([{"type": "short_answer", "body": "몇 시인가요?", "figure": CLOCK}])
        packed = json.loads(str(saved.pack(w, Theme(), "elementary", "")).replace("\\u003c", "<").replace("\\u003e", ">").replace("\\u0026", "&"))
        self.assertEqual(packed["version"], 6)
        again = saved.unpack("x.json", json.dumps(packed, ensure_ascii=False).encode())
        self.assertEqual(again.worksheet.blocks[0].figure["kind"], "clock")


class FigureRenderTest(unittest.TestCase):
    def _q_html(self, figure):
        html = render(ws([{"type": "short_answer", "body": "그림을 보고 답하세요.", "answer": "1", "figure": figure}]))
        start = html.index('<section class="blk q short"')
        return html[start:html.index("</section>", start)]

    def test_narrow_figure_sits_beside_question(self):
        q = self._q_html(CLOCK)
        self.assertIn('class="q-fig side"', q)
        self.assertIn("<svg", q)
        self.assertNotIn("[그림", q)

    def test_side_figure_comes_before_text_so_text_wraps_beside_it(self):
        q = self._q_html(CLOCK)
        self.assertLess(q.index('class="q-fig side"'), q.index("그림을 보고 답하세요."))

    def test_below_figure_comes_after_text(self):
        q = self._q_html(BARS)
        self.assertGreater(q.index('class="q-fig below"'), q.index("그림을 보고 답하세요."))

    def test_wide_figure_sits_below_question(self):
        self.assertIn('class="q-fig below"', self._q_html(BARS))

    def test_question_without_figure_is_unchanged(self):
        self.assertNotIn("q-fig", self._q_html({}))

    def test_question_figures_do_not_take_figure_numbers(self):
        html = render(ws([
            {"type": "short_answer", "body": "가", "answer": "1", "figure": CLOCK},
            {"type": "diagram", "body": "막대그래프", "diagram": BARS},
        ]))
        self.assertIn("[그림 1]", html)  # 문항 안 그림은 번호를 차지하지 않는다

    def test_every_question_type_can_show_figure(self):
        from worksheet_maker.schema import QUESTION_TYPES
        extra = {"multiple_choice": {"items": ["1", "2"]}, "ox": {"items": ["가는 나다."]}, "drill": {"items": ["1 + 1 = [[2]]"]},
                 "cornell": {"items": ["낱말: 뜻"]}, "fill_blank": {"body": "3 + 4 = [[7]]"}}
        for t in sorted(QUESTION_TYPES):
            with self.subTest(t):
                block = {"type": t, "body": "그림을 보세요.", "figure": CLOCK, **extra.get(t, {})}
                self.assertIn('class="q-fig side"', render(ws([block])))

    def test_side_kinds_are_known(self):
        self.assertTrue(diagrams.SIDE_KINDS <= set(diagrams.KINDS))
        self.assertIn("clock", diagrams.SIDE_KINDS)
        self.assertNotIn("bar_chart", diagrams.SIDE_KINDS)


def blocks_of(w):
    return [(b.type, bool(b.figure)) for b in w.blocks]


class AttachFiguresTest(unittest.TestCase):
    def setUp(self):
        from worksheet_maker.llm import _attach_figures
        self.attach = _attach_figures

    def test_diagram_before_one_question_moves_inside(self):
        w = self.attach(ws([
            {"type": "diagram", "body": "시계", "diagram": CLOCK},
            {"type": "short_answer", "body": "위 시계는 몇 시 몇 분인가요?", "answer": "3시 30분"},
        ]))
        self.assertEqual(blocks_of(w), [("short_answer", True)])
        self.assertEqual(w.blocks[0].figure["kind"], "clock")

    def test_shared_diagram_stays(self):
        w = self.attach(ws([
            {"type": "diagram", "diagram": BARS},
            {"type": "short_answer", "body": "위 그래프에서 사과는 몇 명인가요?", "answer": "3명"},
            {"type": "short_answer", "body": "그래프에서 가장 많은 것은?", "answer": "배"},
        ]))
        self.assertEqual(blocks_of(w), [("diagram", False), ("short_answer", False), ("short_answer", False)])

    def test_diagram_before_section_stays(self):
        w = self.attach(ws([{"type": "diagram", "diagram": CLOCK}, {"type": "section", "title": "활동"}]))
        self.assertEqual(blocks_of(w), [("diagram", False), ("section", False)])

    def test_question_not_pointing_at_figure_stays(self):
        w = self.attach(ws([{"type": "diagram", "diagram": CLOCK},
                            {"type": "short_answer", "body": "3 + 4는 얼마인가요?", "answer": "7"}]))
        self.assertEqual(blocks_of(w), [("diagram", False), ("short_answer", False)])

    def test_question_with_own_figure_keeps_it(self):
        w = self.attach(ws([{"type": "diagram", "diagram": BARS},
                            {"type": "short_answer", "body": "위 시계를 보세요.", "answer": "3시", "figure": CLOCK}]))
        self.assertEqual(blocks_of(w), [("diagram", False), ("short_answer", True)])
        self.assertEqual(w.blocks[1].figure["kind"], "clock")

    def test_postprocess_attaches(self):
        from worksheet_maker.llm import _postprocess
        w = _postprocess(ws([{"type": "diagram", "diagram": CLOCK},
                             {"type": "short_answer", "body": "위 시계는 몇 시 몇 분인가요?", "answer": "3시 30분"}]), grade=2)
        self.assertEqual(blocks_of(w), [("short_answer", True)])


class FigureChecksTest(unittest.TestCase):
    def test_pointing_at_own_figure_is_not_missing_source(self):
        from worksheet_maker.verify import missing_sources
        w = ws([{"type": "short_answer", "body": "위 그림을 보고 모두 몇 개인지 쓰세요.", "answer": "12",
                 "figure": {"kind": "array", "rows": 3, "cols": 4}}])
        self.assertEqual(missing_sources(w), [])

    def test_own_scene_label_showing_answer_is_caught(self):
        from worksheet_maker.verify import answer_shown
        w = ws([{"type": "fill_blank", "body": "그림을 보고 빈칸에 알맞은 글자를 쓰세요. c[[a]]t",
                 "figure": {"kind": "scene", "emojis": ["🐱"], "labels": ["cat"]}}])
        self.assertEqual([n for n, _ in answer_shown(w)], [1])

    def test_own_base_ten_showing_answer_is_caught(self):
        from worksheet_maker.verify import figure_issues
        w = ws([{"type": "short_answer", "body": "32 + 15는 얼마인가요?", "answer": "47",
                 "figure": {"kind": "base_ten", "hundreds": 0, "tens": 4, "ones": 7}}])
        self.assertTrue(any("정답" in msg for _, msg in figure_issues(w)))

    def test_review_text_shows_figure_under_question(self):
        from worksheet_maker.llm import _review_text
        text, _ = _review_text(ws([{"type": "short_answer", "body": "몇 시인가요?", "answer": "3시 30분", "figure": CLOCK}]))
        lines = text.splitlines()
        q = next(i for i, ln in enumerate(lines) if "몇 시인가요?" in ln)
        fig_line = next(ln for ln in lines[q:] if ln.strip().startswith("그림:"))
        self.assertIn('"kind": "clock"', fig_line)

    def test_quality_counts_figure_inside_question(self):
        from worksheet_maker.quality import measure
        r = measure(ws([{"type": "short_answer", "body": "가", "answer": "1", "figure": CLOCK},
                        {"type": "short_answer", "body": "나", "answer": "2"}]))
        self.assertEqual(r.with_figure, 1)


class ReviseBlockFigureTest(unittest.TestCase):
    def test_revise_shows_figure_and_keeps_it_when_ai_omits(self):
        from unittest import mock
        from worksheet_maker import llm
        seen = {}

        def fake(client, model, prompt, files, schema):
            seen["prompt"] = prompt
            return json.dumps({"type": "short_answer", "title": "", "body": "몇 시 몇 분인가요?", "items": [], "rows": [],
                               "answer": "3시 30분", "solution": "짧은바늘 3과 4 사이", "diagram_json": "", "figure_json": ""}), "m"
        with mock.patch.object(llm, "_generate_with_retry", fake):
            new = llm.revise_block(api_key="test-key", block={"type": "short_answer", "body": "몇 시?", "figure": CLOCK},
                                   instruction="더 쉽게", context={})
        self.assertIn("figure_json", seen["prompt"])
        self.assertEqual(new.figure["kind"], "clock")


class ReviewFixesTest(unittest.TestCase):
    def test_partial_repair_prompt_shows_figure_as_json_string(self):
        from worksheet_maker import partial_repair
        draft = ws([{"type": "short_answer", "body": "다음 시계는 몇 시인가요?", "answer": "3시 30분", "figure": CLOCK},
                    {"type": "diagram", "diagram": BARS}]).model_dump()
        before = json.dumps(draft, ensure_ascii=False, sort_keys=True)
        text = partial_repair.prompt("원래 지시", draft, [], "worksheet")
        self.assertIn('"figure_json": "{', text)
        self.assertIn('"diagram_json": "{', text)
        self.assertNotIn('"figure": {', text)
        self.assertEqual(json.dumps(draft, ensure_ascii=False, sort_keys=True), before)  # 원본 초안은 그대로

    def test_review_rewrites_question_own_figure_not_shared_diagram(self):
        from unittest import mock
        from worksheet_maker import llm
        w = ws([
            {"type": "diagram", "diagram": BARS},
            {"type": "short_answer", "body": "다음 시계는 몇 시 몇 분인가요?", "answer": "3시 30분", "figure": CLOCK},
            {"type": "short_answer", "body": "위 그래프에서 배는 몇 명인가요?", "answer": "5명"},
        ])
        calls = []

        def fake_revise(*, api_key, block, instruction, context, model="m"):
            calls.append((block["type"], instruction))
            return Block.model_validate({k: v for k, v in block.items() if not k.startswith("_")})

        issues = {"issues": [{"num": 1, "problem": "unclear", "note": "그림이 정답을 그대로 보여 줘요", "answer": "", "solution": ""}]}
        with mock.patch.object(llm, "_generate_with_retry", return_value=(json.dumps(issues), "m")), \
             mock.patch.object(llm, "revise_block", fake_revise):
            llm.review_worksheet(api_key="test-key", ws=w, grade=2, subject="수학", limits="")
        self.assertTrue(calls)
        self.assertNotIn("diagram", [t for t, _ in calls])  # 함께 보는 그래프는 건드리지 않는다
        self.assertTrue(any("figure_json" in ins for _, ins in calls))

    def test_figure_question_does_not_say_above(self):
        from worksheet_maker.llm import _attach_figures
        moved = _attach_figures(ws([
            {"type": "diagram", "diagram": BARS},
            {"type": "short_answer", "body": "위의 그래프에서 가장 많은 과일은?", "answer": "배"},
        ]))
        self.assertEqual(moved.blocks[0].body, "다음 그래프에서 가장 많은 과일은?")
        own = _attach_figures(ws([{"type": "short_answer", "body": "위 시계는 몇 시인가요?", "answer": "3시", "figure": CLOCK}]))
        self.assertEqual(own.blocks[0].body, "다음 시계는 몇 시인가요?")
        shared = _attach_figures(ws([
            {"type": "diagram", "diagram": BARS},
            {"type": "short_answer", "body": "위 그래프에서 사과는 몇 명인가요?", "answer": "3명"},
            {"type": "short_answer", "body": "위 그래프에서 배는 몇 명인가요?", "answer": "5명"},
        ]))
        self.assertEqual(shared.blocks[1].body, "위 그래프에서 사과는 몇 명인가요?")  # 따로 둔 자료 그림은 정말 위에 있다

    def test_side_figure_keeps_question_first_line_style(self):
        from pathlib import Path
        css = (Path(__file__).resolve().parent.parent / "worksheet_maker" / "templates" / "worksheet.css").read_text(encoding="utf-8")
        self.assertNotIn(".q-text p:first-child", css)  # 그림 div가 첫 자식이면 첫 줄 굵기·한글 양식 '문제 굵게'가 빠진다
        self.assertIn(".q-text p:first-of-type", css)


class DeferredMinorsTest(unittest.TestCase):
    def setUp(self):
        from worksheet_maker.llm import _attach_figures
        self.attach = _attach_figures

    def test_unrelated_words_do_not_attach(self):
        for body in ("단위를 붙여 답을 쓰세요.", "학교의 위치를 쓰세요."):
            with self.subTest(body):
                w = self.attach(ws([{"type": "diagram", "diagram": CLOCK}, {"type": "short_answer", "body": body, "answer": "1"}]))
                self.assertEqual(blocks_of(w), [("diagram", False), ("short_answer", False)])

    def test_second_question_naming_figure_without_above_keeps_it_shared(self):
        w = self.attach(ws([
            {"type": "diagram", "diagram": BARS},
            {"type": "short_answer", "body": "위 그래프에서 사과는 몇 명인가요?", "answer": "3명"},
            {"type": "short_answer", "body": "그래프에서 두 과일의 차는 몇 명인가요?", "answer": "2명"},
        ]))
        self.assertEqual(blocks_of(w)[0], ("diagram", False))

    def test_two_diagrams_in_a_row_stay_separate(self):
        w = self.attach(ws([
            {"type": "diagram", "diagram": CLOCK},
            {"type": "diagram", "diagram": {"kind": "clock", "hour": 5, "minute": 0}},
            {"type": "short_answer", "body": "위 두 시계의 시각 차이는 몇 시간인가요?", "answer": "1시간 30분"},
        ]))
        self.assertEqual(blocks_of(w), [("diagram", False), ("diagram", False), ("short_answer", False)])

    def test_caption_with_numbers_missing_from_question_stays(self):
        w = self.attach(ws([
            {"type": "diagram", "body": "한 상자에 6개씩 들어 있어요", "diagram": {"kind": "groups", "groups": 4, "per_group": 6}},
            {"type": "short_answer", "body": "위 그림에서 사과는 모두 몇 개인가요?", "answer": "24"},
        ]))
        self.assertEqual(blocks_of(w), [("diagram", False), ("short_answer", False)])

    def test_caption_numbers_already_in_question_can_move(self):
        w = self.attach(ws([
            {"type": "diagram", "body": "4묶음", "diagram": {"kind": "groups", "groups": 4, "per_group": 6}},
            {"type": "short_answer", "body": "위 그림은 6개씩 4묶음입니다. 모두 몇 개인가요?", "answer": "24"},
        ]))
        self.assertEqual(blocks_of(w), [("short_answer", True)])

    def _revise(self, instruction, figure_json=""):
        from unittest import mock
        from worksheet_maker import llm

        def fake(client, model, prompt, files, schema):
            return json.dumps({"type": "short_answer", "title": "", "body": "몇 시인가요?", "items": [], "rows": [],
                               "answer": "3시 30분", "solution": "", "diagram_json": "", "figure_json": figure_json}), "m"
        with mock.patch.object(llm, "_generate_with_retry", fake):
            return llm.revise_block(api_key="test-key", block={"type": "short_answer", "body": "몇 시?", "figure": CLOCK},
                                    instruction=instruction, context={})

    def test_ai_help_can_remove_figure_when_asked(self):
        self.assertEqual(self._revise("그림을 빼 주세요").figure, {})

    def test_ai_help_keeps_figure_when_not_mentioned(self):
        self.assertEqual(self._revise("문제를 더 쉽게").figure["kind"], "clock")

    def test_newer_saved_file_is_flagged(self):
        data = {"app": "hanjang", "version": 99, "theme": Theme().model_dump(),
                "worksheet": {"title": "새 형식", "blocks": []}}
        self.assertTrue(saved.unpack("new.json", json.dumps(data).encode()).newer)
        data["version"] = saved.FORMAT_VERSION
        self.assertFalse(saved.unpack("cur.json", json.dumps(data).encode()).newer)


if __name__ == "__main__":
    unittest.main()


class MeasureFigureIssueTests(unittest.TestCase):
    def check(self, show, answer):
        from worksheet_maker.verify import figure_issues
        w = Worksheet(title='온도', blocks=[Block(type='short_answer', body='다음 온도계가 가리키는 온도는 몇 °C인가요?',
                                                  answer=answer, figure={'kind': 'thermometer', 'value': 25, 'show_reading': show})])
        return [m for _, m in figure_issues(w) if '정답 숫자' in m]

    def test_shown_reading_equal_to_answer(self):
        self.assertTrue(self.check(True, '25 °C'))
        self.assertTrue(self.check(True, '25'))

    def test_hidden_or_different(self):
        self.assertFalse(self.check(False, '25 °C'))
        self.assertFalse(self.check(True, '30 °C'))

    def test_cylinder_too(self):
        from worksheet_maker.verify import figure_issues
        w = Worksheet(title='부피', blocks=[Block(type='short_answer', body='물의 부피는?', answer='60 mL',
                                                  figure={'kind': 'cylinder', 'value': 60, 'show_reading': True})])
        self.assertTrue(any('정답 숫자' in m for _, m in figure_issues(w)))

    def test_negative_temperature(self):
        from worksheet_maker.verify import figure_issues
        w = Worksheet(title='온도', blocks=[Block(type='short_answer', body='온도는?', answer='-5 °C',
                                                  figure={'kind': 'thermometer', 'min': -20, 'max': 20, 'value': -5, 'show_reading': True})])
        self.assertTrue(any('정답 숫자' in m for _, m in figure_issues(w)))


class TalkFigureCheckTests(unittest.TestCase):
    TALK = {'kind': 'dialogue', 'names': ['민수', '지아'], 'texts': ['I like apples.', 'Me too.']}

    def test_dialogue_is_a_source_for_above_dialogue(self):
        from worksheet_maker.verify import missing_sources
        q = {'type': 'short_answer', 'body': '위 대화를 읽고 민수가 좋아하는 것을 쓰세요.', 'answer': '사과'}
        block = ws([{'type': 'diagram', 'body': '대화', 'diagram': self.TALK}, q])
        self.assertEqual(missing_sources(block), [])
        inside = ws([{**q, 'figure': self.TALK}])
        self.assertEqual(missing_sources(inside), [])
        scene = ws([{'type': 'diagram', 'body': '그림', 'diagram': {'kind': 'scene', 'emojis': ['🍎']}}, q])
        self.assertTrue(missing_sources(scene))

    def test_compass_and_seesaw_words_are_not_other_sources(self):
        from worksheet_maker.verify import missing_sources
        compass = ws([{'type': 'short_answer', 'body': '다음 방위표에서 □에 알맞은 방위를 쓰세요.', 'answer': '동',
                       'figure': {'kind': 'compass', 'hide': ['동']}}])
        self.assertEqual(missing_sources(compass), [])
        seesaw = ws([{'type': 'short_answer', 'body': '위 시소에서 더 무거운 쪽은?', 'answer': '왼쪽',
                      'figure': {'kind': 'balance', 'tilt': 'left'}}])
        self.assertEqual(missing_sources(seesaw), [])

    def test_dialogue_comprehension_is_not_answer_shown(self):
        from worksheet_maker.verify import answer_shown
        talk = {'kind': 'dialogue', 'texts': ['What do you like?', 'I like apples.']}
        block = ws([{'type': 'diagram', 'body': '대화', 'diagram': talk},
                    {'type': 'short_answer', 'body': '위 대화에서 Amy가 좋아하는 과일을 영어로 쓰세요.', 'answer': 'apples'}])
        self.assertEqual(answer_shown(block), [])

    def test_dialogue_text_shows_english_answer(self):
        from worksheet_maker.verify import answer_shown
        q = {'type': 'fill_blank', 'body': 'I like a[[pples]].'}
        self.assertEqual([n for n, _ in answer_shown(ws([{**q, 'figure': self.TALK}]))], [1])
        hidden = {**self.TALK, 'hide': [1]}
        self.assertEqual(answer_shown(ws([{**q, 'figure': hidden}])), [])
        block = ws([{'type': 'diagram', 'body': '대화', 'diagram': self.TALK}, q])
        self.assertEqual([n for n, _ in answer_shown(block)], [1])


class CountFigureIssueTests(unittest.TestCase):
    """묶음·배열 그림의 수가 문항의 수와 맞는지 (2026-12 측정 E01: 동그라미 5개 옆에 '6은 2와 4')."""

    def issues(self, blocks):
        from worksheet_maker import verify
        return verify.figure_issues(ws(blocks))

    def test_groups_total_not_in_question_is_flagged(self):
        found = self.issues([
            {"type": "diagram", "diagram": {"kind": "groups", "groups": 5, "per_group": 1, "item": "circle"}},
            {"type": "fill_blank", "body": "6은 2와 [[4]](으)로 가를 수 있어요.", "answer": "4"},
        ])
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][0], 1)
        self.assertIn("그림의 수(5)", found[0][1])

    def test_groups_matching_factors_or_answer_is_not_flagged(self):
        self.assertEqual(self.issues([
            {"type": "short_answer", "body": "사탕이 4개씩 3묶음 있어요. 모두 몇 개인가요?", "answer": "12개",
             "figure": {"kind": "groups", "groups": 3, "per_group": 4}},
        ]), [])
        self.assertEqual(self.issues([
            {"type": "short_answer", "body": "모두 몇 개인지 쓰세요.", "answer": "6",
             "figure": {"kind": "groups", "groups": 2, "per_group": 3}},
        ]), [])

    def test_array_total_checked_in_question_figure(self):
        found = self.issues([
            {"type": "short_answer", "body": "의자가 모두 몇 개인가요?", "answer": "12개",
             "figure": {"kind": "array", "rows": 3, "cols": 5}},
        ])
        self.assertEqual(len(found), 1)
        self.assertIn("그림의 수(15)", found[0][1])

    def test_figure_without_numbers_in_question_is_skipped(self):
        self.assertEqual(self.issues([
            {"type": "short_answer", "body": "묶음은 몇 개인지 세어 보세요.", "answer": "",
             "figure": {"kind": "groups", "groups": 3, "per_group": 2}},
        ]), [])


class FigureQualityChecksTests(unittest.TestCase):
    """2026-12-19 4단계 측정에서 직접 읽어 찾은 틀린 그림들."""

    def issues(self, blocks):
        from worksheet_maker import verify
        return [m for _, m in verify.figure_issues(ws(blocks))]

    def test_groups_used_for_unequal_addition_is_flagged(self):
        found = self.issues([{"type": "essay", "body": "사과 2개와 사과 5개를 합쳤을 때 전체 사과가 7개가 되는 이유를 말해 보세요.",
                              "answer": "2와 5를 모으면 7", "figure": {"kind": "groups", "groups": 2, "per_group": 5}}])
        self.assertTrue(any("같은 수씩" in m for m in found))

    def test_groups_with_equal_group_words_is_not_flagged(self):
        self.assertEqual(self.issues([{"type": "short_answer", "body": "5개씩 2묶음이면 모두 몇 개인지 쓰세요.", "answer": "",
                                       "figure": {"kind": "groups", "groups": 2, "per_group": 5}}]), [])

    def test_base_ten_reading_question_with_other_number_is_flagged(self):
        found = self.issues([{"type": "multiple_choice", "body": "다음 수 모형이 나타내는 수는 얼마인가요?",
                              "items": ["3520000", "352000", "3502000", "3250000"], "answer": "① 3520000",
                              "figure": {"kind": "base_ten", "hundreds": 3, "tens": 5, "ones": 2}}])
        self.assertTrue(any("수 모형 그림의 수(352)" in m for m in found))
        self.assertEqual(self.issues([{"type": "multiple_choice", "body": "다음 수 모형이 나타내는 수는 얼마인가요?",
                                       "items": ["352", "325", "235"], "answer": "① 352",
                                       "figure": {"kind": "base_ten", "hundreds": 3, "tens": 5, "ones": 2}}]), [])

    def test_number_line_answer_outside_range_is_flagged(self):
        found = self.issues([{"type": "fill_blank", "body": "규칙에 따라 빈칸에 알맞은 수를 써 보세요. 10000, 20000, [[30000]], 40000",
                              "answer": "30000", "figure": {"kind": "number_line", "start": 10000, "end": 10100, "step": 100}}])
        self.assertTrue(any("수직선" in m for m in found))
        self.assertEqual(self.issues([{"type": "short_answer", "body": "34를 십의 자리에서 버림하면?", "answer": "30",
                                       "figure": {"kind": "number_line", "start": 0, "end": 50, "step": 10, "marks": [34]}}]), [])

    def test_korean_answer_on_scene_label_is_flagged(self):
        blank = self.issues([{"type": "fill_blank", "body": "신분증을 확인하고 [[투표용지]]를 받았습니다.", "answer": "투표용지",
                              "figure": {"kind": "scene", "emojis": ["🗳️", "📃"], "labels": ["투표함", "투표용지"]}}])
        self.assertTrue(any("투표용지" in m and "이름표" in m for m in blank))
        short = self.issues([{"type": "short_answer", "body": "조개 화석이 나온 곳은 옛날에 어떤 곳이었는지 쓰세요.", "answer": "바다",
                              "figure": {"kind": "scene", "emojis": ["🐚", "🌊"], "labels": ["조개 화석", "옛 바다"]}}])
        self.assertTrue(any("바다" in m for m in short))

    def test_map_labels_are_data_not_leak(self):
        self.assertEqual(self.issues([{"type": "short_answer", "body": "다음 지도에서 가줄 3열에 있는 곳을 쓰세요.", "answer": "중앙도서관",
                                       "figure": {"kind": "map_grid", "rows": 3, "cols": 3, "labels": ["중앙도서관"],
                                                  "emojis": ["🏫"], "at_rows": [1], "at_cols": [3]}}]), [])


class DecorativeFigureTests(unittest.TestCase):
    def test_labeled_single_cards_are_decorative(self):
        from worksheet_maker.quality import is_decorative
        self.assertTrue(is_decorative({"kind": "scene", "emojis": ["🥚", "🧪"], "labels": ["달걀 껍데기", "식초"], "counts": [1, 1]}))
        self.assertFalse(is_decorative({"kind": "scene", "emojis": ["🌹", "🌼"], "labels": ["빨간 꽃", "파란 꽃"], "counts": [3, 4]}))
        self.assertFalse(is_decorative({"kind": "scene", "emojis": ["🐶"]}))  # 이름표 없는 낱말 카드
        self.assertFalse(is_decorative({"kind": "clock", "hour": 3, "minute": 0}))

    def test_decorative_figures_counted_in_measure(self):
        from worksheet_maker.quality import measure
        r = measure(ws([{"type": "short_answer", "body": "가", "answer": "1",
                         "figure": {"kind": "scene", "emojis": ["🎀"], "labels": ["리본"], "counts": [1]}},
                        {"type": "short_answer", "body": "나", "answer": "2", "figure": CLOCK}]))
        self.assertEqual((r.with_figure, r.decorative_figures), (2, 1))


class FigureQualityChecks2Tests(unittest.TestCase):
    """2026-12-20 다시 잰 학습지에서 직접 읽어 찾았지만 프로그램이 놓친 틀린 그림들."""

    def issues(self, blocks):
        from worksheet_maker import verify
        return [m for _, m in verify.figure_issues(ws(blocks))]

    def test_groups_showing_division_answer_is_flagged(self):  # E05: 12개를 4모둠에 → 그림이 3개씩 4묶음
        found = self.issues([{"type": "short_answer", "body": "축구공 12개를 4개 모둠에 똑같이 나누어 줄 때, 한 모둠이 받는 축구공은 몇 개입니까?",
                              "answer": "3개", "figure": {"kind": "groups", "groups": 4, "per_group": 3}}])
        self.assertTrue(any("정답(3)" in m for m in found))
        found = self.issues([{"type": "short_answer", "body": "사탕 12개를 3개씩 묶으면 몇 묶음이 됩니까?",
                              "answer": "4묶음", "figure": {"kind": "groups", "groups": 4, "per_group": 3}}])
        self.assertTrue(any("정답(4)" in m for m in found))

    def test_groups_for_multiplication_total_is_not_flagged(self):
        self.assertEqual(self.issues([{"type": "short_answer", "body": "3개씩 4묶음이면 모두 몇 개입니까?", "answer": "12개",
                                       "figure": {"kind": "groups", "groups": 4, "per_group": 3}}]), [])

    def test_group_count_matched_only_in_solution_is_flagged(self):  # E20: 34개를 10개씩 담을 상자 → 그림은 10개씩 3상자
        found = self.issues([{"type": "short_answer", "answer": "4개",
                              "body": "상자 1개에는 화석이 10개씩 들어갑니다. 화석 34개를 모두 담으려면 상자는 최소 몇 개가 필요한지 올림을 활용하여 구해 보세요.",
                              "solution": "34를 올림하면 40이므로 10개씩 3상자에 30개, 남은 4개를 담을 상자 1개가 더 필요합니다.",
                              "figure": {"kind": "groups", "groups": 3, "per_group": 10}}])
        self.assertTrue(any("그림의 수(30)" in m for m in found))

    def test_scene_count_differs_from_label_number(self):  # E11: 이름표 '물건 13개', 그린 수 10
        found = self.issues([{"type": "short_answer", "body": "물건 13개를 상자에 10개씩 담으면 상자는 몇 개 필요한가요?", "answer": "2",
                              "figure": {"kind": "scene", "emojis": ["📦", "🍎"], "labels": ["상자", "물건 13개"], "counts": [1, 12]}}])
        self.assertTrue(any("물건 13개" in m for m in found))
        self.assertEqual(self.issues([{"type": "short_answer", "body": "사과 3개와 사과 4개를 모으면 모두 몇 개인가요?", "answer": "7",
                                       "figure": {"kind": "scene", "emojis": ["🍎", "🍎"], "labels": ["사과 3개", "사과 4개"],
                                                  "counts": [3, 4]}}]), [])

    def test_scene_can_draw_up_to_twenty(self):
        spec = diagrams.normalize({"kind": "scene", "emojis": ["🍎"], "labels": ["물건 13개"], "counts": [13]})
        self.assertEqual(spec["counts"], [13])
        self.assertEqual(str(diagrams.render_svg(spec)).count("🍎"), 13)

    def test_empty_map_grid_is_flagged(self):  # E19: 장소가 하나도 없는 지도로 위치를 물음
        found = self.issues([{"type": "multiple_choice", "body": "다음 지도와 방위표를 보고 나래시의 위치를 바르게 설명한 것을 고르세요.",
                              "items": ["가람시의 남쪽", "지도 중앙"], "answer": "② 지도 중앙",
                              "figure": {"kind": "map_grid", "rows": 3, "cols": 3, "emojis": [], "labels": [], "compass": True}}])
        self.assertTrue(any("지도" in m and "장소" in m for m in found))

    def test_english_word_card_is_not_decorative(self):  # E14: 🍎 '사과' → apple 은 풀이에 쓰이는 낱말 카드
        from worksheet_maker.quality import measure
        r = measure(ws([{"type": "short_answer", "body": "다음 그림의 과일 이름을 영어로 써 보세요.", "answer": "apple",
                         "figure": {"kind": "scene", "emojis": ["🍎"], "labels": ["사과"], "counts": [1]}}]))
        self.assertEqual((r.with_figure, r.decorative_figures), (1, 0))

    def test_map_grid_keeps_places_without_emojis(self):  # 이모지를 빼먹었다고 이름·위치가 있는 장소를 모두 버리지 않는다
        spec = diagrams.normalize({"kind": "map_grid", "rows": 3, "cols": 3, "labels": ["시장", "학교"],
                                   "at_rows": [3, 1], "at_cols": [3, 2]})
        self.assertEqual(spec["labels"], ["시장", "학교"])
        self.assertIn("시장", str(diagrams.render_svg(spec)))

    def test_number_line_can_span_large_numbers(self):  # 30000~40000을 30000~30100으로 자르던 문제
        spec = diagrams.normalize({"kind": "number_line", "start": 30000, "end": 40000, "step": 1000})
        self.assertEqual((spec["start"], spec["end"], spec["step"]), (30000, 40000, 1000))
        self.assertIn("35000", str(diagrams.render_svg(spec)))
        wide = diagrams.normalize({"kind": "number_line", "start": 0, "end": 100000, "step": 10})  # 눈금이 수천 개가 되지 않게
        self.assertLessEqual(str(diagrams.render_svg(wide)).count("<line"), 120)
        small = diagrams.normalize({"kind": "number_line", "start": 0, "end": 20, "step": 5})
        self.assertEqual((small["start"], small["end"], small["step"]), (0, 20, 5))

    def test_groups_showing_quotient_in_choice_answer_is_flagged(self):  # E05: 정답 보기 '24 ÷ 4 = 6', 그림 6개씩 4묶음
        found = self.issues([{"type": "multiple_choice", "body": "축구공 24개를 똑같이 4상자에 나누어 담을 때 알맞은 나눗셈식은?",
                              "items": ["24 ÷ 4 = 5", "24 ÷ 4 = 6", "24 × 4 = 96"], "answer": "② 24 ÷ 4 = 6",
                              "figure": {"kind": "groups", "groups": 4, "per_group": 6}}])
        self.assertTrue(any("정답(6)" in m for m in found))

    def test_scene_count_unrelated_to_question_numbers(self):  # E11: 사탕 34개 문제에 사탕 5개 그림
        found = self.issues([{"type": "multiple_choice", "body": "사탕 34개를 10개씩 봉지에 담을 때 필요한 봉지는 모두 몇 개인지 골라 보세요.",
                              "items": ["2개", "3개", "4개"], "answer": "③ 4개",
                              "figure": {"kind": "scene", "emojis": ["🍬", "🛍️"], "labels": ["사탕", "봉지"], "counts": [5, 1]}}])
        self.assertTrue(any("그린 수(5)" in m for m in found))
        self.assertEqual(self.issues([{"type": "short_answer", "body": "그림을 보고 사과는 모두 몇 개인지 써 보세요.", "answer": "7개",
                                       "figure": {"kind": "scene", "emojis": ["🍎", "🍎"], "labels": ["", ""], "counts": [3, 4]}}]), [])

    def test_base_ten_for_big_number_says_to_remove_it(self):  # E19: 352400을 묻는데 수 모형 400
        found = self.issues([{"type": "short_answer", "body": "십만 모형 3개, 만 모형 5개, 천 모형 2개, 백 모형 4개일 때 수를 숫자로 쓰세요.",
                              "answer": "352400", "figure": {"kind": "base_ten", "hundreds": 4, "tens": 0, "ones": 0}}])
        self.assertTrue(any("999" in m for m in found))

    def test_choice_answer_given_only_as_circled_number(self):  # 탐구형 검토 때 정답은 '③'뿐 — 보기의 식을 읽는다
        found = self.issues([{"type": "multiple_choice", "body": "24명을 4개 모둠으로 똑같이 나눌 때 알맞은 식은?",
                              "items": ["24 + 4 = 28", "24 - 4 = 20", "24 ÷ 4 = 6"], "answer": "③",
                              "figure": {"kind": "groups", "groups": 4, "per_group": 6}}])
        self.assertTrue(any("정답(6)" in m for m in found))

    def test_base_ten_with_rounding_question_is_not_flagged(self):  # E11 재측정: 432를 올림 → 500 (432는 그림에만 있다)
        self.assertEqual(self.issues([{"type": "multiple_choice", "body": "다음 수 모형이 나타내는 수를 올림하여 백의 자리까지 나타낸 것은?",
                                       "items": ["400", "430", "440", "500"], "answer": "④ 500",
                                       "figure": {"kind": "base_ten", "hundreds": 4, "tens": 3, "ones": 2}}]), [])

    def test_scene_counts_ignore_question_number_in_title(self):  # E20 재측정: 과학 문제의 모래 3·퇴적물 2 그림
        self.assertEqual(self.issues([{"type": "multiple_choice", "title": "1", "answer": "② 화석",
                                       "body": "다음 그림의 지층 모형에서 볼 수 있듯이, 생물의 몸이 파묻혀 만들어지는 이것은 무엇인가?",
                                       "items": ["마그마", "화석", "대리암"],
                                       "figure": {"kind": "scene", "emojis": ["🏖️", "🦴", "🧱"], "labels": ["모래", "뼈", "퇴적물"],
                                                  "counts": [3, 1, 2]}}]), [])

    def test_dialogue_blank_token_hides_bubble_and_fixes_zero_based_hide(self):
        # E14 2번: ['Hello!', '[[blank]]!']에 hide=[1]로 0-based 실수가 섞여도 첫 대사는 보이고 둘째가 빈 말풍선
        spec = diagrams.normalize({"kind": "dialogue", "texts": ["Hello!", "[[blank]]!"],
                                   "names": ["민수", "지영"], "emojis": ["🧒", "👧"], "hide": [1]})
        self.assertEqual(spec["hide"], [2])
        svg = str(diagrams.render_svg(spec))
        self.assertIn("Hello!", svg)
        self.assertNotIn("blank", svg.lower())
        # 문장 일부에만 [[...]]가 있는 경우 밑줄 빈칸으로 치환
        inline_spec = diagrams.normalize({"kind": "dialogue", "texts": ["Hi!", "My name is [[Minji]]."], "hide": []})
        inline_svg = str(diagrams.render_svg(inline_spec))
        self.assertIn("______", inline_svg)
        self.assertNotIn("Minji", inline_svg)

    def test_scene_leaked_answer_label_is_auto_masked(self):
        from worksheet_maker import verify
        from worksheet_maker.render import render
        # E14 3번: 'pencil'의 뜻 [[연필]]에 ✏️/'연필' 카드 → 이름표 자동 숨김
        w = ws([{"type": "fill_blank", "body": "필기구를 나타내는 영어 단어 'pencil'의 우리말 뜻은 [[연필]]이에요.",
                 "answer": "연필", "figure": {"kind": "scene", "emojis": ["✏️"], "labels": ["연필"], "counts": [1]}}])
        # render는 원본을 건드리지 않고 출력 HTML에서만 정답 이름표를 숨긴다
        html = render(w, show_answers=False)
        self.assertEqual(w.blocks[0].figure["labels"], ["연필"])
        self.assertIn("✏️", html)
        self.assertNotIn(">연필<", html)
        # verify.mask_scene_answer_labels 호출 후에는 figure_issues도 0건
        self.assertEqual(verify.mask_scene_answer_labels(w), 1)
        self.assertEqual(w.blocks[0].figure["labels"], [""])
        self.assertEqual(verify.figure_issues(w), [])
        # 반대로 🍎 '사과' → apple 은 정답(영어)이 이름표(한글)에 없으므로 보존
        w_keep = ws([{"type": "short_answer", "body": "그림의 과일을 영어로 쓰세요.", "answer": "apple",
                      "figure": {"kind": "scene", "emojis": ["🍎"], "labels": ["사과"], "counts": [1]}}])
        self.assertEqual(verify.mask_scene_answer_labels(w_keep), 0)
        self.assertEqual(w_keep.blocks[0].figure["labels"], ["사과"])
