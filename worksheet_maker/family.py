"""가족 대결, 60초 연습, 미니북과 받아쓰기용 독립 HTML."""
from fractions import Fraction
from random import Random
import re
import unicodedata

from jinja2 import Environment, FileSystemLoader

from . import arithmetic as math, interactive, subjects
from .diagrams import render_svg
from .render import _option_text
from .schema import QUESTION_TYPES

_env = Environment(loader=FileSystemLoader(interactive.TEMPLATE_DIR), autoescape=True)
_env.filters["plain"] = lambda text: re.sub(r"\[\[.*?\]\]", "□", text).replace("**", "")


def _page(name, title, **data):
    return _env.get_template(name + ".html.j2").render(title=title, **data)


def _numbers(answer):
    if not re.fullmatch(r"\d{1,6}", answer):
        return []
    n = int(answer)
    rng = Random()
    start = max(0, n - rng.randrange(4))
    values = list(range(start, start+4))
    rng.shuffle(values)
    return [str(i) for i in values]


def family_game(ws):
    """원본 문항 순서를 유지하고, 연습과 O/X만 소문항으로 분리한다."""
    cards, refs = [], []
    for b in ws.blocks:
        if b.type not in QUESTION_TYPES:
            refs.append(b)
            continue
        item = interactive._render_block(b, 0)
        common = dict(refs=len(refs), figure=render_svg(b.figure), text=b.body or b.title)
        if b.type in ("drill", "ox") and b.items:
            for i, line in enumerate(b.items):
                answer = ", ".join(interactive._BLANK_RE.findall(line))
                if b.type == "ox":
                    answer = item["ox_rows"][i]["ans"]
                cards.append(dict(**common, line=line, answer=answer,
                                  options=["O", "X"] if b.type == "ox" and answer else _numbers(answer)))
        else:
            answer = item["display_answer"]
            options = []
            if b.type == "multiple_choice":
                options = [_option_text(o) for o in b.items]
                idx = item["correct_idx"]
                if 0 <= idx < len(options):
                    answer = options[idx]
                else:
                    common["text"] += "\n" + " / ".join(options)
                    options = []
            elif b.type in ("short_answer", "fill_blank"):
                options = _numbers(answer)
            elif b.items:
                common["text"] += "\n" + "\n".join(b.items)
            cards.append(dict(**common, line="", answer=answer, options=options))
    return _page("duo", ws.title, cards=cards, refs=refs, diagram=render_svg)


def vocabulary(grade):
    if grade not in (3, 4, 5, 6):
        raise ValueError("영어는 3학년부터 고를 수 있어요.")
    return subjects._EN_WORDS_34 if grade < 5 else subjects._EN_WORDS_56


ENGLISH = ("영단어 · 그림", "영단어 · 뜻")
TABLE = "구구단"


def arcade_topics(grade):
    topics = [t for t in math.TOPICS[grade] if t in math._SYMBOLS and not (grade == 2 and t == math.MUL)]
    if grade >= 2:
        topics.append(TABLE)
    if grade >= 3:
        topics.extend(ENGLISH)
    return topics


def speed_cards(grade, topic, seed=None):
    if topic not in arcade_topics(grade):
        raise ValueError("학년과 연습할 내용을 확인해 주세요.")
    rng = Random(seed)
    if topic in ENGLISH:
        words = vocabulary(grade)
        return [dict(q=emoji + " " + ko if topic == ENGLISH[0] else ko, a=word,
                     choices=[word, *rng.sample([w for _, w, _ in words if w != word], 3)])
                for emoji, word, ko in words]
    source = 2 if topic == TABLE else grade
    op = math.MUL if topic == TABLE else topic
    pairs = math._draw(rng, source, op, 1, None, 60)
    cards = []
    for pair in pairs:
        ans = pair.answer
        # 4학년은 보기까지 같은 분모로 두고, 같은 값을 가진 보기는 만들지 않는다.
        if "/" in ans and grade == 4:
            n, d = map(int, ans.split("/"))
            others = [f"{i}/{d}" for i in range(1, d + 2) if i != n]
        else:
            others = sorted({x.answer for x in pairs if Fraction(x.answer) != Fraction(ans)})
        cards.append(dict(q=pair.expression(op), a=ans, choices=[ans, *rng.sample(others, 3)]))
    return cards


def arcade(grade, topic, seed=None):
    return _page("arcade", f"{grade}학년 {topic}", cards=speed_cards(grade, topic, seed))


DICTATION = {
    1: "나무|하늘|우산|토끼|학교|달이 떠요|비가 와요|새가 날아요|꽃이 피어요|손을 씻어요",
    2: "햇살|풀잎|운동장|작은 연못|넓은 마당|공을 던져요|책을 읽어요|문을 닫아요|옷을 입어요|꽃밭을 걸어요",
    3: "맑은 하늘|밝은 달빛|같이 가자|숲길을 걷다|앉아서 쉬다|시계를 맞춰요|동생을 도와요|약속을 지켜요|글을 천천히 읽어요|친구와 함께 웃어요",
    4: "며칠 뒤에|깨끗한 교실|햇볕이 따뜻해요|나뭇잎이 흔들려요|넓은 들판을 달려요|책상 위를 치웠어요|그림을 완성했어요|내일 다시 만나요|문제를 풀 수 있어요|어떤 색이 좋아요",
    5: "곧 출발할 거예요|할 일이 많아요|오랜만에 만났어요|어떻게 알았어요|생각보다 쉬웠어요|친구를 기다렸어요|빗물이 고였어요|맡은 일을 마쳤어요|가방을 메고 가요|안전띠를 매요",
    6: "웬일로 일찍 왔어요|왠지 기분이 좋아요|서로의 의견을 존중해요|동생을 도와줄 거예요|할 수 있는 만큼 해요|사흘 동안 비가 왔어요|역할을 나누었어요|끝까지 포기하지 않아요|다시 한 번 생각해요|내일 뵙겠습니다",
}


def dictation(grade, text):
    lines = [re.sub(r"^\d{1,2}[.)]\s*", "", line.strip()) for line in unicodedata.normalize("NFC", text).splitlines() if line.strip()]
    if not 1 <= len(lines) <= 10 or any(not line or len(line) > 24 for line in lines):
        raise ValueError("한 줄에 한 문장씩 1~10줄, 띄어쓰기 포함 한 줄 24자까지 적어 주세요.")
    return _page("dictation", f"{grade}학년 받아쓰기", lines=lines, cols=max(14, max(map(len, lines))))


# 각 항목은 종이 한 면의 제목과 요점이다. 학년군 첫 학년에서 배우는 내용 위주.
_NOTES = {
    "국어": (
        "문장 끝|말을 마치면 마침표를 써요.|오늘은 맑아요.",
        "물어볼 때|묻는 문장 끝에 물음표를 써요.|어디에 가니?",
        "소리 내어 읽기|뜻이 통하도록 알맞게 쉬어 가요.|나는 / 책을 읽어요.",
        "듣기|이야기하는 사람을 보며 들어요.|끝까지 들어요.",
        "말하기|듣는 사람을 생각하며 말해요.|또박또박 말해요.",
        "이야기|누가 무엇을 했는지 찾아요.|토끼가 뛰어요.",
    ),
    "수학": (
        "모으기|둘과 셋을 모으면 다섯이에요.|2 + 3 = 5", "가르기|일곱을 넷과 셋으로 갈라요.|7 − 4 = 3",
        "열 개씩|열 개씩 묶음 두 개와 낱개 셋이에요.|23", "수의 순서|하나 더 큰 수를 말해요.|15 → 16",
        "시계|긴바늘이 12, 짧은바늘이 3을 가리켜요.|3시", "규칙|빨강과 파랑을 차례로 놓아요.|🔴 🔵 🔴 🔵",
    ),
    "영어": (
        "인사하기|Hello!|안녕!", "이름 묻기|What's your name?|이름이 뭐니?",
        "안부 묻기|How are you?|어떻게 지내니?", "감사하기|Thank you.|고마워.",
        "사과하기|I'm sorry.|미안해.", "헤어질 때|See you!|또 만나!",
    ),
    "사회": (
        "장소|사람이 생활하는 곳이에요.|학교 · 집", "우리 동네|자주 가는 곳을 떠올려요.|놀이터 · 가게",
        "자연환경|자연에서 볼 수 있어요.|산 · 강", "인문환경|사람들이 만들어 놓았어요.|도로 · 다리",
        "옛날의 생활|옛날 물건에서 생활 모습을 짐작해요.|맷돌", "달라진 모습|같은 장소의 옛날과 오늘을 비교해요.|사진 두 장",
    ),
    "과학": (
        "관찰|생김새를 자세히 살펴봐요.|색 · 모양", "분류|기준을 정해 나누어요.|날개가 있나요?",
        "나비의 한살이|알에서 애벌레가 나와요.|알 → 애벌레 → 번데기 → 어른벌레",
        "식물의 자람|싹이 튼 뒤 변화를 기록해요.|잎의 수", "물체와 물질|물체를 만드는 재료를 물질이라고 해요.|유리컵과 유리",
        "안전한 관찰|모르는 식물을 함부로 만지거나 먹지 않아요.|눈으로 살펴요.",
    ),
}


_REVIEW = {
    "수학": (
        "받아올림|일의 자리에서 모인 10은 십의 자리 1이에요.|128 + 135 = 263",
        "받아내림|십의 자리 1은 일의 자리 10이에요.|352 − 127 = 225",
        "곱셈|십의 자리와 일의 자리로 나누어 곱해요.|23 × 3 = 60 + 9 = 69",
        "나눗셈|나머지는 나누는 수보다 작아요.|17 ÷ 5 → 몫 3, 나머지 2",
        "분수|똑같이 나눈 네 부분 중 한 부분이에요.|1/4", "소수|0.1이 다섯 개예요.|0.5",
    ),
    "국어": (
        "중심 생각|글쓴이가 가장 하고 싶은 말을 찾아요.|제목이 힌트예요.",
        "문단|하나의 중심 내용으로 묶은 부분이에요.|중심 문장을 찾아요.",
        "사실|맞는지 확인할 수 있는 내용이에요.|일주일은 7일이다.",
        "의견|어떤 일에 대한 생각이에요.|나는 일요일이 좋다.",
        "원인|어떤 일이 일어난 까닭이에요.|비가 내려서", "결과|그 까닭으로 일어난 일이에요.|땅이 젖었어요.",
    ),
}


def books(grade):
    return (["구구단"] if grade >= 2 else []) + (["영단어"] if grade >= 3 else []) + [
        s + " 핵심 수첩" for s in _NOTES if grade >= 3 or s in ("국어", "수학")]


def minibook(grade, topic, table=2):
    if topic not in books(grade) or table not in range(2, 10):
        raise ValueError("학년과 수첩 종류를 확인해 주세요.")
    title = topic
    if topic == "구구단":
        title = f"구구단 · {table}단"
        notes = [(f"{table}단 · {i}번째와 {i+1}번째",) + tuple(f"{table} × {j} = {table*j}" for j in range(i, i+2))
                 for i in (1, 3, 5, 7)]
        notes += [(f"{table}씩 9묶음", f"{table} × 9 = {table*9}", f"{table} × 8에 {table} 더하기"),
                  ("거꾸로 퀴즈", f"{table} × □ = {table*7}", "정답은 7")]
    elif topic == "영단어":
        notes = Random().sample(vocabulary(grade), 6)
    else:
        subject = topic.split()[0]
        source = _REVIEW.get(subject, _NOTES[subject]) if grade >= 3 else _NOTES[subject]
        notes = [tuple(note.split("|")) for note in source]
    pages = [("한장 · 주머니 책", title, "이름 __________"), *notes, ("끝까지 읽었어요", "☆ ☆ ☆", "다시 볼 쪽 ____")]
    return _page("minibook", title, pages=pages, order=[5, 4, 3, 2, 6, 7, 8, 1])
