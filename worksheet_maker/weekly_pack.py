"""'이번 주 매일 10분' 5일치 공부 꾸러미 + 도장판 표지 + 학부모용 통합 정답지 생성기.

AI 키 없이 1~6학년의 수학(계산·그림 문장제)·국어·영어·사회·과학·우리 가족 융합 미션을
월~금 5일치로 자동 구성해 단일 A4 인쇄용 HTML로 묶어 준다.
"""
from __future__ import annotations

import re
from random import Random

from markupsafe import escape

from . import arithmetic, missions, render as render_mod, subjects as subject_engine
from .render import grade_level
from .schema import Worksheet
from .theme import Theme

DAYS = ("월요일", "화요일", "수요일", "목요일", "금요일")

# 요일마다 고를 수 있는 활동 종류
SLOT_KINDS_LOWER = ("수학 계산식", "수학 그림 문장제", "수학 생활", "국어")
SLOT_KINDS_UPPER = ("수학 계산식", "수학 그림 문장제", "수학 생활", "국어", "영어", "사회", "과학", "융합 미션")


def slot_kinds_for(grade: int) -> tuple[str, ...]:
    return SLOT_KINDS_LOWER if grade <= 2 else SLOT_KINDS_UPPER


def default_plan(grade: int) -> list[str]:
    """학년에 맞는 월~금 5일 기본 추천 공부 계획."""
    if grade <= 2:
        return ["수학 계산식", "국어", "수학 그림 문장제", "수학 생활", "국어"]
    return ["수학 계산식", "국어", "수학 그림 문장제", "영어", "융합 미션"]


def _make_day_worksheet(
    day_idx: int, grade: int, slot_kind: str, difficulty: str, rng: Random,
) -> Worksheet:
    day_name = DAYS[day_idx]
    seed = rng.randint(1, 999_999)
    if slot_kind == "수학 계산식":
        topics = arithmetic.TOPICS[grade]
        topic = topics[rng.randrange(len(topics))]
        ws = next(iter(arithmetic.make(
            grade, topic, count=8, difficulty=difficulty, mode=arithmetic.MODES[0],
            seed=seed, problem_format=arithmetic.FORMATS[0],
        ).values()))
    elif slot_kind == "수학 그림 문장제":
        topics = arithmetic.TOPICS[grade]
        topic = topics[rng.randrange(len(topics))]
        ws = next(iter(arithmetic.make(
            grade, topic, count=4, difficulty=difficulty, mode=arithmetic.MODES[0],
            seed=seed, problem_format=arithmetic.FORMATS[1],
        ).values()))
    elif slot_kind == "수학 생활":
        topics = subject_engine.TOPICS["수학"][grade]
        topic = topics[rng.randrange(len(topics))]
        ws = next(iter(subject_engine.make(
            "수학", grade, topic, count=min(5, subject_engine.max_count("수학", grade, topic)),
            difficulty=difficulty, mode=subject_engine.MODES[0], seed=seed,
        ).values()))
    elif slot_kind == "융합 미션" and grade >= 3:
        m_topics = missions.topics_for(grade)
        topic = m_topics[rng.randrange(len(m_topics))]
        ws = next(iter(missions.make(
            topic, grade=grade, difficulty=difficulty, mode=missions.MODES[0],
            seeds=missions.new_seeds(Random(seed)),
        ).values()))
    else:
        subj = slot_kind if slot_kind in subject_engine.TOPICS and grade in subject_engine.TOPICS[slot_kind] else "국어"
        topics = subject_engine.TOPICS[subj][grade]
        topic = topics[rng.randrange(len(topics))]
        ws = next(iter(subject_engine.make(
            subj, grade, topic, count=min(5, subject_engine.max_count(subj, grade, topic)),
            difficulty=difficulty, mode=subject_engine.MODES[0], seed=seed,
        ).values()))

    ws.lesson = f"{day_name} · {day_idx + 1}일차"
    return ws


def build_weekly_worksheets(
    grade: int,
    plan: list[str] | None = None,
    *,
    difficulty: str = "보통",
    seed: int | None = None,
) -> list[tuple[str, str, Worksheet]]:
    """[(요일, 활동종류, Worksheet), ...] 5일치를 생성한다."""
    rng = Random(seed)
    slots = list(plan) if plan else default_plan(grade)
    if len(slots) != len(DAYS):
        slots = (slots + default_plan(grade))[: len(DAYS)]
    return [(DAYS[i], slots[i], _make_day_worksheet(i, grade, slots[i], difficulty, rng)) for i in range(len(DAYS))]


def _cover_html(
    grade: int,
    days_items: list[tuple[str, str, Worksheet]],
    *,
    title: str,
    child_name: str,
) -> str:
    rows = []
    for idx, (day, slot, ws) in enumerate(days_items, 1):
        rows.append(
            f"<tr>"
            f"<td class='wk-day'><b>{escape(day)}</b><br><span class='wk-sub'>{idx}일차</span></td>"
            f"<td class='wk-topic'><b>{escape(ws.title)}</b><br><span class='wk-sub'>{escape(slot)} · {escape(ws.subject)}</span></td>"
            f"<td class='wk-date'>&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;</td>"
            f"<td class='wk-stamp'><div class='stamp-circle'>도장</div></td>"
            f"<td class='wk-mood'>😊 &nbsp; 😐 &nbsp; 😣</td>"
            f"</tr>"
        )
    name_line = escape(child_name.strip()) if child_name.strip() else "________________"
    return (
        "<main class='sheet wk-cover'>"
        "<div class='wk-hero'>"
        f"<div class='wk-badge'>초등 {grade}학년 · 이번 주 매일 10분 공부 꾸러미</div>"
        f"<h1 class='wk-title'>{escape(title)}</h1>"
        f"<p class='wk-name'>이름: <b>{name_line}</b> &nbsp;&nbsp; 기간: ____년 ___월 ___일 ~ ___월 ___일</p>"
        "</div>"
        "<h2 class='wk-sec'>🗓️ 이번 주 공부 도장판</h2>"
        "<p class='wk-desc'>하루에 한 장씩 풀고, 다 푼 날 도장이나 스티커를 붙이고 기분에 동그라미 해 보세요!</p>"
        "<table class='wk-table'>"
        "<thead><tr><th style='width:14%'>요일</th><th>오늘 공부할 내용</th><th style='width:13%'>푼 날짜</th>"
        "<th style='width:14%'>완료 도장</th><th style='width:17%'>오늘 기분</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
        "<div class='wk-note-box'>"
        "<div class='wk-note-title'>💌 이번 주 부모님 응원 한마디</div>"
        "<div class='wk-note-line'></div><div class='wk-note-line'></div>"
        "</div>"
        "<p class='wk-tip'>💡 인쇄 안내: 이 파일은 <b>표지(1쪽) → 월~금 학습지 → 맨 뒤 학부모용 통합 정답지</b> 순서예요. "
        "인쇄한 뒤 맨 뒤 정답지만 따로 떼어 보관하시면 편해요.</p>"
        "</main>"
    )


def render_weekly_pack(
    grade: int,
    plan: list[str] | None = None,
    *,
    difficulty: str = "보통",
    title: str = "",
    child_name: str = "",
    theme: Theme | None = None,
    footer: str = "",
    seed: int | None = None,
) -> tuple[str, list[tuple[str, str, Worksheet]]]:
    """5일치 공부 꾸러미(표지·도장판 + 월~금 문제지 + 학부모용 통합 정답지) 단일 HTML을 만든다."""
    th = theme or Theme()
    lv = grade_level(grade)
    days_items = build_weekly_worksheets(grade, plan, difficulty=difficulty, seed=seed)
    pack_title = title.strip() or f"{grade}학년 이번 주 매일 10분 공부 꾸러미"

    rendered_docs = [
        render_mod.render(
            ws, level=lv, footer=footer, theme=th,
            show_answers=True, show_print_button=False,
            per_page=0, include_saved_data=False,
        )
        for _, _, ws in days_items
    ]
    first = rendered_docs[0]
    head_end = first.find("</head>")
    body_open = re.search(r"<body[^>]*>", first)
    if head_end < 0 or not body_open:
        return first, days_items

    main_re = re.compile(r"<main\b[^>]*>.*?</main>", re.S)
    question_pages: list[str] = []
    answer_pages: list[str] = []
    for (day, _, ws), doc in zip(days_items, rendered_docs):
        for chunk in main_re.findall(doc):
            if "answer-sheet" in chunk[:120]:
                # 정답지 머리말에 요일 라벨을 붙여 학부모가 한눈에 찾게 한다
                tagged = chunk.replace(
                    '<span class="tag">정답과 해설</span>',
                    f'<span class="tag">{escape(day)} 정답과 해설</span>',
                    1,
                )
                tagged = re.sub(r'<main\s+class="([^"]*)"', r'<main class="\1 wk-page"', tagged, count=1)
                answer_pages.append(tagged)
            else:
                paged = re.sub(r'<main\s+class="([^"]*)"', r'<main class="\1 wk-page"', chunk, count=1)
                question_pages.append(paged)

    cover = _cover_html(grade, days_items, title=pack_title, child_name=child_name)
    ans_divider = (
        "<main class='sheet wk-page wk-ans-cover'>"
        "<div class='wk-ans-inner'>"
        "<div class='wk-cut'>✂️ 여기서부터 학부모 보관용 정답·해설지입니다</div>"
        f"<h2>{escape(pack_title)} · 5일치 정답 모음</h2>"
        "<p>아이에게 앞쪽 학습지(표지 + 월~금)만 나눠 주고, 뒤쪽 정답지는 따로 보관해 채점에 활용해 주세요.</p>"
        "</div></main>"
    )

    extra_css = """<style>
.wk-page { break-before: page; }
.wk-bar { position: fixed; top: 12px; right: 12px; z-index: 20; display: flex; gap: 8px; }
@media print { .wk-bar { display: none; } }
.wk-cover { display: flex; flex-direction: column; justify-content: space-between; }
.wk-hero {
  background: var(--c-tint, #f2f7ff); border: 2px solid var(--c-main, #1d5fd6);
  border-radius: 5mm; padding: 8mm 7mm; text-align: center; margin-bottom: 6mm;
}
.wk-badge {
  display: inline-block; background: var(--c-main, #1d5fd6); color: #fff;
  font-size: 9.5pt; font-weight: 700; padding: 1.2mm 4.5mm; border-radius: 999px; margin-bottom: 3mm;
}
.wk-title { margin: 0 0 3mm; font-size: 20pt; color: var(--c-dark, #163b85); }
.wk-name { margin: 0; font-size: 11pt; color: var(--c-ink, #1c2434); }
.wk-sec { margin: 2mm 0 1.5mm; font-size: 13pt; color: var(--c-dark, #163b85); }
.wk-desc { margin: 0 0 3mm; font-size: 9.5pt; color: var(--c-muted, #4b5d7a); }
.wk-table { width: 100%; border-collapse: collapse; margin-bottom: 6mm; }
.wk-table th, .wk-table td { border: 1pt solid var(--c-border, #b8d0f8); padding: 3.5mm 3mm; vertical-align: middle; }
.wk-table th { background: var(--c-tint2, #e5efff); font-size: 9.5pt; text-align: center; color: var(--c-dark, #163b85); }
.wk-day, .wk-date, .wk-stamp, .wk-mood { text-align: center; }
.wk-sub { font-size: 8.5pt; color: var(--c-muted, #4b5d7a); }
.stamp-circle {
  width: 14mm; height: 14mm; border-radius: 50%; margin: 0 auto;
  border: 1.2pt dashed var(--c-main, #1d5fd6); color: var(--c-border, #b8d0f8);
  display: flex; align-items: center; justify-content: center; font-size: 8pt; font-weight: 700;
}
.wk-note-box {
  border: 1.2pt solid var(--c-border, #b8d0f8); border-radius: 3.5mm; padding: 4mm 5mm; background: #fafcff;
}
.wk-note-title { font-weight: 700; font-size: 10.5pt; color: var(--c-dark, #163b85); margin-bottom: 2mm; }
.wk-note-line { height: 9mm; border-bottom: 0.7pt dashed var(--c-border, #b8d0f8); }
.wk-tip { margin: 4mm 0 0; font-size: 8.8pt; color: var(--c-muted, #4b5d7a); text-align: center; }
.wk-ans-cover { display: flex; align-items: center; justify-content: center; }
.wk-ans-inner {
  width: 100%; text-align: center; border: 2pt dashed var(--c-border, #b8d0f8);
  border-radius: 5mm; padding: 14mm 10mm; background: var(--c-tint, #f2f7ff);
}
.wk-cut { font-size: 11pt; font-weight: 700; color: var(--c-main, #1d5fd6); margin-bottom: 4mm; }
</style>
"""
    btn = (
        '<div class="wk-bar">'
        '<button class="print-btn" style="position:static" type="button" onclick="window.print()">'
        '🖨️ 5일치 꾸러미 한 번에 인쇄하기</button></div>'
    )
    html = (
        first[:head_end]
        + extra_css
        + first[head_end:body_open.end()]
        + "\n"
        + btn
        + "\n"
        + cover
        + "\n"
        + "\n".join(question_pages)
        + "\n"
        + ans_divider
        + "\n"
        + "\n".join(answer_pages)
        + "\n</body>\n</html>"
    )
    return html, days_items
