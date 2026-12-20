"""3단계 새 그림 종류(과학·사회·국어·영어)와 공통 바탕."""
import unittest
import xml.etree.ElementTree as ET

from worksheet_maker import diagrams
from worksheet_maker.diagrams import normalize, render_svg

EVIL = '<script>alert(1)</script>"&'


def width(line: str) -> float:
    return sum(1 if ord(c) > 0x2E7F else 0.55 for c in line)


class CommonHelperTests(unittest.TestCase):
    def test_wrap_limits_width_and_lines(self):
        lines = diagrams._wrap("안녕하세요 반갑습니다 오늘은 날씨가 좋네요", 8)
        self.assertLessEqual(len(lines), 3)
        self.assertTrue(lines)
        for line in lines:
            self.assertLessEqual(width(line), 8)

    def test_wrap_empty_and_overflow(self):
        self.assertEqual(diagrams._wrap("", 8), [])
        long = diagrams._wrap("가" * 100, 8)
        self.assertEqual(len(long), 3)
        self.assertTrue(long[-1].endswith("…"))
        self.assertLessEqual(width(long[-1]), 8)

    def test_wrap_keeps_short_text(self):
        self.assertEqual(diagrams._wrap("Hi!", 8), ["Hi!"])

    def test_choice_list_accepts_values_and_korean_labels(self):
        self.assertEqual(diagrams._choice_list(["전지", "bulb", "모름"], "parts"), ["battery", "bulb"])
        self.assertEqual(diagrams._choice_list("전지", "parts"), [])

    def test_steps(self):
        self.assertEqual(diagrams._steps([2, "3", 9, 2, "x"], 4), [2, 3])
        self.assertEqual(diagrams._steps(None, 4), [])

    def test_multiline_names(self):
        self.assertEqual(diagrams.MULTILINE, frozenset({"texts", "events", "whens"}))


# 종류마다 같은 틀로 확인하는 공통 시험. 새 종류를 만들 때마다 NEW_KINDS에 이름을 더한다.
NEW_KINDS: list[str] = []
# 종류마다 글자 칸 (나쁜 글자를 넣어 볼 칸)
TEXT_FIELDS: dict[str, dict] = {}
# 종류마다 가리기를 켠 설계도와, 가려져서 SVG에 나오면 안 되는 글
HIDDEN: dict[str, tuple[dict, str]] = {}


class NewKindCommonTests(unittest.TestCase):
    def test_default_renders_valid_svg(self):
        for k in NEW_KINDS:
            with self.subTest(kind=k):
                svg = str(render_svg({"kind": k, **diagrams.KINDS[k][2]}))
                self.assertIn("<svg", svg)
                ET.fromstring(svg)

    def test_labels_and_choices(self):
        for k in NEW_KINDS:
            for name in diagrams.KINDS[k][2]:
                with self.subTest(kind=k, name=name):
                    self.assertIn(name, diagrams.PARAM_LABELS)

    def test_evil_text_is_escaped(self):
        for k in NEW_KINDS:
            if k not in TEXT_FIELDS:  # 글자 칸이 없는 그림 (전기 회로)
                continue
            with self.subTest(kind=k):
                spec = {"kind": k, **TEXT_FIELDS[k]}
                self.assertTrue(normalize(spec), "그릴 수 있어야 한다")
                svg = str(render_svg(spec))
                self.assertNotIn("<script", svg)
                self.assertIn("&lt;", svg)
                ET.fromstring(svg)

    def test_hidden_text_is_not_drawn(self):
        for k in NEW_KINDS:
            if k not in HIDDEN:
                continue
            with self.subTest(kind=k):
                spec, gone = HIDDEN[k]
                svg = str(render_svg({"kind": k, **spec}))
                self.assertIn("<svg", svg)
                self.assertNotIn(gone, svg)

    def test_strange_values_do_not_raise(self):
        bad = [{"x": 1}, "엉망", None, [], 7]
        for k in NEW_KINDS:
            for name in diagrams.KINDS[k][2]:
                for v in bad:
                    with self.subTest(kind=k, name=name, v=v):
                        render_svg({"kind": k, name: v})
            with self.subTest(kind=k, json="broken"):
                self.assertEqual(normalize('{"kind": "' + k + '", '), {})


# ----- 3-1 과학 측정: 온도계·눈금실린더·저울 -----
NEW_KINDS += ["thermometer", "cylinder", "balance"]
TEXT_FIELDS.update({
    "thermometer": {"value": 25, "unit": EVIL, "show_reading": True},
    "cylinder": {"value": 60, "unit": EVIL, "show_reading": True},
    "balance": {"left_label": EVIL, "right_label": EVIL},
})
HIDDEN.update({
    "thermometer": ({"value": 25, "show_reading": False}, "25 °C"),
    "cylinder": ({"value": 60, "show_reading": False}, "60 mL"),
})


class MeasureKindTests(unittest.TestCase):
    def test_thermometer_clamps(self):
        s = normalize({"kind": "thermometer", "min": 0, "max": 40, "value": 55, "step": 7})
        self.assertEqual(s["value"], 40)
        self.assertEqual((s["max"] - s["min"]) % s["step"], 0)
        s = normalize({"kind": "thermometer", "min": 30, "max": 10, "value": 30})
        self.assertGreaterEqual(s["max"], s["min"] + 5)

    def test_thermometer_reading(self):
        hidden = str(render_svg({"kind": "thermometer", "value": 25, "show_reading": False}))
        self.assertIn("□", hidden)
        self.assertNotIn("25 °C", hidden)
        shown = str(render_svg({"kind": "thermometer", "value": 25, "show_reading": True}))
        self.assertIn("25 °C", shown)
        self.assertNotIn("□", shown)

    def test_cylinder_clamps_and_curved_surface(self):
        s = normalize({"kind": "cylinder", "max": 100, "step": 30, "value": 150})
        self.assertEqual(s["value"], 100)
        self.assertEqual(s["max"] % s["step"], 0)
        svg = str(render_svg({"kind": "cylinder", "value": 60}))
        self.assertRegex(svg, r'class="meniscus"[^>]*d="[^"]*[QC]')
        self.assertIn("□", svg)

    def test_balance_tilt(self):
        import re
        def pans(tilt):
            svg = str(render_svg({"kind": "balance", "tilt": tilt}))
            return [float(y) for y in re.findall(r'class="pan" [^>]*?cy="([\d.]+)"', svg)]
        left, right = pans("left")
        self.assertGreater(left, right)  # SVG는 아래로 갈수록 y가 크다
        left, right = pans("right")
        self.assertLess(left, right)
        left, right = pans("even")
        self.assertEqual(left, right)

    def test_balance_values(self):
        s = normalize({"kind": "balance", "left_emoji": "abc", "left_count": 99, "tilt": "up"})
        self.assertEqual(s["left_emoji"], "")  # 이모지가 아니면 예시 과일 대신 빈 칸 (검토 지적 6)
        self.assertEqual(s["left_count"], 8)
        self.assertEqual(s["tilt"], "even")

    def test_measure_kinds_go_beside_question(self):
        self.assertIn("thermometer", diagrams.SIDE_KINDS)
        self.assertIn("cylinder", diagrams.SIDE_KINDS)
        self.assertNotIn("balance", diagrams.SIDE_KINDS)


# ----- 3-2 과학 구조: 전기 회로·순환 -----
NEW_KINDS += ["circuit", "cycle"]
TEXT_FIELDS.update({"cycle": {"labels": [EVIL, "나비"]}})
HIDDEN.update({"cycle": ({"labels": ["알", "애벌레", "번데기"], "hide": [2]}, "애벌레")})


class StructureKindTests(unittest.TestCase):
    def test_circuit_needs_battery(self):
        self.assertEqual(normalize({"kind": "circuit", "parts": ["bulb", "switch_on"]}), {})

    def test_circuit_korean_parts(self):
        s = normalize({"kind": "circuit", "parts": ["전지", "전구", "열린 스위치"]})
        self.assertEqual(s["parts"], ["battery", "bulb", "switch_off"])

    def test_circuit_part_count(self):
        s = normalize({"kind": "circuit", "parts": ["battery"] + ["bulb"] * 9})
        self.assertEqual(len(s["parts"]), 5)
        self.assertEqual(normalize({"kind": "circuit", "parts": ["battery"]}), {})

    def test_circuit_light_decided_by_program(self):
        closed = str(render_svg({"kind": "circuit", "parts": ["battery", "switch_on", "bulb"], "show_light": True}))
        self.assertIn('class="ray"', closed)
        opened = str(render_svg({"kind": "circuit", "parts": ["battery", "switch_off", "bulb"], "show_light": True}))
        self.assertNotIn('class="ray"', opened)
        off = str(render_svg({"kind": "circuit", "parts": ["battery", "bulb"], "show_light": False}))
        self.assertNotIn('class="ray"', off)

    def test_cycle_arrows(self):
        line = str(render_svg({"kind": "cycle", "labels": ["처음", "가운데", "끝"], "loop": False}))
        self.assertEqual(line.count('class="arrow"'), 2)
        loop = str(render_svg({"kind": "cycle", "labels": ["알", "애벌레", "번데기", "어른벌레"], "loop": True}))
        self.assertEqual(loop.count('class="arrow"'), 4)

    def test_cycle_lists(self):
        s = normalize({"kind": "cycle", "labels": ["a", "b", "c", "d"], "emojis": ["🥚", "x"]})
        self.assertEqual(s["emojis"], ["🥚", "", "", ""])
        self.assertEqual(normalize({"kind": "cycle", "labels": ["하나"]}), {})
        self.assertEqual(len(normalize({"kind": "cycle", "labels": list("abcdefgh")})["labels"]), 6)
        self.assertEqual(normalize({"kind": "cycle", "labels": ["a", "b"], "hide": [3, 1]})["hide"], [1])


# ----- 3-3 사회: 방위표·격자 지도·연표 -----
NEW_KINDS += ["compass", "map_grid", "timeline"]
TEXT_FIELDS.update({
    "map_grid": {"emojis": ["🏫"], "labels": [EVIL], "at_rows": [1], "at_cols": [1], "scale_label": EVIL},
    "timeline": {"events": [EVIL, "사건"], "whens": [EVIL, "1592년"]},
})
HIDDEN.update({
    "compass": ({"directions": 4, "hide": ["동"]}, ">동<"),
    "timeline": ({"events": ["훈민정음 창제", "임진왜란"], "whens": ["1443년", "1592년"], "hide": [1]}, "훈민정음"),
})


class SocialKindTests(unittest.TestCase):
    def test_compass_hide_only_drawn_directions(self):
        self.assertEqual(normalize({"kind": "compass", "directions": 4, "hide": ["북동", "동", "위"]})["hide"], ["동"])
        self.assertEqual(normalize({"kind": "compass", "directions": 8, "hide": ["북동"]})["hide"], ["북동"])
        self.assertEqual(normalize({"kind": "compass", "directions": 6})["directions"], 4)
        svg = str(render_svg({"kind": "compass", "directions": 8, "hide": ["남서"]}))
        self.assertIn(">북동<", svg)
        self.assertNotIn(">남서<", svg)
        self.assertIn("□", svg)

    def test_compass_beside_question(self):
        self.assertIn("compass", diagrams.SIDE_KINDS)

    def test_map_grid_places(self):
        s = normalize({"kind": "map_grid", "rows": 3, "cols": 3, "emojis": ["🏫", "🏥", "🏞️"], "labels": ["학교", "병원", "공원"],
                       "at_rows": [5, 2, 2], "at_cols": [1, 2, 2]})
        self.assertEqual(s["labels"], ["병원"])  # 칸 밖(5줄)은 빼고, 같은 칸 두 번째는 버린다
        self.assertEqual(normalize({"kind": "map_grid", "rows": 99})["rows"], 8)

    def test_map_grid_row_names(self):
        svg = str(render_svg({"kind": "map_grid", "rows": 3}))
        for name in ("가", "나", "다"):
            self.assertIn(f">{name}<", svg)
        self.assertNotIn(">라<", svg)

    def test_map_grid_only_given_places(self):
        s = normalize({"kind": "map_grid", "emojis": ["🏠"], "labels": ["집"], "at_rows": [1], "at_cols": [1]})
        self.assertEqual(s["labels"], ["집"])

    def test_timeline_pairs(self):
        s = normalize({"kind": "timeline", "events": ["가", "나", "다"], "whens": ["1년", "2년"]})
        self.assertEqual(s["events"], ["가", "나"])
        self.assertEqual(normalize({"kind": "timeline", "events": ["가"], "whens": ["1년"]}), {})
        s = normalize({"kind": "timeline", "events": ["가", "나"]})
        self.assertEqual(s["whens"], ["", ""])  # 때를 안 주면 빈 칸 (예시 값이 섞이지 않게)


# ----- 3-4 국어·영어: 말풍선 대화·만화 칸 -----
NEW_KINDS += ["dialogue", "comic"]
TEXT_FIELDS.update({
    "dialogue": {"names": [EVIL], "texts": [EVIL]},
    "comic": {"emojis": ["🧒", "🐶"], "texts": [EVIL, "멍멍"]},
})
HIDDEN.update({
    "dialogue": ({"texts": ["안녕? 어디 가?", "도서관에 가."], "hide": [2]}, "도서관"),
    "comic": ({"emojis": ["🧒", "🐶"], "texts": ["강아지야!", "멍멍!"], "hide": [1]}, "강아지야"),
})


class TalkKindTests(unittest.TestCase):
    def test_dialogue_line_count_and_long_text(self):
        s = normalize({"kind": "dialogue", "texts": ["하나", "둘", "셋", "넷", "다섯"]})
        self.assertEqual(len(s["texts"]), 4)
        self.assertEqual(len(s["names"]), 4)
        self.assertEqual(normalize({"kind": "dialogue", "texts": []}), {})
        svg = str(render_svg({"kind": "dialogue", "texts": ["가나다라마 " * 14]}))
        self.assertIn("…", svg)

    def test_dialogue_hidden_bubble_stays(self):
        svg = str(render_svg({"kind": "dialogue", "texts": ["안녕", "반가워", "잘 가", "또 봐"], "hide": [2]}))
        self.assertEqual(svg.count('class="bubble"'), 4)
        self.assertNotIn("반가워", svg)

    def test_dialogue_given_lists_only(self):
        s = normalize({"kind": "dialogue", "texts": ["Hello!"]})
        self.assertEqual(s["names"], [""])
        self.assertEqual(s["emojis"], ["🙂"])

    def test_comic_panels(self):
        s = normalize({"kind": "comic", "emojis": ["abc", "🐶"], "texts": ["가", "나", "다"]})
        self.assertEqual(s["emojis"], ["", "🐶", ""])
        svg = str(render_svg({"kind": "comic", "emojis": ["abc", "🐶"], "texts": ["가", "나", "다"]}))
        self.assertEqual(svg.count('class="panel"'), 3)
        self.assertEqual(len(normalize({"kind": "comic", "texts": list("가나다라마바")})["texts"]), 4)
        self.assertEqual(normalize({"kind": "comic", "texts": ["하나"]}), {})
        self.assertEqual(normalize({"kind": "comic", "emojis": ["🧒🐶"], "texts": ["가", "나"]})["emojis"][0], "🧒🐶")



class EmojiPrintTests(unittest.TestCase):
    def test_color_emoji_variation_selector_kept(self):
        # 5단계부터 컬러 이모지 우선 렌더링(흑백 프린터에서는 명암 있는 회색톤으로 출력)
        svg = diagrams._emoji(0, 0, "🌧️", 20)
        self.assertIn("🌧️", svg)
        self.assertIn('class="dg-emoji"', svg)

    def test_zwj_sequence_kept(self):
        self.assertIn("👩‍🏫", diagrams._emoji(0, 0, "👩‍🏫", 20))

    def test_four_panel_comic_is_not_tall(self):
        import re
        svg = str(render_svg({"kind": "comic", "texts": ["가", "나", "다", "라"]}))
        w, h = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
        self.assertLessEqual(h, w * 1.0)



class ReviewFixTests(unittest.TestCase):
    def test_reading_value_lands_on_a_tick(self):
        for lo, hi, step, value in ((0, 40, 10, 25), (0, 50, 10, 35), (-20, 40, 10, -7), (0, 1000, 100, 750)):
            with self.subTest(value=value):
                m = diagrams._minor_for(lo, hi, step, value)
                self.assertIsNotNone(m)
                self.assertAlmostEqual(((value - lo) / m) % 1, 0)
                self.assertLessEqual((hi - lo) / m, 100)

    def test_huge_and_nan_numbers_do_not_raise(self):
        for spec in ({"kind": "dialogue", "texts": ["a"], "hide": ["inf"]},
                     {"kind": "dialogue", "texts": ["a"], "hide": [1e308 * 10]},
                     {"kind": "map_grid", "emojis": ["🏫"], "labels": ["a"], "at_rows": ["nan"], "at_cols": [1]},
                     {"kind": "map_grid", "emojis": ["🏫"], "labels": ["a"], "at_rows": [1e999], "at_cols": [1]},
                     {"kind": "groups", "groups": 1e999}, {"kind": "cycle", "labels": ["a", "b"], "hide": ["-inf"]}):
            with self.subTest(spec=spec):
                normalize(spec)
                render_svg(spec)

    def test_balance_does_not_mix_example_fruit(self):
        s = normalize({"kind": "balance", "left_label": "추 10g", "right_label": "추 20g", "tilt": "right"})
        self.assertEqual((s["left_emoji"], s["right_emoji"]), ("", ""))
        self.assertEqual((s["left_count"], s["right_count"]), (0, 0))
        s = normalize({"kind": "balance", "left_emoji": "🍎", "left_count": 3})
        self.assertEqual((s["right_emoji"], s["right_count"]), ("", 0))

    def test_timeline_whens_without_events_do_not_use_example_events(self):
        s = normalize({"kind": "timeline", "whens": ["1900", "1950"]})
        self.assertEqual(s, {})

    def test_measure_needs_value_and_reads_leading_number(self):
        self.assertEqual(normalize({"kind": "thermometer", "show_reading": False}), {})
        self.assertEqual(normalize({"kind": "thermometer", "value": "25°C"})["value"], 25)
        self.assertEqual(normalize({"kind": "cylinder", "value": "-"}), {})


class TrailingBlankTests(unittest.TestCase):
    def test_trailing_blank_kept_only_when_hidden(self):
        self.assertEqual(normalize({"kind": "dialogue", "texts": ["a", ""], "hide": [2]})["texts"], ["a", ""])
        self.assertEqual(normalize({"kind": "dialogue", "texts": ["a", "", ""]})["texts"], ["a"])
        self.assertEqual(normalize({"kind": "comic", "texts": ["a", "b", ""], "emojis": ["🧒", "🐶"]})["texts"], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
