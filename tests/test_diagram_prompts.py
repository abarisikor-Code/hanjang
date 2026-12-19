"""3단계 새 그림 종류를 생성·검토 지시와 그림 가리키는 말에 연결 (AI 호출 없음)."""
import json
import unittest
from unittest.mock import patch

from worksheet_maker import curriculum, diagrams, llm, schema
from worksheet_maker.schema import Worksheet
from worksheet_maker.verify import missing_sources

NEW = ["thermometer", "cylinder", "balance", "circuit", "cycle", "compass", "map_grid", "timeline", "dialogue", "comic"]


def ws(blocks):
    return Worksheet.model_validate({"title": "시험", "blocks": blocks})


class GuideAndPromptTests(unittest.TestCase):
    def capture(self, generate, **kwargs):
        raw = json.dumps({"title": "시험 학습지", "blocks": []})
        with patch("google.genai.Client"), patch.object(llm, "_generate_for_request", return_value=(raw, "시험 모델")) as call:
            generate(api_key="시험용", **kwargs)
        return call.call_args.args[2]

    def test_component_guide_lists_new_kinds(self):
        guide = schema.component_guide()
        for k in NEW:
            self.assertIn(k, guide)

    def test_diagram_description_mentions_other_subjects(self):
        desc = schema.BLOCK_TYPES["diagram"][1]
        for word in ("과학", "사회", "대화"):
            self.assertIn(word, desc)

    def test_generation_prompts_name_subject_figures(self):
        prompts = [
            self.capture(llm.generate_for_standards, grade=5, subject="과학", standards=curriculum.find(["6과01-03"])),
            self.capture(llm.generate_from_outline, title="온도 재기", subject="과학"),
            self.capture(llm.generate_integrated, grade=4, picks={"수학": curriculum.find(["4수01-04"]),
                         "사회": curriculum.find(["4사05-02"])}, candidates={}, theme="", task_type="project"),
        ]
        for prompt in prompts:
            for k in ("thermometer", "map_grid", "dialogue"):
                self.assertIn(k, prompt)
            self.assertIn(llm._SUBJECT_FIGURE_RULE, prompt)


class AttachNewFigureTests(unittest.TestCase):
    THERMO = {"kind": "thermometer", "value": 25}
    TALK = {"kind": "dialogue", "names": ["민수"], "texts": ["안녕?"]}

    def test_thermometer_moves_into_question(self):
        w = llm._attach_figures(ws([{"type": "diagram", "body": "온도계", "diagram": self.THERMO},
                                    {"type": "short_answer", "body": "위 온도계가 가리키는 온도는 몇 °C인가요?", "answer": "25 °C"}]))
        self.assertEqual(len(w.blocks), 1)
        self.assertEqual(w.blocks[0].figure["kind"], "thermometer")
        self.assertIn("다음 온도계", w.blocks[0].body)

    def test_dialogue_moves_into_question(self):
        w = llm._attach_figures(ws([{"type": "diagram", "body": "대화", "diagram": self.TALK},
                                    {"type": "short_answer", "body": "위 대화에서 민수가 한 말은?", "answer": "안녕?"}]))
        self.assertEqual(len(w.blocks), 1)
        self.assertEqual(w.blocks[0].figure["kind"], "dialogue")
        self.assertIn("다음 대화", w.blocks[0].body)

    def test_talk_word_only_for_talk_figures(self):
        scene = {"kind": "scene", "emojis": ["🧒"], "labels": ["민수"]}
        w = llm._attach_figures(ws([{"type": "diagram", "body": "장면", "diagram": scene},
                                    {"type": "short_answer", "body": "위 대화에서 민수가 한 말은?", "answer": "안녕"}]))
        self.assertEqual(len(w.blocks), 2)

    def test_map_and_timeline_words(self):
        for kind, body in (("map_grid", "위 지도에서 학교는 어느 칸에 있나요?"), ("timeline", "위 연표에서 가장 먼저 일어난 일은?")):
            with self.subTest(kind=kind):
                w = llm._attach_figures(ws([{"type": "diagram", "body": "자료", "diagram": {"kind": kind}},
                                            {"type": "short_answer", "body": body, "answer": "가2"}]))
                self.assertEqual(len(w.blocks), 1)
                self.assertNotIn("위 ", w.blocks[0].body)


class MissingNewSourceTests(unittest.TestCase):
    def test_reference_without_figure(self):
        for body in ("위 연표를 보고 답하세요.", "위 지도에서 병원을 찾으세요.", "위 온도계의 눈금을 읽으세요."):
            with self.subTest(body=body):
                self.assertTrue(missing_sources(ws([{"type": "short_answer", "body": body, "answer": "가"}])))

    def test_reference_with_figure(self):
        self.assertEqual(missing_sources(ws([{"type": "diagram", "body": "연표", "diagram": {"kind": "timeline"}},
                                             {"type": "short_answer", "body": "위 연표를 보고 답하세요.", "answer": "가"}])), [])


class GuideRoundTripTests(unittest.TestCase):
    def test_guide_examples_normalize(self):
        for k in NEW:
            with self.subTest(kind=k):
                self.assertTrue(diagrams.normalize({"kind": k, **diagrams.KINDS[k][2]}))


if __name__ == "__main__":
    unittest.main()
