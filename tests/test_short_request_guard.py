"""남은 시간이 짧으면 요청을 보내지 않는다 (2026-12-19 측정: 남은 7.6초로 보낸 검토가 400으로 거절됨)."""
import unittest
from types import SimpleNamespace

from worksheet_maker import llm


class ShortRequestGuardTest(unittest.TestCase):
    def client(self):
        self.sent = []
        models = SimpleNamespace(generate_content=lambda **kw: self.sent.append(kw))
        return SimpleNamespace(models=models)

    def test_under_minimum_is_not_sent(self):
        client = self.client()
        with llm.generation_phase_budget(8):
            with self.assertRaises(llm._BudgetExpired):
                llm._generate(client, llm.MODELS[0], "지시", [], {"type": "object"})
        self.assertEqual(self.sent, [])

    def test_minimum_is_at_least_ten_seconds(self):
        self.assertGreaterEqual(llm.MIN_REQUEST_SECONDS, 10)


if __name__ == "__main__":
    unittest.main()
