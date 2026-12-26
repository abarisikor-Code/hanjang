"""도식 그리기 — 수학·과학·사회·국어·영어 (무료, AI 그림 모델 불필요).

AI는 도식의 '설계도'(spec: 종류와 숫자)만 정하고, 이 모듈이 언제나 같은 규칙으로 정확한 흑백 SVG를 그린다.
예: {"kind": "groups", "groups": 16, "per_group": 4} → 4개씩 16묶음, 정확히 64개.

새 도식을 추가할 때: KINDS에 설명과 기본값을 넣고, _draw_<kind> 함수를 만든다.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from html import escape

from markupsafe import Markup

INK = "#111"
SHADE = "#bdbdbd"  # 흑백 레이저 프린터에서 옅은 회색으로 나오는 색

# 종류: (한국어 이름, AI·사용자용 형식 설명, 기본값)
KINDS: dict[str, tuple[str, str, dict]] = {
    "groups": ("묶음 그림", "곱셈·나눗셈처럼 같은 수씩 묶을 때만(수가 다른 두 덩어리의 덧셈·모으기는 scene의 counts, 몫을 묻는 나눗셈은 답이 보이므로 나누기 전 전체를 scene의 counts로). groups(묶음 수 1~20), per_group(묶음마다 개수 1~20), "
               "item(circle|square|star|triangle 또는 상황에 맞는 이모지 하나, 예: 🌰 ⚽ 🍎), "
               "group_label(묶음 아래 글자, 선택)", {"groups": 3, "per_group": 4, "item": "circle", "group_label": ""}),
    "array": ("배열", "곱셈의 배열. rows(줄 1~15), cols(칸 1~15)", {"rows": 3, "cols": 5}),
    "number_line": ("수직선", "start, end(end-start는 100 이하이거나 step의 20배 이하, 예: 30000~40000에 step 1000), step(눈금 숫자 간격), jumps(뛰어 세기 점 목록, 예: [0,3,6,9]), "
                    "marks(점 찍을 수 목록), hidden(숫자 대신 □로 보일 수 목록)",
                    {"start": 0, "end": 20, "step": 5, "jumps": [], "marks": [], "hidden": []}),
    "fraction": ("분수 그림", "style(bar|circle), denominator(분모 2~12), numerator(색칠할 칸 수, 분모의 4배까지 → 여러 개 그림)",
                 {"style": "bar", "denominator": 4, "numerator": 3}),
    "clock": ("시계", "hour(1~12), minute(0~59), show_hands(false면 바늘 없는 빈 시계)", {"hour": 3, "minute": 30, "show_hands": True}),
    "bar_chart": ("막대그래프", "title, labels(항목 이름 목록, 10개 이하), values(수 목록), unit(단위, 예: 명)",
                  {"title": "", "labels": ["사과", "배", "귤"], "values": [5, 3, 7], "unit": "명"}),
    "line_chart": ("꺾은선그래프", "title, labels(가로축 이름 목록), values(수 목록), unit(단위, 예: °C)",
                   {"title": "", "labels": ["1월", "2월", "3월", "4월"], "values": [2, 5, 9, 14], "unit": "°C"}),
    "shape": ("도형", "shape(triangle|right_triangle|equilateral|isosceles|square|rectangle|parallelogram|trapezoid|rhombus|"
              "polygon|circle), sides(polygon의 변 수 3~10), side_labels(변 길이 글자 목록, 예: ['5 cm','3 cm']), "
              "radius_label(circle의 반지름 글자)", {"shape": "rectangle", "sides": 5, "side_labels": [], "radius_label": ""}),
    "angle": ("각도", "degrees(1~359), show_value(false면 각도 자리에 □)", {"degrees": 60, "show_value": True}),
    "scene": ("그림 카드", "세거나(counts) 고를 것이 있는 간단한 흑백 그림. 이름표만 단 장식으로 쓰지 않고, 이름표에 정답 낱말을 쓰지 않는다. emojis(이모지 목록 1~6개, 예: ['🏪','🍎','🧒']), "
              "labels(각 그림 아래 글자 목록), counts(각 그림을 몇 개 그릴지 1~20, 생략하면 1)",
              {"emojis": ["🏪", "🍎", "🧒"], "labels": ["가게", "사과", "민수"], "counts": [1, 3, 1]}),
    "pictograph": ("그림그래프", "그림그래프. labels(항목 이름), values(수), emoji(그림 하나, 예: 🙂), big(큰 그림 하나가 나타내는 수, 기본 10), "
                   "unit(단위, 예: 명). 작은 그림 하나는 1(또는 big이 100이면 10)",
                   {"labels": ["가", "나", "다"], "values": [23, 15, 31], "emoji": "🙂", "big": 10, "unit": "명"}),
    "base_ten": ("수 모형", "자릿값. 999까지의 수만 그린다(천 이상 큰 수에는 쓰지 않는다). hundreds(백 모형 0~9), tens(십 모형 0~18), ones(일 모형 0~18 — 10 이상은 받아올림하기 전 모습을 보일 때만)", {"hundreds": 1, "tens": 3, "ones": 5}),
    # ----- 과학 -----
    "thermometer": ("온도계", "과학 온도 재기. min·max(눈금 범위), step(숫자 쓰는 간격), value(가리키는 온도), unit(기본 °C), "
                    "show_reading(true면 옆에 '25 °C'를 적고, false면 □로 가린다 — 온도를 읽는 문제는 false)",
                    {"min": 0, "max": 40, "step": 10, "value": 25, "unit": "°C", "show_reading": False}),
    "cylinder": ("눈금실린더", "과학 부피 재기. max(가장 큰 눈금 10~1000), step(숫자 쓰는 간격), value(물의 부피), unit(기본 mL), "
                 "show_reading(true면 옆에 값을 적고 false면 □ — 부피를 읽는 문제는 false)",
                 {"max": 100, "step": 10, "value": 60, "unit": "mL", "show_reading": False}),
    "balance": ("저울", "윗접시 저울·시소로 무게 비교. left_emoji·left_count(왼쪽 접시 그림과 개수 0~8), left_label(왼쪽 이름), "
                "right_emoji·right_count·right_label(오른쪽), tilt(left=왼쪽이 무거워 내려감|right|even=수평)",
                {"left_emoji": "🍎", "left_count": 2, "left_label": "", "right_emoji": "🍐", "right_count": 1,
                 "right_label": "", "tilt": "even"}),
    "circuit": ("전기 회로", "전지·전구·스위치를 한 줄(직렬)로 이은 회로. parts(차례대로 2~5개, battery=전지|bulb=전구|"
                "switch_on=닫힌 스위치|switch_off=열린 스위치, 전지 하나 이상), show_light(true면 불이 켜지는 전구에 빛줄기 — "
                "켜지는지는 프로그램이 정한다. 불이 켜지는지 묻는 문제는 false)",
                {"parts": ["battery", "switch_on", "bulb"], "show_light": False}),
    "cycle": ("순환·차례", "한살이·물의 순환·일의 차례·이야기 흐름. labels(단계 이름 2~6개), emojis(단계마다 그림, 없으면 빈 글자), "
              "loop(true면 원으로 돌아오는 순환, false면 한 줄 차례), hide(□로 가릴 단계 번호 목록, 1부터)",
              {"labels": ["알", "애벌레", "번데기", "어른벌레"], "emojis": ["🥚", "🐛", "", "🦋"], "loop": True, "hide": []}),
    # ----- 사회 -----
    "compass": ("방위표", "동서남북. directions(4 또는 8), hide(□로 가릴 방위 목록, 예: ['동'] — 북 동 남 서 북동 북서 남동 남서)",
                {"directions": 4, "hide": []}),
    "map_grid": ("격자 지도", "칸으로 나눈 간단한 지도. rows·cols(2~8, 줄 이름은 가·나·다…, 열은 1·2·3…), "
                 "emojis·labels(장소 그림과 이름 목록), at_rows·at_cols(장소마다 줄·열 번호, 1부터), compass(true면 북쪽 표시), "
                 "scale_label(축척 글, 예: '0  100 m', 선택)",
                 {"rows": 4, "cols": 5, "emojis": ["🏫", "🏥", "🏞️"], "labels": ["학교", "병원", "공원"],
                  "at_rows": [1, 3, 4], "at_cols": [2, 4, 1], "compass": True, "scale_label": ""}),
    "timeline": ("연표", "역사의 차례. events(사건 목록 2~8개, 일어난 차례대로), whens(사건마다 때, 예: '1443년'), "
                 "hide(□로 가릴 사건 번호 목록, 1부터)",
                 {"events": ["훈민정음 창제", "임진왜란"], "whens": ["1443년", "1592년"], "hide": []}),
    # ----- 국어·영어 -----
    "dialogue": ("말풍선 대화", "인물이 주고받는 말 1~4줄. texts(줄마다 한 사람의 말), names(말한 사람 이름), emojis(인물 그림, 예: 🧒 👧), "
                 "hide(빈 말풍선으로 둘 줄 번호 목록, 1부터 — '빈 말풍선에 알맞은 말' 문제). 홀수 줄은 왼쪽, 짝수 줄은 오른쪽 사람",
                 {"emojis": ["🧒", "👧"], "names": ["민수", "지아"], "texts": ["안녕? 어디 가?", "도서관에 가."], "hide": []}),
    "comic": ("만화 칸", "이야기 장면 2~4칸. emojis(칸마다 그림, 이모지 1~3개 붙여 쓰기 가능, 예: 🧒🐶), texts(칸마다 말풍선 글, 20자 안팎), "
              "hide(빈 말풍선으로 둘 칸 번호 목록, 1부터)",
              {"emojis": ["🧒", "🐶", "🧒🐶"], "texts": ["강아지야!", "멍멍!", "같이 놀자."], "hide": []}),
}

# 문항 안 그림(Block.figure)을 문항 글 오른쪽에 둘 좁은 그림. 나머지(그래프·수직선·그림 카드 등)는 문항 글 아래에 둔다.
SIDE_KINDS = frozenset({"clock", "angle", "fraction", "shape", "base_ten", "array", "groups", "thermometer", "cylinder", "compass"})


# 글자 칸 중 정해진 값만 받는 것 (편집 화면에서 고르기 상자로 보여 준다): 값 → 한국어 이름
CHOICES: dict[str, dict[str, str]] = {
    "item": {"circle": "●", "square": "■", "star": "★", "triangle": "▲"},
    "style": {"bar": "막대", "circle": "원"},
    "big": {10: "10", 100: "100"},
    "tilt": {"left": "왼쪽이 무거움", "right": "오른쪽이 무거움", "even": "수평"},
    "directions": {4: "4방위", 8: "8방위"},
    "parts": {"battery": "전지", "bulb": "전구", "switch_on": "닫힌 스위치", "switch_off": "열린 스위치"},
    "shape": {
        "triangle": "삼각형", "right_triangle": "직각삼각형", "equilateral": "정삼각형", "isosceles": "이등변삼각형",
        "square": "정사각형", "rectangle": "직사각형", "parallelogram": "평행사변형", "trapezoid": "사다리꼴",
        "rhombus": "마름모", "polygon": "정다각형", "circle": "원",
    },
}

# 편집 화면에 보일 칸 이름
PARAM_LABELS = {
    "groups": "묶음 수", "per_group": "묶음마다 개수", "item": "모양", "group_label": "묶음 아래 글자",
    "rows": "줄 수", "cols": "칸 수", "start": "시작 수", "end": "끝 수", "step": "숫자 쓰는 간격",
    "jumps": "뛰어 세기 (쉼표로)", "marks": "점 찍을 수 (쉼표로)", "hidden": "□로 가릴 수 (쉼표로)",
    "style": "모양", "denominator": "분모 (똑같이 나눈 수)", "numerator": "색칠할 칸 수", "hour": "시", "minute": "분",
    "show_hands": "시곗바늘 보이기", "title": "제목", "labels": "항목 이름 (쉼표로)", "values": "수 (쉼표로)", "unit": "단위",
    "shape": "도형", "sides": "변의 수 (정다각형)", "side_labels": "변 길이 글자 (쉼표로)", "radius_label": "반지름 글자",
    "degrees": "각도(°)", "show_value": "각도 숫자 보이기", "hundreds": "백 모형", "tens": "십 모형", "ones": "일 모형",
    "emojis": "그림 (이모지, 쉼표로)", "counts": "그림 개수 (쉼표로)", "emoji": "그림 (이모지 하나)", "big": "큰 그림 하나의 수",
    "min": "가장 낮은 눈금", "max": "가장 높은 눈금", "value": "눈금 값", "show_reading": "읽은 값 보이기 (끄면 □)",
    "left_emoji": "왼쪽 접시 그림", "left_count": "왼쪽 개수", "left_label": "왼쪽 이름",
    "right_emoji": "오른쪽 접시 그림", "right_count": "오른쪽 개수", "right_label": "오른쪽 이름", "tilt": "기울기",
    "parts": "부품 (쉼표로, 차례대로)", "show_light": "켜지는 전구 빛 보이기", "loop": "돌아오는 순환",
    "hide": "□로 가릴 번호 (쉼표로)", "directions": "방위 수", "at_rows": "줄 번호 (쉼표로)", "at_cols": "열 번호 (쉼표로)",
    "compass": "방위표 넣기", "scale_label": "축척 글", "events": "사건 (한 줄에 하나)", "whens": "때 (쉼표로)",
    "names": "이름 (쉼표로)", "texts": "말 (한 줄에 하나)",
}


def _is_emoji(v) -> bool:
    """이모지 한 개(변형 선택자·합자 포함)인지. 한글·영문·숫자는 아니다."""
    if not isinstance(v, str) or not v.strip() or len(v.strip()) > 8:
        return False
    return unicodedata.category(v.strip()[0]) in ("So", "Sk")


def guide() -> str:
    """AI 프롬프트에 넣는 도식 형식 설명."""
    lines = [f'- {k} ({name}): {desc}' for k, (name, desc, _) in KINDS.items()]
    return "\n".join(lines)


# ----- 설계도 정리 (AI·사용자가 준 값을 안전한 범위로) -----
def _int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(round(float(v)))))
    except (TypeError, ValueError, OverflowError):  # 글자·NaN·무한대
        return default


def _nums(v, limit=30) -> list[float]:
    out = []
    for x in (v if isinstance(v, list) else []):
        try:
            f = float(x)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f):
            out.append(f)
    return out[:limit]


_DIRS = ["북", "동", "남", "서", "북동", "남동", "남서", "북서"]  # 4방위 다음에 사이 방위
ROW_NAMES = "가나다라마바사아"


def _strs(v, limit=12, length=20) -> list[str]:
    return [str(x)[:length] for x in (v if isinstance(v, list) else [])][:limit]


# 줄마다 하나씩 쓰는 목록 값 (말·사건처럼 쉼표가 들어갈 수 있는 글). 편집 화면은 여러 줄 입력칸으로 보여 준다.
MULTILINE = frozenset({"texts", "events", "whens"})
# 소수를 받을 수 있는 숫자 값 (편집 화면에서 소수 입력칸으로 보여 준다: 36.5 °C)
DECIMAL = frozenset({"value"})


def _emoji_run(v) -> str:
    """이모지 1~3개를 붙여 쓴 글자면 그대로, 아니면 빈 글자."""
    t = str(v or "").strip() if isinstance(v, str) else ""
    if not t or len(t) > 12:
        return ""
    joiners = {"\u200d", "\ufe0f", "\ufe0e"}
    if not all(unicodedata.category(c) in ("So", "Sk") or c in joiners for c in t):
        return ""
    count = sum(1 for c in t if unicodedata.category(c) == "So")
    return t if 1 <= count <= 3 else ""


def _cw(c: str) -> float:
    """글자 너비(한글·전각 1, 그 밖 0.55)."""
    return 1 if ord(c) > 0x2E7F else 0.55


def _wrap(s: str, width: float, max_lines: int = 3) -> list[str]:
    """글을 너비 width(한글 글자 수 기준) 안의 줄로 나눈다. 띄어쓰기에서 끊고, 넘치면 마지막 줄 끝을 '…'로."""
    lines, cur, w = [], "", 0.0
    for c in " ".join(str(s or "").split()):
        if w + _cw(c) > width:
            cut = cur.rfind(" ")
            if c != " " and cut > 0:  # 낱말 중간이면 앞 띄어쓰기에서 끊는다
                lines.append(cur[:cut])
                cur = cur[cut + 1:]
            else:
                lines.append(cur)
                cur = ""
            w = sum(_cw(x) for x in cur)
            if c == " " and not cur:
                continue
        cur += c
        w += _cw(c)
    if cur.strip():
        lines.append(cur)
    lines = [ln.strip() for ln in lines if ln.strip()]
    if len(lines) > max_lines:
        last = lines[max_lines - 1]
        while last and sum(_cw(x) for x in last) + 1 > width:
            last = last[:-1]
        lines = lines[:max_lines - 1] + [last.rstrip() + "…"]
    return lines


def _num(v, lo, hi, default) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, x)) if math.isfinite(x) else default


def _lead_num(v) -> float | None:
    """수, 또는 '25°C'처럼 수로 시작하는 글의 앞 수. 없으면 None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(v)) if isinstance(v, str) else None
    return float(m.group(1)) if m else None


def _on(v) -> bool:
    """켜짐/꺼짐 값 (모르는 값은 꺼짐)."""
    return v in (True, "true", "True", 1, "1")


def _scale_step(span: int, step) -> int:
    """눈금 숫자 간격: 범위를 나누어떨어지게 하고 숫자가 20개를 넘지 않게."""
    st = _int(step, 1, 100000, 0)
    if st and st * 20 >= span and span % st == 0 and st <= span:
        return st
    for c in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500):
        if c * 20 >= span and span % c == 0:
            return c
    return span


def _choice_list(v, name: str) -> list[str]:
    """목록 값을 CHOICES[name]의 값으로. 영어 값과 한국어 이름표 둘 다 받고 모르는 값은 버린다."""
    opts = CHOICES.get(name, {})
    back = {str(label).replace(" ", ""): key for key, label in opts.items()}
    out = []
    for x in (v if isinstance(v, list) else []):
        t = str(x).strip()
        if t in opts:
            out.append(t)
        elif t.replace(" ", "") in back:
            out.append(back[t.replace(" ", "")])
    return out


_WHOLE_BLANK = re.compile(
    r"^\s*(?:\[\[\s*(?:blank|빈칸|_+|\?+)?\s*\]\]|\[?\s*blank\s*\]?)\s*[.!?]?\s*$",
    re.I,
)
_INLINE_BLANK = re.compile(r"\[\[.*?\]\]|\[\s*blank\s*\]", re.I)


def _clean_bubble_texts(texts: list[str], hide) -> tuple[list[str], list[int]]:
    """말풍선·만화 글의 '[[blank]]'·'[[답]]' 표기를 빈 말풍선(hide)이나 밑줄 빈칸으로 정리한다.
    AI가 0부터 세어 직전 정상 대사를 가린 실수(예: ['Hello!', '[[blank]]!'], hide=[1])도 함께 바로잡는다."""
    hide_list = _steps(hide, len(texts))
    cleaned: list[str] = []
    for i, t in enumerate(texts):
        if _WHOLE_BLANK.match(t):
            step = i + 1
            if i >= 1 and i in hide_list and step not in hide_list and not _WHOLE_BLANK.match(texts[i - 1]):
                hide_list = [h for h in hide_list if h != i]
            if step not in hide_list:
                hide_list.append(step)
            cleaned.append("")
        else:
            cleaned.append(_INLINE_BLANK.sub("______", t))
    return cleaned, sorted(hide_list)


def _trim_blank(texts: list[str], hide) -> list[str]:
    """끝의 빈 말은 뺀다. 단, 빈 말풍선으로 가린(hide) 줄은 학생이 쓸 자리이므로 남긴다."""
    keep = set(_steps(hide, len(texts)))
    while texts and not texts[-1] and len(texts) not in keep:
        texts = texts[:-1]
    return texts


def _steps(v, n: int) -> list[int]:
    """'가릴 번호' 목록을 1~n의 겹치지 않는 정수로."""
    out = []
    for x in (v if isinstance(v, list) else []):
        try:
            i = int(float(x))
        except (TypeError, ValueError, OverflowError):
            continue
        if 1 <= i <= n and i not in out:
            out.append(i)
    return out


def normalize(spec) -> dict:
    """문자열(JSON)이나 dict를 받아 그릴 수 있는 설계도로 정리한다. 알 수 없으면 {}."""
    if isinstance(spec, str):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", spec.strip())
        try:
            spec = json.loads(text) if text else {}
        except json.JSONDecodeError:
            return {}
    if not isinstance(spec, dict) or spec.get("kind") not in KINDS:
        return {}
    kind = spec["kind"]
    d = {**KINDS[kind][2], **{k: v for k, v in spec.items() if v is not None}}
    if kind == "groups":
        g, p = _int(d["groups"], 1, 20, 3), _int(d["per_group"], 1, 20, 4)
        item = d.get("item") if d.get("item") in ("circle", "square", "star", "triangle") or _is_emoji(d.get("item")) else "circle"
        item = item.strip()
        return {"kind": kind, "groups": g, "per_group": p, "item": item, "group_label": str(d.get("group_label") or "")[:12]}
    if kind == "array":
        return {"kind": kind, "rows": _int(d["rows"], 1, 15, 3), "cols": _int(d["cols"], 1, 15, 5)}
    if kind == "number_line":
        # 폭은 눈금 수로 제한한다: 100 이하이거나 눈금 숫자 20칸 이하 (30000~40000을 1000씩은 그릴 수 있게)
        start = _int(d["start"], -1000, 100_000_000, 0)
        step = _int(d["step"], 1, 10_000_000, 0)
        end = _int(d["end"], start + 1, start + max(100, step * 20), start + 10)
        step = min(step, end - start) if step else max(1, (end - start) // 10)
        inside = lambda xs: [x for x in xs if start <= x <= end]  # noqa: E731
        return {"kind": kind, "start": start, "end": end, "step": step, "jumps": inside(_nums(d.get("jumps")))[:20],
                "marks": inside(_nums(d.get("marks"))), "hidden": inside(_nums(d.get("hidden")))}
    if kind == "fraction":
        den = _int(d["denominator"], 2, 12, 4)
        return {"kind": kind, "style": "circle" if d.get("style") == "circle" else "bar", "denominator": den,
                "numerator": _int(d["numerator"], 0, den * 4, 1)}
    if kind == "clock":
        return {"kind": kind, "hour": _int(d["hour"], 1, 12, 3), "minute": _int(d["minute"], 0, 59, 0),
                "show_hands": d.get("show_hands") not in (False, "false", 0, "0")}
    if kind in ("bar_chart", "line_chart"):
        labels, values = _strs(d.get("labels"), 10), _nums(d.get("values"), 10)
        n = min(len(labels), len(values))
        if n == 0:
            return {}
        return {"kind": kind, "title": str(d.get("title") or "")[:30], "labels": labels[:n],
                "values": [max(0.0, v) for v in values[:n]], "unit": str(d.get("unit") or "")[:6],
                **({"show_values": True} if spec.get("show_values") is True else {})}
    if kind == "shape":
        shapes = ("triangle", "right_triangle", "equilateral", "isosceles", "square", "rectangle", "parallelogram",
                  "trapezoid", "rhombus", "polygon", "circle")
        return {"kind": kind, "shape": d.get("shape") if d.get("shape") in shapes else "rectangle",
                "sides": _int(d.get("sides"), 3, 10, 5), "side_labels": _strs(d.get("side_labels"), 10, 12),
                "radius_label": str(d.get("radius_label") or "")[:12]}
    if kind == "angle":
        return {"kind": kind, "degrees": _int(d["degrees"], 1, 359, 60), "show_value": d.get("show_value") not in (False, "false", 0, "0")}
    if kind == "scene":
        # 예시 기본값이 섞이지 않도록 받은 값만 쓰고, 그림·글자·개수를 짝지어 함께 거른다.
        raw = spec.get("emojis") if isinstance(spec.get("emojis"), list) else []
        labels = _strs(spec.get("labels"), 6, 16)  # '우유 2L 300mL'처럼 단위가 잘리지 않게 넉넉히
        counts = spec.get("counts") if isinstance(spec.get("counts"), list) else []
        rows = [(e.strip(), labels[i] if i < len(labels) else "", _int(counts[i], 1, 20, 1) if i < len(counts) else 1)
                for i, e in enumerate(raw[:6]) if _is_emoji(e)]
        if not rows:
            return {}
        result = {"kind": kind, "emojis": [r[0] for r in rows], "labels": [r[1] for r in rows], "counts": [r[2] for r in rows]}
        if spec.get("strip") is True and result["counts"] == [1, 1]:
            result["strip"] = True
        return result
    if kind == "pictograph":
        labels, values = _strs(d.get("labels"), 6), _nums(d.get("values"), 6)
        n = min(len(labels), len(values))
        if n == 0:
            return {}
        big = 100 if _int(d.get("big"), 1, 1000, 10) >= 100 else 10
        return {"kind": kind, "labels": labels[:n], "values": [int(max(0, min(v, big * 9 + big - 1))) for v in values[:n]],
                "emoji": d.get("emoji").strip() if _is_emoji(d.get("emoji")) else "🙂", "big": big, "unit": str(d.get("unit") or "")[:6]}
    if kind == "base_ten":
        return {"kind": kind, "hundreds": _int(d["hundreds"], 0, 9, 1), "tens": _int(d["tens"], 0, 18, 3), "ones": _int(d["ones"], 0, 18, 5)}
    if kind in ("thermometer", "cylinder"):
        value = _lead_num(spec.get("value"))  # 가리키는 값이 없으면 예시 값(25·60)을 그리지 않는다 — 정답과 어긋난다
        if value is None:
            return {}
        if kind == "thermometer":
            lo = _int(d["min"], -50, 100, 0)
            hi = _int(d["max"], lo + 5, lo + 150, lo + 40)
            return {"kind": kind, "min": lo, "max": hi, "step": _scale_step(hi - lo, d["step"]),
                    "value": _num(value, lo, hi, lo), "unit": str(d.get("unit") or "")[:4], "show_reading": _on(d.get("show_reading"))}
        hi = _int(d["max"], 10, 1000, 100)
        return {"kind": kind, "max": hi, "step": _scale_step(hi, d["step"]), "value": _num(value, 0, hi, 0),
                "unit": str(d.get("unit") or "")[:4], "show_reading": _on(d.get("show_reading"))}
    if kind == "balance":
        out = {"kind": kind}
        given = any(k.startswith(("left_", "right_")) for k in spec)  # 하나라도 주면 예시 과일(🍎·🍐)을 섞지 않는다
        for side, emoji in (("left", "🍎"), ("right", "🍐")):
            e = (spec if given else d).get(f"{side}_emoji")
            out[f"{side}_emoji"] = e.strip() if _is_emoji(e) else ("" if given else emoji)
            count = (spec if given else d).get(f"{side}_count", 1 if out[f"{side}_emoji"] else 0)
            out[f"{side}_count"] = _int(count, 0, 8, 1 if out[f"{side}_emoji"] else 0)
            out[f"{side}_label"] = str(d.get(f"{side}_label") or "")[:8]
        out["tilt"] = d.get("tilt") if d.get("tilt") in ("left", "right", "even") else "even"
        return out
    if kind == "circuit":
        parts = _choice_list(spec.get("parts") if "parts" in spec else d["parts"], "parts")[:5]
        if len(parts) < 2 or "battery" not in parts:
            return {}
        return {"kind": kind, "parts": parts, "show_light": _on(d.get("show_light"))}
    if kind == "cycle":
        labels = [_INLINE_BLANK.sub("□", x) for x in _strs(spec.get("labels") if "labels" in spec else d["labels"], 6, 12)]
        if len(labels) < 2:
            return {}
        raw = spec.get("emojis") if "labels" in spec else d["emojis"]
        raw = raw if isinstance(raw, list) else []
        emojis = [raw[i].strip() if i < len(raw) and _is_emoji(raw[i]) else "" for i in range(len(labels))]
        return {"kind": kind, "labels": labels, "emojis": emojis, "loop": d.get("loop") not in (False, "false", 0, "0"),
                "hide": _steps(d.get("hide"), len(labels))}
    if kind == "compass":
        n = 8 if _int(d["directions"], 0, 99, 4) == 8 else 4
        names = _DIRS[:n]
        hide = [h for h in _strs(d.get("hide"), 8, 4) if h.strip() in names]
        return {"kind": kind, "directions": n, "hide": [h.strip() for h in hide]}
    if kind == "map_grid":
        rows, cols = _int(d["rows"], 2, 8, 4), _int(d["cols"], 2, 8, 5)
        given = any(k in spec for k in ("emojis", "labels", "at_rows", "at_cols"))
        src = spec if given else d  # 예시 장소가 섞이지 않게, 하나라도 주면 받은 값만 쓴다
        emojis = src.get("emojis") if isinstance(src.get("emojis"), list) else []
        labels, rs, cs = _strs(src.get("labels"), 8, 8), _nums(src.get("at_rows"), 8), _nums(src.get("at_cols"), 8)
        places, used = [], set()
        for i in range(min(len(labels), len(rs), len(cs), 8)):  # 이모지는 없어도 된다 (이름표만 있는 장소)
            r, c = int(rs[i]), int(cs[i])
            if not (1 <= r <= rows and 1 <= c <= cols) or (r, c) in used:
                continue
            used.add((r, c))
            emoji = emojis[i] if i < len(emojis) and isinstance(emojis[i], str) else ""
            places.append((emoji.strip() if _is_emoji(emoji) else "", labels[i], r, c))
        return {"kind": kind, "rows": rows, "cols": cols, "emojis": [p[0] for p in places], "labels": [p[1] for p in places],
                "at_rows": [p[2] for p in places], "at_cols": [p[3] for p in places],
                "compass": d.get("compass") not in (False, "false", 0, "0"), "scale_label": str(d.get("scale_label") or "")[:14]}
    if kind == "timeline":
        src = spec if ("events" in spec or "whens" in spec) else d
        events = [_INLINE_BLANK.sub("□", e.strip()) for e in _strs(src.get("events"), 8, 16)]
        whens = _strs(src.get("whens"), 8, 10)
        n = min(len(events), len(whens)) if whens else len(events)
        if n < 2:
            return {}
        return {"kind": kind, "events": events[:n], "whens": whens[:n] if whens else [""] * n, "hide": _steps(d.get("hide"), n)}
    if kind == "dialogue":
        src = spec if "texts" in spec else d
        raw_texts = [t.strip() for t in _strs(src.get("texts"), 4, 80)]
        texts, hide_list = _clean_bubble_texts(raw_texts, d.get("hide"))
        texts = _trim_blank(texts, hide_list)
        if not texts:
            return {}
        raw, names = src.get("emojis") if isinstance(src.get("emojis"), list) else [], _strs(src.get("names"), 4, 8)
        return {"kind": kind, "texts": texts, "names": [names[i] if i < len(names) else "" for i in range(len(texts))],
                "emojis": [raw[i].strip() if i < len(raw) and _is_emoji(raw[i]) else "🙂" for i in range(len(texts))],
                "hide": _steps(hide_list, len(texts))}
    if kind == "comic":
        src = spec if ("texts" in spec or "emojis" in spec) else d
        raw_texts = [t.strip() for t in _strs(src.get("texts"), 4, 40)]
        texts, hide_list = _clean_bubble_texts(raw_texts, d.get("hide"))
        texts = _trim_blank(texts, hide_list)
        raw = src.get("emojis") if isinstance(src.get("emojis"), list) else []
        n = min(4, max(len(texts), len(raw)))
        if n < 2:
            return {}
        return {"kind": kind, "emojis": [_emoji_run(raw[i]) if i < len(raw) else "" for i in range(n)],
                "texts": [texts[i] if i < len(texts) else "" for i in range(n)], "hide": _steps(hide_list, n)}
    return {}


# ----- 그리기 -----
def _svg(w: float, h: float, body: str, label: str) -> Markup:
    return Markup(
        f'<svg class="dg" viewBox="0 0 {w:.0f} {h:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="{escape(label)}">{body}</svg>'
    )


def _text(x, y, s, size=14, anchor="middle", weight=400) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" '
            f'fill="{INK}">{escape(str(s))}</text>')


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


EMOJI_FONT = "'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', 'Noto Emoji', sans-serif"


def _emoji(x, y, e, size) -> str:
    # 컬러 이모지로 또렷하게 그리고, 흑백 프린터에서는 명암 있는 회색톤으로 자연스럽게 인쇄된다.
    return (f'<text class="dg-emoji" x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="middle" dominant-baseline="central" '
            f'style="font-family: {EMOJI_FONT}" fill="{INK}">{escape(e)}</text>')


def _item(kind: str, cx: float, cy: float, r: float = 6) -> str:
    if kind not in ("circle", "square", "star", "triangle"):
        return _emoji(cx, cy + 1, kind, r * 2.4)
    if kind == "square":
        return f'<rect x="{cx - r:.1f}" y="{cy - r:.1f}" width="{2 * r:.1f}" height="{2 * r:.1f}" fill="{INK}"/>'
    if kind == "triangle":
        return f'<polygon points="{cx:.1f},{cy - r:.1f} {cx + r:.1f},{cy + r:.1f} {cx - r:.1f},{cy + r:.1f}" fill="{INK}"/>'
    if kind == "star":
        pts = []
        for i in range(10):
            rr = r * 1.2 if i % 2 == 0 else r * 0.5
            a = -math.pi / 2 + i * math.pi / 5
            pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
        return f'<polygon points="{" ".join(pts)}" fill="{INK}"/>'
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{INK}"/>'


def _draw_groups(s: dict) -> Markup:
    g, p = s["groups"], s["per_group"]
    inner_cols = math.ceil(math.sqrt(p))
    inner_rows = math.ceil(p / inner_cols)
    gap, pad = 18, 10
    bw, bh = inner_cols * gap + pad * 2 - 4, inner_rows * gap + pad * 2 - 4
    per_row = max(1, min(g, int(620 // (bw + 14))))
    rows = math.ceil(g / per_row)
    label_h = 18 if s["group_label"] else 0
    W = per_row * (bw + 14) + 10
    H = rows * (bh + 14 + label_h) + 10
    out = []
    for i in range(g):
        r, c = divmod(i, per_row)
        x0, y0 = 10 + c * (bw + 14), 10 + r * (bh + 14 + label_h)
        out.append(f'<rect x="{x0}" y="{y0}" width="{bw}" height="{bh}" rx="8" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        for k in range(p):
            rr, cc = divmod(k, inner_cols)
            out.append(_item(s["item"], x0 + pad + 7 + cc * gap, y0 + pad + 7 + rr * gap))
        if s["group_label"]:
            out.append(_text(x0 + bw / 2, y0 + bh + 15, s["group_label"], 12))
    return _svg(W, H, "".join(out), f"{p}개씩 {g}묶음")


def _draw_array(s: dict) -> Markup:
    r, c, gap = s["rows"], s["cols"], 24
    W, H = c * gap + 20, r * gap + 20
    dots = "".join(_item("circle", 22 + j * gap, 22 + i * gap, 7) for i in range(r) for j in range(c))
    return _svg(W, H, dots, f"{r}줄 {c}칸 배열")


def _draw_number_line(s: dict) -> Markup:
    a, b, step = s["start"], s["end"], s["step"]
    W, x0, x1, y = 640, 30, 610, 90
    X = lambda v: x0 + (v - a) * (x1 - x0) / (b - a)  # noqa: E731
    out = [f'<line x1="{x0 - 15}" y1="{y}" x2="{x1 + 15}" y2="{y}" stroke="{INK}" stroke-width="2"/>',
           f'<polygon points="{x1 + 22},{y} {x1 + 12},{y - 5} {x1 + 12},{y + 5}" fill="{INK}"/>']
    unit = 1 if b - a <= 40 else (step if step < (b - a) / 5 else max(1, (b - a) // 20))
    v = a
    while v <= b:
        big = (v - a) % step == 0
        out.append(f'<line x1="{X(v):.1f}" y1="{y - (9 if big else 5)}" x2="{X(v):.1f}" y2="{y + (9 if big else 5)}" '
                   f'stroke="{INK}" stroke-width="{1.6 if big else 1}"/>')
        if big:
            if v in s["hidden"]:
                out.append(f'<rect x="{X(v) - 10:.1f}" y="{y + 14}" width="20" height="20" fill="none" stroke="{INK}"/>')
            else:
                out.append(_text(X(v), y + 30, _fmt(v), 13))
        v += unit
    for h in s["hidden"]:
        if (h - a) % step:
            out.append(f'<rect x="{X(h) - 10:.1f}" y="{y + 14}" width="20" height="20" fill="none" stroke="{INK}"/>')
    js = s["jumps"]
    for p, q in zip(js, js[1:]):
        mx, top = (X(p) + X(q)) / 2, y - 10 - min(40, abs(X(q) - X(p)) * 0.35)
        out.append(f'<path d="M{X(p):.1f},{y - 4} Q{mx:.1f},{top:.1f} {X(q):.1f},{y - 4}" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        out.append(f'<polygon points="{X(q):.1f},{y - 3} {X(q) - (5 if q > p else -5):.1f},{y - 12} {X(q) + (2 if q > p else -2):.1f},{y - 11}" fill="{INK}"/>')
        d = q - p
        out.append(_text(mx, top + 2, ("+" if d > 0 else "−") + _fmt(abs(d)), 12, weight=700))
    for m in s["marks"]:
        out.append(f'<circle cx="{X(m):.1f}" cy="{y}" r="5.5" fill="{INK}"/>')
    return _svg(W, 135, "".join(out), f"{a}부터 {b}까지 수직선")


def _draw_fraction(s: dict) -> Markup:
    d, n = s["denominator"], s["numerator"]
    wholes = max(1, math.ceil(n / d))
    out = []
    if s["style"] == "circle":
        R, gap = 60, 20
        W, H = wholes * (2 * R + gap) + gap, 2 * R + 30
        for w in range(wholes):
            cx, cy = gap + R + w * (2 * R + gap), R + 15
            for k in range(d):
                a0, a1 = -math.pi / 2 + 2 * math.pi * k / d, -math.pi / 2 + 2 * math.pi * (k + 1) / d
                filled = w * d + k < n
                p0 = (cx + R * math.cos(a0), cy + R * math.sin(a0))
                p1 = (cx + R * math.cos(a1), cy + R * math.sin(a1))
                large = 1 if a1 - a0 > math.pi else 0
                out.append(f'<path d="M{cx},{cy} L{p0[0]:.1f},{p0[1]:.1f} A{R},{R} 0 {large} 1 {p1[0]:.1f},{p1[1]:.1f} Z" '
                           f'fill="{SHADE if filled else "none"}" stroke="{INK}" stroke-width="1.5"/>')
    else:
        bw, bh, gap = 520, 44, 16
        W, H = bw + 20, wholes * (bh + gap) + 10
        for w in range(wholes):
            y0 = 10 + w * (bh + gap)
            for k in range(d):
                filled = w * d + k < n
                out.append(f'<rect x="{10 + k * bw / d:.1f}" y="{y0}" width="{bw / d:.1f}" height="{bh}" '
                           f'fill="{SHADE if filled else "none"}" stroke="{INK}" stroke-width="1.5"/>')
    return _svg(W, H, "".join(out), f"{d}분의 {n}")


def _draw_clock(s: dict) -> Markup:
    cx = cy = 110
    R = 95
    out = [f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{INK}" stroke-width="3"/>']
    for i in range(60):
        a = math.radians(i * 6 - 90)
        r0 = R - (10 if i % 5 == 0 else 5)
        out.append(f'<line x1="{cx + r0 * math.cos(a):.1f}" y1="{cy + r0 * math.sin(a):.1f}" '
                   f'x2="{cx + R * math.cos(a):.1f}" y2="{cy + R * math.sin(a):.1f}" stroke="{INK}" '
                   f'stroke-width="{2 if i % 5 == 0 else 1}"/>')
    for h in range(1, 13):
        a = math.radians(h * 30 - 90)
        out.append(_text(cx + (R - 24) * math.cos(a), cy + (R - 24) * math.sin(a) + 6, h, 17, weight=700))
    if s["show_hands"]:
        m, h = s["minute"], s["hour"] % 12 + s["minute"] / 60
        am, ah = math.radians(m * 6 - 90), math.radians(h * 30 - 90)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + 40 * math.cos(ah):.1f}" y2="{cy + 40 * math.sin(ah):.1f}" '
                   f'stroke="{INK}" stroke-width="6" stroke-linecap="round"/>')
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + 58 * math.cos(am):.1f}" y2="{cy + 58 * math.sin(am):.1f}" '
                   f'stroke="{INK}" stroke-width="3" stroke-linecap="round"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{INK}"/>')
    label = f"{s['hour']}시 {s['minute']}분" if s["show_hands"] else "빈 시계"
    return _svg(220, 220, "".join(out), label)


def _nice_max(v: float) -> tuple[float, float]:
    """세로축 최댓값과 눈금 간격."""
    if v <= 0:
        return 5, 1
    raw = v / 5
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)
    return math.ceil(v / step) * step, step


def _draw_chart(s: dict, line: bool) -> Markup:
    labels, values = s["labels"], s["values"]
    top, step = _nice_max(max(values))
    W, H, L, B, T, Rr = 600, 300, 60, 250, 40, 20
    if s.get("show_values"):
        T = 54
    Y = lambda v: B - (v / top) * (B - T)  # noqa: E731
    out = []
    if s["title"]:
        out.append(_text(W / 2, 22, s["title"], 15, weight=700))
    v = 0.0
    while v <= top + 1e-9:
        out.append(f'<line x1="{L}" y1="{Y(v):.1f}" x2="{W - Rr}" y2="{Y(v):.1f}" stroke="#999" stroke-width="0.8"/>')
        out.append(_text(L - 8, Y(v) + 4, _fmt(round(v, 6)), 12, anchor="end"))
        v += step
    out.append(f'<line x1="{L}" y1="{T - 5}" x2="{L}" y2="{B}" stroke="{INK}" stroke-width="1.5"/>')
    out.append(f'<line x1="{L}" y1="{B}" x2="{W - Rr}" y2="{B}" stroke="{INK}" stroke-width="1.5"/>')
    if s["unit"]:
        out.append(_text(L - 8, T - 12, f"({s['unit']})", 12, anchor="end"))
    slot = (W - Rr - L) / len(values)
    pts = []
    for i, (lab, val) in enumerate(zip(labels, values)):
        cx = L + slot * (i + 0.5)
        out.append(_text(cx, B + 20, lab, 12))
        if line:
            pts.append((cx, Y(val)))
        else:
            bw = min(48, slot * 0.6)
            out.append(f'<rect x="{cx - bw / 2:.1f}" y="{Y(val):.1f}" width="{bw:.1f}" height="{B - Y(val):.1f}" '
                       f'fill="{SHADE}" stroke="{INK}" stroke-width="1.2"/>')
    if line:
        out.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{INK}" stroke-width="2"/>')
        out += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{INK}"/>' for x, y in pts]
    if s.get("show_values"):
        for i, value in enumerate(values):
            out.append(_text(L + slot * (i + .5), Y(value) - 6, _fmt(value), 13, weight=700))
    return _svg(W, H, "".join(out), s["title"] or ("꺾은선그래프" if line else "막대그래프"))


def _draw_shape(s: dict) -> Markup:
    sh = s["shape"]
    W, H = 360, 260
    pts: list[tuple[float, float]]
    if sh == "circle":
        cx, cy, R = 180, 130, 100
        out = [f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{INK}" stroke-width="2"/>',
               f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{INK}"/>']
        if s["radius_label"]:
            out.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + R}" y2="{cy}" stroke="{INK}" stroke-width="1.5"/>')
            out.append(_text(cx + R / 2, cy - 8, s["radius_label"], 13))
        return _svg(W, H, "".join(out), "원")
    table = {
        "triangle": [(70, 220), (290, 220), (120, 50)],
        "right_triangle": [(80, 220), (290, 220), (80, 50)],
        "equilateral": [(80, 225), (280, 225), (180, 52)],
        "isosceles": [(100, 225), (260, 225), (180, 35)],
        "square": [(90, 40), (270, 40), (270, 220), (90, 220)],
        "rectangle": [(50, 60), (310, 60), (310, 200), (50, 200)],
        "parallelogram": [(100, 60), (320, 60), (260, 200), (40, 200)],
        "trapezoid": [(120, 60), (240, 60), (310, 200), (50, 200)],
        "rhombus": [(180, 25), (300, 130), (180, 235), (60, 130)],
    }
    if sh == "polygon":
        n = s["sides"]
        pts = [(180 + 100 * math.cos(-math.pi / 2 + 2 * math.pi * k / n), 130 + 100 * math.sin(-math.pi / 2 + 2 * math.pi * k / n))
               for k in range(n)]
    else:
        pts = table[sh]
    # 가로·세로 두 길이를 읽는 직사각형은 오른쪽의 소수·분수 단위까지 선과 띄워 둔다.
    labeled_rectangle = sh == "rectangle" and len(s["side_labels"]) == 2 and len(s["side_labels"][1]) <= 8
    if labeled_rectangle:
        W, H = 400, 148
        pts = [(60, 40), (310, 40), (310, 136), (60, 136)]
    out = [f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{INK}" stroke-width="2"/>']
    if sh in ("right_triangle", "square", "rectangle"):
        corners = [0] if sh == "right_triangle" else range(4)
        for i in corners:
            (x, y), (xn, yn), (xp, yp) = pts[i], pts[(i + 1) % len(pts)], pts[i - 1]
            ux, uy = (xn - x) / math.dist((x, y), (xn, yn)) * 14, (yn - y) / math.dist((x, y), (xn, yn)) * 14
            vx, vy = (xp - x) / math.dist((x, y), (xp, yp)) * 14, (yp - y) / math.dist((x, y), (xp, yp)) * 14
            out.append(f'<polyline points="{x + ux:.1f},{y + uy:.1f} {x + ux + vx:.1f},{y + uy + vy:.1f} {x + vx:.1f},{y + vy:.1f}" '
                       f'fill="none" stroke="{INK}" stroke-width="1.2"/>')
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    for i, lab in enumerate(s["side_labels"][:len(pts)]):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % len(pts)]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = mx - cx, my - cy
        d = math.hypot(dx, dy) or 1
        if labeled_rectangle and i == 1:
            size = min(14, 76 / max(1, sum(_cw(c) for c in lab)))
            out.append(_text(mx + 8, my + 5, lab, size, anchor="start"))
        else:
            out.append(_text(mx + dx / d * 20, my + dy / d * 20 + 5, lab, 13))
    return _svg(W, H, "".join(out), sh)


def _draw_angle(s: dict) -> Markup:
    deg = s["degrees"]
    vx, vy, L = 170, 170, 140
    a = math.radians(deg)
    out = [f'<line x1="{vx}" y1="{vy}" x2="{vx + L}" y2="{vy}" stroke="{INK}" stroke-width="2"/>',
           f'<line x1="{vx}" y1="{vy}" x2="{vx + L * math.cos(a):.1f}" y2="{vy - L * math.sin(a):.1f}" stroke="{INK}" stroke-width="2"/>',
           f'<circle cx="{vx}" cy="{vy}" r="3.5" fill="{INK}"/>']
    r = 34
    large = 1 if deg > 180 else 0
    out.append(f'<path d="M{vx + r},{vy} A{r},{r} 0 {large} 0 {vx + r * math.cos(a):.1f},{vy - r * math.sin(a):.1f}" '
               f'fill="none" stroke="{INK}" stroke-width="1.5"/>')
    mid = a / 2
    tx, ty = vx + 58 * math.cos(mid), vy - 58 * math.sin(mid) + 5
    if s["show_value"]:
        out.append(_text(tx, ty, f"{deg}°", 15, weight=700))
    else:
        out.append(f'<rect x="{tx - 11:.1f}" y="{ty - 16:.1f}" width="22" height="22" fill="none" stroke="{INK}"/>')
        out.append(_text(tx + 16, ty, "°", 15))
    return _svg(340, 200 if deg <= 180 else 330, "".join(out), f"{deg}도 각")


def _draw_base_ten(s: dict) -> Markup:
    u = 9  # 작은 정육면체 한 칸
    out, x = [], 10
    for _ in range(s["hundreds"]):
        out.append(f'<rect x="{x}" y="10" width="{10 * u}" height="{10 * u}" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        out += [f'<line x1="{x + k * u}" y1="10" x2="{x + k * u}" y2="{10 + 10 * u}" stroke="{INK}" stroke-width="0.6"/>' for k in range(1, 10)]
        out += [f'<line x1="{x}" y1="{10 + k * u}" x2="{x + 10 * u}" y2="{10 + k * u}" stroke="{INK}" stroke-width="0.6"/>' for k in range(1, 10)]
        x += 10 * u + 12
    for _ in range(s["tens"]):
        out.append(f'<rect x="{x}" y="10" width="{u}" height="{10 * u}" fill="none" stroke="{INK}" stroke-width="1.5"/>')
        out += [f'<line x1="{x}" y1="{10 + k * u}" x2="{x + u}" y2="{10 + k * u}" stroke="{INK}" stroke-width="0.6"/>' for k in range(1, 10)]
        x += u + 6
    if s["ones"]:
        x += 6
        for k in range(s["ones"]):
            r, c = divmod(k, 3)
            out.append(f'<rect x="{x + c * (u + 4)}" y="{10 + 10 * u - (r + 1) * (u + 4) + 4}" width="{u}" height="{u}" '
                       f'fill="none" stroke="{INK}" stroke-width="1.3"/>')
        x += 3 * (u + 4)
    W = max(x + 10, 120)
    return _svg(W, 10 * u + 20, "".join(out), f"백 {s['hundreds']}, 십 {s['tens']}, 일 {s['ones']}")


def _draw_scene(s: dict) -> Markup:
    if s.get("strip"):
        # 두 수를 읽는 자료는 그림과 수량을 나란히 놓아 풀이 공간을 남긴다.
        parts = []
        for i, (icon, label) in enumerate(zip(s["emojis"], s["labels"])):
            x = 4 + i * 204
            size = min(19, 132 / max(1, sum(_cw(c) for c in label)))
            parts.append(f'<rect class="dg-frame" x="{x}" y="4" width="196" height="54" rx="10" '
                         f'fill="none" stroke="{INK}" stroke-width="1.5"/>')
            parts.append(_emoji(x + 28, 31, icon, 32))
            parts.append(_text(x + 120, 31 + size * .35, label, size, weight=700))
        return _svg(408, 62, "".join(parts), " / ".join(s["labels"]))
    cell, out, x = 110, [], 10
    W = 20 + cell * len(s["emojis"])
    for e, lab, n in zip(s["emojis"], s["labels"], s["counts"]):
        size = 64 if n == 1 else (34 if n <= 4 else (24 if n <= 12 else 19))
        per_row = 1 if n == 1 else (2 if n <= 4 else (4 if n <= 12 else 5))
        rows = math.ceil(n / per_row)
        for k in range(n):
            r, c = divmod(k, per_row)
            cx = x + cell / 2 + (c - (min(n, per_row) - 1) / 2) * size * 1.05
            cy = 60 + (r - (rows - 1) / 2) * size * 1.05
            out.append(_emoji(cx, cy, e, size))
        if lab:
            out.append(_text(x + cell / 2, 132, lab, 14 if len(lab) <= 7 else max(9, round(14 * 7 / len(lab))), weight=700))
        x += cell
    out.insert(0, f'<rect class="dg-frame" x="3" y="3" width="{W - 6}" height="142" rx="14" fill="none" stroke="{INK}" stroke-width="1.5"/>')
    return _svg(W, 148, "".join(out), " ".join(s["labels"]))


def _draw_pictograph(s: dict) -> Markup:
    big, small = s["big"], s["big"] // 10
    L, row_h, W = 90, 46, 600
    out = [f'<rect x="1" y="1" width="{W - 2}" height="{row_h * len(s["labels"]) + 40}" fill="none" stroke="{INK}" stroke-width="1.5"/>',
           f'<line x1="{L}" y1="1" x2="{L}" y2="{row_h * len(s["labels"]) + 1}" stroke="{INK}"/>']
    for i, (lab, v) in enumerate(zip(s["labels"], s["values"])):
        y = 1 + i * row_h
        if i:
            out.append(f'<line x1="1" y1="{y}" x2="{W - 1}" y2="{y}" stroke="{INK}" stroke-width="0.8"/>')
        out.append(_text(L / 2, y + row_h / 2 + 5, lab, 14, weight=700))
        x = L + 22
        for _ in range(v // big):
            out.append(_emoji(x, y + row_h / 2, s["emoji"], 30))
            x += 34
        for _ in range((v % big) // max(1, small)):
            out.append(_emoji(x, y + row_h / 2 + 4, s["emoji"], 16))
            x += 19
    y = row_h * len(s["labels"]) + 1
    out.append(f'<line x1="1" y1="{y}" x2="{W - 1}" y2="{y}" stroke="{INK}" stroke-width="0.8"/>')
    out.append(_emoji(W - 250, y + 20, s["emoji"], 26))
    out.append(_text(W - 230, y + 25, f"{big}{s['unit']}", 13, anchor="start"))
    out.append(_emoji(W - 150, y + 22, s["emoji"], 14))
    out.append(_text(W - 138, y + 25, f"{small}{s['unit']}", 13, anchor="start"))
    return _svg(W, y + 40, "".join(out), "그림그래프")


# ----- 과학 -----
def _reading(s: dict) -> str:
    return f"{_fmt(s['value'])} {s['unit']}".strip() if s["show_reading"] else "□"


def _minor_for(lo: float, hi: float, step: int, value: float) -> float | None:
    """작은 눈금 간격: 가리키는 값이 눈금 위에 오도록(25 °C가 24·26 사이에 끼지 않게) 하고, 눈금은 100개 이하."""
    fits = [m for m in (step / 10, step / 5, step / 2, step) if m > 0 and (hi - lo) / m <= 100]
    for m in fits:
        k = (value - lo) / m
        if abs(k - round(k)) < 1e-9:
            return m
    return fits[0] if fits else None


def _ticks(lo: float, hi: float, minor: float | None) -> list[float]:
    if not minor:
        return []
    n = int(round((hi - lo) / minor))
    return [lo + i * minor for i in range(n + 1)]


def _draw_thermometer(s: dict) -> Markup:
    lo, hi, step = s["min"], s["max"], s["step"]
    cx, top, bottom = 62, 24, 236
    y = lambda v: bottom - (v - lo) / (hi - lo) * (bottom - top)
    out = [f'<rect x="{cx - 8}" y="{top - 12}" width="16" height="{bottom - top + 30}" rx="8" fill="none" stroke="{INK}" stroke-width="1.6"/>',
           f'<circle cx="{cx}" cy="{bottom + 30}" r="16" fill="{SHADE}" stroke="{INK}" stroke-width="1.6"/>']
    level = y(s["value"])
    out.append(f'<rect x="{cx - 4}" y="{level:.1f}" width="8" height="{bottom + 20 - level:.1f}" fill="{SHADE}"/>')
    for v in _ticks(lo, hi, _minor_for(lo, hi, step, s["value"])):
        half = abs(((v - lo) / (step / 2)) - round((v - lo) / (step / 2))) < 1e-9  # 큰 눈금의 가운데는 조금 길게
        out.append(f'<line x1="{cx - 8}" y1="{y(v):.1f}" x2="{cx - (14 if half else 12)}" y2="{y(v):.1f}" stroke="{INK}" stroke-width="0.8"/>')
    for v in range(lo, hi + 1, step):
        out.append(f'<line x1="{cx - 8}" y1="{y(v):.1f}" x2="{cx - 17}" y2="{y(v):.1f}" stroke="{INK}" stroke-width="1.2"/>')
        out.append(_text(cx - 20, y(v) + 5, v, 15, anchor="end"))
    out.append(f'<polygon points="{cx + 12},{level:.1f} {cx + 20},{level - 5:.1f} {cx + 20},{level + 5:.1f}" fill="{INK}"/>')
    out.append(_text(cx + 24, level + 6, _reading(s), 17, anchor="start", weight=700))
    return _svg(150, bottom + 52, "".join(out), "온도계")


def _draw_cylinder(s: dict) -> Markup:
    hi, step = s["max"], s["step"]
    left, right, top, zero = 52, 92, 34, 250
    y = lambda v: zero - v / hi * (zero - top)
    out = []
    if s["value"] > 0:
        lv, mid = y(s["value"]), (left + right) / 2
        out.append(f'<path class="meniscus" d="M{left},{lv - 4:.1f} Q{mid},{lv + 4:.1f} {right},{lv - 4:.1f} L{right},{zero} L{left},{zero} Z" '
                   f'fill="{SHADE}" stroke="{INK}" stroke-width="1"/>')
    out += [f'<path d="M{left},{top - 18} L{left},{zero} M{right},{top - 18} L{right},{zero}" fill="none" stroke="{INK}" stroke-width="1.6"/>',
            f'<path d="M{left - 6},{top - 22} L{left},{top - 18} M{right},{top - 18} L{right + 4},{top - 22}" fill="none" stroke="{INK}" stroke-width="1.6"/>',
            f'<line x1="{left}" y1="{zero}" x2="{right}" y2="{zero}" stroke="{INK}" stroke-width="1.6"/>',
            f'<rect x="{left - 22}" y="{zero}" width="{right - left + 44}" height="10" rx="2" fill="none" stroke="{INK}" stroke-width="1.6"/>']
    for v in _ticks(0, hi, _minor_for(0, hi, step, s["value"]))[1:]:
        half = abs((v / (step / 2)) - round(v / (step / 2))) < 1e-9
        out.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{left + (10 if half else 7)}" y2="{y(v):.1f}" stroke="{INK}" stroke-width="0.8"/>')
    for v in range(step, hi + 1, step):
        out.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{left + 14}" y2="{y(v):.1f}" stroke="{INK}" stroke-width="1.2"/>')
        out.append(_text(left - 4, y(v) + 5, v, 14, anchor="end"))
    lv = y(s["value"])
    out.append(f'<polygon points="{right + 6},{lv:.1f} {right + 14},{lv - 5:.1f} {right + 14},{lv + 5:.1f}" fill="{INK}"/>')
    out.append(_text(right + 18, lv + 6, _reading(s), 17, anchor="start", weight=700))
    return _svg(190, zero + 14, "".join(out), "눈금실린더")


def _draw_balance(s: dict) -> Markup:
    px, py, half = 200, 64, 128
    a = {"left": 1, "right": -1, "even": 0}[s["tilt"]] * math.radians(8)
    ends = {"left": (px - half * math.cos(a), py + half * math.sin(a)), "right": (px + half * math.cos(a), py - half * math.sin(a))}
    out = [f'<path d="M{px},{py} L{px},190 M{px - 46},196 L{px + 46},196" stroke="{INK}" stroke-width="3" fill="none"/>',
           f'<rect x="{px - 50}" y="190" width="100" height="10" rx="3" fill="none" stroke="{INK}" stroke-width="1.6"/>',
           f'<line x1="{ends["left"][0]:.1f}" y1="{ends["left"][1]:.1f}" x2="{ends["right"][0]:.1f}" y2="{ends["right"][1]:.1f}" '
           f'stroke="{INK}" stroke-width="4" stroke-linecap="round"/>',
           f'<polygon points="{px},{py - 2} {px - 8},{py + 12} {px + 8},{py + 12}" fill="{INK}"/>']
    for side in ("left", "right"):
        ex, ey = ends[side]
        pan = ey + 46
        out.append(f'<path d="M{ex:.1f},{ey:.1f} L{ex - 40:.1f},{pan:.1f} M{ex:.1f},{ey:.1f} L{ex + 40:.1f},{pan:.1f}" '
                   f'stroke="{INK}" stroke-width="1" fill="none"/>')
        out.append(f'<ellipse class="pan" cx="{ex:.1f}" cy="{pan:.1f}" rx="54" ry="8" fill="none" stroke="{INK}" stroke-width="1.6"/>')
        n = s[f"{side}_count"]
        per = min(n, 4)
        for k in range(n):
            r, c = divmod(k, 4)
            cnt = per if r < n // 4 else (n % 4 or 4)
            x, yy = ex + (c - (cnt - 1) / 2) * 24, pan - 18 - r * 24
            out.append(_emoji(x, yy, s[f"{side}_emoji"], 22) if s[f"{side}_emoji"] else _item("circle", x, yy + 6, 8))
        if s[f"{side}_label"]:
            out.append(_text(ex, pan + 28, s[f"{side}_label"], 14, weight=700))
    return _svg(400, 212, "".join(out), "저울")


def _arrow(x1, y1, x2, y2, gap=0.0, box=None, off=0.0) -> str:
    """(x1,y1)→(x2,y2) 화살표. 양 끝을 gap만큼(box=(반너비, 반높이)이면 그 상자 테두리 밖까지) 줄이고,
    off만큼 옆으로 비킨다(두 칸이 서로 오가는 화살표가 겹치지 않게)."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    if box:
        gap = min(box[0] / abs(ux) if ux else math.inf, box[1] / abs(uy) if uy else math.inf) + 6
    x1, y1, x2, y2 = x1 - uy * off, y1 + ux * off, x2 - uy * off, y2 + ux * off
    ax, ay, bx, by = x1 + ux * gap, y1 + uy * gap, x2 - ux * gap, y2 - uy * gap
    hx, hy = bx - ux * 10, by - uy * 10
    return (f'<g class="arrow"><line x1="{ax:.1f}" y1="{ay:.1f}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="{INK}" stroke-width="1.8"/>'
            f'<polygon points="{bx:.1f},{by:.1f} {hx - uy * 5:.1f},{hy + ux * 5:.1f} {hx + uy * 5:.1f},{hy - ux * 5:.1f}" fill="{INK}"/></g>')


def _part(kind: str, cx: float, cy: float, lit: bool) -> str:
    """회로 부품 하나 (가로 방향, 가운데 cx·cy). 부품 자리의 도선은 흰 칸으로 덮고 그린다."""
    out = [f'<rect x="{cx - 32}" y="{cy - 4}" width="64" height="8" fill="#fff"/>']
    line = lambda x1, x2: f'<line x1="{x1:.1f}" y1="{cy:.1f}" x2="{x2:.1f}" y2="{cy:.1f}" stroke="{INK}" stroke-width="1.8"/>'
    if kind == "battery":
        out += [line(cx - 32, cx - 6), line(cx + 6, cx + 32),
                f'<line x1="{cx - 6}" y1="{cy - 17}" x2="{cx - 6}" y2="{cy + 17}" stroke="{INK}" stroke-width="2"/>',
                f'<line x1="{cx + 6}" y1="{cy - 8}" x2="{cx + 6}" y2="{cy + 8}" stroke="{INK}" stroke-width="5"/>',
                _text(cx - 16, cy - 20, "+", 14, weight=700), _text(cx + 16, cy - 20, "−", 14, weight=700)]
    elif kind == "bulb":
        out += [line(cx - 32, cx - 15), line(cx + 15, cx + 32),
                f'<circle cx="{cx}" cy="{cy - 4}" r="15" fill="#fff" stroke="{INK}" stroke-width="1.8"/>',
                f'<path d="M{cx - 15},{cy} L{cx - 7},{cy} L{cx - 4},{cy - 10} L{cx},{cy - 2} L{cx + 4},{cy - 10} L{cx + 7},{cy} L{cx + 15},{cy}" '
                f'fill="none" stroke="{INK}" stroke-width="1.2"/>']
        if lit:
            for a in range(-150, -20, 26):
                r = math.radians(a)
                out.append(f'<line class="ray" x1="{cx + 20 * math.cos(r):.1f}" y1="{cy - 4 + 20 * math.sin(r):.1f}" '
                           f'x2="{cx + 29 * math.cos(r):.1f}" y2="{cy - 4 + 29 * math.sin(r):.1f}" stroke="{INK}" stroke-width="1.6"/>')
    else:
        end = (cx + 18, cy) if kind == "switch_on" else (cx + 14, cy - 18)
        out += [line(cx - 32, cx - 18), line(cx + 18, cx + 32),
                f'<circle cx="{cx - 18}" cy="{cy}" r="3" fill="{INK}"/><circle cx="{cx + 18}" cy="{cy}" r="3" fill="{INK}"/>',
                f'<line x1="{cx - 18}" y1="{cy}" x2="{end[0]}" y2="{end[1]}" stroke="{INK}" stroke-width="2.4" stroke-linecap="round"/>']
    return "".join(out)


def _draw_circuit(s: dict) -> Markup:
    parts = s["parts"]
    lit = s["show_light"] and "switch_off" not in parts and "bulb" in parts  # 직렬 회로: 열린 스위치가 없으면 켜진다
    top, left, right = 44, 40, 360
    bottom = 164 if len(parts) > 3 else 124  # 아래쪽에 부품이 없으면 고리를 낮게
    out = [f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" rx="6" fill="none" stroke="{INK}" stroke-width="1.8"/>']
    n_top = min(3, len(parts)) if len(parts) <= 3 else math.ceil(len(parts) / 2)
    rows = [(top, parts[:n_top]), (bottom, parts[n_top:])]
    for y, row in rows:
        for i, part in enumerate(row):
            out.append(_part(part, left + (right - left) * (i + 1) / (len(row) + 1), y, lit))
    names = " ".join(CHOICES["parts"][p] for p in parts)
    return _svg(400, bottom + 32, "".join(out), f"전기 회로: {names}")


def _cycle_node(x, y, label, emoji, hidden) -> str:
    out = [f'<rect x="{x - 46:.1f}" y="{y - 32:.1f}" width="92" height="64" rx="12" fill="#fff" stroke="{INK}" stroke-width="1.5"/>']
    text = "□" if hidden else label
    size = 15 if len(text) <= 5 else max(10, round(15 * 5 / len(text)))
    if emoji:
        out.append(_emoji(x, y - 10, emoji, 26))
        out.append(_text(x, y + 23, text, size, weight=700))
    else:
        out.append(_text(x, y + 5, text, size + 1, weight=700))
    return "".join(out)


def _draw_cycle(s: dict) -> Markup:
    n, labels = len(s["labels"]), s["labels"]
    if s["loop"]:
        R = {2: 70, 3: 92, 4: 110}.get(n, 140)
        c = R + 60
        pts = [(c + R * math.cos(-math.pi / 2 + 2 * math.pi * i / n), c + R * math.sin(-math.pi / 2 + 2 * math.pi * i / n))
               for i in range(n)]
        pairs = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
        W = H = 2 * c
    else:
        pts = [(66 + 130 * i, 50) for i in range(n)]
        pairs = list(zip(pts, pts[1:]))
        W, H = 132 + 130 * (n - 1), 100
    out = []
    for (x1, y1), (x2, y2) in pairs:
        out.append(_arrow(x1, y1, x2, y2, box=(46, 32), off=14 if s["loop"] and n == 2 else 0))
    for i, (x, y) in enumerate(pts):
        out.append(_cycle_node(x, y, labels[i], s["emojis"][i], i + 1 in s["hide"]))
    return _svg(W, H, "".join(out), " → ".join("□" if i + 1 in s["hide"] else t for i, t in enumerate(labels)))


# ----- 사회 -----
def _draw_compass(s: dict) -> Markup:
    c = 90
    out = [f'<circle cx="{c}" cy="{c}" r="6" fill="none" stroke="{INK}" stroke-width="1.4"/>']
    order = [i for i in range(s["directions"]) if i >= 4] + [3, 2, 1, 0]  # 사이 방위 → 동서남북, 북쪽 화살표가 맨 위에
    for i in order:
        name = _DIRS[i]
        a = -math.pi / 2 + (i * math.pi / 2 if i < 4 else math.pi / 4 + (i - 4) * math.pi / 2)
        L, w = (54, 9) if i < 4 else (36, 6)
        ux, uy = math.cos(a), math.sin(a)
        tip, l_, r_ = (c + ux * L, c + uy * L), (c - uy * w, c + ux * w), (c + uy * w, c - ux * w)
        fill = INK if name == "북" else "#fff"
        out.append(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {l_[0]:.1f},{l_[1]:.1f} {r_[0]:.1f},{r_[1]:.1f}" '
                   f'fill="{fill}" stroke="{INK}" stroke-width="1.3"/>')
        R = L + (16 if i < 4 else 17)
        out.append(_text(c + ux * R, c + uy * R + 6, "□" if name in s["hide"] else name, 19 if i < 4 else 15, weight=700))
    return _svg(2 * c, 2 * c, "".join(out), "방위표")


def _north(x, y) -> str:
    """지도 귀퉁이의 작은 북쪽 표시."""
    return (f'<polygon points="{x},{y - 20} {x - 7},{y + 4} {x},{y - 2} {x + 7},{y + 4}" fill="{INK}"/>'
            + _text(x, y - 25, "북", 12, weight=700))


def _draw_map_grid(s: dict) -> Markup:
    cell, L, T = 58, 30, 28
    rows, cols = s["rows"], s["cols"]
    gw, gh = cols * cell, rows * cell
    out = [f'<rect x="{L}" y="{T}" width="{gw}" height="{gh}" fill="none" stroke="{INK}" stroke-width="1.6"/>']
    for c in range(1, cols):
        out.append(f'<line x1="{L + c * cell}" y1="{T}" x2="{L + c * cell}" y2="{T + gh}" stroke="{INK}" stroke-width="0.6"/>')
    for r in range(1, rows):
        out.append(f'<line x1="{L}" y1="{T + r * cell}" x2="{L + gw}" y2="{T + r * cell}" stroke="{INK}" stroke-width="0.6"/>')
    for c in range(cols):
        out.append(_text(L + c * cell + cell / 2, T - 9, c + 1, 13, weight=700))
    for r in range(rows):
        out.append(_text(L - 14, T + r * cell + cell / 2 + 5, ROW_NAMES[r], 13, weight=700))
    for e, lab, r, c in zip(s["emojis"], s["labels"], s["at_rows"], s["at_cols"]):
        x, y = L + (c - 1) * cell + cell / 2, T + (r - 1) * cell + cell / 2
        if e:
            out.append(_emoji(x, y - 7, e, 24))
        if lab:
            if len(lab) > 6:
                out.append(_text(x, y + (13 if e else 0), lab[:4], 10, weight=700))
                out.append(_text(x, y + (24 if e else 11), lab[4:], 10, weight=700))
            else:
                out.append(_text(x, y + (19 if e else 5), lab, 11 if len(lab) <= 4 else 9, weight=700))
    W, H = L + gw + 10, T + gh + 10
    if s["compass"]:
        out.append(_north(L + gw + 30, T + 40))
        W = L + gw + 52
    if s["scale_label"]:
        y = T + gh + 22
        out.append(f'<path d="M{L},{y - 5} L{L},{y} L{L + cell},{y} L{L + cell},{y - 5}" '
                   f'fill="none" stroke="{INK}" stroke-width="1.4"/>')
        out.append(_text(L + cell + 10, y + 4, s["scale_label"], 12, anchor="start"))
        H = y + 12
    return _svg(W, H, "".join(out), "격자 지도: " + " ".join(s["labels"]))


def _draw_timeline(s: dict) -> Markup:
    n, gap, axis = len(s["events"]), 124, 92
    W = 80 + gap * (n - 1) + 50
    out = [f'<line x1="20" y1="{axis}" x2="{W - 18}" y2="{axis}" stroke="{INK}" stroke-width="2"/>',
           f'<polygon points="{W - 6},{axis} {W - 18},{axis - 6} {W - 18},{axis + 6}" fill="{INK}"/>']
    for i, (ev, when) in enumerate(zip(s["events"], s["whens"])):
        x = 60 + gap * i
        out.append(f'<circle cx="{x}" cy="{axis}" r="5" fill="{INK}"/>')
        lines = ["□"] if i + 1 in s["hide"] else _wrap(ev, 8, 2)
        for k, line in enumerate(reversed(lines)):
            out.append(_text(x, axis - 16 - k * 17, line, 14, weight=700))
        for k, line in enumerate(_wrap(when, 9, 2)):
            out.append(_text(x, axis + 24 + k * 15, line, 12))
    shown = ["□" if i + 1 in s["hide"] else e for i, e in enumerate(s["events"])]
    return _svg(W, axis + 50, "".join(out), "연표: " + " → ".join(shown))


# ----- 국어·영어 -----
def _bubble(x: float, y: float, w: float, h: float, tail_x: float, tail_y: float) -> str:
    """둥근 말풍선(x, y, 너비, 높이)과 (tail_x, tail_y)를 가리키는 꼬리."""
    cx = min(max(tail_x, x + 16), x + w - 16)
    edge = y + h if tail_y > y + h else (y if tail_y < y else None)
    out = f'<rect class="bubble" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="14" fill="#fff" stroke="{INK}" stroke-width="1.5"/>'
    if edge is None:  # 옆을 가리키는 꼬리
        side = x if tail_x < x else x + w
        cy = y + h / 2
        return (out + f'<path d="M{side:.1f},{cy - 7:.1f} L{tail_x:.1f},{tail_y:.1f} L{side:.1f},{cy + 7:.1f}" fill="#fff" stroke="{INK}" stroke-width="1.5"/>'
                f'<line x1="{side:.1f}" y1="{cy - 6:.1f}" x2="{side:.1f}" y2="{cy + 6:.1f}" stroke="#fff" stroke-width="3"/>')
    return (out + f'<path d="M{cx - 7:.1f},{edge:.1f} L{tail_x:.1f},{tail_y:.1f} L{cx + 7:.1f},{edge:.1f}" fill="#fff" stroke="{INK}" stroke-width="1.5"/>'
            f'<line x1="{cx - 6:.1f}" y1="{edge:.1f}" x2="{cx + 6:.1f}" y2="{edge:.1f}" stroke="#fff" stroke-width="3"/>')


def _draw_dialogue(s: dict) -> Markup:
    W, y, out = 480, 8, []
    for i, (text, name, emoji) in enumerate(zip(s["texts"], s["names"], s["emojis"])):
        left = i % 2 == 0
        hidden = i + 1 in s["hide"]
        lines = [] if hidden else _wrap(text, 16, 3)
        h = max(50, 24 + 21 * (len(lines) if lines else 2))
        px = 42 if left else W - 42
        cy = y + h / 2
        out.append(_emoji(px, cy - (8 if name else 0), emoji, 34))
        if name:
            out.append(_text(px, cy + 28, name, 14, weight=700))
        bx = 88 if left else 72
        out.append(_bubble(bx, y, 320, h, px + (22 if left else -22), cy))
        for k, line in enumerate(lines):
            out.append(_text(bx + 16, y + 29 + k * 21, line, 17, anchor="start"))
        y += h + 14
    shown = [("(빈 말풍선)" if i + 1 in s["hide"] else t) for i, t in enumerate(s["texts"])]
    return _svg(W, y, "".join(out), "대화: " + " / ".join(shown))


def _draw_comic(s: dict) -> Markup:
    n, pw = len(s["texts"]), 156
    per_row = 2 if n == 4 else n  # 네 칸은 2×2로 놓아 좁은 칸(2단 평가지)에서도 글자가 작아지지 않게
    ph = 150 if n == 4 else 196  # 2×2는 칸을 낮춰 그림 높이 제한(70mm)에 걸려 작아지지 않게
    out = []
    for i, (emoji, text) in enumerate(zip(s["emojis"], s["texts"])):
        r, c = divmod(i, per_row)
        x, y = 6 + c * (pw + 10), 6 + r * (ph + 10)
        out.append(f'<rect class="panel" x="{x}" y="{y}" width="{pw}" height="{ph}" fill="none" stroke="{INK}" stroke-width="1.8"/>')
        out.append(_text(x + 12, y + 17, i + 1, 13, weight=700))
        hidden = i + 1 in s["hide"]
        lines = [] if hidden else _wrap(text, 8, 3)
        if hidden or lines:
            h = 16 + 19 * (len(lines) if lines else 2)
            out.append(_bubble(x + 8, y + 24, pw - 16, h, x + pw / 2 - 10, y + 24 + h + 14))
            for k, line in enumerate(lines):
                out.append(_text(x + pw / 2, y + 24 + 22 + k * 19, line, 15, weight=700))
        if emoji:
            big = 48 if ph > 160 else 40
            out.append(_emoji(x + pw / 2, y + ph - big * 0.75, emoji, big if len(emoji) <= 2 else round(big * 0.7)))
    rows = math.ceil(n / per_row)
    shown = [("(빈 말풍선)" if i + 1 in s["hide"] else t) for i, t in enumerate(s["texts"])]
    return _svg(12 + per_row * (pw + 10) - 10, 12 + rows * (ph + 10) - 10, "".join(out), "만화: " + " / ".join(shown))


def render_svg(spec) -> Markup:
    """설계도 → SVG. 그릴 수 없으면 빈 문자열."""
    s = normalize(spec)
    if not s:
        return Markup("")
    kind = s["kind"]
    if kind in ("bar_chart", "line_chart"):
        return _draw_chart(s, line=kind == "line_chart")
    return globals()[f"_draw_{kind}"](s)
