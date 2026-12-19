"""학습지 품질을 API 없이 숫자로 잰다 (개선 전후 비교용).

교사 채점(docs/quality-rubric.md)과 함께 쓴다. 이 숫자만으로 문항이 좋은지 보증하지는 않는다.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from . import verify
from .content_review import question_count
from .schema import QUESTION_TYPES, Worksheet

_OPENING_CHARS = 8
_NO_ANSWER_TYPES = {"drawing"}  # 정답 없이 그리는 문항


@dataclass
class QualityReport:
    questions: int  # 문항 수 (반복 연습 묶음은 items 한 줄을 한 문제로)
    with_figure: int  # 그림이 붙은 문항 수
    figure_ratio: float  # with_figure / questions (문항이 없으면 0)
    question_types: int  # 쓰인 문항 종류 수
    program_issues: int  # 프로그램 검사 지적 수 (자료 없음·정답 드러남·그림/보기 문제)
    empty_answers: int  # 정답이 빈 문항 수 (그리기 제외)
    repeated_openings: int  # 앞 문항과 문장 첫머리가 같은 문항 수
    figure_mismatch: int = 0  # 그림과 문항의 수가 맞지 않는 곳 (verify.figure_issues)

    def as_dict(self) -> dict:
        return asdict(self)


def has_figure(ws: Worksheet, index: int) -> bool:
    """index번째 블록이 문항이고, 그 문항에 그림이 붙었는지 (문항 안 그림, 또는 바로 앞 블록이 도식)."""
    blocks = ws.blocks
    if not 0 <= index < len(blocks) or blocks[index].type not in QUESTION_TYPES:
        return False
    if blocks[index].figure:
        return True
    prev = blocks[index - 1] if index > 0 else None
    return prev is not None and prev.type == "diagram" and bool(prev.diagram)


def _opening(body: str) -> str:
    text = re.sub(r"\[\[.*?\]\]", "", body)
    return re.sub(r"\s+", " ", text).strip()[:_OPENING_CHARS]


def measure(ws: Worksheet) -> QualityReport:
    copy = ws.model_copy(deep=True)  # 검사 함수가 받은 학습지를 바꾸지 않게
    q_index = [i for i, b in enumerate(copy.blocks) if b.type in QUESTION_TYPES]
    questions = [copy.blocks[i] for i in q_index]
    with_figure = sum(has_figure(copy, i) for i in q_index)

    seen, repeated = set(), 0
    for b in questions:
        key = _opening(b.body)
        if key and key in seen:
            repeated += 1
        seen.add(key)

    figure_problems = len(verify.figure_issues(copy))
    issues = len(verify.missing_sources(copy)) + len(verify.answer_shown(copy)) + figure_problems
    count = question_count(copy)
    return QualityReport(
        questions=count,
        with_figure=with_figure,
        figure_ratio=round(with_figure / count, 3) if count else 0.0,
        question_types=len({b.type for b in questions}),
        program_issues=issues,
        empty_answers=sum(1 for b in questions if b.type not in _NO_ANSWER_TYPES and not b.answer_text().strip()),
        repeated_openings=repeated,
        figure_mismatch=figure_problems,
    )
