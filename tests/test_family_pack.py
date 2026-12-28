"""실제 자료나 키를 사용하지 않는 가족 활동·사진 판독 검사."""
import io
import json
import re
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest
from http_compat import httpx, patch_send
from worksheet_maker import daily_mix, family, llm, photo_check as photo, verify
from worksheet_maker.schema import Block, Worksheet


def picture():
    output = io.BytesIO()
    im = Image.new("RGB", (100, 110), "white")
    exif = im.getexif()
    exif[315] = "sample-author"
    im.save(output, "JPEG", exif=exif)
    return output.getvalue()


def row(label, answer, status="clear"):
    return dict(id=label, read=answer, status=status, reason="일의 자리를 확인해 보세요.")


class FamilyTests(unittest.TestCase):
    def test_all_arcades(self):
        for grade in range(1, 7):
            topics = family.arcade_topics(grade)
            self.assertEqual(family.TABLE in topics, grade >= 2)
            self.assertEqual(family.ENGLISH[0] in topics, grade >= 3)
            for topic in topics:
                with self.subTest(grade=grade, topic=topic):
                    cards = family.speed_cards(grade, topic, seed=17)
                    self.assertGreaterEqual(len(cards), 12)
                    for card in cards:
                        self.assertIn(card["a"], card["choices"])
                        self.assertEqual(len(set(card["choices"])), 4)
                        if topic not in family.ENGLISH:
                            self.assertEqual(verify.calc(card["q"]), Fraction(card["a"]))
                            self.assertEqual(len(set(map(Fraction, card["choices"]))), 4)
        with self.assertRaises(ValueError):
            family.arcade(1, "구구단")

    def test_book_order(self):
        for grade in range(1, 7):
            for book in family.books(grade):
                html = family.minibook(grade, book)
                self.assertEqual(re.findall(r"<i>(\d)</i>", html), list("54326781"))
                self.assertIn("rotate(180deg)", html)
                self.assertIn("A4 landscape", html)
        self.assertIn("7 × 9 = 63", family.minibook(2, "구구단", 7))

    def test_default_and_custom_dictation(self):
        for g, text in family.DICTATION.items():
            html = family.dictation(g, text.replace("|", "\n"))
            self.assertEqual(html.count('class="listen"'), 10)
        html = family.dictation(1, "1. 눈\n2) </script><img src=x>")
        self.assertNotIn("</script><img", html)
        self.assertIn("ko-KR", html)
        for invalid in ("", "글"*25, "글\n"*11):
            with self.assertRaises(ValueError):
                family.dictation(1, invalid)

    def test_duo(self):
        sheet = Worksheet(title="<img>", blocks=[
            Block(type="reading", body="<script>alert(1)</script>"),
            Block(type="drill", items=["3+5=[[8]]", "4+5=[[9]]"]),
            Block(type="ox", items=["맞음", "아님"], answer="(1) O (2) X"),
            Block(type="essay", body="생각", answer="</script><img>")])
        html = family.family_game(sheet)
        self.assertEqual(html.count('class="problem"'), 5)
        self.assertNotIn("[[8]]", html)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("</script><img>", html)
        self.assertIn('1500', html)
        for grade in range(1, 7):
            ws = daily_mix.make_daily_10min(grade, seed=10)
            self.assertEqual(family.family_game(ws).count('class="problem"'), len(photo.questions(ws)))


class PhotoTests(unittest.TestCase):
    def setUp(self):
        self.ws = Worksheet(title="가상", blocks=[
            Block(type="reading", body="앞 자료"),
            Block(type="drill", items=["3 + 5 = [[8]]", "4 + 5 = [[9]]"]),
            Block(type="multiple_choice", body="고르기", items=["하나", "둘"], answer="② 둘"),
            Block(type="ox", items=["맞다", "아니다"], answer="(1) O (2) X"),
            Block(type="essay", body="설명", answer="예시")])

    def test_unknown_blur_duplicate_and_missing(self):
        report = photo.compare(photo.questions(self.ws), [
            row("1(1)", "8"), row("1(2)", "7"), row("2", "2"), row("3(1)", "O", "uncertain"),
            row("3(2)", "X"), row("3(2)", "O"), row("4", "예시"), row("9", "큰 수")])
        self.assertEqual([r["판정"] for r in report], [photo.RIGHT, photo.WRONG, photo.RIGHT] + [photo.CHECK]*3)
        self.assertTrue(all(r["판정"] == photo.CHECK for r in photo.compare(photo.questions(self.ws), [])))

    def test_retry_subquestions_only(self):
        sheet = photo.retry_sheet(self.ws, ["1(2)", "3(2)"])
        self.assertEqual([q.answer for q in photo.questions(sheet)], ["9", "X"])
        self.assertIn("앞 자료", sheet.model_dump_json())
        self.assertNotIn("3 + 5", sheet.model_dump_json())
        self.assertEqual(len(self.ws.blocks[1].items), 2)

    def test_diagnosis_and_equivalent_values(self):
        ws = Worksheet(blocks=[Block(type="drill", items=["38 + 25 = [[63]]", "1/6 + 3/6 = [[4/6]]"])])
        report = photo.compare(photo.questions(ws), [row("1(1)", "53"), row("1(2)", "2/3")])
        self.assertIn("십의 자리", report[0]["확인할 점"])
        self.assertEqual(report[1]["판정"], photo.CHECK)

    def test_photo_cleanup(self):
        data = photo.clean_photo(picture())
        self.assertFalse(Image.open(io.BytesIO(data)).getexif())
        with self.assertRaises(ValueError):
            photo.clean_photo(b"not an image")

    def test_sdk_offline(self):
        replies = []
        def send(request, **kwargs):
            replies.append(json.loads(request.content))
            raw = json.dumps({"rows": [row("1(1)", "8"), row("1(2)", "7")]})
            return httpx.Response(200, request=request, json={"candidates":[{"content":{"parts":[{"text":raw}]}}]})
        with patch_send(side_effect=send):
            report = photo.read_photo(self.ws, photo.clean_photo(picture()), api_key="offline-test", model=llm.MODELS[0])
        self.assertEqual(len(replies), 1)
        self.assertEqual(report[1]["판정"], photo.WRONG)
        self.assertEqual(report[1]["확인할 점"], "일의 자리를 확인해 보세요.")
        self.assertNotIn("offline-test", str(replies))

    def test_app_consent_and_clinic(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.button(key="home_daily_10min").click().run()
        app.session_state["w_api_key"] = "offline-test"
        app.button(key="open_photo").click().run()
        with patch.object(photo, "read_photo") as read:
            app.file_uploader[0].set_value(("test.jpg", picture(), "image/jpeg")).run()
            self.assertFalse(app.exception)
            self.assertTrue(next(b for b in app.button if "판독하고" in b.label).disabled)
            next(c for c in app.checkbox if "동의해요" in c.label).check().run()
            read.assert_not_called()
            ws = Worksheet.model_validate(app.session_state["ws"])
            items = photo.questions(ws)
            report = photo.compare(items, [])
            report[0]["판정"] = photo.WRONG
            read.return_value = report
            next(b for b in app.button if "판독하고" in b.label).click().run()
            read.assert_called_once()
            self.assertEqual(app.multiselect[0].value, [items[0].label])
            next(b for b in app.button if "오답 클리닉" in b.label).click().run()
            self.assertFalse(app.exception)
            self.assertNotIn("photo_report", app.session_state)
            self.assertEqual(len(photo.questions(Worksheet.model_validate(app.session_state["ws"]))), 1)
