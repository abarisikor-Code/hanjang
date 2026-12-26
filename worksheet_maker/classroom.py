"""4단계: 전자칠판 수업 모드 + 교사용 수업 패키지(지도안·마무리 3문제·세트 일괄 인쇄).

AI 호출 없이 현재 학습지(Worksheet)만으로 결정론적·오프라인 완결 HTML을 만든다.
모든 텍스트는 Jinja2 자동 이스케이프와 render의 안전한 인라인 필터를 거친다.
"""

from __future__ import annotations

import re

from markupsafe import Markup

from . import render as render_mod
from .schema import BLOCK_TYPES, QUESTION_TYPES, Block, Worksheet
from .theme import Theme, css_vars

_CIRCLED = render_mod.CIRCLED
_REF_TYPES = frozenset({"reading", "table", "diagram", "image", "concept"})
_SOLO_SLIDE_TYPES = frozenset({"concept", "reading", "activity"})


def _correct_choice_index(b: Block) -> int:
    """선택형 문항의 정답 인덱스(0-based). 찾지 못하면 -1."""
    if b.type != "multiple_choice" or not b.items:
        return -1
    ans = (b.answer or "").strip()
    if not ans:
        return -1
    for i, ch in enumerate(_CIRCLED[: len(b.items)]):
        if ch in ans:
            return i
    m = re.fullmatch(r"\(?(\d{1,2})[.)]?", ans)
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < len(b.items):
            return idx
    norm_ans = render_mod._option_text(ans).strip()
    for i, opt in enumerate(b.items):
        if render_mod._option_text(opt).strip() == norm_ans:
            return i
    return -1


def _display_answer(b: Block) -> str:
    ans = b.answer_text().strip()
    if ans:
        if b.type == "multiple_choice":
            idx = _correct_choice_index(b)
            if 0 <= idx < len(b.items):
                opt_text = render_mod._option_text(b.items[idx]).strip()
                if opt_text and opt_text not in ans:
                    return f"{_CIRCLED[idx]} {opt_text}"
        return ans
    if b.type in ("essay", "drawing"):
        return "학생의 생각을 자유롭게 쓰고 친구들과 나누어 보세요."
    return "(정답이 비어 있어요)"


def _teaching_tip(ws: Worksheet, b: Block) -> str:
    """과목·문항 유형·도식에 맞춘 실용적 교실 발문과 예상 실수 확인 포인트."""
    fig_kind = (b.figure or {}).get("kind", "")
    subj = ws.subject or ""
    if fig_kind == "thermometer":
        return "큰 눈금 하나가 몇 °C인지 먼저 세어 보게 하고, 눈금과 눈높이를 맞춰 읽도록 안내하세요."
    if fig_kind == "cylinder":
        return "물 표면의 오목한 아랫부분 눈금을 읽는지 확인하고, 작은 눈금 한 칸의 값을 함께 짚어 보세요."
    if fig_kind == "balance":
        return "저울이 아래로 내려간 쪽이 더 무겁다는 점을 먼저 말로 확인한 뒤 답을 고르게 하세요."
    if fig_kind == "circuit":
        return "전지·전선·스위치·전구가 끊긴 곳 없이 한 바퀴로 이어지는지 손가락으로 따라가 보게 하세요."
    if fig_kind in ("map_grid", "compass"):
        return "기준이 되는 장소에 먼저 점을 찍고, 위쪽(북) 방위표를 확인한 뒤 이동 방향이나 칸 수를 세게 하세요."
    if fig_kind == "timeline":
        return "연표에서 왼쪽에서 오른쪽으로 시간이 흐른다는 점을 확인하고, 앞뒤 사건과 연결해 추리해 보게 하세요."
    if fig_kind in ("bar_chart", "line_chart"):
        return "가로축과 세로축의 단위부터 함께 읽은 뒤, 가장 큰 값·작은 값과 변화 이유를 이야기 나누어 보세요."
    if fig_kind == "fraction":
        return "전체가 똑같이 몇 칸으로 나뉘었는지(분모)와 색칠된 칸 수(분자)를 먼저 짚어 보게 하세요."
    if fig_kind == "dialogue":
        if "영어" in subj:
            return "질문과 알맞은 대답을 짝과 역할을 바꾸어 두 번 소리 내어 읽어 보게 하세요."
        return "대화 속 두 인물이 각각 무엇을 말하고 있는지 짚어 보고, 필요한 조건을 식으로 옮기게 하세요."
    if fig_kind in ("groups", "array", "base_ten"):
        return "식을 쓰기 전에 그림에서 '묶음 수와 한 묶음의 개수' 또는 자릿값을 먼저 말로 설명해 보게 하세요."
    if "나머지" in (b.body + b.answer_text()):
        return "나머지가 나누는 수보다 작은지, 검산식(나누는 수 × 몫 + 나머지)으로 맞는지 꼭 확인하게 하세요."
    if b.type == "multiple_choice":
        return "정답을 고른 까닭뿐 아니라 나머지 보기가 왜 틀렸는지 한 가지씩 말해 보게 하면 이해가 깊어집니다."
    if b.type == "essay":
        return "풀이 과정이나 까닭을 완전한 문장으로 쓰게 하고, 서로 다른 설명 2~3가지를 칠판에서 비교해 보세요."
    if b.type == "ox":
        return "X라고 표시한 문장은 어느 낱말을 어떻게 고치면 맞는 문장이 되는지 함께 고쳐 보게 하세요."
    if b.type == "drill":
        return "시간을 정해 푼 뒤, 자주 틀린 문제 2~3개를 골라 받아올림·받아내림이나 계산 순서를 함께 점검하세요."
    return "답을 구한 과정을 짝에게 한 문장으로 설명해 보게 한 뒤 전체와 정답을 확인하세요."


def render_board(ws: Worksheet, *, theme: Theme | None = None, level: str = "elementary") -> str:
    """전자칠판 수업 모드 단일 완결 HTML (오프라인 동작, 외부 통신 없음)."""
    theme = theme or Theme()
    slides: list[dict] = []
    pending_refs: list[Block] = []
    q_num = 0
    sec_title = ""

    for b in ws.blocks:
        if b.type == "section":
            sec_title = (b.title or b.body or "").strip()
            pending_refs = []
            continue
        if b.type in _SOLO_SLIDE_TYPES and (b.body or b.items or b.rows):
            slides.append({
                "kind": "material",
                "badge": "📘",
                "short": "자료",
                "label": b.title or BLOCK_TYPES.get(b.type, ("자료",))[0],
                "type_label": sec_title or BLOCK_TYPES.get(b.type, ("자료",))[0],
                "body": b.body,
                "options": list(b.items),
                "rows": b.rows,
                "figure": b.diagram if b.type == "diagram" else b.figure,
                "image": b.image,
                "refs": [],
                "open_ref": False,
            })
        if b.type in _REF_TYPES and (b.body or b.items or b.rows or b.diagram or b.image):
            pending_refs.append(b)
            continue
        if b.type in QUESTION_TYPES:
            q_num += 1
            body = b.body or b.title or ("다음 설명이 맞으면 O, 틀리면 X를 고르세요." if b.type == "ox" else "다음 문제를 풀어 보세요.")
            opts = list(b.items)
            longest = max((len(o) for o in opts), default=0)
            slides.append({
                "kind": "question",
                "badge": str(q_num),
                "short": f"{q_num}번",
                "label": f"{q_num}번 문제" + (f" · {sec_title}" if sec_title else ""),
                "type_label": BLOCK_TYPES.get(b.type, ("문항",))[0],
                "qtype": b.type,
                "body": body,
                "figure": b.figure,
                "options": opts,
                "single_col": longest > 18,
                "correct_idx": _correct_choice_index(b),
                "answer": _display_answer(b),
                "solution": b.solution.strip(),
                "refs": list(pending_refs),
                "open_ref": any(r.type in ("table", "diagram", "image") for r in pending_refs),
            })

    env = render_mod._env()
    return env.get_template("board.html.j2").render(
        ws=ws,
        slides=slides,
        theme_vars=Markup(css_vars(theme, ws.subject, ws.kind)),
    )


def render_teacher_guide(
    ws: Worksheet, *, theme: Theme | None = None, level: str = "elementary", footer: str = "",
) -> str:
    """교사용 수업 가이드·정답·발문지 A4 HTML."""
    theme = theme or Theme()
    items: list[dict] = []
    q_num = 0
    fig_count = 0
    for b in ws.blocks:
        if b.figure or (b.type == "diagram" and b.diagram):
            fig_count += 1
        if b.type not in QUESTION_TYPES:
            continue
        q_num += 1
        raw_stem = (b.body or b.title or "").strip()
        if b.type == "fill_blank":
            raw_stem = re.sub(r"\[\[(.*?)\]\]", " (      ) ", raw_stem)
        elif b.type == "drill" and b.items:
            preview = ", ".join(re.sub(r"\[\[(.*?)\]\]", "□", it) for it in b.items[:4])
            raw_stem = f"{raw_stem or '연습 문제'} — {preview}" + (" …" if len(b.items) > 4 else "")
        items.append({
            "num": q_num,
            "type_label": BLOCK_TYPES.get(b.type, ("문항",))[0],
            "body": raw_stem.replace("\n", " "),
            "figure": b.figure,
            "answer": _display_answer(b),
            "solution": b.solution.strip(),
            "tip": _teaching_tip(ws, b),
        })
    env = render_mod._env()
    return env.get_template("teacher_guide.html.j2").render(
        ws=ws,
        items=items,
        fig_count=fig_count,
        footer=footer,
        theme_vars=Markup(css_vars(theme, ws.subject, ws.kind)),
    )


def exit_ticket_worksheet(ws: Worksheet, count: int = 3) -> Worksheet:
    """현재 학습지에서 앞·중간·끝 대표 문항을 골라 수업 마무리 형성평가(3문제) 학습지를 만든다."""
    q_indices = [i for i, b in enumerate(ws.blocks) if b.type in QUESTION_TYPES]
    if not q_indices:
        return ws.model_copy(deep=True)
    n = min(max(1, count), len(q_indices))
    if len(q_indices) <= n:
        picked = q_indices
    elif n == 3:
        picked = [q_indices[0], q_indices[len(q_indices) // 2], q_indices[-1]]
    else:
        step = (len(q_indices) - 1) / max(1, n - 1)
        picked = sorted({q_indices[round(k * step)] for k in range(n)})

    chosen_blocks: list[Block] = []
    added: set[int] = set()
    for idx in picked:
        # 바로 앞 블록이 문항에 필요한 자료(표·도식·읽기)면 함께 넣는다
        if idx > 0 and (idx - 1) not in added and ws.blocks[idx - 1].type in ("table", "diagram", "reading"):
            chosen_blocks.append(ws.blocks[idx - 1].model_copy(deep=True))
            added.add(idx - 1)
        b = ws.blocks[idx].model_copy(deep=True)
        if b.type == "drill" and len(b.items) > 4:
            b.items = b.items[:4]
        chosen_blocks.append(b)
        added.add(idx)

    return Worksheet(
        kind="standard",
        subject=ws.subject,
        unit=ws.unit,
        lesson="마무리 확인",
        title=f"{ws.title} — 수업 마무리 {len(picked)}문제",
        goals=[f"오늘 배운 내용을 핵심 {len(picked)}문제로 확인해요."],
        blocks=chosen_blocks,
    )


def render_exit_ticket(
    ws: Worksheet, *, theme: Theme | None = None, level: str = "elementary",
    footer: str = "", count: int = 3, show_answers: bool = True,
) -> str:
    """수업 마무리 형성평가(3문제) A4 HTML."""
    mini = exit_ticket_worksheet(ws, count=count)
    return render_mod.render(
        mini, level=level, footer=footer, theme=theme,
        show_answers=show_answers, per_page=10, include_saved_data=False,
    )


def render_bundle(
    sheets: dict[str, Worksheet], *, theme: Theme | None = None, level: str = "elementary",
    footer: str = "", show_answers: bool = True,
) -> str:
    """난이도별 세 장·A·B형 평가지 세트를 한 파일로 묶어 한 번에 인쇄할 수 있는 HTML."""
    if not sheets:
        raise ValueError("묶어 인쇄할 학습지가 없습니다.")
    rendered = [
        render_mod.render(
            ws, level=level, footer=footer, theme=theme,
            show_answers=show_answers, show_print_button=False,
            per_page=0, include_saved_data=False,
        )
        for ws in sheets.values()
    ]
    if len(rendered) == 1:
        return rendered[0]

    # 첫 문서의 <head>·<style>·<body> 클래스를 틀로 삼고, 모든 <main class="sheet..."> 본문을 페이지 나눔과 함께 합친다.
    first = rendered[0]
    head_end = first.find("</head>")
    body_open = re.search(r"<body[^>]*>", first)
    if head_end < 0 or not body_open:
        return first

    main_re = re.compile(r"<main\b[^>]*>.*?</main>", re.S)
    pages_html: list[str] = []
    for idx, doc in enumerate(rendered):
        mains = main_re.findall(doc)
        for m_idx, chunk in enumerate(mains):
            if pages_html:
                chunk = re.sub(r'<main\s+class="([^"]*)"', r'<main class="\1 bundle-page"', chunk, count=1)
            pages_html.append(chunk)

    extra_css = (
        "<style>\n"
        ".bundle-page { break-before: page; }\n"
        ".bundle-bar { position: fixed; top: 12px; right: 12px; z-index: 20; display: flex; gap: 8px; }\n"
        "@media print { .bundle-bar { display: none; } }\n"
        "</style>\n"
    )
    btn = f'<div class="bundle-bar"><button class="print-btn" style="position:static" type="button" onclick="window.print()">전체 {len(sheets)}장 한 번에 인쇄하기</button></div>'
    return (
        first[:head_end]
        + extra_css
        + first[head_end:body_open.end()]
        + "\n"
        + btn
        + "\n"
        + "\n".join(pages_html)
        + "\n</body>\n</html>"
    )
