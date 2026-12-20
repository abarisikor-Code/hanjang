"""학습지 설계도: 문항을 쓰기 전에 문항마다 목표·형식·수준·그림 계획을 먼저 정한다.

설계도는 학습지에 인쇄하지 않는다. AI는 선택지 값(형식·수준·그림 종류)과 짧은 글만 고르고,
최소 그림 수와 준수 여부는 프로그램이 정하고 확인한다(2026-12 측정: 그림 붙은 문항 5%).
"""

from __future__ import annotations

from . import diagrams
from .quality import figure_of, has_figure, is_decorative
from .schema import QUESTION_TYPES, Worksheet

LEVELS = ("기억", "이해", "적용", "이유 설명")
QTYPES = ("short_answer", "multiple_choice", "fill_blank", "ox", "essay")


def min_figures(grade: int, subject: str, kind: str, n: int) -> int:
    """그림이 붙어야 하는 최소 문항 수. 반복 연습은 0."""
    if kind == "drill":
        return 0
    if grade <= 2 or subject == "수학":
        return max(1, n // 3)
    if subject in ("국어", "영어"):
        return 1 if n >= 4 else 0
    return max(1, n // 4)  # 과학·사회·융합


def response_schema() -> dict:
    text = {"type": "string"}
    item = {
        "type": "object",
        "properties": {
            "goal": text,
            "qtype": {"type": "string", "enum": list(QTYPES)},
            "level": {"type": "string", "enum": list(LEVELS)},
            "context": text,
            "figure_kind": {"type": "string", "enum": [""] + list(diagrams.KINDS)},
            "figure_note": text,
        },
        "required": ["goal", "qtype", "level", "context", "figure_kind", "figure_note"],
    }
    return {"type": "object", "properties": {"questions": {"type": "array", "items": item}}, "required": ["questions"]}


def build_prompt(context: str, request: str, kind: str, n: int, minimum: int) -> str:
    return f"""너는 초등 학습지를 설계하는 경험 많은 교사다. 문항을 쓰기 전에 설계도만 만든다. JSON으로만 답한다.
HTML·CSS·디자인·학습지 본문·정답은 쓰지 않는다. 모양과 그림은 프로그램이 그린다.

## 수업 조건
{context}
{f"## 요청{chr(10)}{request.strip()}" if request.strip() else ""}

## 설계도 규칙
- questions는 꼭 {n}개다. 학습지에 나올 차례대로 쓴다. 학습지 유형: {kind}.
- goal: 그 문항으로 무엇을 확인하는지 한 줄. context: 문항의 상황 한 줄(같은 상황을 그대로 반복하지 않는다).
- qtype은 문항 형식, level은 기억·이해·적용·이유 설명 중 하나다. 한 형식만 몰아 쓰지 않고, 적용과 이유 설명을 넣는다.
- figure_kind: 그 문항 하나만 보고 푸는 그림이 있으면 아래 그림 종류 중 하나, 없으면 빈 글자.
  그림이 필요한 문항은 최소 {minimum}개다. 수·도형·측정·자료·순서·위치·대화처럼 그림으로 보면 쉬워지는 문항에 붙인다.
- figure_note: 그림에 들어갈 수·이름과 □로 가릴 칸을 짧게 쓴다. 그림의 수는 문항·정답과 꼭 맞아야 하고,
  정답을 그대로 보여 주면 안 되는 그림은 가릴 칸을 적는다. 그림이 없으면 빈 글자.
- 그림은 풀이에 실제로 쓰여야 한다: 세거나 읽거나 비교할 것이 그림에 있어야 한다. 이름표 단 카드 하나씩 놓는 장식 그림
  (예: 달걀·식초, 리본·가위)은 그림으로 세지 않으니 정하지 않는다. 그림 이름표에 정답 낱말을 쓰지 않는다.
- 묶음 그림(groups)은 같은 수씩 묶을 때(곱셈·나눗셈)만 쓴다. 수가 다른 두 덩어리(덧셈·모으기·가르기)는 scene의 counts로 그린다. 나눗셈은 나눈 뒤 모습(몫)을 그리면 답이 보이므로 나누기 전 전체를 scene의 counts로 그린다.
- 그림 카드에 그린 개수(counts)는 이름표의 수·문제의 수와 같게 한다(이름표가 '물건 13개'면 13개).
- 수 모형·수직선은 문항에 나오는 수와 정답을 그 그림으로 확인할 수 있게 정한다(수직선 범위 안에 답이 있게).

## 그림 종류
{diagrams.guide()}
"""


def parse(data: dict, n: int, minimum: int, kind: str = "standard") -> tuple[list[dict], list[str]]:
    """설계도를 읽어 (문항 목록, 부족 사유)를 돌려준다. 문항 수가 다르면 ValueError."""
    raw = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(raw, list) or len(raw) != n:
        raise ValueError("설계도의 문항 수가 요청과 다릅니다.")
    questions = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("설계도 문항 형식이 올바르지 않습니다.")
        q = {k: str(item.get(k) or "").strip() for k in ("goal", "qtype", "level", "context", "figure_kind", "figure_note")}
        if q["figure_kind"] not in diagrams.KINDS:
            q["figure_kind"], q["figure_note"] = "", ""
        questions.append(q)
    why = []
    planned = sum(bool(q["figure_kind"]) for q in questions)
    if planned < minimum:
        why.append(f"그림 문항 {planned}/{minimum}")
    levels = {q["level"] for q in questions}
    if kind in ("standard", "test") and n >= 4 and not {"적용", "이유 설명"} <= levels:
        why.append("수준 부족")
    counts = [sum(q["qtype"] == t for q in questions) for t in QTYPES]
    if n >= 4 and max(counts, default=0) * 3 > n * 2:
        why.append("형식 편중")
    return questions, why


def instruction(plan: list[dict]) -> str:
    lines = ["## 설계도 (이 순서와 계획대로 쓴다)",
             "그림을 정한 문항은 그 문항의 figure_json(여러 문항이 함께 보면 바로 앞 diagram 블록)에 그 종류로 그리고, "
             "그림의 수·이름을 문항·정답과 맞춘다. 그림을 정하지 않은 문항에는 그림을 억지로 넣지 않는다."]
    for i, q in enumerate(plan, 1):
        figure = f"그림: {q['figure_kind']} ({q['figure_note']})" if q.get("figure_kind") else "그림 없음"
        lines.append(f"{i}. [{q.get('qtype', '')}·{q.get('level', '')}] {q.get('goal', '')} — 상황: {q.get('context', '')} — {figure}")
    return "\n".join(lines)


def _figured(ws: Worksheet, index: int) -> bool:
    """문항에 풀이에 쓰이는 그림이 있는지. 한 도식을 뒤따르는 여러 문항이 함께 보면(사이에 문항·설명 글만) 모두 그림 있음.
    장식 그림(quality.is_decorative)은 그림으로 세지 않는다."""
    if has_figure(ws, index):
        return not is_decorative(figure_of(ws, index), ws.blocks[index])
    for block in reversed(ws.blocks[:index]):
        if block.type == "diagram":
            return bool(block.diagram) and not is_decorative(block.diagram, ws.blocks[index])
        if block.type not in QUESTION_TYPES and block.type != "text":
            return False
    return False


def compliance_issues(ws: Worksheet, plan: list[dict] | None, minimum: int) -> list[dict]:
    """설계도대로 그림이 들어갔는지. 종류는 강요하지 않는다(다른 그림이라도 붙어 있으면 된다)."""
    q_index = [i for i, b in enumerate(ws.blocks) if b.type in QUESTION_TYPES]
    fix = "설계도에서 정한 그림을 그 문항의 figure_json으로 넣고, 그림의 수를 문항·정답과 맞춘다."
    if plan:
        found = []
        for number, (step, index) in enumerate(zip(plan, q_index), 1):
            if step.get("figure_kind") and not _figured(ws, index):
                why = ("풀이에 쓰이지 않는 장식 그림(이름표 단 카드 하나씩)만 있습니다." if is_decorative(figure_of(ws, index), ws.blocks[index])
                       else "그림이 없습니다.")
                found.append(dict(category="figure", question=number,
                                  evidence=f"설계도에서 {step['figure_kind']} 그림을 정했는데 {why}", fix=fix))
        return found
    have = sum(_figured(ws, i) for i in q_index)
    if have < minimum:
        return [dict(category="figure", question=0,
                     evidence=f"그림이 붙은 문항이 {have}개로 최소 {minimum}개보다 적습니다.",
                     fix="그림으로 보면 쉬워지는 문항을 골라 풀이에 실제로 쓰이는 figure_json 그림(측정·순환·지도·대화·만화·그래프 등)을 넣고 수를 문항·정답과 맞춘다. 이름표 카드 1개씩 놓는 장식용 scene은 넣지 않는다.")]
    return []
