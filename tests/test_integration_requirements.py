"""외부 AI 호출 없이 영역·과목 융합 지시의 전달을 확인한다."""
import unittest

from worksheet_maker import fusion, llm


class IntegrationRequirementTests(unittest.TestCase):
    def test_integrated_tasks_share_minimum_and_semantic_review(self):
        for task in ('project', 'story', 'inquiry'):
            with self.subTest(task=task):
                text = fusion.rule(task, ['국어', '수학'], 'inquiry')
                for expected in ('4~7개이면 최소 2개', '8개 이상이면 최소 3개',
                                 '두 과목 이상의 배운 내용', '융합 문항으로 세지 않는다',
                                 'linkage 참고 안내'):
                    self.assertIn(expected, text)

    def test_separate_subjects_do_not_receive_fusion_quota(self):
        text = fusion.rule('separate', ['국어', '수학'], 'standard')
        self.assertNotIn('[실제 융합 문항 기준]', text)

    def test_single_subject_combined_requires_two_selected_standards(self):
        text = llm.MIX_RULES['combined']
        for expected in ('둘 이상의 내용이 모두 풀이에 필요', '4~7개이면 최소 2개',
                         '8개 이상이면 최소 3개', '고르지 않은 성취기준',
                         'linkage 참고 안내'):
            self.assertIn(expected, text)
        self.assertNotIn('최소 3개', llm.MIX_RULES['separate'])


if __name__ == '__main__':
    unittest.main()
