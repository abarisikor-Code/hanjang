"""주말용 오려서 노는 학습 보드게임 · 짝맞추기 메모리 카드 생성기 (AI 키 없이 즉시 생성).

기존 5과목·수학 문제 엔진에서 문제-정답 쌍을 뽑아:
1) A4 가로 1쪽 주사위 보드게임판 + 2쪽 부모님용 정답표
2) A4 세로 1쪽 16장(8쌍) 짝맞추기·메모리 카드(가위 점선 절취선) + 2쪽 짝 확인표
를 단일 오프라인 인쇄용 HTML로 조판한다.
"""
from __future__ import annotations

import re
from random import Random

from markupsafe import escape

from . import arithmetic, classroom, subjects as subject_engine
from .diagrams import render_svg
from .schema import QUESTION_TYPES, Block
from .theme import Theme, css_vars

_BLANK_RE = re.compile(r"\[\[(.*?)\]\]")


def available_subjects(grade: int) -> tuple[str, ...]:
    if grade <= 2:
        return ("수학", "국어")
    return ("수학", "국어", "영어", "사회", "과학")


def topics_for(grade: int, subject: str) -> tuple[str, ...]:
    if subject == "수학":
        return arithmetic.TOPICS[grade] + subject_engine.TOPICS["수학"][grade]
    return subject_engine.TOPICS.get(subject, {}).get(grade, ())


def _short_prompt(b: Block) -> str:
    if b.type == "fill_blank":
        return _BLANK_RE.sub(" (   ) ", b.body).strip()
    if b.type == "ox":
        return (b.items[0] + " (O/X)") if b.items else b.title
    return (b.body or b.title or "").strip()


def _extract_pairs(
    grade: int, subject: str, topic: str, need: int, *, difficulty: str = "보통", seed: int | None = None,
) -> list[dict]:
    """기존 엔진에서 문제-정답 쌍(최대 need개, 중복 제거)을 뽑는다."""
    rng = Random(seed)
    pairs: list[dict] = []
    seen: set[tuple[str, str]] = set()

    for attempt in range(4):
        if len(pairs) >= need:
            break
        sub_seed = rng.randint(1, 999_999)
        if subject == "수학" and topic in arithmetic.TOPICS[grade]:
            ws = next(iter(arithmetic.make(
                grade, topic, count=max(need, 12), difficulty=difficulty,
                mode=arithmetic.MODES[0], seed=sub_seed, problem_format=arithmetic.FORMATS[0],
            ).values()))
        else:
            cap = subject_engine.max_count(subject, grade, topic)
            ws = next(iter(subject_engine.make(
                subject, grade, topic, count=min(max(need, 8), cap),
                difficulty=difficulty, mode=subject_engine.MODES[0], seed=sub_seed,
            ).values()))

        for b in ws.blocks:
            if b.type == "drill":
                for it in b.items:
                    ans_list = _BLANK_RE.findall(it)
                    if not ans_list:
                        continue
                    q_txt = _BLANK_RE.sub(" □", it).strip()
                    a_txt = " / ".join(x.strip() for x in ans_list)
                    if (q_txt, a_txt) not in seen:
                        seen.add((q_txt, a_txt))
                        pairs.append({"q": q_txt, "a": a_txt, "svg": ""})
            elif b.type in QUESTION_TYPES:
                q_txt = _short_prompt(b)
                a_txt = classroom._display_answer(b).strip()
                # 객관식 정답에 '② ' 원문자가 있으면 보기 글자만 깔끔히 추출
                a_clean = re.sub(r"^[①-⑩]\s*", "", a_txt).strip() or a_txt
                if not q_txt or not a_clean or (q_txt, a_clean) in seen:
                    continue
                # 너무 긴 서술형은 카드/보드게임에 맞지 않으므로 짧게 정리
                if len(q_txt) > 58:
                    q_txt = q_txt[:56] + "…"
                if len(a_clean) > 28:
                    a_clean = a_clean[:26] + "…"
                seen.add((q_txt, a_clean))
                svg = str(render_svg(b.figure)) if b.figure else ""
                pairs.append({"q": q_txt, "a": a_clean, "svg": svg})
        # 한 단원에서 문제가 부족하면(예: 소규모 단원) 같은 과목의 다른 단원에서 보충
        if len(pairs) < need and attempt >= 1:
            all_t = topics_for(grade, subject)
            if len(all_t) > 1:
                topic = all_t[(all_t.index(topic) + 1) % len(all_t)]

    return pairs[:need]


def render_board_game(
    grade: int,
    subject: str,
    topic: str,
    *,
    difficulty: str = "보통",
    theme: Theme | None = None,
    seed: int | None = None,
) -> str:
    """A4 가로 1쪽 주사위 보드게임판 + 2쪽 부모님용 정답표 HTML."""
    th = theme or Theme()
    pairs = _extract_pairs(grade, subject, topic, 14, difficulty=difficulty, seed=seed)
    # 18칸 S자 경로 (3행 × 6열): 0=출발, 4·9·13=이벤트 칸, 17=도착, 나머지=문제 칸
    events = {
        4: ("🌟 보너스!", "주사위 한 번 더!"),
        9: ("🚀 점프!", "앞으로 2칸 이동!"),
        13: ("🌀 잠깐 휴식", "한 번 쉬거나 1칸 뒤로!"),
    }
    cells: list[dict] = []
    q_idx = 0
    for pos in range(18):
        if pos == 0:
            cells.append({"kind": "start", "no": 0, "title": "🚩 출발!", "body": "주사위를 굴려 시작해요"})
        elif pos == 17:
            cells.append({"kind": "goal", "no": 17, "title": "🏆 도착!", "body": "오늘의 공부 챔피언!"})
        elif pos in events:
            t, d = events[pos]
            cells.append({"kind": "event", "no": pos, "title": t, "body": d})
        else:
            p = pairs[q_idx % len(pairs)] if pairs else {"q": "자유 질문!", "a": "-", "svg": ""}
            q_idx += 1
            cells.append({"kind": "q", "no": q_idx, "q": p["q"], "a": p["a"], "svg": p["svg"]})

    # S자 배치: 1행(0→5), 2행(11←6), 3행(12→17)
    grid_order = [0, 1, 2, 3, 4, 5, 11, 10, 9, 8, 7, 6, 12, 13, 14, 15, 16, 17]
    arrows = {0: "→", 1: "→", 2: "→", 3: "→", 4: "→", 5: "↓",
              6: "←", 7: "←", 8: "←", 9: "←", 10: "←", 11: "↓",
              12: "→", 13: "→", 14: "→", 15: "→", 16: "→", 17: ""}

    cell_html = []
    for pos in grid_order:
        c = cells[pos]
        arr = f'<span class="bg-arr">{arrows[pos]}</span>' if arrows[pos] else ""
        if c["kind"] in ("start", "goal", "event"):
            cell_html.append(
                f'<div class="bg-cell bg-{c["kind"]}">{arr}'
                f'<div class="bg-ev-title">{escape(c["title"])}</div>'
                f'<div class="bg-ev-body">{escape(c["body"])}</div></div>'
            )
        else:
            mini_svg = f'<div class="bg-svg">{c["svg"]}</div>' if c["svg"] else ""
            cell_html.append(
                f'<div class="bg-cell bg-q">{arr}'
                f'<span class="bg-no">{c["no"]}</span>'
                f'{mini_svg}'
                f'<div class="bg-txt">{escape(c["q"])}</div></div>'
            )

    ans_rows = [
        f'<tr><td style="width:12%;text-align:center"><b>{c["no"]}번</b></td>'
        f'<td>{("<span class=ans-svg>" + c["svg"] + "</span>") if c["svg"] else ""}{escape(c["q"])}</td>'
        f'<td style="width:28%"><b>{escape(c["a"])}</b></td></tr>'
        for c in cells if c["kind"] == "q"
    ]

    vars_css = css_vars(th, subject, "standard")
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>{escape(f"{grade}학년 {subject} {topic} 주사위 보드게임")}</title>
<style>
:root {{ {vars_css} }}
@page {{ size: A4 landscape; margin: 10mm; }}
* {{ box-sizing: border-box; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{
  margin: 0; background: #e8ecf2; color: #1c2434;
  font-family: "Pretendard", "Apple SD Gothic Neo", "Malgun Gothic", "맑은 고딕", sans-serif;
  word-break: keep-all;
}}
.print-bar {{ position: fixed; top: 12px; right: 12px; z-index: 20; }}
.print-btn {{
  background: var(--c-main, #1d5fd6); color: #fff; border: 0; border-radius: 8px;
  padding: 8px 16px; font-size: 13px; font-weight: 700; cursor: pointer;
}}
@media print {{ .print-bar {{ display: none; }} body {{ background: #fff; }} .page {{ box-shadow: none; margin: 0; }} }}
.page {{
  width: 277mm; min-height: 190mm; margin: 10mm auto; background: #fff;
  padding: 6mm 7mm; border-radius: 4mm; box-shadow: 0 3px 16px rgba(0,0,0,.12);
}}
.page + .page {{ break-before: page; }}
.bg-head {{
  display: flex; align-items: center; justify-content: space-between;
  background: var(--c-main, #1d5fd6); color: #fff; border-radius: 3.5mm; padding: 3mm 5mm; margin-bottom: 4mm;
}}
.bg-head h1 {{ margin: 0; font-size: 15pt; }}
.bg-rule {{ font-size: 9pt; opacity: .95; }}
.bg-grid {{
  display: grid; grid-template-columns: repeat(6, 1fr); grid-template-rows: repeat(3, 49mm); gap: 3mm;
}}
.bg-cell {{
  position: relative; border: 1.5pt solid var(--c-border, #b8d0f8); border-radius: 3.5mm;
  padding: 2.5mm 2.8mm; display: flex; flex-direction: column; justify-content: center; align-items: center;
  text-align: center; background: #fff; overflow: hidden;
}}
.bg-start {{ background: #e9f9ef; border-color: #16a34a; }}
.bg-goal {{ background: #fff7e6; border-color: #d97706; border-width: 2pt; }}
.bg-event {{ background: var(--c-tint2, #e5efff); border-style: dashed; border-color: var(--c-main, #1d5fd6); }}
.bg-ev-title {{ font-size: 11.5pt; font-weight: 800; color: var(--c-dark, #163b85); margin-bottom: 1.5mm; }}
.bg-ev-body {{ font-size: 8.8pt; color: #334155; }}
.bg-no {{
  position: absolute; top: 1.8mm; left: 2.2mm; width: 5.5mm; height: 5.5mm; border-radius: 50%;
  background: var(--c-main, #1d5fd6); color: #fff; font-size: 8pt; font-weight: 800;
  display: inline-flex; align-items: center; justify-content: center;
}}
.bg-arr {{ position: absolute; bottom: 1mm; right: 2mm; font-size: 10pt; font-weight: 800; color: var(--c-main, #1d5fd6); opacity: .7; }}
.bg-txt {{ font-size: 9.2pt; font-weight: 600; line-height: 1.35; margin-top: 1.5mm; }}
.bg-svg {{ width: 100%; display: flex; justify-content: center; margin-top: 1mm; }}
.bg-svg svg {{ width: 28mm; height: 18mm; max-width: 100%; display: block; }}
.ans-svg {{ display: inline-flex; vertical-align: middle; margin-right: 2mm; }}
.ans-svg svg {{ width: 12mm; height: 11mm; display: block; }}
.ans-table {{ width: 100%; border-collapse: collapse; font-size: 9.5pt; margin-top: 3mm; }}
.ans-table th, .ans-table td {{ border: 0.8pt solid var(--c-border, #b8d0f8); padding: 2mm 3mm; }}
.ans-table th {{ background: var(--c-tint, #f2f7ff); color: var(--c-dark, #163b85); }}
</style>
</head>
<body>
<div class="print-bar"><button class="print-btn" type="button" onclick="window.print()">🎲 보드게임판 인쇄하기 (A4 가로)</button></div>
<main class="page">
  <div class="bg-head">
    <h1>🎲 {escape(f"{grade}학년 {subject} · {topic} 주사위 보드게임")}</h1>
    <div class="bg-rule">주사위를 굴려 칸의 문제를 맞히면 통과! 틀리면 1칸 뒤로 · 심판은 2쪽 정답표 참고</div>
  </div>
  <div class="bg-grid">{''.join(cell_html)}</div>
</main>
<main class="page">
  <div class="bg-head">
    <h1>🔑 심판(부모님)용 보드게임 정답표</h1>
    <div class="bg-rule">{escape(f"{grade}학년 {subject} · {topic}")}</div>
  </div>
  <table class="ans-table">
    <thead><tr><th>칸 번호</th><th>문제</th><th>정답</th></tr></thead>
    <tbody>{''.join(ans_rows)}</tbody>
  </table>
</main>
</body>
</html>"""


def render_match_cards(
    grade: int,
    subject: str,
    topic: str,
    *,
    difficulty: str = "보통",
    pairs_count: int = 8,
    theme: Theme | None = None,
    seed: int | None = None,
) -> str:
    """A4 세로 1쪽 16장(8쌍) 오려서 노는 짝맞추기·메모리 카드 + 2쪽 정답표 HTML."""
    th = theme or Theme()
    pairs = _extract_pairs(grade, subject, topic, pairs_count, difficulty=difficulty, seed=seed)
    rng = Random(seed)
    cards: list[dict] = []
    for idx, p in enumerate(pairs, 1):
        cards.append({"kind": "q", "pair": idx, "text": p["q"], "svg": p["svg"]})
        cards.append({"kind": "a", "pair": idx, "text": p["a"], "svg": ""})
    rng.shuffle(cards)

    card_html = []
    for c in cards:
        badge = "❓ 문제 카드" if c["kind"] == "q" else "💡 정답 카드"
        mini_svg = f'<div class="mc-svg">{c["svg"]}</div>' if c["svg"] else ""
        card_html.append(
            f'<div class="mc-card mc-{c["kind"]}">'
            f'<div class="mc-badge">{badge}</div>'
            f'{mini_svg}'
            f'<div class="mc-txt">{escape(c["text"])}</div>'
            f'</div>'
        )
    ans_rows = [
        f'<tr><td style="width:12%;text-align:center"><b>짝 {idx}</b></td>'
        f'<td>{("<span class=ans-svg>" + p["svg"] + "</span>") if p["svg"] else ""}{escape(p["q"])}</td>'
        f'<td style="width:30%"><b>{escape(p["a"])}</b></td></tr>'
        for idx, p in enumerate(pairs, 1)
    ]
    vars_css = css_vars(th, subject, "standard")
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>{escape(f"{grade}학년 {subject} {topic} 짝맞추기 카드")}</title>
<style>
:root {{ {vars_css} }}
@page {{ size: A4 portrait; margin: 12mm; }}
* {{ box-sizing: border-box; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{
  margin: 0; background: #e8ecf2; color: #1c2434;
  font-family: "Pretendard", "Apple SD Gothic Neo", "Malgun Gothic", "맑은 고딕", sans-serif;
  word-break: keep-all;
}}
.print-bar {{ position: fixed; top: 12px; right: 12px; z-index: 20; }}
.print-btn {{
  background: var(--c-main, #1d5fd6); color: #fff; border: 0; border-radius: 8px;
  padding: 8px 16px; font-size: 13px; font-weight: 700; cursor: pointer;
}}
@media print {{ .print-bar {{ display: none; }} body {{ background: #fff; }} .page {{ box-shadow: none; margin: 0; }} }}
.page {{
  width: 186mm; min-height: 270mm; margin: 10mm auto; background: #fff;
  padding: 6mm; border-radius: 4mm; box-shadow: 0 3px 16px rgba(0,0,0,.12);
}}
.page + .page {{ break-before: page; }}
.mc-head {{
  background: var(--c-tint, #f2f7ff); border: 1.5pt solid var(--c-main, #1d5fd6);
  border-radius: 3.5mm; padding: 3mm 5mm; margin-bottom: 4mm;
  display: flex; justify-content: space-between; align-items: center;
}}
.mc-head h1 {{ margin: 0; font-size: 13.5pt; color: var(--c-dark, #163b85); }}
.mc-sub {{ font-size: 8.5pt; color: #475569; }}
.mc-grid {{
  display: grid; grid-template-columns: repeat(4, 1fr); grid-template-rows: repeat(4, 57mm); gap: 0;
  border-top: 1pt dashed #94a3b8; border-left: 1pt dashed #94a3b8;
}}
.mc-card {{
  border-right: 1pt dashed #94a3b8; border-bottom: 1pt dashed #94a3b8;
  padding: 3mm 2.5mm; display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; position: relative;
}}
.mc-q {{ background: #f8fbff; }}
.mc-a {{ background: #f4fdf7; }}
.mc-badge {{
  position: absolute; top: 2.5mm; left: 50%; transform: translateX(-50%);
  font-size: 7.5pt; font-weight: 800; padding: 0.6mm 2.5mm; border-radius: 999px; white-space: nowrap;
}}
.mc-q .mc-badge {{ background: var(--c-tint2, #e5efff); color: var(--c-dark, #163b85); }}
.mc-a .mc-badge {{ background: #dcfce7; color: #166534; }}
.mc-txt {{ font-size: 9.5pt; font-weight: 700; line-height: 1.35; margin-top: 2mm; }}
.mc-a .mc-txt {{ font-size: 12pt; color: #14532d; }}
.mc-svg {{ width: 100%; display: flex; justify-content: center; margin-top: 4.5mm; }}
.mc-svg svg {{ width: 26mm; height: 24mm; max-width: 100%; display: block; }}
.ans-svg {{ display: inline-flex; vertical-align: middle; margin-right: 2mm; }}
.ans-svg svg {{ width: 12mm; height: 11mm; display: block; }}
.ans-table {{ width: 100%; border-collapse: collapse; font-size: 10pt; margin-top: 4mm; }}
.ans-table th, .ans-table td {{ border: 0.8pt solid var(--c-border, #b8d0f8); padding: 2.5mm 3mm; }}
.ans-table th {{ background: var(--c-tint, #f2f7ff); color: var(--c-dark, #163b85); }}
</style>
</head>
<body>
<div class="print-bar"><button class="print-btn" type="button" onclick="window.print()">✂️ 카드 16장 인쇄하기</button></div>
<main class="page">
  <div class="mc-head">
    <h1>🃏 {escape(f"{grade}학년 {subject} · {topic} 짝맞추기 카드")}</h1>
    <div class="mc-sub">✂️ 점선을 따라 오려 뒤집고, 문제 카드(파랑)와 정답 카드(초록)의 짝을 찾아보세요!</div>
  </div>
  <div class="mc-grid">{''.join(card_html)}</div>
</main>
<main class="page">
  <div class="mc-head">
    <h1>🔑 짝 확인용 정답표 (부모님 보관용)</h1>
    <div class="mc-sub">{escape(f"{grade}학년 {subject} · {topic} ({len(pairs)}쌍)")}</div>
  </div>
  <table class="ans-table">
    <thead><tr><th>짝 번호</th><th>❓ 문제 카드</th><th>💡 정답 카드</th></tr></thead>
    <tbody>{''.join(ans_rows)}</tbody>
  </table>
</main>
</body>
</html>"""
