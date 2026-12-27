"""첫 화면 '오늘 10분 추천 1장' 원클릭 종합 학습지 생성기 (AI 키 불필요).

학년(1~6학년)만 고르면 그 학년 교육과정에 맞는 수학 계산·그림 문장제·생활 수학·국어·영어·사회/과학을
딱 10분 분량(6문항)으로 골고루 섞어 A4 한 장 학습지와 정답·풀이를 즉시 만든다.
"""
from __future__ import annotations

from random import Random

from . import arithmetic, subjects as subject_engine, verify
from .schema import QUESTION_TYPES, Block, Worksheet


def _pick_subject_questions(
    subj: str, grade: int, need: int, difficulty: str, rng: Random,
) -> list[Block]:
    topics = subject_engine.TOPICS.get(subj, {}).get(grade, ())
    if not topics:
        return []
    topic = topics[rng.randrange(len(topics))]
    cap = subject_engine.max_count(subj, grade, topic)
    ws = next(iter(subject_engine.make(
        subj, grade, topic, count=min(max(need + 1, 2), cap),
        difficulty=difficulty, mode=subject_engine.MODES[0], seed=rng.randint(1, 999_999),
    ).values()))
    out = [b for b in ws.blocks if b.type in QUESTION_TYPES]
    return out[:need]


def make_daily_10min(
    grade: int,
    *,
    difficulty: str = "보통",
    seed: int | None = None,
) -> Worksheet:
    """학년별 오늘의 10분 추천 학습지(6문항)를 AI 키 없이 즉시 만든다."""
    g = max(1, min(6, int(grade)))
    rng = Random(seed)

    # 1) 수학 계산 워밍업 (drill 4문제 1묶음)
    arith_topics = arithmetic.TOPICS[g]
    t_calc = arith_topics[rng.randrange(len(arith_topics))]
    ws_calc = next(iter(arithmetic.make(
        g, t_calc, count=4, difficulty=difficulty, mode=arithmetic.MODES[0],
        seed=rng.randint(1, 999_999), problem_format=arithmetic.FORMATS[0],
    ).values()))
    calc_blocks = [b for b in ws_calc.blocks if b.type in QUESTION_TYPES][:1]

    # 2) 수학 그림 문장제
    t_word = arith_topics[rng.randrange(len(arith_topics))]
    word_need = 2 if g <= 2 else 1
    ws_word = next(iter(arithmetic.make(
        g, t_word, count=word_need + 1, difficulty=difficulty, mode=arithmetic.MODES[0],
        seed=rng.randint(1, 999_999), problem_format=arithmetic.FORMATS[1],
    ).values()))
    word_blocks = [b for b in ws_word.blocks if b.type in QUESTION_TYPES][:word_need]

    # 3) 수학 생활 1문항
    life_blocks = _pick_subject_questions("수학", g, 1, difficulty, rng)

    blocks: list[Block] = [
        Block(type="section", title="1. 수학 워밍업 (계산 · 문장제 · 생활 수학)"),
        *calc_blocks,
        *word_blocks,
        *life_blocks,
    ]

    if g <= 2:
        # 1~2학년: 국어 2문항 추가 (총 6문항)
        kor_blocks = _pick_subject_questions("국어", g, 2, difficulty, rng)
        blocks.append(Block(type="section", title="2. 국어 쏙쏙 연습"))
        blocks.extend(kor_blocks)
        sub_label = "수학 · 국어"
    else:
        # 3~6학년: 국어 1 + 영어 1 + 사회/과학 1 (총 6문항)
        kor_blocks = _pick_subject_questions("국어", g, 1, difficulty, rng)
        eng_blocks = _pick_subject_questions("영어", g, 1, difficulty, rng)
        extra_subj = rng.choice(["사회", "과학"])
        extra_blocks = _pick_subject_questions(extra_subj, g, 1, difficulty, rng)
        blocks.append(Block(type="section", title=f"2. 국어 · 영어 · {extra_subj} 한입"))
        blocks.extend(kor_blocks + eng_blocks + extra_blocks)
        sub_label = f"수학 · 국어 · 영어 · {extra_subj}"

    ws = Worksheet(
        kind="standard",
        title=f"{g}학년 오늘의 10분 추천 학습지",
        subject=sub_label,
        unit="매일 10분 골고루 연습",
        lesson="집에서 연습",
        goals=[f"{g}학년 꼭 챙길 {sub_label} 문제를 10분 안에 차근차근 풀어 보아요."],
        blocks=blocks,
    )
    verify.strip_numbers(ws)
    verify.mask_scene_answer_labels(ws)
    return ws
