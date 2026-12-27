"""틀린 문제 번호만 체크하면 핵심 요령 + 쌍둥이 복습 문제 + 한 단계 응용으로 '오답 클리닉 1장'을 만든다.

- 수학(계산식·그림 문장제)·5과목·융합 미션 학습지는 AI 키 없이 즉시 오프라인 생성.
- 일반 AI 학습지/불러온 파일은 API 키가 있으면 AI로 쌍둥이 클리닉 생성,
  키가 없어도 계산식 변형 또는 원문항 재도전 복습지로 바로 만든다.
"""
from __future__ import annotations

import re
from random import Random

from . import arithmetic, classroom, missions, subjects as subject_engine, verify
from .schema import QUESTION_TYPES, Block, Worksheet

_NEXT_LEVEL = {"쉬움": "보통", "보통": "어려움", "어려움": "어려움"}
_EXPR_RE = re.compile(r"(\d+)\s*([+\-×÷*/])\s*(\d+)")


def _question_blocks(ws: Worksheet) -> list[tuple[int, Block]]:
    """(1-based 문항 번호, Block) 목록을 돌려준다."""
    out: list[tuple[int, Block]] = []
    q_no = 0
    for b in ws.blocks:
        if b.type in QUESTION_TYPES:
            q_no += 1
            out.append((q_no, b))
    return out


def _block_key(b: Block) -> str:
    """같은 질문 문구를 공유하더라도 그림·보기·정답이 다르면 다른 문항으로 구분한다."""
    fig = repr(b.figure) if b.figure else ""
    return f"{b.type}|{b.body}|{tuple(b.items)}|{b.answer}|{fig}"


def _fresh_from_settings(
    settings: dict, need: int, *, difficulty: str, existing_keys: set[str], rng: Random,
) -> list[Block]:
    """기존 과목·수학·미션 설정에서 원문항과 겹치지 않는 새 문항을 뽑는다."""
    subj = settings.get("subject", "수학")
    grade = int(settings.get("grade", 3))
    topic = settings.get("topic", "")
    collected: list[Block] = []
    seen = set(existing_keys)

    for _ in range(3):
        if len(collected) >= need:
            break
        sub_seed = rng.randint(1, 999_999)
        if subj == "수학" and topic in arithmetic.TOPICS.get(grade, ()):
            pfmt = settings.get("problem_format", arithmetic.FORMATS[0])
            ws = next(iter(arithmetic.make(
                grade, topic, count=max(need + 2, 6), difficulty=difficulty,
                mode=arithmetic.MODES[0], seed=sub_seed, problem_format=pfmt,
            ).values()))
            for b in ws.blocks:
                if b.type == "drill":
                    fresh_items = [it for it in b.items if it not in seen]
                    if fresh_items:
                        picked = fresh_items[: max(need, 4)]
                        seen.update(picked)
                        collected.append(b.model_copy(update={"items": picked}))
                        return collected
                elif b.type in QUESTION_TYPES:
                    k = _block_key(b)
                    if k not in seen:
                        seen.add(k)
                        collected.append(b)
        elif subj == "융합 미션":
            m_ws = next(iter(missions.make(
                topic, grade=grade, difficulty=difficulty, mode=missions.MODES[0],
                design=settings.get("design"), seeds=missions.new_seeds(Random(sub_seed)),
            ).values()))
            for b in m_ws.blocks:
                if b.type in QUESTION_TYPES:
                    k = _block_key(b)
                    if k not in seen:
                        seen.add(k)
                        collected.append(b)
        else:
            if subj in subject_engine.TOPICS and grade in subject_engine.TOPICS[subj] and topic in subject_engine.TOPICS[subj][grade]:
                cap = subject_engine.max_count(subj, grade, topic)
                s_ws = next(iter(subject_engine.make(
                    subj, grade, topic, count=min(max(need + 2, 4), cap),
                    difficulty=difficulty, mode=subject_engine.MODES[0], seed=sub_seed,
                ).values()))
                for b in s_ws.blocks:
                    if b.type in QUESTION_TYPES:
                        k = _block_key(b)
                        if k not in seen:
                            seen.add(k)
                            collected.append(b)
    return collected[:need]


def _mutate_arithmetic_block(b: Block, rng: Random, delta_choices: tuple[int, ...] = (2, 3, 5, -2, -3)) -> Block | None:
    """설정이 없는 일반 학습지에서도 단순 사칙연산 문항은 숫자만 바꿔 쌍둥이 문제를 만든다."""
    text = b.body or ""
    m = _EXPR_RE.search(text)
    if not m:
        return None
    a, op, c = int(m.group(1)), m.group(2), int(m.group(3))
    if op in ("/", "÷"):
        return None  # 나눗셈은 나누어떨어짐 유지가 필요해 안전하게 건너뜀
    for _ in range(8):
        da = rng.choice(delta_choices)
        dc = rng.choice(delta_choices)
        na, nc = a + da, c + dc
        if na <= 0 or nc <= 0:
            continue
        if op == "-" and na <= nc:
            continue
        if (na, nc) == (a, c):
            continue
        new_body = text[: m.start()] + f"{na} {op} {nc}" + text[m.end():]
        ans_val = na + nc if op == "+" else (na - nc if op == "-" else na * nc)
        return Block(
            type="short_answer",
            body=new_body,
            answer=str(ans_val),
            solution=f"{na} {op} {nc} = {ans_val}입니다.",
        )
    return None


def build_offline_clinic(
    ws: Worksheet,
    wrong_numbers: list[int],
    *,
    settings: dict | None = None,
    seed: int | None = None,
) -> Worksheet:
    """AI 키 없이 틀린 번호에 맞춘 오답 클리닉 1장을 만든다."""
    q_map = dict(_question_blocks(ws))
    picked_nums = [n for n in sorted(set(wrong_numbers)) if n in q_map]
    if not picked_nums:
        raise ValueError("복습할 틀린 문제 번호를 1개 이상 골라 주세요.")

    rng = Random(seed)
    wrong_blocks = [q_map[n] for n in picked_nums]
    existing_keys = {_block_key(b) for b in ws.blocks if b.type in QUESTION_TYPES} | {
        it for b in ws.blocks if b.type == "drill" for it in b.items
    }
    existing_bodies = {b.body for b in ws.blocks if b.body}

    # 1단계: 핵심 요령 상자
    tip_items: list[str] = []
    seen_tips: set[str] = set()
    for n, b in zip(picked_nums, wrong_blocks):
        hint = classroom._hint(b)
        tip = classroom._teaching_tip(ws, b)
        line = hint or tip or "문제를 끝까지 읽고 구하려는 것이 무엇인지 먼저 밑줄 그어 보세요."
        if line not in seen_tips:
            seen_tips.add(line)
            tip_items.append(f"{n}번 복습 요령: {line}")

    blocks: list[Block] = [
        Block(type="concept", title="🎯 틀린 문제 핵심 요령", items=tip_items[:4]),
    ]

    # 2단계: 쌍둥이 복습 문제
    twin_need = min(max(len(picked_nums) * 2, 2), 6)
    base_diff = (settings or {}).get("difficulty", "보통")
    twins: list[Block] = []
    if settings:
        twins = _fresh_from_settings(settings, twin_need, difficulty=base_diff, existing_keys=existing_keys, rng=rng)
        if not twins:
            # 문항 수가 적은 단원에서 기존 문항과 모두 겹친 경우, 같은 단원의 다른 조합 또는 원문항 재도전으로 채운다
            twins = _fresh_from_settings(settings, twin_need, difficulty=base_diff, existing_keys=set(), rng=rng)
    else:
        for b in wrong_blocks:
            for _ in range(2):
                mut = _mutate_arithmetic_block(b, rng)
                if mut and mut.body not in existing_bodies:
                    existing_bodies.add(mut.body)
                    twins.append(mut)
    if not twins:
        # 식이 없는 일반 문항이면 원문항을 재도전용으로 깔끔히 담는다
        twins = [b.model_copy(deep=True) for b in wrong_blocks]

    blocks.append(Block(type="section", title="1단계 · 숫자·소재만 바꾼 쌍둥이 복습"))
    blocks.extend(twins)

    # 3단계: 한 단계 응용 확인 문제 (1~2문제)
    if settings:
        up_diff = _NEXT_LEVEL.get(base_diff, "어려움")
        used = existing_keys | {_block_key(b) for b in twins}
        challenge = _fresh_from_settings(settings, min(2, max(1, len(picked_nums))),
                                         difficulty=up_diff, existing_keys=used, rng=rng)
        if challenge:
            blocks.append(Block(type="section", title="2단계 · 한 단계 응용 확인"))
            blocks.extend(challenge)

    nums_label = ", ".join(f"{n}번" for n in picked_nums[:5]) + (" 등" if len(picked_nums) > 5 else "")
    clinic_ws = Worksheet(
        kind="standard",
        title=f"{ws.title} · 오답 클리닉",
        subject=ws.subject,
        unit=ws.unit,
        lesson=f"오답 복습 ({nums_label})",
        goals=[f"틀렸던 문제({nums_label})의 핵심 요령을 익히고 비슷한 문제를 스스로 해결할 수 있어요."],
        blocks=blocks,
    )
    verify.strip_numbers(clinic_ws)
    verify.mask_scene_answer_labels(clinic_ws)
    return clinic_ws
