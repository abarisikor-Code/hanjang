"""구글 서버가 붐빌 때(503) 끈질기게 회복한다 (2026-12-22 선생님 화면: 0.8초·1.0초 503 → 3.6-flash 59초 → 3.8 503 → 중단)."""
import unittest
from unittest.mock import patch

from worksheet_maker import llm

LITE, PRO, SLOW = "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.6-flash"


def error(code):
    return type("ServiceError", (Exception,), {"code": code})()


class BusyRecoveryTests(unittest.TestCase):
    def run_plan(self, plan, budget=210):
        """plan: 요청마다 (걸린 초, 오류 번호 또는 None). 부른 모델·기다린 초·끝난 시각을 돌려준다."""
        clock, called, waits, steps = [0.0], [], [], iter(plan)

        def request(model):
            called.append(model)
            seconds, code = next(steps)
            limit = llm._request_timeout_limit.get() or llm.GENERATION_REQUEST_TIMEOUT
            clock[0] += min(seconds, limit)
            if code:
                raise error(code)
            return "ok"

        def sleep(seconds):
            waits.append(seconds)
            clock[0] += seconds

        with patch.object(llm.time, "perf_counter", side_effect=lambda: clock[0]), \
             patch.object(llm.time, "sleep", side_effect=sleep), \
             patch.object(llm.random, "uniform", return_value=2.5), llm.generation_budget(budget):
            try:
                result = llm._with_retry(llm.GENERATION_MODELS, request, stage="2단계 · 내용 검토", recover_busy=True)
            except llm.AnalyzeError:
                result = None
        return result, called, waits, clock[0]

    def test_quick_503_retries_same_model_three_times_with_growing_waits(self):
        result, called, waits, _ = self.run_plan([(1, 503), (1, 503), (1, 503), (1, None)])
        self.assertEqual(result, ("ok", LITE))
        self.assertEqual(called, [LITE] * 4)
        self.assertEqual(waits, [2.5, 5, 10])

    def test_first_model_gets_a_last_chance_after_alternatives_fail(self):
        plan = [(1, 503)] * 4 + [(4, 503), (999, 504), (5, None)]
        result, called, _, end = self.run_plan(plan)
        self.assertEqual(called, [LITE] * 4 + [PRO, SLOW, LITE])
        self.assertEqual(result, ("ok", LITE))
        self.assertLess(end, 210)

    def test_slow_alternative_leaves_time_for_the_last_chance(self):
        result, called, _, end = self.run_plan([(1, 503)] * 4 + [(999, 504), (5, None)], budget=120)
        self.assertEqual(result, ("ok", LITE))
        self.assertEqual(called[-2:], [PRO, LITE])  # 남은 시간이 적으면 세 번째 모델은 건너뛴다
        self.assertLessEqual(end, 120)

    def test_never_more_than_seven_requests(self):
        result, called, _, _ = self.run_plan([(1, 503)] * 20)
        self.assertIsNone(result)
        self.assertEqual(len(called), 7)

    def test_more_reliable_alternative_comes_first(self):
        self.assertEqual(llm.GENERATION_MODELS, [LITE, PRO, SLOW])


if __name__ == "__main__":
    unittest.main()
