"""학년별 수학 연습지와 평가지. AI나 파일 없이 정수와 분수로 계산한다."""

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
    """한 줄의 문제와 정답. 범위·조건을 만족하지 않는 후보는 버린다."""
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
        return (f"{a} − {b}", str(a - b)) if sub else (f"{a} + {b}", str(a + b))
    if topic == MUL:
        if grade == 2:
            a, b = pick(2, 9), pick(1, 9)
        elif grade == 3:
            a = pick(11, 99) if level != 1 else pick(101, 999)
            b = pick(2, 9) if level != 2 else pick(11, 99)
        else:
            a, b = pick(101, 999), pick(11, (19, 49, 99)[level])
        return f"{a} × {b}", str(a * b)
    if topic == DIV:
        b = pick(2, 9) if grade == 3 else pick(11, (15, 29, 49)[level])
        q = pick(2, (12, 29, 99)[level] if grade == 3 else (15, 30, 60)[level])
        r = pick(1, b - 1) if condition == "나머지 있음" else 0
        a = q * b + r
        if not 10 <= a <= 999:
            return
        return f"{a} ÷ {b}", f"{q}, {r}" if r else str(q)
    if topic in (FACTOR, MULTIPLE):
        base = pick(2, (6, 9, 12)[level])
        product = base * pick(2, (5, 8, 12)[level])
        if topic == FACTOR:
            target, word, answer = product, "약수", base
            wrong = pick(2, product - 1)
            if product % wrong == 0:
                return
        else:
            target, word, answer = base, "배수", product
            wrong = pick(base + 1, product + base)
            if wrong % base == 0:
                return
        x, y = sorted((answer, wrong))
        return f"{x}, {y} 중 {target}의 {word}는?", str(answer)
    if topic in (GCD, LCM):
        a, b = sorted(rng.sample(range(2, (19, 36, 60)[level] + 1), 2))
        if lcm(a, b) > 360 or (level and gcd(a, b) == 1):
            return
        value = gcd(a, b) if topic == GCD else lcm(a, b)
        return f"{a}, {b}의 {topic}", str(value)
    if topic in (FA, FS, FM, FD):
        limit = (9, 12, 15)[level]
        d = pick(3, limit)
        e = d if grade == 4 else pick(2, limit)
        if grade > 4 and topic in (FA, FS) and (d == e or lcm(d, e) > 90):
            return
        a, b = pick(1, d - 1), pick(1, e - 1)
        x, y = Fraction(a, d), Fraction(b, e)
        symbol, value = {FA: ("+", x+y), FS: ("−", x-y), FM: ("×", x*y), FD: ("÷", x/y)}[topic]
        if value <= 0 or (topic == FA and value >= 1):
            return
        answer = f"{a+b if topic == FA else a-b}/{d}" if grade == 4 else str(value)
        return f"{a}/{d} {symbol} {b}/{e}", answer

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
        symbol, value = ("+", a+b) if topic == DA else ("−", a-b)
        return f"{decimal(a,p)} {symbol} {decimal(b,p)}", decimal(value, p)
    if topic == DM:
        q = 2 if level == 2 else 1
        return f"{decimal(a,p)} × {decimal(b,q)}", decimal(a*b, p+q)
    p = 2 if level == 2 else 1
    q = 0 if level == 0 else 1
    return f"{decimal(a*b,p+q)} ÷ {decimal(b,p)}", decimal(a, q)


def _draw(rng, grade, topic, level, condition, count):
    used = set()
    result = []
    for _ in range(20000):
        pair = _candidate(rng, grade, topic, level, condition)
        if not pair or pair[0] in used:
            continue
        if topic == MUL and grade == 2 and level != 1:
            # 구구단은 72개뿐이다. 쉬움·어려움은 해당 단을 먼저 뽑는다.
            if (int(pair[0][0]) <= 5) != (level == 0) and len(result) < min(count, 36):
                continue
        result.append(pair)
        used.add(pair[0])
        if len(result) == count:
            return result
    raise ValueError("조건에 맞는 서로 다른 문제가 부족해요. 문제 수를 줄여 주세요.")


def make(grade, topic, count=10, difficulty="보통", mode=MODES[0], condition=None, *, seed=None):
    if (topic not in TOPICS.get(grade, ()) or not 1 <= count <= 30 or difficulty not in LEVELS
            or mode not in MODES or (condition is not None and condition not in options(grade, topic))):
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
    for label, rows in groups.items():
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
