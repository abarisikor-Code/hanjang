"""작은 꾸미기 3가지 (2026-12-20 선생님이 시안에서 고름): A 칭찬 도장 자리 · B 별점 스스로 점검 · C 응원 한마디.
모양은 worksheet.css의 새 꾸밈(modern·classroom·stripe)에서만 보이고, 예전 단색 틀(classic)은 그대로다."""

import re
import unittest
from pathlib import Path

from worksheet_maker.render import render
from worksheet_maker.schema import Worksheet
from worksheet_maker.theme import Theme

CSS = (Path(__file__).resolve().parents[1] / "worksheet_maker" / "templates" / "worksheet.css").read_text()
NEW = ":is(.st-modern, .st-classroom, .st-stripe)"


def sheet(kind="standard"):
    return Worksheet.model_validate({"title": "큰 수", "kind": kind, "blocks": [
        {"type": "short_answer", "body": "350000을 읽어 보세요.", "answer": "삼십오만"},
        {"type": "reflection", "title": "스스로 점검", "items": ["큰 수를 읽을 수 있어요."]},
    ]})


def html(kind="standard", **kw):
    return str(render(sheet(kind), theme=Theme(), show_print_button=False, **kw))


class StampTests(unittest.TestCase):
    def test_stamp_spot_in_header_except_test(self):
        self.assertIn('class="ws-stamp"', html())
        self.assertNotIn('class="ws-stamp"', html("test"))  # 평가는 점수 칸이 있다

    def test_stamp_shown_only_for_new_styles(self):
        self.assertRegex(CSS, r"(?m)^\.ws-stamp \{[^}]*display: none")
        self.assertIn(f"{NEW} .sheet:not(.illustrated) .ws-header.has-stamp", CSS)


class StarCheckTests(unittest.TestCase):
    def test_reflection_has_star_column_and_old_columns(self):
        out = html()
        self.assertIn("rf-star", out)
        self.assertIn("☆☆☆", out)
        self.assertIn("잘함", out)  # 예전 꾸밈(classic)·한글 양식은 세 칸 그대로

    def test_star_column_swapped_by_css(self):
        self.assertRegex(CSS, r"(?m)^\.check-table \.rf-star \{[^}]*display: none")
        self.assertIn(f"{NEW} :is(.sheet:not(.illustrated), .form-box:not(.df)) .check-table .rf-lv", CSS)


class CheerTests(unittest.TestCase):
    def test_cheer_line_is_last_in_body(self):
        out = html()
        body = out[out.index('<div class="ws-body">'):]
        self.assertIn('class="ws-cheer"', body)
        self.assertLess(body.index("reflection"), body.index('class="ws-cheer"'))

    def test_cheer_not_in_answer_sheet_or_saved_editor_blocks(self):
        out = html(show_answers=True)
        self.assertEqual(out.count('class="ws-cheer"'), 1)

    def test_pagination_keeps_cheer_with_previous_block(self):
        # 응원 한마디만 홀로 새 쪽으로 넘어가 종이를 낭비하지 않게, 쪽 나누기는 앞 블록에 붙여 잰다
        self.assertIn('classList.contains("ws-cheer")', html())

    def test_cheer_spans_both_columns_in_test(self):
        self.assertRegex(CSS, r"\.ws-cheer \{[^}]*column-span: all")


if __name__ == "__main__":
    unittest.main()
