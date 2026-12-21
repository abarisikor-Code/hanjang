"""첫 쪽 주제 그림: 배경(scene)과 작은 그림(art)을 이름으로만 고르고, 프로그램이 띠 그림으로 그린다.

- AI는 SCENES·ITEMS의 이름만 돌려준다. 그림·위치·색·크기는 여기서 정한다.
- 정답이나 선택지에 나오는 그림은 그릴 때마다 거른다(visible) — 문제를 고친 뒤에도 힌트가 되지 않게.
- 띠는 첫 쪽에 자리가 있을 때만 보이고, 문제가 밀리면 제목 옆 작은 그림으로 바뀐다(worksheet.html.j2의 paginate).
- 그림 원본: Microsoft Fluent Emoji(MIT). `python tools/build_scenery.py`가 data/scenery/pictures.json을 만든다.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from markupsafe import Markup

if TYPE_CHECKING:
    from .schema import Worksheet

PICTURES = Path(__file__).resolve().parent.parent / "data" / "scenery" / "pictures.json"
MAX_ITEMS = 5


@dataclass(frozen=True)
class Item:
    file: str  # Fluent Emoji 이름
    english: str  # 영어 낱말 문제의 힌트를 거를 때 쓴다 (쉼표로 여러 개)
    size: float = 1.0
    air: bool = False  # 하늘에 띄우는 그림
    also: tuple[str, ...] = ()  # 같은 뜻으로 볼 다른 말 (주제 찾기·정답 거르기)


# 이름 | Fluent 이름 | 영어 | 크기 | 위치(땅/하늘) | 다른 말
_TABLE = """
토끼|Rabbit|rabbit|.9|땅|
여우|Fox|fox|.9|땅|
곰|Bear|bear|.92|땅|
다람쥐|Chipmunk|squirrel,chipmunk|.86|땅|
강아지|Dog|dog,puppy|.95|땅|반려견
고양이|Cat|cat|.95|땅|
병아리|Baby chick|chick|.75|땅|닭
사자|Lion|lion|.95|땅|
호랑이|Tiger|tiger|1|땅|
코끼리|Elephant|elephant|1.1|땅|
기린|Giraffe|giraffe|1.15|땅|
원숭이|Monkey|monkey|.95|땅|
판다|Panda|panda|.9|땅|
펭귄|Penguin|penguin|.9|땅|
개구리|Frog|frog|.8|땅|올챙이
부엉이|Owl|owl|.85|땅|올빼미
새|Bird|bird|.6|하늘|철새,참새
젖소|Cow|cow|1.05|땅|목장
말|Horse|horse|1.05|땅|승마
돼지|Pig|pig|1|땅|
공룡|Sauropod|dinosaur|1.2|땅|화석
티라노사우루스|T-rex|dinosaur|1.15|땅|육식 공룡
나비|Butterfly|butterfly|.5|하늘|애벌레,곤충
꿀벌|Honeybee|bee|.5|하늘|곤충
무당벌레|Lady beetle|ladybug|.6|땅|곤충
달팽이|Snail|snail|.7|땅|
거북|Turtle|turtle|.9|땅|거북이
물고기|Tropical fish|fish|.75|하늘|어류
고래|Spouting whale|whale|1.05|땅|
돌고래|Dolphin|dolphin|.95|하늘|
문어|Octopus|octopus|.9|땅|
게|Crab|crab|.8|땅|갯벌
조개|Spiral shell|shell|.7|땅|소라,갯벌
산호|Coral|coral|.95|땅|바닷속
나무|Deciduous tree|tree|1.1|땅|숲
소나무|Evergreen tree|tree,pine|1.12|땅|침엽수
야자나무|Palm tree|palm,tree|1.12|땅|열대
새싹|Seedling|sprout,plant|.75|땅|식물,한살이
꽃|Blossom|flower|.65|땅|꽃밭
해바라기|Sunflower|sunflower,flower|1|땅|
튤립|Tulip|tulip,flower|.95|땅|
선인장|Cactus|cactus|1|땅|사막
버섯|Mushroom|mushroom|.8|땅|곰팡이,균류
단풍잎|Maple leaf|leaf|.65|땅|낙엽,가을
네잎클로버|Four leaf clover|clover|.7|땅|
사과|Red apple|apple|.75|땅|과일
딸기|Strawberry|strawberry|.7|땅|과일
수박|Watermelon|watermelon|.85|땅|
포도|Grapes|grape,grapes|.8|땅|
바나나|Banana|banana|.8|땅|
귤|Tangerine|orange,tangerine|.7|땅|과일
당근|Carrot|carrot|.8|땅|채소
옥수수|Ear of corn|corn|.85|땅|채소
빵|Bread|bread|.8|땅|빵집,제과
피자|Pizza|pizza|.85|땅|
쿠키|Cookie|cookie|.7|땅|과자
컵케이크|Cupcake|cupcake,cake|.8|땅|
생일 케이크|Birthday cake|cake,birthday|.95|땅|생일,생일잔치
아이스크림|Soft ice cream|ice cream|.9|땅|
사탕|Candy|candy|.65|땅|
우유|Glass of milk|milk|.75|땅|
주먹밥|Rice ball|rice|.75|땅|밥,급식
냄비|Pot of food|pot,soup|.9|땅|요리,음식
축구공|Soccer ball|soccer,ball|.68|땅|축구
골대|Goal net|goal|1.15|땅|축구
야구공|Baseball|baseball,ball|.65|땅|야구
농구공|Basketball|basketball,ball|.75|땅|농구
배드민턴|Badminton|badminton|.9|땅|
운동화|Running shoe|shoe,shoes|.82|땅|운동,달리기,체육
트로피|Trophy|trophy|.95|땅|우승,대회
메달|Sports medal|medal|.8|땅|대회,우승
깃발|Triangular flag|flag|1|땅|운동회
자전거|Bicycle|bicycle,bike|1.05|땅|
스케이트보드|Skateboard|skateboard|.8|땅|
책|Books|book,books|.9|땅|도서관,독서
펼친 책|Open book|book|.95|땅|독서,동화,이야기
연필|Pencil|pencil|.85|땅|글쓰기,필기
크레파스|Crayon|crayon|.8|땅|그림 그리기
붓|Paintbrush|brush|.85|땅|미술,그리기
팔레트|Artist palette|paint|.9|땅|미술,색칠
공책|Notebook|notebook|.9|땅|일기
자|Straight ruler|ruler|.9|땅|길이 재기
삼각자|Triangular ruler|ruler,triangle|.9|땅|도형,각도
가위|Scissors|scissors|.8|땅|만들기
책가방|Backpack|bag,backpack|.95|땅|학교,준비물
시계|Watch|watch,clock|.8|땅|시각,시간표
달력|Tear-off calendar|calendar|.85|땅|날짜,요일
퍼즐|Puzzle piece|puzzle|.8|땅|추리,암호
주사위|Game die|dice|.7|땅|가능성,놀이
주판|Abacus|abacus|.9|땅|계산
막대그래프|Bar chart|graph,chart|.85|땅|그래프,통계
메가폰|Megaphone|megaphone|.85|땅|발표,주장,토론
말풍선|Speech balloon|speech|.75|하늘|대화,토의,회의
편지|Envelope|letter,envelope|.75|땅|우체통
신문|Newspaper|newspaper|.9|땅|기사,기자
투표함|Ballot box with ballot|vote|1|땅|투표,선거
마이크|Microphone|microphone|.85|땅|노래,인터뷰
기타|Guitar|guitar|1|땅|악기,연주
피아노|Musical keyboard|piano|.95|땅|악기,연주
북|Drum|drum|.85|땅|악기,연주
음표|Musical notes|music|.55|하늘|노래,음악,소리
카메라|Camera|camera|.85|땅|사진,사진관
비눗방울|Bubbles|bubble,bubbles|.55|하늘|
풍선|Balloon|balloon|.8|하늘|잔치
선물|Wrapped gift|gift,present|.85|땅|선물 상자
폭죽|Party popper|party|.85|땅|축제,잔치
연|Kite|kite|.75|하늘|연날리기
돋보기|Magnifying glass tilted right|magnifier|.85|땅|탐구,관찰,탐정,조사
현미경|Microscope|microscope|1|땅|관찰,미생물,세포
시험관|Test tube|test tube|.85|땅|실험,용액,산과 염기
증류기|Alembic|flask|.9|땅|실험,용액,혼합물
자석|Magnet|magnet|.8|땅|자기력,나침반
전구|Light bulb|light,bulb|.8|땅|전기,회로,발명
건전지|Battery|battery|.8|땅|전기,회로
온도계|Thermometer|thermometer|.95|땅|온도,기온
양팔저울|Balance scale|scale|1.05|땅|무게,저울
물방울|Droplet|water,drop|.6|땅|물의 상태,수증기
불꽃|Fire|fire|.85|땅|연소,소화
얼음|Ice|ice|.8|땅|녹는
비커|Tumbler glass|glass,cup|.8|땅|들이
톱니바퀴|Gear|gear|.8|땅|기계,발명
로봇|Robot|robot|.95|땅|인공지능,코딩
컴퓨터|Laptop|computer|.9|땅|인터넷,매체
청진기|Stethoscope|stethoscope|.85|땅|건강,병원,감염병
비누|Soap|soap|.8|땅|손 씻기,위생
바위|Rock|rock,stone|.75|땅|암석,지층,퇴적
화산|Volcano|volcano|1.15|땅|마그마,용암,지진
산|Mountain|mountain|1.15|땅|등산,산지
눈 덮인 산|Snow-capped mountain|mountain|1.15|땅|
섬|Desert island|island|1.1|땅|
뼈|Bone|bone|.7|땅|화석,발굴
무지개|Rainbow|rainbow|.95|하늘|
해|Sun|sun|.6|하늘|태양,해님,햇빛
구름|Cloud|cloud|.62|하늘|날씨
비구름|Cloud with rain|rain|.75|하늘|비가,강수,날씨
우산|Umbrella|umbrella|.9|땅|비 오는
눈송이|Snowflake|snow|.5|하늘|겨울,눈이 내
썰매|Sled|sled|.8|땅|겨울
달|Crescent moon|moon|.62|하늘|달의,밤하늘
별|Star|star|.45|하늘|별자리,밤하늘
별똥별|Shooting star|star|.6|하늘|밤하늘
행성|Ringed planet|planet|.72|하늘|태양계,토성
지구|Globe showing asia-australia|earth,globe|.9|땅|지구의,세계,대륙
로켓|Rocket|rocket|.95|땅|우주
인공위성|Satellite|satellite|.72|하늘|우주
망원경|Telescope|telescope|1|땅|천문대,별자리
비행접시|Flying saucer|ufo|.7|하늘|외계인
집|House|house,home|1|땅|우리 집,가족
학교|School|school|1.1|땅|등교,학급
병원|Hospital|hospital|1.1|땅|
가게|Department store|store,shop|1.05|땅|시장,마트,가격
박물관|Classical building|museum|1.05|땅|전시,문화유산,유적
도시|Cityscape|city|1.1|땅|빌딩
공장|Factory|factory|1.05|땅|산업,생산
버스|Bus|bus|1.05|땅|교통,체험학습,소풍
자동차|Automobile|car|.95|땅|교통
기차|Locomotive|train|1.05|땅|기차역,여행
비행기|Airplane|airplane,plane|.75|하늘|여행,공항
배|Sailboat|boat,ship|1|땅|항구,항해
신호등|Vertical traffic light|traffic light|.95|땅|교통 안전,횡단보도
세계 지도|World map|map|.95|땅|지도,고장,지역,위치
나침반|Compass|compass|.8|땅|방위,탐험
텐트|Tent|tent|1.05|땅|캠핑,야영
장바구니|Basket|basket|.85|땅|시장,장보기
쇼핑 카트|Shopping cart|cart|.95|땅|마트,물건 사기
동전|Coin|coin,money|.65|땅|용돈,돈을,경제
재활용|Recycling symbol|recycle|.8|땅|환경 보호,분리배출,쓰레기
두루마리|Scroll|scroll|.85|땅|역사,옛날,기록
항아리|Amphora|jar,pot|.95|땅|유물,토기,옛날
왕관|Crown|crown|.75|땅|왕이,임금
마법 지팡이|Magic wand|magic|.8|땅|마법
유니콘|Unicorn|unicorn|.95|땅|상상
열쇠|Key|key|.75|땅|비밀,보물
"""


def _parse_items() -> dict[str, Item]:
    out = {}
    for row in _TABLE.strip().splitlines():
        name, file, english, size, place, also = row.split("|")
        out[name] = Item(file, english, float(size), place == "하늘", tuple(w for w in also.split(",") if w))
    return out


ITEMS = _parse_items()


@dataclass(frozen=True)
class Scene:
    shape: str  # hills / sea / space / room
    colors: tuple[str, str, str]  # 하늘(벽), 뒤, 바닥
    pool: tuple[str, ...]  # 고른 그림이 모자랄 때
    back: tuple[tuple[str, int, int, int], ...] = ()  # (그림, 왼쪽, 바닥 높이, 크기)


def _pool(text: str) -> tuple[str, ...]:
    return tuple(text.split(","))


SCENES: dict[str, Scene] = {
    "들판": Scene("hills", ("#E8F4FB", "#D3E9C9", "#B5D99C"), _pool("나비,해바라기,강아지,연,꿀벌,달팽이,무당벌레,튤립,새싹"),
                (("해", 1700, 66, 54), ("구름", 330, 60, 56), ("구름", 1190, 56, 48))),
    "숲속": Scene("hills", ("#FFF6E0", "#D9EBC0", "#B9DB95"), _pool("토끼,여우,다람쥐,곰,부엉이,버섯,개구리,달팽이"),
                (("소나무", 30, 128, 108), ("나무", 125, 130, 96), ("나무", 1580, 128, 100), ("소나무", 1674, 130, 108), ("구름", 520, 56, 48))),
    "바다": Scene("sea", ("#DDF1FA", "#C2E4F3", "#F3E3B8"), _pool("물고기,거북,고래,문어,게,산호,조개,돌고래"),
                (("비눗방울", 300, 62, 38), ("비눗방울", 1440, 70, 34))),
    "우주": Scene("space", ("#EAE8F8", "#D9D5F1", "#C6C0E6"), _pool("로켓,행성,지구,인공위성,망원경,비행접시,별똥별"),
                (("별", 300, 50, 30), ("별", 1120, 44, 26), ("별", 1730, 60, 32))),
    "마을": Scene("hills", ("#EAF3FB", "#DCE6EE", "#C5DDB4"), _pool("집,학교,버스,가게,자전거,자동차,신호등,병원"),
                (("나무", 40, 130, 92), ("나무", 1670, 130, 92), ("구름", 420, 56, 50), ("구름", 1290, 54, 46))),
    "운동장": Scene("hills", ("#E6F3FC", "#CBE6C0", "#A6D48C"), _pool("축구공,운동화,트로피,깃발,골대,농구공,메달,배드민턴"),
                 (("해", 1700, 66, 54), ("구름", 340, 58, 54), ("구름", 1200, 54, 46))),
    "교실": Scene("room", ("#FFF7E6", "#FBE8C6", "#E9CFA4"), _pool("책,연필,책가방,크레파스,지구,공책,삼각자,가위")),
    "실험실": Scene("room", ("#EEF6F8", "#D9EAEE", "#C3D9DF"), _pool("돋보기,시험관,현미경,자석,전구,온도계,건전지,양팔저울")),
    "겨울": Scene("hills", ("#E9F2FA", "#DCE9F4", "#F7FBFE"), _pool("펭귄,썰매,눈 덮인 산,집,토끼,선물"),
                (("소나무", 30, 128, 104), ("소나무", 1674, 130, 104), ("눈송이", 340, 50, 34), ("눈송이", 760, 44, 28), ("눈송이", 1230, 52, 34))),
}
_BY_SUBJECT = (("과학", "실험실"), ("사회", "마을"), ("국어", "숲속"), ("영어", "들판"), ("수학", "교실"))
_SCENE_WORDS = {"바다": ("바다", "갯벌", "해양"), "우주": ("우주", "태양계", "밤하늘", "별자리"), "겨울": ("겨울", "눈사람"),
                "운동장": ("축구", "야구", "농구", "운동회", "체육"), "마을": ("마을", "고장", "시장", "지역", "선거", "교통"),
                "숲속": ("숲속", "숲에"), "들판": ("공룡", "식물", "곤충", "농장", "동물원")}


# ----- 고르기 -----
def schema_properties() -> dict:
    """생성 응답에 더하는 칸. 이름만 받는다."""
    return {
        "scene": {"type": "string", "enum": list(SCENES), "description": "학습지 맨 위 장식 그림의 배경. 주제에 가장 어울리는 것"},
        "art": {"type": "array", "items": {"type": "string"},
                "description": "장식 그림 3~5개의 이름. 학습지의 주제·관심사와 어울리는 것만 아래 이름 그대로 고른다. "
                               "정답이나 선택지에 나오는 것은 고르지 않는다: " + ", ".join(ITEMS)},
    }


def clean_scene(value: object) -> str:
    return value if isinstance(value, str) and value in SCENES else ""


def clean_art(value: object) -> list[str]:
    names = [v.strip() for v in value if isinstance(v, str)] if isinstance(value, list) else []
    return [n for n in dict.fromkeys(names) if n in ITEMS][:MAX_ITEMS]


def _words(name: str) -> tuple[str, ...]:
    return (name, *ITEMS[name].also)


def _topic_text(ws: Worksheet) -> tuple[str, str]:
    head = " ".join([ws.title, ws.unit])
    return head, " ".join([b.title + " " + b.body for b in ws.blocks])


def suggest(ws: Worksheet) -> tuple[str, list[str]]:
    """AI가 고르지 않았을 때(직접 만든 학습지·예전 파일) 글에 나온 낱말로 고른다."""
    head, body = _topic_text(ws)

    def score(words) -> int:
        return sum(head.count(w) * 5 + min(body.count(w), 4) for w in words if len(w) >= 2)

    ranked = sorted(((score(_words(n)), -i, n) for i, n in enumerate(ITEMS)), reverse=True)
    art = [n for s, _, n in ranked if s >= 2][:MAX_ITEMS]
    scene, best = "", 4  # 제목에 나오거나 본문에 거듭 나올 때만
    for name, words in _SCENE_WORDS.items():
        if (s := score(words)) > best:
            scene, best = name, s
    scene = scene or next((s for word, s in _BY_SUBJECT if word in ws.subject), "들판")
    return scene, _topped_up(scene, art)


def _topped_up(scene: str, art: list[str], least: int = 4) -> list[str]:
    extra = [n for n in SCENES[scene].pool if n not in art]
    return [*art, *extra[:max(0, least - len(art))]]


def fill(ws: Worksheet) -> Worksheet:
    """새로 만든 학습지에 주제 그림을 붙인다. 평가에는 넣지 않는다."""
    if ws.kind == "test":
        ws.scene, ws.art = "", []
        return ws
    if not ws.scene or not ws.art:
        scene, art = suggest(ws)
        ws.scene = ws.scene or scene
        ws.art = ws.art or art
    return ws


def another(ws: Worksheet) -> list[str]:
    """같은 배경에서 지금과 다른 그림을 차례로 고른다."""
    pool = [n for n in SCENES[ws.scene or "들판"].pool]
    last = max((pool.index(n) for n in ws.art if n in pool), default=-1)
    turned = pool[last + 1:] + pool[:last + 1]
    return ([n for n in turned if n not in ws.art] + [n for n in turned if n in ws.art])[:4]


# ----- 정답 힌트 거르기 -----
_BLANK = re.compile(r"\[\[(.*?)\]\]", re.DOTALL)
_COUNTING = re.compile(r"세어|수를 세|하나씩 세|묶어 세")


def _hint_texts(ws: Worksheet) -> tuple[str, str]:
    """(정답·선택지 글, 문항 전체 글). 빈칸은 정답을 채워 본다."""
    from .schema import QUESTION_TYPES

    answers, questions = [], []
    for b in ws.blocks:
        texts = [b.title, b.body, *b.items]
        answers += [m for t in texts for m in _BLANK.findall(t)]
        if b.type in QUESTION_TYPES:
            answers.append(b.answer)
            if b.type == "multiple_choice":
                answers += b.items
            questions += [*texts, b.answer]
    return " ".join(answers), " ".join(_BLANK.sub(r"\1", t) for t in questions)


def visible(ws: Worksheet) -> list[str]:
    """지금 학습지에 그려도 되는 그림만."""
    return [n for n in ws.art if n not in _hidden(ws)]


def drawn(ws: Worksheet) -> list[str]:
    """실제로 그릴 그림: 정답 힌트라서 뺀 만큼 같은 배경의 다른 그림으로 채운다(셋까지)."""
    hidden = _hidden(ws)
    names = [n for n in ws.art if n not in hidden]
    pool = SCENES[ws.scene].pool if ws.scene else ()
    spare = [n for n in pool if n not in hidden and n not in ws.art]
    return names + spare[:max(0, min(3, len(ws.art)) - len(names))]


def _hidden(ws: Worksheet) -> set[str]:
    answers, questions = _hint_texts(ws)
    if "수학" in ws.subject and _COUNTING.search(questions):
        return set(ITEMS)
    english = "영어" in ws.subject
    where = questions if english else answers
    low = where.lower()

    def shows(name: str) -> bool:
        if not english and name in ws.title:
            return False  # 제목에 이미 인쇄된 소재는 힌트가 아니다
        if any(w in where for w in _words(name)):
            return True
        return any(re.search(rf"(?<![a-z]){re.escape(w)}(?:s|es)?(?![a-z])", low) for w in ITEMS[name].english.split(","))

    return {n for n in ITEMS if shows(n)}


# ----- 그리기 -----
@lru_cache(maxsize=1)
def _pictures() -> dict[str, str]:
    return json.loads(PICTURES.read_text(encoding="utf-8"))


_CREDIT = "<!-- 그림: Fluent Emoji, Copyright (c) Microsoft Corporation, MIT License -->"


class _Pen:
    def __init__(self) -> None:
        self.n = 0

    def draw(self, name: str, x: float, base: float, size: float) -> str:
        """그림 하나. 원본의 id가 겹치지 않게 그릴 때마다 새 이름을 붙인다."""
        self.n += 1
        inner = _pictures().get(name, "").replace("@@", f"ar{self.n}_")
        return f'<g transform="translate({x:.0f} {base - size:.0f}) scale({size / 32:.3f})">{inner}</g>'


def _ground(scene: Scene) -> str:
    sky, back, floor = scene.colors
    out = f'<rect width="1800" height="140" fill="{sky}"/>'
    if scene.shape == "sea":
        out += (f'<path d="M0 34Q75 22 150 34T300 34T450 34T600 34T750 34T900 34T1050 34T1200 34T1350 34T1500 34T1650 34T1800 34V140H0Z" fill="{back}"/>'
                f'<path d="M0 122Q450 104 900 118T1800 112V140H0Z" fill="{floor}"/>')
    elif scene.shape == "space":
        out += f'<path d="M0 126Q900 70 1800 126V140H0Z" fill="{back}"/><path d="M0 134Q900 96 1800 134V140H0Z" fill="{floor}"/>'
        out += "".join(f'<circle cx="{x}" cy="{y}" r="3" fill="#A79FD6"/>' for x, y in ((90, 40), (420, 26), (700, 60), (980, 24), (1350, 34), (1600, 26)))
    elif scene.shape == "room":
        out += "".join(f'<path d="M{x} 0h36l-18 26z" fill="{back}"/>' for x in range(20, 1800, 60))
        out += f'<rect y="112" width="1800" height="28" fill="{floor}"/>'
    else:
        out += (f'<path d="M0 95Q230 45 480 88T960 78T1400 86T1800 66V140H0Z" fill="{back}"/>'
                f'<path d="M0 118Q450 98 900 114T1800 106V140H0Z" fill="{floor}"/>')
    return out


def _strip(scene: Scene, names: list[str], hidden: set[str], pen: _Pen) -> str:
    out = _ground(scene) + "".join(pen.draw(n, x, base, size) for n, x, base, size in scene.back if n not in hidden)
    left, right = (270, 1530) if scene.back and scene.back[0][1] < 60 else (110, 1640)
    step = (right - left) / max(1, len(names))
    for i, name in enumerate(names):
        item = ITEMS[name]
        size = 98 * item.size
        floats = item.air or (scene.shape == "sea" and name in ("물고기", "거북", "고래"))
        base = (min(100, 34 + size) if i % 2 else min(112, 50 + size)) if floats else 132
        out += pen.draw(name, left + step * (i + .5) - size / 2, base, size)
    return ('<svg class="art-strip" viewBox="0 0 1800 140" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">' + out + "</svg>")


def _mini(names: list[str], pen: _Pen) -> str:
    names = names[:3]
    if not names:
        return ""
    out = "".join(pen.draw(n, 110 * i + 5, 100, 96) for i, n in enumerate(names))
    return (f'<svg class="art-mini" viewBox="0 0 {110 * len(names)} 104" style="--n:{len(names)}" aria-hidden="true" '
            f'xmlns="http://www.w3.org/2000/svg">{out}</svg>')


def draw(ws: Worksheet) -> dict[str, Markup] | None:
    """조판에 넣을 {strip, mini}. 글은 들어가지 않고 이름표 밖의 값은 쓰지 않으므로 안전하다."""
    scene = SCENES.get(ws.scene)
    if scene is None or ws.kind == "test":
        return None
    hidden, pen = _hidden(ws), _Pen()
    names = drawn(ws)
    return {"strip": Markup(_CREDIT + _strip(scene, names, hidden, pen)), "mini": Markup(_mini(names, pen))}
