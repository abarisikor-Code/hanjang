"""태블릿·PC에서 아이가 직접 풀고 자동 채점하는 단일 HTML 학습지 생성기.

외부 네트워크·API 키 없이 파일 하나만으로 오프라인 동작한다.
- 객관식 터치 선택, 빈칸·단답·연산식 입력, O/X 토글, 서술형 자가 점검
- 손가락/펜 연습장(Canvas), 정답 노출 없는 힌트, 즉시 자동 채점, 틀린 문제만 다시 풀기
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape

from . import classroom
from .diagrams import render_svg
from .render import CIRCLED, LEVELS, _inline, _option_text, _paras, level_key
from .schema import QUESTION_TYPES, Block, Worksheet
from .theme import Theme, css_vars

TEMPLATE_DIR = Path(__file__).parent / "templates"
_BLANK_RE = re.compile(r"\[\[(.*?)\]\]")
_OX_ANS_RE = re.compile(r"\((\d+)\)\s*([OXox○×])")


def _ox_answers(b: Block) -> list[str]:
    """O/X 정답 문자열('(1) O (2) X' 등)을 진술문별 'O'/'X' 목록으로 뽑는다."""
    n = len(b.items)
    if not n:
        return []
    ans = (b.answer or "").strip()
    found = {int(k): ("O" if v.upper() in ("O", "○") else "X") for k, v in _OX_ANS_RE.findall(ans)}
    if found:
        return [found.get(i, "") for i in range(1, n + 1)]
    marks = [("O" if c.upper() in ("O", "○") else "X") for c in re.findall(r"[OXox○×]", ans)]
    if len(marks) == n:
        return marks
    return [""] * n


def _blank_parts(text: str) -> list[dict]:
    """'사과 [[3]]개와 배 [[2]]개' → [{'t':'text','html':...}, {'t':'blank','ans':'3'}, ...]."""
    parts: list[dict] = []
    pos = 0
    for m in _BLANK_RE.finditer(text or ""):
        if m.start() > pos:
            parts.append({"t": "text", "html": str(_inline(text[pos:m.start()]))})
        ans = m.group(1).strip()
        parts.append({"t": "blank", "ans": ans, "width": max(4, min(len(ans) + 3, 14))})
        pos = m.end()
    if pos < len(text or ""):
        parts.append({"t": "text", "html": str(_inline((text or "")[pos:]))})
    return parts


def _render_block(b: Block, q_num: int) -> dict:
    """각 블록을 인터랙티브 템플릿이 안전하게 그릴 dict로 변환한다."""
    item: dict = {
        "type": b.type,
        "is_question": b.type in QUESTION_TYPES,
        "num": q_num,
        "title": b.title,
        "title_html": str(_inline(b.title)) if b.title else "",
        "body": b.body,
        "body_html": str(_paras(b.body, blanks=False)) if b.body else "",
        "source": b.source,
        "rows": b.rows,
        "image": b.image,
        "svg": str(render_svg(b.diagram)) if b.type == "diagram" and b.diagram else "",
        "fig_svg": str(render_svg(b.figure)) if b.figure else "",
        "hint": classroom._hint(b) if b.type in QUESTION_TYPES else "",
        "display_answer": classroom._display_answer(b) if b.type in QUESTION_TYPES else "",
        "solution": b.solution,
        "solution_html": str(_inline(b.solution)) if b.solution else "",
    }
    if b.type == "multiple_choice":
        item["options"] = [{"mark": CIRCLED[i] if i < len(CIRCLED) else str(i + 1),
                            "text": _option_text(o), "html": str(_inline(_option_text(o)))}
                           for i, o in enumerate(b.items)]
        item["correct_idx"] = classroom._correct_choice_index(b)
    elif b.type == "fill_blank":
        item["parts"] = _blank_parts(b.body)
        item["answers"] = [p["ans"] for p in item["parts"] if p["t"] == "blank"]
    elif b.type == "short_answer":
        item["answer"] = (b.answer_text() or "").strip()
    elif b.type == "drill":
        item["drill_rows"] = [{"no": i + 1, "parts": _blank_parts(it),
                               "answers": [p["ans"] for p in _blank_parts(it) if p["t"] == "blank"]}
                              for i, it in enumerate(b.items)]
    elif b.type == "ox":
        ans_list = _ox_answers(b)
        item["ox_rows"] = [{"no": i + 1, "html": str(_inline(it)), "ans": ans_list[i] if i < len(ans_list) else ""}
                           for i, it in enumerate(b.items)]
    elif b.type == "concept":
        parsed = []
        for it in b.items:
            if ":" in it:
                k, v = it.split(":", 1)
                parsed.append({"term": str(_inline(k.strip())), "desc": str(_inline(v.strip()))})
            elif "—" in it:
                k, v = it.split("—", 1)
                parsed.append({"term": str(_inline(k.strip())), "desc": str(_inline(v.strip()))})
            else:
                parsed.append({"term": "", "desc": str(_inline(it.strip()))})
        item["concepts"] = parsed
    elif b.type == "activity":
        item["steps"] = [str(_inline(it)) for it in b.items]
    elif b.type == "cornell":
        rows = []
        for it in b.items:
            k, v = it.split(":", 1) if ":" in it else ("", it)
            rows.append({"term": str(_inline(k.strip())), "parts": _blank_parts(v.strip())})
        item["cornell_rows"] = rows
    return item


def render_interactive(ws: Worksheet, *, theme: Theme | None = None, level: str = "elementary") -> str:
    """Worksheet를 태블릿·PC에서 직접 풀고 자동 채점할 수 있는 오프라인 단일 HTML로 렌더링한다."""
    th = theme or Theme()
    lv = LEVELS[level_key(level)]
    blocks_data: list[dict] = []
    q_num = 0
    for b in ws.blocks:
        if b.type in QUESTION_TYPES:
            q_num += 1
        blocks_data.append(_render_block(b, q_num if b.type in QUESTION_TYPES else 0))

    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    tmpl = env.get_template("interactive.html.j2")
    # JS 채점용 정답 메타만 JSON으로 안전하게 전달
    quiz_meta = []
    for it in blocks_data:
        if not it["is_question"]:
            continue
        quiz_meta.append({
            "num": it["num"],
            "type": it["type"],
            "correctIdx": it.get("correct_idx", -1),
            "answer": it.get("answer", ""),
            "answers": it.get("answers", []),
            "ox": [r["ans"] for r in it.get("ox_rows", [])],
            "drill": [r["answers"] for r in it.get("drill_rows", [])],
        })
    meta_json = json.dumps(quiz_meta, ensure_ascii=False).replace("</", "<\\/")
    return tmpl.render(
        ws=ws,
        lv=lv,
        theme_vars=Markup(css_vars(th, ws.subject, ws.kind)),
        blocks=blocks_data,
        total_questions=q_num,
        meta_json=Markup(meta_json),
        escape=escape,
    )
