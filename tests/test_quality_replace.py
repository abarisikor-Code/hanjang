"""2단계: 자동 품질검사(inspect_ws)와 문제별 부분 교체(arithmetic.replace_blocks, llm.replace_questions, app UI) 검사."""

from __future__ import annotations

import json
from pathlib import Path
import unittest
from unittest.mock import patch

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

from worksheet_maker import arithmetic, inspect_ws, llm
from worksheet_maker.schema import Block, Worksheet


class InspectWorksheetTests(unittest.TestCase):
    def test_clean_worksheet_passes_all_categories(self):
        ws = Worksheet(
            subject="수학",
            title="덧셈 확인",
            blocks=[
                Block(type="short_answer", body="12 + 15 = ?", answer="27", solution="12 + 15 = 27"),
                Block(type="short_answer", body="34 + 21 = ?", answer="55", solution="34 + 21 = 55"),
            ],
        )
        rep = inspect_ws.inspect_worksheet(ws, grade=2)
        self.assertTrue(rep.ok)
        self.assertEqual(rep.problem_questions, ())
        self.assertEqual(rep.local_fix_count, 0)
        self.assertTrue(all(c.ok for c in rep.categories))

    def test_detects_calc_duplicate_source_empty_and_warnings_without_mutating(self):
        ws = Worksheet(
            subject="수학",
            title="점검 시험",
            blocks=[
                Block(type="short_answer", body="12 + 15를 계산하세요.", answer="28"),  # 1번: 계산 오답
                Block(type="short_answer", body="위 표를 보고 가장 큰 값을 쓰세요.", answer=""),  # 2번: 자료 누락 + 빈 정답
                Block(type="short_answer", body="사과 3개와 배 4개를 더하면 몇 개일까요?", answer="7개"),  # 3번
                Block(type="short_answer", body="사과 3개와 배 4개를 더하면 몇 개일까요?", answer="7개"),  # 4번: 중복
            ],
        )
        before = ws.model_dump()
        rep = inspect_ws.inspect_worksheet(ws, grade=2, warnings=["3번: 학년 적합성 확인 필요"])
        # 원본은 변경되지 않아야 한다
        self.assertEqual(ws.model_dump(), before)
        self.assertFalse(rep.ok)
        self.assertEqual(rep.problem_questions, (1, 2, 3, 4))
        self.assertGreaterEqual(rep.local_fix_count, 1)
        by_key = {c.key: c for c in rep.categories}
        self.assertFalse(by_key["calc"].ok)
        self.assertFalse(by_key["source"].ok)
        self.assertFalse(by_key["duplicate"].ok)
        self.assertFalse(by_key["ai_review"].ok)

        # 프로그램 즉시 바로잡기로 1번 계산 오답이 27로 고쳐진다
        fixed, notes = inspect_ws.apply_local_fixes(ws, grade=2)
        self.assertEqual(fixed.blocks[0].answer, "27")
        self.assertTrue(notes)
        rep2 = inspect_ws.inspect_worksheet(fixed, grade=2)
        self.assertTrue({c.key: c for c in rep2.categories}["calc"].ok)

    def test_detects_duplicate_inside_drill_block(self):
        ws = Worksheet(
            subject="수학",
            title="연습",
            blocks=[Block(type="drill", items=["12 + 13 = [[25]]", "12 + 13 = [[25]]"])],
        )
        rep = inspect_ws.inspect_worksheet(ws, grade=2)
        self.assertIn(1, rep.problem_questions)
        self.assertTrue(any("같아요" in f.message for f in rep.findings))


class ArithmeticReplaceTests(unittest.TestCase):
    def test_replace_only_selected_word_problem_blocks(self):
        ws = arithmetic.make(3, arithmetic.DIV, count=5, condition="나머지 있음", seed=11,
                             problem_format=arithmetic.FORMATS[1])["연습"]
        replaced = arithmetic.replace_blocks(
            ws, [1, 3], grade=3, topic=arithmetic.DIV, condition="나머지 있음",
            problem_format=arithmetic.FORMATS[1], seed=99,
        )
        # 선택하지 않은 0, 2, 4번은 그대로 유지
        for keep in (0, 2, 4):
            self.assertEqual(replaced.blocks[keep].model_dump(), ws.blocks[keep].model_dump())
        # 선택한 1, 3번은 새 문제(그림·정답 포함)로 교체되고 전체 점검 통과
        self.assertNotEqual(replaced.blocks[1].model_dump(), ws.blocks[1].model_dump())
        self.assertNotEqual(replaced.blocks[3].model_dump(), ws.blocks[3].model_dump())
        self.assertTrue(inspect_ws.inspect_worksheet(replaced, grade=3).ok)

    def test_replace_drill_block_generates_fresh_items(self):
        ws = arithmetic.make(2, arithmetic.ADD, count=6, seed=7, problem_format=arithmetic.FORMATS[0])["연습"]
        replaced = arithmetic.replace_blocks(ws, [0], grade=2, topic=arithmetic.ADD, seed=42)
        self.assertEqual(len(replaced.blocks[0].items), 6)
        self.assertNotEqual(replaced.blocks[0].items, ws.blocks[0].items)
        self.assertTrue(inspect_ws.inspect_worksheet(replaced, grade=2).ok)


class LlmReplaceQuestionsTests(unittest.TestCase):
    def test_replaces_only_target_and_auto_verifies_answer(self):
        ws = Worksheet(
            subject="수학",
            title="덧셈",
            blocks=[
                Block(type="concept", title="핵심", items=["덧셈: 두 수를 모아요."]),
                Block(type="short_answer", body="11 + 12 = ?", answer="23", solution="23"),
                Block(type="short_answer", body="문제가 있는 문항", answer=""),
                Block(type="short_answer", body="30 + 40 = ?", answer="70", solution="70"),
            ],
        )
        # AI가 2번 블록(at=2)만 교체하면서 계산을 살짝 틀려도 프로그램 검산이 37로 바로잡는다
        patch_json = json.dumps({
            "header": {},
            "block_edits": [{
                "at": 2, "delete": 1,
                "values": [{
                    "type": "short_answer", "title": "", "body": "15 + 22를 계산하세요.",
                    "items": [], "rows": [], "source": "", "lines": 1,
                    "answer": "38", "solution": "15 + 22 = 38",
                }],
            }],
        }, ensure_ascii=False)
        with patch.object(llm, "_generate_with_retry", return_value=(patch_json, llm.MODELS[0])):
            new_ws, notes, used = llm.replace_questions(
                api_key="test-key", ws=ws, block_indices=[2],
                reasons={2: ["2번: 정답이 비어 있어요."]},
                context={"title": "덧셈", "subject": "수학", "unit": "덧셈", "goals": [], "level": "elementary", "grade": 2},
            )
        self.assertEqual(used, llm.MODELS[0])
        self.assertEqual(new_ws.blocks[1].body, "11 + 12 = ?")
        self.assertEqual(new_ws.blocks[3].body, "30 + 40 = ?")
        self.assertEqual(new_ws.blocks[2].body, "15 + 22를 계산하세요.")
        self.assertEqual(new_ws.blocks[2].answer, "37")  # 자동 검산 교정
        self.assertTrue(notes)

    def test_rejects_edit_touching_unselected_question_and_retries(self):
        ws = Worksheet(
            subject="수학",
            title="테스트",
            blocks=[
                Block(type="short_answer", body="1 + 1 = ?", answer="2"),
                Block(type="short_answer", body="문제 문항", answer=""),
            ],
        )
        bad_patch = json.dumps({
            "header": {},
            "block_edits": [{"at": 0, "delete": 1, "values": [{"type": "short_answer", "body": "9 + 9 = ?", "answer": "18", "solution": "18"}]}],
        }, ensure_ascii=False)
        good_patch = json.dumps({
            "header": {},
            "block_edits": [{"at": 1, "delete": 1, "values": [{"type": "short_answer", "body": "3 + 4 = ?", "answer": "7", "solution": "7"}]}],
        }, ensure_ascii=False)
        with patch.object(llm, "_generate_with_retry", side_effect=[(bad_patch, llm.MODELS[0]), (good_patch, llm.MODELS[1])]) as mock_call:
            new_ws, _, used = llm.replace_questions(
                api_key="test-key", ws=ws, block_indices=[1],
                reasons={1: ["정답 비어 있음"]},
                context={"title": "테스트", "subject": "수학", "unit": "", "goals": [], "level": "lower", "grade": 1},
            )
        self.assertEqual(mock_call.call_count, 2)
        self.assertEqual(used, llm.MODELS[1])
        self.assertEqual(new_ws.blocks[0].body, "1 + 1 = ?")
        self.assertEqual(new_ws.blocks[1].body, "3 + 4 = ?")


class QualityPanelAppTests(unittest.TestCase):
    def test_local_fix_button_repairs_calc_error_and_keeps_undo(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(APP_PATH, default_timeout=20).run()
        assert not at.exception
        ws_dict = Worksheet(
            subject="수학",
            title="검산 테스트",
            blocks=[
                Block(type="short_answer", body="14 + 25를 계산하세요.", answer="40"),
                Block(type="short_answer", body="20 + 30을 계산하세요.", answer="50"),
            ],
        ).model_dump()
        for i, b in enumerate(ws_dict["blocks"]):
            b["_id"] = f"q{i}"
        at.session_state["page"] = "result"
        at.session_state["ws"] = ws_dict
        at.run()
        self.assertFalse(at.exception)

        fix_btn = next(b for b in at.button if "즉시 바로잡기" in b.label)
        fix_btn.click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["ws"]["blocks"][0]["answer"], "39")
        self.assertTrue(at.session_state["ws_hist"])  # 되돌리기 이력 보존

    def test_math_partial_replace_in_app_changes_only_picked_question(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(APP_PATH, default_timeout=20).run()
        settings = dict(grade=2, topic=arithmetic.MUL, count=4, difficulty="보통",
                        mode=arithmetic.MODES[0], condition=None, problem_format=arithmetic.FORMATS[1])
        sheets = arithmetic.make(**settings, seed=12)
        ws = sheets["연습"]
        ws_dict = ws.model_dump()
        for i, b in enumerate(ws_dict["blocks"]):
            b["_id"] = f"m{i}"
        at.session_state["page"] = "result"
        at.session_state["ws"] = ws_dict
        at.session_state["math_set"] = (sheets, settings, "연습")
        at.session_state["manual_answers"] = True
        at.run()
        self.assertFalse(at.exception)

        orig_q1 = dict(at.session_state["ws"]["blocks"][0])
        orig_q2 = dict(at.session_state["ws"]["blocks"][1])
        ms = next(m for m in at.multiselect if "교체할 문항" in m.label)
        ms.select(2).run()
        btn = next(b for b in at.button if "바로 바꾸기" in b.label)
        btn.click().run()
        self.assertFalse(at.exception)
        # 1번은 그대로, 2번만 새 문항(그림·정답 포함)으로 교체
        self.assertEqual(at.session_state["ws"]["blocks"][0]["body"], orig_q1["body"])
        self.assertEqual(at.session_state["ws"]["blocks"][0]["answer"], orig_q1["answer"])
        self.assertNotEqual(
            (at.session_state["ws"]["blocks"][1]["body"], at.session_state["ws"]["blocks"][1]["figure"], at.session_state["ws"]["blocks"][1]["answer"]),
            (orig_q2["body"], orig_q2["figure"], orig_q2["answer"]),
        )


if __name__ == "__main__":
    unittest.main()
