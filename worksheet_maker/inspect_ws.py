"""학습지 자동 품질검사 및 프로그램 즉시 교정 (API 불필요).

완성 화면에서 언제든 현재 학습지를 검사해 선생님이 바로 확인할 수 있는 점검표와
문항별 지적 목록을 만든다. 원본 Worksheet는 절대 변경하지 않는다.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from . import verify
from .schema import QUESTION_TYPES, Worksheet

_NO_ANSWER_TYPES = frozenset({"drawing"})
_WARN_QNUM = re.compile(r"(?:^|\s|\[)(\d{1,2})\s*번")
_NORM_WS = re.compile(r"[\s.,?!·…\"'“”‘’()（）\[\]]+")


@dataclass(frozen=True)
class CheckCategory:
    key: str
    label: str
    ok: bool
    summary: str


@dataclass(frozen=True)
class Finding:
    category: str
    question: int  # 1부터 시작하는 문항 번호 (학습지 전체면 0)
    block_index: int  # ws.blocks 배열 위치 (해당 없으면 -1)
    message: str
    fixable_locally: bool = False


@dataclass(frozen=True)
class Inspection:
    categories: tuple[CheckCategory, ...]
    findings: tuple[Finding, ...]
    problem_questions: tuple[int, ...]
    problem_block_indices: tuple[int, ...]
    local_fix_count: int

    @property
    def ok(self) -> bool:
        return not self.findings


def question_block_map(ws: Worksheet) -> dict[int, int]:
    """문항 번호(1..N) → ws.blocks 배열 위치. drill 묶음은 해당 블록 1개로 연결한다."""
    out: dict[int, int] = {}
    q_num = 0
    for idx, b in enumerate(ws.blocks):
        if b.type in QUESTION_TYPES:
            q_num += 1
            out[q_num] = idx
    return out


def _reduce_for_grade(grade: int | None, level: str = "elementary") -> bool:
    if grade is not None:
        return grade >= 5
    return level == "upper"


def _norm_text(text: str) -> str:
    cleaned = re.sub(r"\[\[.*?\]\]", "", text or "")
    return _NORM_WS.sub("", cleaned).lower()


def _parse_qnum(text: str) -> int:
    m = _WARN_QNUM.search(text or "")
    return int(m.group(1)) if m else 0


def _duplicate_and_empty_findings(ws: Worksheet, qmap: dict[int, int]) -> list[Finding]:
    findings: list[Finding] = []
    seen_body: dict[str, int] = {}
    q_num = 0
    for idx, b in enumerate(ws.blocks):
        if b.type not in QUESTION_TYPES:
            continue
        q_num += 1
        # 1) 빈 정답 (그리기 제외)
        if b.type not in _NO_ANSWER_TYPES and not b.answer_text().strip():
            findings.append(Finding("duplicate", q_num, idx, f"{q_num}번: 정답이 비어 있어요."))
        # 2) 선택형 보기 부족·빈 보기
        if b.type == "multiple_choice":
            non_empty = [o.strip() for o in b.items if str(o).strip()]
            if len(non_empty) < 2:
                findings.append(Finding("duplicate", q_num, idx, f"{q_num}번: 선택지 보기가 2개보다 적어요."))
        # 3) 반복 연습 묶음 안의 중복 계산식
        if b.type == "drill":
            seen_items: dict[str, int] = {}
            for k, item in enumerate(b.items, 1):
                key = _norm_text(item)
                if not key:
                    continue
                if key in seen_items:
                    findings.append(Finding(
                        "duplicate", q_num, idx,
                        f"{q_num}번 묶음의 ({seen_items[key]})번과 ({k})번 문제가 같아요.",
                    ))
                    break
                seen_items[key] = k
            continue
        # 4) 문항 본문 중복 (그림이 다르면 별개, 선택형은 보기까지 같을 때 중복으로 본다)
        key = _norm_text(b.body or b.title)
        if b.type == "multiple_choice" and b.items:
            key += "|" + "|".join(sorted(_norm_text(o) for o in b.items))
        if b.figure:
            key += "|" + json.dumps(b.figure, sort_keys=True, ensure_ascii=False)
        if len(key) >= 8:
            if key in seen_body:
                prev_q = seen_body[key]
                findings.append(Finding("duplicate", q_num, idx, f"{q_num}번이 {prev_q}번과 같은 문제예요."))
            else:
                seen_body[key] = q_num
    return findings


def _figure_present(ws: Worksheet) -> bool:
    return any(b.figure or (b.type == "diagram" and b.diagram) for b in ws.blocks)


def inspect_worksheet(
    ws: Worksheet,
    *,
    grade: int | None = None,
    level: str = "elementary",
    warnings: list[str] | tuple[str, ...] = (),
) -> Inspection:
    """현재 학습지를 프로그램으로 검사해 점검표와 문항별 지적을 돌려준다."""
    copy = ws.model_copy(deep=True)
    qmap = question_block_map(copy)
    reduce = _reduce_for_grade(grade, level)
    findings: list[Finding] = []

    # 1. 계산·수 읽기 검산 (사본에 실행해 실제 고쳐질 오류가 있는지 확인)
    calc_copy = copy.model_copy(deep=True)
    calc_fixes = verify.check(calc_copy, reduce=reduce) + verify.check_number_words(calc_copy)
    calc_findings: list[Finding] = []
    for note in calc_fixes:
        qn = _parse_qnum(note)
        calc_findings.append(Finding(
            "calc", qn, qmap.get(qn, -1),
            note if qn else f"계산 검산 확인: {note}",
            fixable_locally=True,
        ))
    findings.extend(calc_findings)

    # 2. 그림과 문제 수량·자릿값 일치
    fig_issues = verify.figure_issues(copy) + verify.place_value_issues(copy)
    fig_findings = [
        Finding("figure", qn, qmap.get(qn, -1), f"{qn}번: {msg}" if qn else msg)
        for qn, msg in fig_issues
    ]
    findings.extend(fig_findings)

    # 3. 정답 노출 (영어 이름표·대화, 풀이 예시 복제, 그림 카드 정답 이름표)
    leak_issues = verify.answer_shown(copy) + verify.example_leaks(copy)
    leak_findings = [
        Finding("leak", qn, qmap.get(qn, -1), f"{qn}번: {msg}" if qn else msg)
        for qn, msg in leak_issues
    ]
    mask_copy = copy.model_copy(deep=True)
    masked_count = verify.mask_scene_answer_labels(mask_copy)
    if masked_count and not leak_findings:
        leak_findings.append(Finding(
            "leak", 0, -1,
            f"그림 카드 이름표에 정답이 그대로 적힌 곳 {masked_count}개를 가릴 수 있어요.",
            fixable_locally=True,
        ))
    findings.extend(leak_findings)

    # 4. 자료 연결 ('위 글/표/그림을 보고'인데 자료가 없는 경우)
    src_issues = verify.missing_sources(copy)
    src_findings = [
        Finding("source", qn, qmap.get(qn, -1), f"{qn}번: {msg}" if qn else msg)
        for qn, msg in src_issues
    ]
    # 잘못된 편집으로 미션 단서가 사라졌을 때 안내한다.
    if copy.lesson == "융합 미션":
        sections = [i for i, b in enumerate(copy.blocks) if b.type == "section"]
        if not sections or not qmap or copy.blocks[max(qmap.values())].type != "essay":
            src_findings.append(Finding("source", 0, -1, "마지막 미션의 질문이 있는지 확인해 주세요."))
        for num, start in enumerate(sections, 1):
            end = sections[num] if num < len(sections) else len(copy.blocks)
            if (num < len(sections) and not copy.blocks[start].title.startswith(f"미션 {num} ")) or not any(
                start < i < end for i in qmap.values()
            ):
                src_findings.append(Finding("source", 0, -1, f"미션 {num}의 순서와 빠진 문제를 확인해 주세요."))
        for q, i in qmap.items():
            b = copy.blocks[i]
            if "미션 2에서 구한" in b.body and not any(x.figure.get("kind") == "cylinder" for x in copy.blocks[:i]):
                src_findings.append(Finding("source", q, i, f"{q}번에 필요한 물의 양을 읽을 그림이 없어요."))
    findings.extend(src_findings)

    # 5. 중복 문항·빈 정답·보기 점검
    dup_findings = _duplicate_and_empty_findings(copy, qmap)
    findings.extend(dup_findings)

    # 6. 생성 시 AI 검토가 남긴 주의 항목 (학년 적합성·사실 확인 등)
    warn_findings: list[Finding] = []
    for raw in warnings or ():
        text = str(raw).strip()
        if not text:
            continue
        qn = _parse_qnum(text)
        warn_findings.append(Finding("ai_review", qn, qmap.get(qn, -1), text))
    findings.extend(warn_findings)

    has_fig = _figure_present(copy)
    categories = [
        CheckCategory(
            "calc", "계산·수 읽기 정답 검산", not calc_findings,
            "검산 가능한 식에서 오류를 찾지 못했어요" if not calc_findings else f"{len(calc_findings)}건 수정 필요 (바로잡기 가능)",
        ),
        CheckCategory(
            "figure", "그림과 문제 수량 일치", not fig_findings,
            ("확인 가능한 수량에 이상이 없어요" if has_fig else "그림 없음 (확인 완료)") if not fig_findings else f"{len(fig_findings)}건 확인 필요",
        ),
        CheckCategory(
            "leak", "정답 노출 확인", not leak_findings,
            "정답 노출 없음" if not leak_findings else f"{len(leak_findings)}건 노출 가능성",
        ),
        CheckCategory(
            "source", "자료·문항 연결 확인", not src_findings,
            "자료와 문항 연결 정상" if not src_findings else f"{len(src_findings)}건 자료 누락",
        ),
        CheckCategory(
            "duplicate", "중복 문항·빈 정답 확인", not dup_findings,
            "중복 문항·빈 정답 없음" if not dup_findings else f"{len(dup_findings)}건 확인 필요",
        ),
    ]
    if warn_findings:
        categories.append(CheckCategory(
            "ai_review", "AI 검토 주의 사항", False, f"{len(warn_findings)}건 확인 필요",
        ))

    problem_qs = sorted({f.question for f in findings if f.question > 0 and f.block_index >= 0})
    problem_idxs = tuple(qmap[q] for q in problem_qs)
    local_fix_count = sum(1 for f in findings if f.fixable_locally)
    return Inspection(
        categories=tuple(categories),
        findings=tuple(findings),
        problem_questions=tuple(problem_qs),
        problem_block_indices=problem_idxs,
        local_fix_count=local_fix_count,
    )


def apply_local_fixes(
    ws: Worksheet,
    *,
    grade: int | None = None,
    level: str = "elementary",
) -> tuple[Worksheet, list[str]]:
    """AI 호출 없이 프로그램 검산·이름표 가리기만으로 바로잡을 수 있는 오류를 고친다."""
    fixed = ws.model_copy(deep=True)
    reduce = _reduce_for_grade(grade, level)
    notes: list[str] = []
    verify.strip_numbers(fixed)
    notes.extend(verify.check(fixed, reduce=reduce))
    notes.extend(verify.check_number_words(fixed))
    masked = verify.mask_scene_answer_labels(fixed)
    if masked:
        notes.append(f"그림 카드 이름표 정답 노출 {masked}곳을 가렸어요.")
    return fixed, notes
