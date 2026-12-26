"""학년별 수학 연습지와 평가지. AI나 파일 없이 정수와 분수로 계산한다."""

from dataclasses import dataclass
from fractions import Fraction
from math import gcd, lcm
from random import Random

from .schema import Block, Worksheet

ADD, SUB, MUL, DIV = "덧셈", "뺄셈", "곱셈", "나눗셈"
FA, FS, FM, FD = ("분수의 " + op for op in (ADD, SUB, MUL, DIV))
DA, DS, DM, DD = ("소수의 " + op for op in (ADD, SUB, MUL, DIV))
FACTOR, MULTIPLE = "약수 찾기", "배수 찾기"
GCD, LCM = "최대공약수", "최소공배수"
TOPICS = {
    1: (ADD, SUB),
    2: (ADD, SUB, MUL),
    3: (ADD, SUB, MUL, DIV),
    4: (MUL, DIV, FA, FS, DA, DS),
    5: (FACTOR, MULTIPLE, GCD, LCM, FA, FS, FM, DM),
    6: (FD, DD),
}
LEVELS = ("쉬움", "보통", "어려움")
MODES = ("연습지 한 장", "난이도별 세 장", "A·B형 평가지 두 장")
FORMATS = ("계산식", "그림 문장제")
_SYMBOLS = {
    ADD: "+", FA: "+", DA: "+", SUB: "−", FS: "−", DS: "−",
    MUL: "×", FM: "×", DM: "×", DIV: "÷", FD: "÷", DD: "÷",
}


@dataclass(frozen=True)
class _Problem:
    # 분수는 4학년의 원래 분모를 보존해야 하므로 인쇄할 수 그대로 담는다.
    a: str
    b: str
    answer: str
    target: int | None = None  # 약수·배수 찾기의 기준 수

    def expression(self, topic):
        if topic in (FACTOR, MULTIPLE):
            return f"{self.a}, {self.b} 중 {self.target}의 {topic[:2]}는?"
        if topic in (GCD, LCM):
            return f"{self.a}, {self.b}의 {topic}"
        symbol = _SYMBOLS[topic]
        return f"{self.a} {symbol} {self.b}"


def options(grade, topic):
    if topic in (ADD, SUB):
        return (0,) if grade == 1 else tuple(range(grade + (topic == ADD)))
    if topic == DIV:
        return ("나머지 없음", "나머지 있음")
    return ()


def exchanges(a, b, subtract):
    count = carry = 0
    while a or b:
        x, y = a % 10, b % 10
        carry = int(x < y + carry if subtract else x + y + carry >= 10)
        count += carry
        a, b = a // 10, b // 10
    return count


def decimal(n, places):
    unit = 10 ** places
    return f"{n // unit}.{n % unit:0{places}d}".rstrip("0").rstrip(".")


def _candidate(rng, grade, topic, level, condition):
    """문제에 쓸 두 수와 정답. 범위·조건을 만족하지 않는 후보는 버린다."""
    pick = rng.randint
    if topic in (ADD, SUB):
        sub = topic == SUB
        low = 100 if grade == 3 else 10
        high = low * 10 - 1
        a = pick(low, high)
        b = pick(1 if grade == 1 else low, high)
        if grade == 1 and level == 0:
            b = pick(1, 9)
        if grade == 1 and level and (b < 10 or (max(a, b) >= 50) != (level == 2)):
            return
        if condition is None:
            condition = min(level, max(options(grade, topic)))
        if grade == 2 and sub and level == 2 and condition and a % 10 != 0:
            return
        if (sub and a <= b) or (grade == 1 and a + b > 99 and not sub):
            return
        if exchanges(a, b, sub) != condition:
            return
        return _Problem(str(a), str(b), str(a - b if sub else a + b))
    if topic == MUL:
        if grade == 2:
            a, b = pick(2, 9), pick(1, 9)
        elif grade == 3:
            a = pick(11, 99) if level != 1 else pick(101, 999)
            b = pick(2, 9) if level != 2 else pick(11, 99)
        else:
            a, b = pick(101, 999), pick(11, (19, 49, 99)[level])
        return _Problem(str(a), str(b), str(a * b))
    if topic == DIV:
        b = pick(2, 9) if grade == 3 else pick(11, (15, 29, 49)[level])
        q = pick(2, (12, 29, 99)[level] if grade == 3 else (15, 30, 60)[level])
        r = pick(1, b - 1) if condition == "나머지 있음" else 0
        a = q * b + r
        if not 10 <= a <= 999:
            return
        return _Problem(str(a), str(b), f"{q}, {r}" if r else str(q))
    if topic in (FACTOR, MULTIPLE):
        base = pick(2, (6, 9, 12)[level])
        product = base * pick(2, (5, 8, 12)[level])
        if topic == FACTOR:
            target, answer = product, base
            wrong = pick(2, product - 1)
            if product % wrong == 0:
                return
        else:
            target, answer = base, product
            wrong = pick(base + 1, product + base)
            if wrong % base == 0:
                return
        x, y = sorted((answer, wrong))
        return _Problem(str(x), str(y), str(answer), target)
    if topic in (GCD, LCM):
        a, b = sorted(rng.sample(range(2, (19, 36, 60)[level] + 1), 2))
        if lcm(a, b) > 360 or (level and gcd(a, b) == 1):
            return
        value = gcd(a, b) if topic == GCD else lcm(a, b)
        return _Problem(str(a), str(b), str(value))
    if topic in (FA, FS, FM, FD):
        limit = (9, 12, 15)[level]
        d = pick(3, limit)
        e = d if grade == 4 else pick(2, limit)
        if grade > 4 and topic in (FA, FS) and (d == e or lcm(d, e) > 90):
            return
        a, b = pick(1, d - 1), pick(1, e - 1)
        x, y = Fraction(a, d), Fraction(b, e)
        value = {FA: x+y, FS: x-y, FM: x*y, FD: x/y}[topic]
        if value <= 0 or (topic == FA and value >= 1):
            return
        answer = f"{a+b if topic == FA else a-b}/{d}" if grade == 4 else str(value)
        return _Problem(f"{a}/{d}", f"{b}/{e}", answer)

    # 소수점 아래 자릿수를 따로 기록해 반올림 오차를 없앤다.
    p = 1 if level == 0 else 2
    a, b = pick(1, 99), pick(1, 99)
    if a % 10 == 0 or b % 10 == 0:
        return
    if topic in (DA, DS):
        if a <= b:
            return
        if level == 1:
            b = (b % 10) * 10
            if a <= b:
                return
        value = a+b if topic == DA else a-b
        return _Problem(decimal(a, p), decimal(b, p), decimal(value, p))
    if topic == DM:
        q = 2 if level == 2 else 1
        return _Problem(decimal(a, p), decimal(b, q), decimal(a*b, p+q))
    p = 2 if level == 2 else 1
    q = 0 if level == 0 else 1
    return _Problem(decimal(a*b, p+q), decimal(b, p), decimal(a, q))


def _draw(rng, grade, topic, level, condition, count):
    used = set()
    result = []
    for _ in range(20000):
        pair = _candidate(rng, grade, topic, level, condition)
        if not pair or pair.expression(topic) in used:
            continue
        if topic == MUL and grade == 2 and level != 1:
            # 구구단은 72개뿐이다. 쉬움·어려움은 해당 단을 먼저 뽑는다.
            if (int(pair.a) <= 5) != (level == 0) and len(result) < min(count, 36):
                continue
        result.append(pair)
        used.add(pair.expression(topic))
        if len(result) == count:
            return result
    raise ValueError("조건에 맞는 서로 다른 문제가 부족해요. 문제 수를 줄여 주세요.")


def make(grade, topic, count=10, difficulty="보통", mode=MODES[0], condition=None, *, seed=None, problem_format=FORMATS[0]):
    if (topic not in TOPICS.get(grade, ()) or not 1 <= count <= 30 or difficulty not in LEVELS
            or problem_format not in FORMATS or mode not in MODES or (condition is not None and condition not in options(grade, topic))):
        raise ValueError("학년과 문제 조건을 다시 확인해 주세요.")
    if topic == DIV and condition is None:
        condition = "나머지 없음"
    rng = Random(seed)
    exam = mode == MODES[2]
    if exam:
        pairs = _draw(rng, grade, topic, LEVELS.index(difficulty), condition, count*2)
        groups = {"A형": pairs[::2], "B형": pairs[1::2]}
    elif mode == MODES[1]:
        groups = {name: _draw(rng, grade, topic, i, condition, count) for i, name in enumerate(LEVELS)}
    else:
        groups = {"연습": _draw(rng, grade, topic, LEVELS.index(difficulty), condition, count)}

    sheets = {}
    remainder = condition == "나머지 있음"
    instruction = "몫과 나머지를 차례로 구하세요." if remainder else "계산해 보세요."
    if topic in (GCD, LCM):
        instruction = f"두 수의 {topic}를 구하세요."
    if topic in (FACTOR, MULTIPLE):
        instruction = "두 수 중 알맞은 수를 쓰세요."
    # 같은 세트에서는 같은 순번의 A·B형과 난이도별 문제가 같은 상황을 쓰게 한다.
    offset = rng.randrange(3)
    for label, problems in groups.items():
        if problem_format == FORMATS[1]:
            blocks = [_story(topic, problem, i, offset) for i, problem in enumerate(problems)]
            sheets[label] = Worksheet(kind="test" if exam else "standard", subject="수학",
                                      unit=f"{grade}학년", title=f"{topic} 그림 문장제 · {label}", blocks=blocks)
            continue
        rows = [(problem.expression(topic), problem.answer) for problem in problems]
        if exam:
            blocks = []
            for expr, answer in rows:
                if remainder:
                    q, r = answer.split(", ")
                    expr += "의 몫과 나머지를 구하세요."
                    answer = f"몫 {q}, 나머지 {r}"
                blocks.append(Block(type="short_answer", body=expr, answer=answer))
        else:
            items = []
            for expr, answer in rows:
                if remainder:
                    q, r = answer.split(", ")
                    items.append(f"{expr} = 몫 [[{q}]], 나머지 [[{r}]]")
                elif topic in (FACTOR, MULTIPLE):
                    items.append(f"{expr} [[{answer}]]")
                else:
                    items.append(f"{expr} = [[{answer}]]")
            blocks = [Block(type="drill", title=instruction, items=items[i:i+10]) for i in range(0, count, 10)]
        sheets[label] = Worksheet(kind="test" if exam else "drill", subject="수학", unit=f"{grade}학년",
                                  title=f"{topic} · {label}", blocks=blocks)
    return sheets


def _cards(left_icon, left, right_icon, right):
    return {"kind": "scene", "strip": True, "emojis": [left_icon, right_icon], "labels": [left, right]}


def _conversation(left, right):
    return {"kind": "dialogue", "names": ["민서", "지우"], "emojis": ["👧", "👦"], "texts": [left, right]}


def _whole_story(topic, p, variant, alternate):
    a, b = p.a, p.b
    if topic in (ADD, SUB):
        add = topic == ADD
        if alternate:
            if variant == 0:
                fig = _cards("📚", f"처음 {a}권", "📖", f"{'받은 책' if add else '빌려준 책'} {b}권")
                change = "책을 더 받았어요." if add else "책을 빌려주었어요."
                why = "받은 책을 처음 책 수에 더해요." if add else "처음 책 수에서 빌려준 책 수를 빼요."
                return f"도서관에서 {change} 이제 도서관에 있는 책은 몇 권인가요?", fig, "권", why
            if variant == 1:
                fig = _cards("🌷", f"튤립 {a}송이", "🌻", f"해바라기 {b}송이")
                question = "꽃은 모두 몇 송이인가요?" if add else "해바라기는 튤립보다 몇 송이 적나요?"
                why = "두 종류의 꽃을 합해요." if add else "튤립 수에서 해바라기 수를 빼요."
                return "꽃밭의 꽃을 세어 보았어요. " + question, fig, "송이", why
            fig = _conversation(f"지금 {a}점이야.", f"방금 {b}점을 {'잃었어' if add else '얻었어'}.")
            why = "잃은 점수를 다시 더해요." if add else "새로 얻은 점수를 빼요."
            return "두 친구가 같은 팀이에요. 바로 전에는 이 팀이 몇 점이었나요?", fig, "점", why
        if variant == 0:
            fig = _cards("🍎", f"사과 {a}개", "🍐", f"배 {b}개")
            question = "과일은 모두 몇 개인가요?" if add else "사과는 배보다 몇 개 더 많나요?"
            reason = "두 과일의 수를 합해요." if add else "사과 수에서 배의 수를 빼면 차이를 알 수 있어요."
            return "과일 가게의 기록을 보세요. " + question, fig, "개", reason
        if variant == 1:
            fig = _conversation(f"나는 {a}장을 모았어.", f"나는 {b}장을 모았어.")
            question = "둘이 모은 카드는 모두 몇 장인가요?" if add else "지우가 민서와 카드 수가 같아지려면 몇 장을 더 모아야 하나요?"
            reason = "두 사람이 모은 카드 수를 더해요." if add else "민서의 카드 수에서 지우의 카드 수를 빼요."
            return question, fig, "장", reason
        n = int(a)
        fig = {"kind": "base_ten", "hundreds": n // 100, "tens": n // 10 % 10, "ones": n % 10}
        change = f"{b}개를 더 넣었어요." if add else f"{b}개를 꺼냈어요."
        reason = f"처음 구슬 수는 {a}개입니다. " + ("넣은 수만큼 더해요." if add else "꺼낸 수만큼 빼요.")
        return f"구슬 {a}개를 수 모형으로 나타냈어요. {change} 이제 몇 개인가요?", fig, "개", reason
    if topic == MUL:
        if int(a) <= 9:
            if variant == 1:
                fig = {"kind": "array", "rows": int(b), "cols": int(a)}
                item = "운동장에 선 학생 한 명" if alternate else "강당에 놓인 의자 한 개"
                unit = "명" if alternate else "개"
                return (f"점 하나는 {item}입니다. 가로 한 줄에 {a}{unit}씩 있어요. 모두 몇 {unit}인가요?",
                        fig, unit, f"한 줄에 {a}{unit}씩 {b}줄이므로 곱해요.")
            icon, question, item = {
                (0, False): ("🍓", "접시에 딸기를 담았어요.", "딸기는"),
                (0, True): ("🍪", "상자에 쿠키를 담았어요.", "쿠키는"),
                (2, False): ("star", "깃발에 별을 그렸어요.", "별은"),
                (2, True): ("circle", "옷에 단추를 달았어요.", "단추는"),
            }[variant, alternate]
            fig = {"kind": "groups", "groups": int(b), "per_group": int(a), "item": icon}
            return (f"{question} 한 묶음에 {a}개씩 있다면 {item} 모두 몇 개인가요?",
                    fig, "개", f"{a}개씩 {b}묶음이므로 곱해요.")
        if alternate:
            item, icon, unit = (("구슬", "🔵", "개"), ("우표", "✉️", "장"), ("씨앗", "🌱", "개"))[variant]
            fig = _cards(icon, f"한 봉지 {a}{unit}", "📦", f"{b}봉지")
            return (f"그림과 같이 포장한 {item} 수를 구하세요.", fig, unit,
                    "한 봉지에 담은 수와 봉지 수를 곱해요.")
        if variant == 0:
            fig = _cards("📄", f"한 묶음 {a}장", "📦", f"{b}묶음")
            return "인쇄소에서 종이를 그림과 같이 보냈어요. 종이는 모두 몇 장인가요?", fig, "장", "한 묶음의 장수에 묶음 수를 곱해요."
        if variant == 1:
            fig = _conversation(f"한 줄에 {a}칸이야.", f"모두 {b}줄이네.")
            return "두 친구가 컴퓨터로 그린 모자이크 도안에는 모두 몇 칸이 있나요?", fig, "칸", "한 줄의 칸 수에 줄 수를 곱해요."
        fig = _cards("📚", f"한 권 {a}쪽", "📦", f"{b}권")
        return "쪽수가 같은 책을 모두 인쇄하려고 해요. 총 몇 쪽을 인쇄해야 하나요?", fig, "쪽", "한 권의 쪽수에 책의 수를 곱해요."

    raise ValueError("자연수 덧셈·뺄셈·곱셈 중에서 골라 주세요.")


def _division_story(p, variant, alternate):
    a, b = p.a, p.b
    q, _, r = p.answer.partition(", ")
    if alternate:
        item, icon, rest = (("구슬", "🔵", "개"), ("카드", "🃏", "장"), ("색연필", "✏️", "자루"))[variant]
        fig = _cards(icon, f"{item} {a}{rest}", "🎁", f"선물 {b}세트")
        body = f"선물 세트마다 {item} 수가 같게 최대한 많이 넣어요. 한 세트에 몇 {rest}씩 넣을 수 있나요?"
        unit, why = rest, "전체 수를 만들 선물 세트 수로 나눠요."
    elif variant == 0:
        fig = _cards("✏️", f"연필 {a}자루", "📦", f"한 상자 {b}자루")
        body = "연필을 상자마다 정해진 수만큼 담아요. 몇 상자를 가득 채울 수 있나요?"
        unit, rest, why = "상자", "자루", "전체 연필 수를 한 상자에 담는 수로 나눠요."
    elif variant == 1:
        fig = _conversation(f"색종이가 {a}장 있어.", f"{b}명이 나눠 쓰자.")
        body = "색종이를 자르지 않고 똑같이 최대한 많이 나누면 한 명이 몇 장씩 받나요?"
        unit, rest, why = "장", "장", "색종이 수를 사람 수로 나눠요."
    else:
        fig = _cards("⭐", f"스티커 {a}장", "📒", f"한 쪽 {b}장")
        body = "스티커를 모음집에 붙여요. 몇 쪽을 가득 채울 수 있나요?"
        unit, rest, why = "쪽", "장", "스티커 수를 한 쪽에 붙이는 수로 나눠요."
    if r:
        body += f" 남는 것은 몇 {rest}인지도 쓰세요."
    answer = f"{q}{unit}" + (f", 남는 것 {r}{rest}" if r else "")
    return body, fig, answer, why


def _measure_story(topic, p, variant, alternate):
    a, b = p.a, p.b
    if topic in (FA, FS, DA, DS):
        add = topic in (FA, DA)
        thing, unit, icon = (("리본", "m", "🎀"), ("주스", "L", "🧃"), ("밀가루", "kg", "🌾"))[variant]
        quantity = "길이를" if variant == 0 else "양을"
        if topic in (FA, FS) and not alternate and int(a.split("/")[1]) <= 12:
            n, d = map(int, a.split("/"))
            fig = {"kind": "fraction", "numerator": n, "denominator": d, "style": "bar"}
            body = f"막대 전체는 1 {unit}입니다. 색칠한 부분은 처음 준비한 {thing}의 {quantity} 나타내요. "
            body += f"{b} {unit}만큼 더 준비하면" if add else f"그중 {b} {unit}만큼 쓰면"
            body += f" {'모두' if add else '남은 것은'} 몇 {unit}인가요?"
            why = f"색칠한 부분은 {d}칸 중 {n}칸이므로 {a} {unit}입니다. "
        elif alternate:
            fig = _conversation(f"나는 {a} {unit} 있어.", f"나는 {b} {unit} 있어.")
            question = "둘이 가진 것을 합하면" if add else "민서가 지우보다 더 가진 것은"
            body = f"두 친구가 준비한 {thing}입니다. {question} 몇 {unit}인가요?"
            why = ""
        else:
            fig = _cards(icon, f"처음 {a} {unit}", "🛒" if add else "✂️" if variant == 0 else "🥣",
                         f"{'추가' if add else '사용'} {b} {unit}")
            body = f"{thing} 준비 기록을 보세요. " + (f"준비한 양은 모두 몇 {unit}인가요?" if add else f"쓰고 남은 양은 몇 {unit}인가요?")
            why = ""
        if topic in (FA, FS):
            d, e = int(a.split("/")[1]), int(b.split("/")[1])
            if d == e:
                why += "분모는 그대로 두고 분자끼리 " + ("더해요." if add else "빼요.")
            else:
                common = lcm(d, e)
                why += f"두 분수를 {int(Fraction(a)*common)}/{common}, {int(Fraction(b)*common)}/{common}로 통분해 계산해요."
        else:
            why += "소수점을 맞추어 " + ("더해요." if add else "빼요.")
        return body, fig, f" {unit}", why

    if topic in (FM, DM):
        if (topic == DM and variant != 1) or (topic == FM and variant == 0):
            place = "전시판" if variant == 0 else "포장지"
            unit = "m"
            width, height = sorted((a, b), key=Fraction, reverse=True)
            fig = {"kind": "shape", "shape": "rectangle", "side_labels": [f"{width} {unit}", f"{height} {unit}"]}
            return (f"직사각형 모양의 {place} 넓이는 몇 {unit}²인가요? 그림에 적힌 길이를 이용하세요.",
                    fig, f" {unit}²", "직사각형의 가로와 세로를 곱해요.")
        if topic == DM:
            fig = _cards("🧵", f"1 m당 {a} g", "📏", f"길이 {b} m")
            return "같은 굵기의 실이에요. 그림에 표시한 길이만큼 자르면 무게는 몇 g인가요?", fig, " g", "1 m의 무게에 길이를 곱해요."
        if variant == 2:
            fig = _cards("🧃", f"주스 {a} L", "🥤", f"전체의 {b}")
            return "준비한 주스의 일부를 컵에 따랐어요. 컵에 따른 주스는 몇 L인가요?", fig, " L", "처음 양에 컵에 따른 부분을 나타내는 분수를 곱해요."
        fig = _cards("🎀", f"전체 {a} m", "✂️", f"전체의 {b}")
        return "리본을 그림과 같이 잘라 썼어요. 사용한 길이는 몇 m인가요?", fig, " m", "전체 길이에 사용한 부분을 나타내는 분수를 곱해요."

    item, unit, icon = (("끈", "m", "🧵"), ("물", "L", "💧"), ("쌀", "kg", "🌾"))[variant]
    fig = _cards(icon, f"(가) {a} {unit}", icon, f"(나) {b} {unit}")
    quantity = "길이는" if item == "끈" else "양은"
    why = "비교하려는 양을 기준이 되는 양으로 나눠요."
    if topic == FD:
        n, d = b.split("/")
        why += f" 나누는 수의 분모와 분자를 바꾸어 곱해요. {a} × {d}/{n} = {p.answer}."
    else:
        places = len(b.split(".")[1])
        scale = 10 ** places
        scaled_a = decimal(int(Fraction(a) * scale * 10), 1)
        scaled_b = int(Fraction(b) * scale)
        why += f" 두 수에 각각 {scale}을 곱해 계산해요. {scaled_a} ÷ {scaled_b} = {p.answer}."
    return f"그림에서 (가)에 표시된 {item}의 {quantity} (나)의 몇 배인가요?", fig, "배", why


def _number_story(topic, p, variant):
    a, b, n = p.a, p.b, p.target
    if topic == FACTOR:
        fig = _cards("📦", f"한 상자 {a}개", "📦", f"한 상자 {b}개")
        item = ("구슬", "공", "주사위")[variant]
        body = f"{item} {n}개를 한 종류의 상자에만 빈자리 없이 모두 담으려고 해요. 몇 개짜리 상자를 골라야 하나요?"
        why = f"상자마다 똑같이 담으려면 상자 크기가 {n}의 약수여야 해요. {n} ÷ {p.answer} = {n // int(p.answer)}"
        return body, fig, "개짜리", why
    if topic == MULTIPLE:
        item, icon = (("딸기", "🍓"), ("단추", "🟡"), ("사과", "🍎"))[variant]
        fig = _cards(icon, f"가 {a}개", icon, f"나 {b}개")
        body = f"두 바구니 중 하나를 골라 {item}를 {n}개씩 포장해요. 하나도 남지 않으려면 몇 개가 든 바구니를 골라야 하나요?"
        why = f"{n}의 배수만 남김없이 포장할 수 있어요. {n} × {int(p.answer) // n} = {p.answer}"
        return body, fig, "개", why
    if topic == GCD:
        x, y, left, right = (("사과", "배", "🍎", "🍐"), ("쿠키", "사탕", "🍪", "🍬"), ("딸기", "귤", "🍓", "🍊"))[variant]
        fig = _cards(left, f"{x} {a}개", right, f"{y} {b}개")
        body = "두 종류를 하나도 남기지 않고 꾸러미마다 종류별 개수가 같게 나눠요. 최대 몇 꾸러미를 만들 수 있나요?"
        why = (f"두 수의 최대공약수는 {p.answer}입니다. 한 꾸러미에 {x} {int(a)//int(p.answer)}개, "
               f"{y} {int(b)//int(p.answer)}개씩 들어가요.")
        return body, fig, "꾸러미", why
    action, icon, unit = (("두 노선의 버스가 출발해요", "🚌", "분"), ("전등 두 개가 깜빡여요", "💡", "초"),
                          ("종 두 개가 울려요", "🔔", "초"))[variant]
    fig = _cards(icon, f"{a}{unit}마다", icon, f"{b}{unit}마다")
    body = f"그림의 간격으로 {action}. 지금 동시에 시작했다면 몇 {unit} 뒤에 처음으로 다시 겹칠까요?"
    why = f"두 간격의 공통인 배수 중 가장 작은 수를 찾아요. {a} × {int(p.answer)//int(a)} = {b} × {int(p.answer)//int(b)} = {p.answer}"
    return body, fig, unit, why


def _story(topic, p, index, offset):
    variant = (index + offset) % 3
    alternate = index % 6 >= 3
    if topic == DIV:
        body, figure, answer, why = _division_story(p, variant, alternate)
    else:
        if topic in (ADD, SUB, MUL):
            body, figure, unit, why = _whole_story(topic, p, variant, alternate)
        elif topic in (FACTOR, MULTIPLE, GCD, LCM):
            body, figure, unit, why = _number_story(topic, p, variant)
        else:
            body, figure, unit, why = _measure_story(topic, p, variant, alternate)
        answer = p.answer + unit
    if topic not in (FACTOR, MULTIPLE, GCD, LCM):
        value = p.answer.replace(", ", " … ")
        why += f" {p.expression(topic)} = {value}"
        if topic == DIV:
            q, _, r = p.answer.partition(", ")
            why += f" (확인: {p.b} × {q}" + (f" + {r}" if r else "") + f" = {p.a})"
    explain = index % 4 == 3
    if explain:
        if topic in (ADD, SUB, MUL, DIV) and not (topic == MUL and p.a == p.b == "2"):
            wrong = {ADD: "두 수의 차를 구하자.", SUB: "두 수를 더하자.",
                     MUL: "두 수를 더하자.", DIV: "두 수를 곱하자."}
            body += f'\n“{wrong[topic]}”라는 친구의 생각을 고치고 답을 구하세요.'
        else:
            body += "\n그렇게 생각한 까닭도 쓰세요."
    return Block(type="short_answer", body=body, figure=figure, answer=answer, solution=why,
                 lines=2 if explain else 1)


def _format_drill_item(topic, problem, remainder):
    expr = problem.expression(topic)
    if remainder:
        q, r = problem.answer.split(", ")
        return f"{expr} = 몫 [[{q}]], 나머지 [[{r}]]"
    if topic in (FACTOR, MULTIPLE):
        return f"{expr} [[{problem.answer}]]"
    return f"{expr} = [[{problem.answer}]]"


def replace_blocks(
    ws: Worksheet,
    block_indices: list[int] | tuple[int, ...],
    *,
    grade: int,
    topic: str,
    difficulty: str = "보통",
    mode: str = MODES[0],
    condition=None,
    problem_format: str = FORMATS[0],
    active_label: str = "",
    seed: int | None = None,
) -> Worksheet:
    """수학 바로 만들기 학습지에서 선택한 문항 블록만 AI 없이 새 문제로 교체한다."""
    if topic not in TOPICS.get(grade, ()):
        raise ValueError("학년과 문제 조건을 다시 확인해 주세요.")
    if topic == DIV and condition is None:
        condition = "나머지 없음"
    level_name = active_label if active_label in LEVELS else difficulty
    level_idx = LEVELS.index(level_name) if level_name in LEVELS else 1
    remainder = condition == "나머지 있음"
    rng = Random(seed)
    out = ws.model_copy(deep=True)
    targets = sorted({int(i) for i in block_indices if 0 <= int(i) < len(out.blocks)})
    if not targets:
        return out

    # 현재 학습지(교체하지 않는 문항 포함)의 기존 본문·그림·항목을 모아 중복을 피한다.
    def _sig(b: Block) -> tuple:
        return (b.body.strip(), repr(b.figure or {}), (b.answer or "").strip())

    existing_sigs = set()
    existing_items = set()
    for i, b in enumerate(out.blocks):
        if i in targets:
            continue
        existing_sigs.add(_sig(b))
        for it in b.items:
            existing_items.add(it.strip())

    for idx in targets:
        cur = out.blocks[idx]
        if cur.type == "drill":
            n = max(1, len(cur.items))
            fresh_items: list[str] = []
            seen = set(existing_items) | set(cur.items)
            for _ in range(20000):
                p = _candidate(rng, grade, topic, level_idx, condition)
                if not p:
                    continue
                item = _format_drill_item(topic, p, remainder)
                if item in seen:
                    continue
                seen.add(item)
                fresh_items.append(item)
                if len(fresh_items) == n:
                    break
            if len(fresh_items) < n:
                pool = _draw(rng, grade, topic, level_idx, condition, n)
                fresh_items = [_format_drill_item(topic, p, remainder) for p in pool]
            cur.items = fresh_items
            existing_items.update(fresh_items)
            continue

        # 일반 문항(그림 문장제 또는 A·B형 계산식 평가지)
        picked = None
        old_sig = _sig(cur)
        for attempt in range(400):
            p = _candidate(rng, grade, topic, level_idx, condition)
            if not p:
                continue
            if problem_format == FORMATS[1]:
                blk = _story(topic, p, idx, (attempt + rng.randrange(3)) % 3)
            else:
                expr, answer = p.expression(topic), p.answer
                if remainder:
                    q, r = answer.split(", ")
                    expr += "의 몫과 나머지를 구하세요."
                    answer = f"몫 {q}, 나머지 {r}"
                blk = Block(type="short_answer", body=expr, answer=answer)
            sig = _sig(blk)
            if sig != old_sig and sig not in existing_sigs:
                picked = blk
                break
        if picked is not None:
            out.blocks[idx] = picked
            existing_sigs.add(_sig(picked))
    return out
