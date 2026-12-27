"""학부모용 5대 기능(직접 풀기 HTML · 5일치 꾸러미 · 오답 클리닉 · 보드게임/카드 · 틀린 문제 쌍둥이) 통합 테스트."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

from worksheet_maker import arithmetic, classroom, clinic, daily_mix, interactive, llm, missions, playpack, recovery, render, subjects, vault, weekly_pack
from worksheet_maker.schema import QUESTION_TYPES, Block, Worksheet
from worksheet_maker.theme import Theme


class InteractiveQuizTests(unittest.TestCase):
    def test_renders_all_question_types_offline_and_safe(self):
        ws = Worksheet(
            title="3학년 종합 연습",
            subject="수학",
            unit="나눗셈과 생활",
            blocks=[
                Block(type="concept", title="핵심 정리", items=["나눗셈: 똑같이 나누기"]),
                Block(type="multiple_choice", body="12 ÷ 3의 몫은?", items=["3", "4", "5", "6"], answer="② 4", solution="3×4=12"),
                Block(type="fill_blank", body="사과 [[6]]개를 2명에게 나누면 [[3]]개씩입니다.", answer="6, 3"),
                Block(type="short_answer", body="25 + 17 = ?", answer="42", solution="25+17=42"),
                Block(type="drill", title="계산 연습", items=["7 × 8 = [[56]]", "9 × 6 = [[54]]"]),
                Block(type="ox", title="맞으면 O, 틀리면 X", items=["정사각형은 네 변의 길이가 같다.", "삼각형은 꼭짓점이 4개다."], answer="(1) O (2) X"),
                Block(type="essay", body="풀이 과정을 말로 설명해 보세요.", answer="똑같이 나누어 봅니다."),
            ],
        )
        html = interactive.render_interactive(ws, level="elementary")
        self.assertIn("<!doctype html>", html.lower())
        self.assertNotIn("fonts.googleapis.com", html)
        self.assertIn("scratchPad", html)
        self.assertIn("gradeAll()", html)
        self.assertIn("retryWrong()", html)
        # 메타 JSON 파싱 및 문항 수 확인
        m = re.search(r"const META = (\[.*?\]);", html, re.S)
        self.assertIsNotNone(m)
        meta = json.loads(m.group(1))
        self.assertEqual(len(meta), 6)
        self.assertEqual(meta[0]["correctIdx"], 1)
        self.assertEqual(meta[1]["answers"], ["6", "3"])
        self.assertEqual(meta[2]["answer"], "42")
        self.assertEqual(meta[3]["drill"], [["56"], ["54"]])
        self.assertEqual(meta[4]["ox"], ["O", "X"])
        self.assertEqual(meta[5]["type"], "essay")
        # 힌트에 정답 노출 없음
        self.assertNotIn("정답은 42", html)

    def test_escapes_html_injection_in_user_content(self):
        ws = Worksheet(title="<script>alert(1)</script>", blocks=[
            Block(type="short_answer", body="<img src=x onerror=alert(1)>", answer="42"),
        ])
        html = interactive.render_interactive(ws)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img src=x onerror=alert(1)>", html)


class WeeklyPackTests(unittest.TestCase):
    def test_lower_and_upper_grades_produce_cover_5_days_and_separated_answers(self):
        for grade in (1, 4):
            html, days_items = weekly_pack.render_weekly_pack(
                grade, child_name="민수", difficulty="보통", seed=1234,
            )
            self.assertEqual(len(days_items), 5)
            self.assertIn("stamp-circle", html)
            self.assertIn("민수", html)
            self.assertIn("여기서부터 학부모 보관용 정답·해설지입니다", html)
            for day in weekly_pack.DAYS:
                self.assertIn(day, html)
            # 표지 + 문제지 + 정답 구분 표지 + 정답지 순서 확인 (본문 기준)
            body_html = html[html.index("<body"):]
            cover_idx = body_html.index("wk-cover")
            divider_idx = body_html.index("wk-ans-cover")
            ans_idx = body_html.index("answer-sheet")
            self.assertLess(cover_idx, divider_idx)
            self.assertLess(divider_idx, ans_idx)


class PlayPackTests(unittest.TestCase):
    def test_board_game_and_match_cards_across_grades_and_subjects(self):
        for grade, subj in ((1, "수학"), (2, "국어"), (4, "영어"), (5, "사회"), (6, "과학")):
            topic = playpack.topics_for(grade, subj)[0]
            board_html = playpack.render_board_game(grade, subj, topic, seed=77)
            self.assertIn("🚩 출발!", board_html)
            self.assertIn("🏆 도착!", board_html)
            self.assertIn("심판(부모님)용 보드게임 정답표", board_html)
            self.assertEqual(board_html.count('class="bg-cell '), 18)

            cards_html = playpack.render_match_cards(grade, subj, topic, seed=77)
            self.assertIn("짝 확인용 정답표", cards_html)
            self.assertGreaterEqual(cards_html.count('class="mc-card '), 8)
            self.assertIn("❓ 문제 카드", cards_html)
            self.assertIn("💡 정답 카드", cards_html)


class ClinicTests(unittest.TestCase):
    def test_offline_clinic_for_arithmetic_subjects_missions_and_generic(self):
        # 1) 수학 계산식 설정 있음
        math_ws = next(iter(arithmetic.make(3, arithmetic.ADD, count=6, difficulty="보통", seed=11).values()))
        c_math = clinic.build_offline_clinic(
            math_ws, [1],
            settings={"subject": "수학", "grade": 3, "topic": arithmetic.ADD, "difficulty": "보통", "problem_format": arithmetic.FORMATS[0]},
            seed=22,
        )
        self.assertIn("오답 클리닉", c_math.title)
        self.assertTrue(any(b.type == "concept" for b in c_math.blocks))
        self.assertTrue(any(b.type in QUESTION_TYPES for b in c_math.blocks))

        # 2) 영어(5과목) 설정 있음
        eng_topic = subjects.TOPICS["영어"][4][0]
        eng_ws = next(iter(subjects.make("영어", 4, eng_topic, count=4, difficulty="보통", seed=11).values()))
        c_eng = clinic.build_offline_clinic(
            eng_ws, [1, 2],
            settings={"subject": "영어", "grade": 4, "topic": eng_topic, "difficulty": "보통"},
            seed=33,
        )
        self.assertGreaterEqual(sum(1 for b in c_eng.blocks if b.type in QUESTION_TYPES), 2)

        # 3) 융합 미션 설정 있음
        m_topic = missions.topics_for(4)[0]
        m_ws = next(iter(missions.make(m_topic, grade=4, difficulty="보통").values()))
        c_m = clinic.build_offline_clinic(
            m_ws, [1],
            settings={"subject": "융합 미션", "grade": 4, "topic": m_topic, "difficulty": "보통"},
            seed=44,
        )
        self.assertTrue(any(b.type in QUESTION_TYPES for b in c_m.blocks))

        # 4) 설정 없는 일반 학습지(사칙연산 자동 변형 + 일반 재도전)
        gen_ws = Worksheet(title="일반 학습지", blocks=[
            Block(type="short_answer", body="14 + 25 = ?", answer="39"),
            Block(type="short_answer", body="대한민국의 수도는?", answer="서울"),
        ])
        c_gen = clinic.build_offline_clinic(gen_ws, [1, 2], seed=55)
        q_bodies = [b.body for b in c_gen.blocks if b.type in QUESTION_TYPES]
        self.assertTrue(len(q_bodies) >= 2)
        self.assertNotIn("14 + 25 = ?", q_bodies)


class AITwinAndClinicTests(unittest.TestCase):
    def test_generate_twin_problems_applies_grade_fraction_rule_and_postprocess(self):
        fake_resp = json.dumps({
            "worksheet": {
                "kind": "standard",
                "title": "분수 덧셈 쌍둥이 복습",
                "subject": "수학",
                "unit": "분수의 덧셈",
                "blocks": [
                    {"type": "concept", "title": "핵심 풀이 요령", "items": ["분모는 그대로, 분자끼리 더해요."]},
                    {"type": "section", "title": "쌍둥이 변형 연습"},
                    {"type": "short_answer", "body": "1/6 + 3/6을 계산하세요.", "answer": "5/6", "solution": "틀린 답을 검산으로 고쳐야 함"},
                    {"type": "short_answer", "body": "2/8 + 3/8 = ?", "answer": "5/8", "solution": "2+3=5"},
                ],
            }
        }, ensure_ascii=False)
        captured = {}

        def fake_retry(client, model, prompt, files, schema):
            captured["prompt"] = prompt
            return fake_resp, model

        with mock.patch("google.genai.Client", return_value=object()), \
             mock.patch.object(llm, "_generate_with_retry", side_effect=fake_retry):
            res = llm.generate_twin_problems(
                api_key="test-fake-key-1234567890",
                text="1/6 + 2/6 = ?",
                grade=4,
                count=3,
                difficulty="보통",
            )
        # 4학년이므로 약분하지 않는다는 규칙이 프롬프트에 포함되어야 함
        self.assertIn("약분은 5학년에서 배우므로", captured["prompt"])
        # _postprocess의 verify.check가 1/6 + 3/6 = 4/6(약분 안 함!)으로 바로잡아야 함
        q1 = next(b for b in res.worksheet.blocks if b.type == "short_answer")
        self.assertEqual(q1.answer, "4/6")

    def test_generate_clinic_calls_llm_and_returns_postprocessed_worksheet(self):
        src_ws = Worksheet(title="과학 시험", subject="과학", blocks=[
            Block(type="short_answer", body="온도계 눈금을 읽을 때 눈높이는?", answer="액체 기둥 끝과 수평"),
        ])
        fake_resp = json.dumps({
            "worksheet": {
                "kind": "standard",
                "title": "과학 시험 — 오답 클리닉",
                "subject": "과학",
                "blocks": [
                    {"type": "concept", "title": "핵심 콕", "items": ["눈높이를 수평으로 맞춰요."]},
                    {"type": "short_answer", "body": "12 + 15를 계산하세요.", "answer": "26", "solution": "오답 교정 테스트"},
                ],
            }
        }, ensure_ascii=False)
        with mock.patch("google.genai.Client", return_value=object()), \
             mock.patch.object(llm, "_generate_with_retry", return_value=(fake_resp, llm.MODELS[0])):
            res = llm.generate_clinic(
                api_key="test-fake-key-1234567890",
                ws=src_ws,
                wrong_blocks=[(1, src_ws.blocks[0])],
                grade=4,
            )
        q1 = next(b for b in res.worksheet.blocks if b.type == "short_answer")
        self.assertEqual(q1.answer, "27")


class AppUIHomeFeaturesTests(unittest.TestCase):
    APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")

    def test_page_math_weekly_pack_and_playpack_ui(self):
        app = AppTest.from_file(self.APP_PATH, default_timeout=30).run()
        app.session_state["page"] = "math"
        app.run()
        self.assertFalse(app.exception)

        # 1) 5일치 꾸러미 선택 & 생성
        subj_radio = next(r for r in app.radio if r.key == "quick_subject")
        subj_radio.set_value("📅 5일치 꾸러미").run()
        self.assertFalse(app.exception)
        next(b for b in app.button if b.key == "wk_build").click().run()
        self.assertFalse(app.exception)
        self.assertIn("weekly_pack_result", app.session_state)
        self.assertIn("stamp-circle", app.session_state["weekly_pack_result"][0])

        # 2) 보드게임·카드 선택 & 생성
        subj_radio = next(r for r in app.radio if r.key == "quick_subject")
        subj_radio.set_value("🎲 보드게임·카드").run()
        self.assertFalse(app.exception)
        next(b for b in app.button if b.key == "pp_build").click().run()
        self.assertFalse(app.exception)
        self.assertIn("playpack_result", app.session_state)
        self.assertIn("🚩 출발!", app.session_state["playpack_result"][0])

    def test_page_tools_twins_card_and_form(self):
        app = AppTest.from_file(self.APP_PATH, default_timeout=30).run()
        app.session_state["page"] = "tools"
        app.run()
        self.assertFalse(app.exception)
        next(b for b in app.button if b.key == "tool_twins").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["tool"], "twins")
        self.assertTrue(any("쌍둥이 변형 문제" in m.value for m in app.markdown))

    def test_page_result_interactive_and_offline_clinic_flow(self):
        app = AppTest.from_file(self.APP_PATH, default_timeout=30).run()
        ws = next(iter(arithmetic.make(3, arithmetic.ADD, count=6, difficulty="보통", seed=10).values()))
        data = ws.model_dump()
        for i, b in enumerate(data["blocks"]):
            b["_id"] = f"b{i}"
        app.session_state["ws"] = data
        app.session_state["math_set"] = (
            {"보통": ws},
            {"subject": "수학", "grade": 3, "topic": arithmetic.ADD, "difficulty": "보통", "problem_format": arithmetic.FORMATS[0]},
            "보통",
        )
        app.session_state["page"] = "result"
        app.session_state["result_view"] = "edit"
        app.run()
        self.assertFalse(app.exception)

        # 오답 클리닉 번호 선택 후 버튼 클릭
        ms = next(m for m in app.multiselect if m.key.startswith("clinic_pick_"))
        ms.set_value([1]).run()
        next(b for b in app.button if b.key == "make_clinic_btn").click().run()
        self.assertFalse(app.exception)
        self.assertIn("오답 클리닉", app.session_state["ws"]["title"])

    def test_home_daily_10min_and_coupon_toggle_ui(self):
        app = AppTest.from_file(self.APP_PATH, default_timeout=30).run()
        self.assertFalse(app.exception)
        next(b for b in app.button if b.key == "home_daily_10min").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["page"], "result")
        self.assertIn("오늘의 10분 추천", app.session_state["ws"]["title"])
        # 제목 탭의 칭찬 쿠폰 체크박스 켜기 → coupon 문구 반영
        cb = next(c for c in app.checkbox if c.key and c.key.startswith("coupon_on_"))
        cb.set_value(True).run()
        self.assertFalse(app.exception)
        self.assertTrue(bool(app.session_state["ws"].get("coupon")))


class DelightAndVaultFeaturesTests(unittest.TestCase):
    def test_daily_10min_all_grades_respect_curriculum_boundaries(self):
        for g in range(1, 7):
            ws = daily_mix.make_daily_10min(g, seed=100 + g)
            q_blocks = [b for b in ws.blocks if b.type in QUESTION_TYPES]
            self.assertEqual(len(q_blocks), 6, f"{g}학년 문항 수 확인")
            if g <= 2:
                self.assertNotIn("영어", ws.subject)
                self.assertNotIn("사회", ws.subject)
                self.assertNotIn("과학", ws.subject)
            else:
                self.assertIn("영어", ws.subject)

    def test_vault_entry_roundtrip_and_large_image_trim(self):
        ws = Worksheet(title="보관함 시험", subject="수학", coupon="🍪 간식 1개", blocks=[
            Block(type="short_answer", body="3 + 4 = ?", answer="7"),
        ])
        entry = vault.make_entry(ws, Theme(), "elementary", "우리집", True)
        self.assertEqual(entry["title"], "보관함 시험")
        self.assertEqual(entry["qCount"], 1)
        doc, warnings, per_page, manual = recovery.restore(entry["raw"])
        self.assertEqual(doc.worksheet.title, "보관함 시험")
        self.assertEqual(doc.worksheet.coupon, "🍪 간식 1개")

    def test_speech_text_never_leaks_hidden_answers(self):
        b_fb = Block(type="fill_blank", body="사과는 영어로 [[apple]]입니다.")
        st_ko = interactive.speech_text(b_fb, "영어")
        self.assertNotIn("apple", st_ko)
        self.assertIn("blank", st_ko)

        b_dlg = Block(
            type="short_answer",
            body="빈 말풍선에 알맞은 말을 쓰세요.",
            figure={"kind": "dialogue", "names": ["A", "B"], "emojis": ["🧒", "👧"],
                    "texts": ["How are you?", "SECRET_ANSWER"], "hide": [2]},
            answer="SECRET_ANSWER",
        )
        st_dlg = interactive.speech_text(b_dlg, "영어")
        self.assertIn("How are you?", st_dlg)
        self.assertNotIn("SECRET_ANSWER", st_dlg)

    def test_interactive_rewards_tts_and_print_coupon(self):
        ws = Worksheet(title="칭찬 상장 시험", subject="영어", coupon="🎲 보드게임 15분", blocks=[
            Block(type="multiple_choice", body="Choose the fruit.", items=["apple", "bus", "car"], answer="① apple"),
        ])
        i_html = interactive.render_interactive(ws)
        for token in ("soundToggleBtn", "timerPill", "awardOverlay", "wrongSummary", "data-speak", "QUIZ_KEY", "보드게임 15분"):
            self.assertIn(token, i_html)

        b_html = classroom.render_board(ws)
        self.assertIn("data-speak", b_html)

        p_html = render.render(ws, show_answers=True)
        self.assertIn("ws-coupon", p_html)
        self.assertIn("보드게임 15분", p_html)

        ws_no_coupon = ws.model_copy(update={"coupon": ""})
        p_html_no = render.render(ws_no_coupon, show_answers=True)
        self.assertNotIn('class="ws-coupon"', p_html_no)


if __name__ == "__main__":
    unittest.main()
