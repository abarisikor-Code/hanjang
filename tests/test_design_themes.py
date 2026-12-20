"""5단계 컬러 디자인 3종(교과서 모던·따뜻한 교실·시원한 스트라이프), 팔레트, [[빈칸]] 렌더링 검사."""

from __future__ import annotations

import json
import unittest

from worksheet_maker import diagrams, saved
from worksheet_maker.illustration import Decoration
from worksheet_maker.render import render
from worksheet_maker.schema import Block, Worksheet
from worksheet_maker.theme import ACTIVE_PRESETS, Theme, exam_theme, list_themes, resolve_palette


class DesignThemeTests(unittest.TestCase):
    def test_default_is_modern_and_all_three_presets_exist(self):
        default = Theme()
        self.assertEqual(default.name, "기본")
        self.assertEqual(default.style, "modern")
        self.assertEqual(default.palette, "auto")

        by_name = {t.name: t for t in list_themes()}
        self.assertEqual(ACTIVE_PRESETS, ("기본", "따뜻한 교실", "시원한 스트라이프"))
        self.assertEqual(by_name["기본"].style, "modern")
        self.assertEqual(by_name["따뜻한 교실"].style, "classroom")
        self.assertEqual(by_name["시원한 스트라이프"].style, "stripe")

        exam = exam_theme()
        self.assertEqual(exam.style, "stripe")
        self.assertEqual(exam.palette, "navy")

    def test_auto_palette_matches_subject_and_kind(self):
        self.assertEqual(resolve_palette("auto", "수학", "standard"), "blue")
        self.assertEqual(resolve_palette("auto", "과학", "standard"), "teal")
        self.assertEqual(resolve_palette("auto", "국어", "standard"), "coral")
        self.assertEqual(resolve_palette("auto", "사회", "inquiry"), "amber")
        self.assertEqual(resolve_palette("auto", "영어", "drill"), "indigo")
        self.assertEqual(resolve_palette("auto", "수학", "test"), "navy")
        # 사용자가 직접 고른 색은 과목보다 우선한다
        self.assertEqual(resolve_palette("coral", "과학", "standard"), "coral")
        self.assertEqual(resolve_palette("mono", "수학", "standard"), "mono")

    def test_render_outputs_style_and_palette_classes_and_vars(self):
        ws = Worksheet(
            subject="과학", title="무게 비교",
            blocks=[Block(type="short_answer", body="무게 단위 [[kg]]을 쓰세요.", answer="kg")],
        )
        for style, pal, expected_pal in [
            ("modern", "auto", "pal-teal"),
            ("classroom", "coral", "pal-coral"),
            ("stripe", "mono", "pal-mono"),
            ("classic", "mono", "pal-mono"),
        ]:
            html = render(ws, theme=Theme(style=style, palette=pal))
            self.assertIn(f"st-{style}", html)
            self.assertIn(expected_pal, html)
            self.assertIn("--c-main:", html)
            # 단답형 본문의 [[kg]]가 정답 그대로 노출되지 않고 빈칸으로 바뀌어야 한다
            self.assertNotIn("[[kg]]", html.split('id="hanjang-data"')[0])
            self.assertIn('class="blank"', html)

    def test_diagram_uses_color_emoji_priority_and_frame_class(self):
        svg = str(diagrams.render_svg({"kind": "scene", "emojis": ["🍎"], "labels": ["사과"], "counts": [3]}))
        self.assertIn('class="dg-frame"', svg)
        self.assertIn('class="dg-emoji"', svg)
        self.assertIn("Apple Color Emoji", svg)
        # 복합 이모지 변형 선택자(U+FE0F)가 지워지지 않고 유지된다
        svg_park = str(diagrams.render_svg({"kind": "scene", "emojis": ["🏞️"], "labels": ["공원"], "counts": [1]}))
        self.assertIn("🏞️", svg_park)

    def test_old_saved_theme_without_style_field_still_loads(self):
        ws = Worksheet(title="예전 학습지", blocks=[Block(type="short_answer", body="1+1?", answer="2")])
        html = render(ws, theme=Theme(name="따뜻한 교실", style="classroom", palette="coral"))
        unpacked = saved.unpack("saved.html", html.encode("utf-8"))
        self.assertIsNotNone(unpacked)
        self.assertEqual(unpacked.theme.style, "classroom")
        self.assertEqual(unpacked.theme.palette, "coral")

        # 예전 형식(style·palette 키 없음)도 오류 없이 기본값으로 복원된다
        old_theme = Theme().model_dump()
        old_theme.pop("style")
        old_theme.pop("palette")
        restored = Theme.model_validate(old_theme)
        self.assertEqual(restored.style, "modern")
        self.assertEqual(restored.palette, "auto")

    def test_illustration_decoration_keeps_illustrated_class_isolated(self):
        ws = Worksheet(title="꾸민 학습지", blocks=[Block(type="short_answer", body="1+1?", answer="2")])
        dec = Decoration(image="data:image/png;base64,iVBORw0KGgo=", palette="forest")
        html = render(ws, theme=Theme(), decoration=dec)
        self.assertIn('class="sheet illustrated"', html)
        self.assertIn("art-forest", html)

    def test_build_portable_includes_all_active_themes(self):
        from tools import build_portable
        for name in ACTIVE_PRESETS:
            if name != "기본":
                self.assertIn(name, build_portable.PRESET_THEMES)
        self.assertIn("시험지형", build_portable.PRESET_THEMES)

    def test_form_pages_inherit_modern_styles_and_keep_leading_figure(self):
        from worksheet_maker import docform, forms
        tiny_png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        ws = Worksheet(title="양식 시험", blocks=[
            Block(type="diagram", body="지도", diagram={"kind": "map_grid", "rows": 2, "cols": 2, "labels": ["학교"], "emojis": ["🏫"], "at_rows": [1], "at_cols": [1]}),
            Block(type="short_answer", body="학교 위치는?", answer="가1"),
        ])
        reg_form = forms.Form(name="칸양식", pages=[forms.FormPage(
            image=tiny_png, width=100, height=140,
            regions=[forms.Region(kind="content", box=[100, 50, 900, 950])],
        )])
        html = render(ws, theme=Theme(style="modern", palette="teal"), form=reg_form)
        self.assertIn(".form-box:not(.df)", html)
        self.assertIn('last.matches("figure.figure")', html)
        # 한글·PDF 양식(.df)은 .form-box.df 클래스를 유지해 자체 DocStyle을 따른다
        df_form = forms.Form(name="그림양식", doc=docform.DocForm(
            img=docform.ImgSource(image=tiny_png, width=100, height=140),
        ))
        html_df = render(ws, theme=Theme(style="modern", palette="teal"), form=df_form)
        self.assertIn("form-box df ", html_df)

    def test_drill_cols_never_overflow_and_match_grade_font(self):
        from worksheet_maker.render import _drill_cols
        # E02 (1~2학년 13pt): 두 자리 덧셈·뺄셈은 4열이 되면 카드 밖으로 삐져나가므로 2열로 통일
        add_items = ["24 + 13 = [[37]]", "67 + 45 = [[112]]", "78 + 49 = [[127]]"]
        sub_items = ["48 - 15 = [[33]]", "71 - 36 = [[35]]", "90 - 54 = [[36]]"]
        self.assertEqual(_drill_cols(add_items, font_pt=13.0), 2)
        self.assertEqual(_drill_cols(sub_items, font_pt=13.0), 2)
        # E07 (3~4학년 12pt): 4열이면 삐져나가므로 2~3열
        en_items = ["사과 → [[a]]", "고양이 → [[c]]", "책상 → [[d]]"]
        self.assertLessEqual(_drill_cols(en_items, font_pt=12.0), 3)
        ws = Worksheet(title="연습", kind="drill", blocks=[Block(type="drill", title="계산", items=sub_items)])
        html = render(ws, theme=Theme(style="modern"), level="lower")
        self.assertIn('style="--cols: 2"', html)
        self.assertIn("minmax(0, 1fr)", html)


if __name__ == "__main__":
    unittest.main()
