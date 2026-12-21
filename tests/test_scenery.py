"""첫 쪽 주제 그림: AI는 이름만 고르고, 프로그램이 그리고 정답 힌트를 거른다."""
import json
import re
import unittest
from pathlib import Path

from worksheet_maker import activity, partial_repair, scenery
from worksheet_maker.illustration import Decoration
from worksheet_maker.render import render
from worksheet_maker.saved import unpack
from worksheet_maker.schema import Block, Worksheet, response_schema
from worksheet_maker.theme import Theme

PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def sheet(**kw):
    base = dict(subject="국어", title="숲속 이야기", scene="숲속", art=["토끼", "곰"],
                blocks=[Block(type="short_answer", body="누가 나왔나요?", answer="다람쥐")])
    return Worksheet(**{**base, **kw})


class CatalogTests(unittest.TestCase):
    def test_every_item_has_a_safe_picture(self):
        pictures = json.loads(scenery.PICTURES.read_text(encoding="utf-8"))
        self.assertEqual(set(scenery.ITEMS), set(pictures))
        for name, svg in pictures.items():
            self.assertNotRegex(svg, r"(?i)<script|<foreignObject|<image|<style|\bon\w+=|https?:|data:|<!", name)

    def test_scenes_use_known_items(self):
        for name, scene in scenery.SCENES.items():
            self.assertGreaterEqual(len(scene.pool), 5, name)
            self.assertLessEqual({*scene.pool, *(b[0] for b in scene.back)}, set(scenery.ITEMS), name)

    def test_license_is_shipped(self):
        self.assertIn("MIT License", (scenery.PICTURES.parent / "LICENSE-fluent-emoji.txt").read_text())


class ChoiceTests(unittest.TestCase):
    def test_schema_asks_for_names_only(self):
        for schema in (response_schema(), activity.response_schema()):
            self.assertEqual(schema["properties"]["scene"]["enum"], list(scenery.SCENES))
            self.assertIn("scene", schema["required"])
            self.assertIn("art", schema["required"])

    def test_repair_does_not_touch_pictures(self):
        for mode in ("worksheet", "activity"):
            header = partial_repair.schema(mode)["properties"]["header"]["properties"]
            self.assertFalse({"scene", "art"} & set(header))

    def test_unknown_names_are_dropped(self):
        ws = sheet(scene="<b>용암", art=["토끼", "없는 그림", "토끼", 3])
        self.assertEqual((ws.scene, ws.art), ("", ["토끼"]))

    def test_fill_keeps_ai_choice_and_completes_missing(self):
        ws = scenery.fill(sheet())
        self.assertEqual((ws.scene, ws.art), ("숲속", ["토끼", "곰"]))
        ws = scenery.fill(sheet(scene="", art=[], title="우리 반 축구 대회", subject="수학"))
        self.assertEqual(ws.scene, "운동장")
        self.assertIn("축구공", ws.art)

    def test_fill_without_topic_uses_subject_default(self):
        ws = scenery.fill(Worksheet(subject="과학", title="정리"))
        self.assertEqual(ws.scene, "실험실")
        self.assertGreaterEqual(len(ws.art), 3)

    def test_test_sheet_has_no_picture(self):
        self.assertEqual(scenery.fill(sheet(kind="test")).scene, "")

    def test_other_pictures_differ(self):
        ws = sheet()
        self.assertNotEqual(set(scenery.another(ws)), set(ws.art))


class AnswerHintTests(unittest.TestCase):
    def names(self, **kw):
        return scenery.visible(sheet(**kw))

    def test_answer_and_choices_are_hidden(self):
        self.assertNotIn("토끼", self.names(blocks=[Block(type="short_answer", body="누구?", answer="토끼입니다")]))
        self.assertNotIn("토끼", self.names(blocks=[Block(type="fill_blank", body="숲에 [[토끼]]가 산다")]))
        self.assertNotIn("곰", self.names(blocks=[Block(type="multiple_choice", body="?", items=["토끼", "곰이 왔다"], answer="①")]))
        self.assertIn("곰", self.names())

    def test_topic_in_title_is_not_a_hint(self):
        blocks = [Block(type="essay", body="알 수 있는 것은?", answer="공룡이 살았다")]
        self.assertIn("공룡", self.names(title="공룡 화석 탐구", art=["공룡"], blocks=blocks))
        self.assertNotIn("공룡", self.names(title="화석 탐구", art=["공룡"], blocks=blocks))

    def test_english_words_in_questions_are_hidden(self):
        blocks = [Block(type="fill_blank", body="r[[a]]bbit 철자를 채워 보세요")]
        self.assertEqual(self.names(subject="영어", blocks=blocks), ["곰"])
        blocks = [Block(type="short_answer", body="'곰'을 영어로 써 보세요", answer="bear")]
        self.assertEqual(self.names(subject="영어", blocks=blocks), ["토끼"])

    def test_hidden_pictures_are_replaced(self):
        ws = sheet(art=["토끼", "곰", "여우"], blocks=[Block(type="short_answer", body="?", answer="토끼와 곰")])
        drawn = scenery.drawn(ws)
        self.assertEqual((drawn[0], len(drawn)), ("여우", 3))
        self.assertFalse({"토끼", "곰"} & set(drawn))
        self.assertEqual(scenery.drawn(sheet(art=["곰"])), ["곰"])  # 하나만 고르면 하나만

    def test_counting_sheet_shows_background_only(self):
        blocks = [Block(type="short_answer", body="그림을 보고 모두 몇 마리인지 세어 보세요", answer="5")]
        self.assertEqual(scenery.drawn(sheet(subject="수학", blocks=blocks)), [])


class RenderTests(unittest.TestCase):
    def test_strip_and_mini_are_drawn(self):
        html = render(sheet())
        self.assertIn('class="art-strip"', html)
        self.assertIn('class="art-mini"', html)
        self.assertIn("Fluent Emoji", html)

    def test_ids_do_not_collide(self):
        ws = sheet(scene="들판", art=list(scenery.ITEMS)[:5])
        ids = re.findall(r'\bid="(ar\d[^"]*)"', render(ws))
        self.assertEqual(len(ids), len(set(ids)))

    def test_not_drawn_where_it_does_not_belong(self):
        for html in (render(sheet(scene="")), render(sheet(kind="test")), render(sheet(), thumbnail=True),
                     render(sheet(), decoration=Decoration(image=PNG)), render(sheet(), theme=Theme(style="classic"))):
            self.assertNotIn('<svg class="art-strip"', html)
            self.assertNotIn('class="art-mini"', html)

    def test_saved_file_keeps_choice(self):
        saved = unpack("a.html", render(sheet()).encode())
        self.assertEqual((saved.worksheet.scene, saved.worksheet.art), ("숲속", ["토끼", "곰"]))

    def test_old_file_without_choice_stays_the_same(self):
        self.assertEqual(Worksheet.model_validate({"title": "예전"}).scene, "")


if __name__ == "__main__":
    unittest.main()
