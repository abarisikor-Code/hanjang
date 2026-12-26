"""5단계(v3.0): 스토리 기반 융합 미션 학습지 엔진 (AI 키 없이 단서 체인 자동 생성).

앞 미션에서 구한 단서(장소·측정값·예산·후보)가 뒤 미션의 계산·판단·최종 글쓰기로
실제 이어지는 스토리형 융합 학습지를 결정론적으로 만든다.
지도·눈금실린더·온도계·전기 회로·표·그래프·대화·정답·해설을 한 번에 계산해 맞춘다.
"""

from __future__ import annotations

from random import Random

from .diagrams import normalize
from .schema import Block, Worksheet, QUESTION_TYPES

GRADES = (3, 4, 5, 6)
LEVELS = ("쉬움", "보통", "어려움")
MODES = ("미션 한 장", "난이도별 세 장", "A·B형 두 장")
CIRCLED = "①②③④⑤"
_ROW_NAMES = "가나다라마"

# (미션 ID, 표시 이름, 가능 학년, 융합 과목, 한 줄 설명)
MISSIONS: tuple[tuple[str, str, tuple[int, ...], str, str], ...] = (
    ("island", "🏝️ 무인도에서 살아남기", (3, 4, 5, 6), "사회 · 과학 · 수학 · 국어",
     "지도에서 식수원을 찾고 정수한 물의 양을 재어 생존 물 배분과 구조 요청 편지를 완성해요."),
    ("park", "🎡 놀이공원 현장체험학습 계획", (3, 4, 5, 6), "사회 · 과학 · 수학 · 국어",
     "놀이공원 지도 거리·시간별 기온·입장료 예산·대기 시간을 분석해 모둠 계획을 세워요."),
    ("space", "🚀 우주 기지 보급선 탐험", (4, 5, 6), "사회 · 과학 · 수학 · 국어",
     "우주 기지 경로·장비 점검·보급품 무게 계산·행성 토양 실험으로 탐사 보고서를 써요."),
    ("festival", "🎪 학교 축제 부스 운영 대작전", (3, 4, 5, 6), "사회 · 수학 · 과학 · 국어",
     "운동장 부스 지도·재료 예산·선호도 그래프·홍보 문구 점검으로 축제 초대장을 만들어요."),
    ("eco", "🌿 우리 동네 환경 지킴이", (3, 4, 5, 6), "사회 · 과학 · 수학 · 국어",
     "동네 수거 지도·쓰레기 양 그래프·재활용 포인트 계산·주민 인터뷰로 제안서를 써요."),
)

CUSTOM = "우리 가족 미션 직접 만들기"
ACTIVITIES = ("지도와 거리", "준비물과 예산", "날씨 관찰", "영어 안내")
SUBJECT = dict(zip(ACTIVITIES, ("사회", "수학", "과학", "영어")))

MISSION_BY_ID = {m[0]: m for m in MISSIONS}


def topics_for(grade: int) -> tuple[str, ...]:
    return tuple(m[1] for m in MISSIONS if grade in m[2]) + ((CUSTOM,) if grade in GRADES else ())


def id_of(name: str) -> str:
    if name in ("custom", CUSTOM):
        return "custom"
    for m in MISSIONS:
        if m[1] == name or m[0] == name:
            return m[0]
    raise ValueError("알 수 없는 융합 미션입니다.")


def _choice(body: str, correct: str, wrongs: list[str], solution: str, rng: Random,
            figure: dict | None = None) -> Block:
    opts = [correct, *wrongs[:3]]
    rng.shuffle(opts)
    return Block(
        type="multiple_choice",
        body=body,
        items=opts,
        figure=figure or {},
        answer=CIRCLED[opts.index(correct)],
        solution=solution,
    )


def _eul(word: str) -> str:
    """받침 유무에 따라 '을' 또는 '를'을 붙인다."""
    w = (word or "").strip()
    if w and "가" <= w[-1] <= "힣" and (ord(w[-1]) - 0xAC00) % 28 != 0:
        return f"{w}을"
    return f"{w}를"


def _place_grid(
    rng: Random,
    places: list[tuple[str, str]],
    *,
    rows: int = 4,
    cols: int = 5,
    scale_m: int = 100,
    min_first_dist: int = 2,
) -> tuple[dict, list[tuple[int, int]], list[int]]:
    """places[0]을 기준점으로 삼고 나머지 장소들과의 맨해튼 거리가 서로 모두 다르게 배치한다."""
    r0, c0 = rng.randint(1, rows), rng.randint(1, cols)
    coords = [(r0, c0)]
    used = {(r0, c0)}
    dists: list[int] = []
    for idx in range(len(places) - 1):
        min_d = min_first_dist if idx == 0 else 1
        cands = [
            (r, c) for r in range(1, rows + 1) for c in range(1, cols + 1)
            if (r, c) not in used and (abs(r - r0) + abs(c - c0)) not in dists
            and (abs(r - r0) + abs(c - c0)) >= min_d
        ]
        if not cands:
            cands = [
                (r, c) for r in range(1, rows + 1) for c in range(1, cols + 1)
                if (r, c) not in used and (abs(r - r0) + abs(c - c0)) not in dists
            ]
        if not cands:
            cands = [(r, c) for r in range(1, rows + 1) for c in range(1, cols + 1) if (r, c) not in used]
        pt = rng.choice(cands)
        used.add(pt)
        coords.append(pt)
        dists.append(abs(pt[0] - r0) + abs(pt[1] - c0))
    fig = {
        "kind": "map_grid", "rows": rows, "cols": cols,
        "emojis": [p[0] for p in places], "labels": [p[1] for p in places],
        "at_rows": [p[0] for p in coords], "at_cols": [p[1] for p in coords],
        "compass": True, "scale_label": f"1칸 = {scale_m} m",
    }
    return fig, coords, dists


# =====================================================================
# 미션 1: 🏝️ 무인도에서 살아남기
# =====================================================================
def _mission_island(grade: int, difficulty: str, streams: list[Random]) -> tuple[str, list[str], list[Block]]:
    rng = streams[0]
    scale_m = 100 if grade == 3 else rng.choice([100, 200])
    places = [("⛺", "야영지"), ("💧", "샘물"), ("⛰️", "봉우리"), ("🏖️", "해변"), ("🌲", "숲")]
    map_fig, coords, dists = _place_grid(rng, places, scale_m=scale_m)
    # 단서 1: 야영지에서 샘물까지의 거리
    water_cells = dists[0]
    water_dist = water_cells * scale_m
    near_i = min(range(4), key=lambda k: dists[k])
    near_name = places[near_i + 1][1]

    # 물 한 통의 양과 전체 식수 계산은 함께 바꾼다.
    rng = streams[1]
    crew = rng.choice([3, 4] if difficulty == "쉬움" else [4, 5, 6])
    per_cup_10 = rng.choice([12, 15, 16, 18, 20])
    water_ml = min(90, max(30, (per_cup_10 // 2) * 10))
    bottles = rng.choice([3, 4, 5])
    total_ml = water_ml * bottles
    need_per_person = 50 if grade == 3 else 60
    total_need = need_per_person * crew
    # 부족/여유 계산이 음수 되지 않게 보정
    while total_ml < total_need:
        bottles += 1
        total_ml = water_ml * bottles
    leftover_ml = total_ml - total_need

    # 단서 3: 구조 신호 지점 3곳의 시야 거리 비교 막대그래프
    spots = ["동쪽 해변", "중앙 봉우리", "남쪽 언덕"]
    rng = streams[3]
    views = sorted(rng.sample([3, 4, 5, 6, 7, 8, 9, 10], 3))
    rng.shuffle(views)
    best_spot_i = max(range(3), key=lambda k: views[k])
    best_spot = spots[best_spot_i]
    best_view = views[best_spot_i]

    blocks = [
        Block(
            type="reading",
            title="🏝️ 모험 시작: 무인도 탐험대의 긴급 임무",
            body=(
                f"우리 탐험대 **{crew}명**이 폭풍을 피해 작은 무인도에 도착했습니다. "
                "해가 지기 전에 ① 지도를 읽어 안전한 길과 거리를 확인하고, ② 정수한 물의 양을 측정해 대원들의 물 계획을 세운 뒤, "
                "③ 가장 멀리서도 구조 신호가 보이는 장소를 찾아 **구조 요청 편지**를 보내야 합니다.\n"
                "앞 미션에서 찾은 **단서**가 다음 미션에 꼭 필요하니 차근차근 해결해 보세요!"
            ),
        ),
        Block(type="section", title="미션 1 · [사회] 무인도 지도 읽고 거리 찾기"),
        Block(
            type="short_answer",
            body=(
                f"지도를 보고 **야영지**에서 **샘물**까지 가로와 세로로만 가장 짧게 이동할 때, "
                f"실제 거리는 몇 m인가요? (한 칸 = {scale_m} m)"
            ),
            figure=map_fig,
            answer=f"{water_dist} m",
            solution=f"야영지({_ROW_NAMES[coords[0][0]-1]}-{coords[0][1]})에서 샘물({_ROW_NAMES[coords[1][0]-1]}-{coords[1][1]})까지 {water_cells}칸이므로 {water_cells} × {scale_m} = {water_dist} m입니다. (참고: 가장 가까운 곳은 {near_name})",
            lines=1,
        ),
        Block(type="section", title="미션 2 · [과학] 정수한 물의 양 측정하기"),
        Block(
            type="short_answer",
            body="대원들이 물통 한 개에 담긴 깨끗한 물을 눈금실린더에 부었습니다. 물통 한 개에 담긴 물은 몇 mL인가요? (이 값이 **단서 A**예요!)",
            figure={"kind": "cylinder", "max": 100, "step": 10, "value": water_ml, "unit": "mL", "show_reading": False},
            answer=f"{water_ml} mL",
            solution=f"눈금실린더의 물 아랫부분 눈금을 읽으면 {water_ml} mL입니다. 이 단서 A를 미션 3에서 사용해요.",
            lines=1,
        ),
        Block(type="section", title="미션 3 · [수학] 단서 A로 탐험대 식수 계획 세우기"),
        Block(
            type="table",
            title="탐험대 식수 배분 조건표",
            rows=[
                ["항목", "내용"],
                ["모은 물통 수", f"똑같은 물통 {bottles}개 (한 개 = 미션 2의 단서 A)"],
                ["탐험대 인원", f"{crew}명"],
                ["이번에 1명에게 나눠 줄 물", f"{need_per_person} mL"],
            ],
        ),
        Block(
            type="short_answer",
            body=(
                f"미션 2에서 구한 물통 한 개의 양(**단서 A**)을 바탕으로, 물통 {bottles}개에 모은 전체 물에서 "
                f"대원 {crew}명이 이번에 마실 물을 나누어 주고 나면 **남는 물은 몇 mL**인가요?"
            ),
            answer=f"{leftover_ml} mL",
            solution=(
                f"모은 물은 {water_ml} × {bottles} = {total_ml} mL이고, "
                f"대원 {crew}명이 마실 물은 {need_per_person} × {crew} = {total_need} mL입니다. "
                f"따라서 남는 물은 {total_ml} − {total_need} = {leftover_ml} mL입니다."
            ),
            lines=2,
        ),
        Block(type="section", title="미션 4 · [과학·사회] 최적의 구조 신호 장소 찾기"),
        _choice(
            "세 후보 지점에서 구조 신호 불빛이 보이는 거리를 측정한 막대그래프입니다. 구조 요청을 보내기에 **가장 알맞은 장소**는 어디인가요?",
            best_spot,
            [s for s in spots if s != best_spot] + ["세 곳 모두 같다"],
            f"{best_spot}에서 불빛이 {best_view} km로 가장 멀리까지 보이므로 구조 신호를 보내기에 가장 알맞아요.",
            streams[3],
            figure={"kind": "bar_chart", "title": "후보 지점별 구조 신호 가시 거리", "labels": spots, "values": views, "unit": "km"},
        ),
        Block(type="section", title="최종 미션 · [국어] 단서를 모아 구조 요청 편지 쓰기"),
        Block(
            type="essay",
            body=(
                "미션 1~4에서 찾아낸 단서(**① 샘물까지의 거리, ② 남는 식수량, ③ 선택한 구조 신호 장소와 까닭**)를 "
                "모두 포함하여 구조대에 보낼 짧은 구조 요청 편지(3~4문장)를 작성하세요."
            ),
            answer=f"예시 답안: 야영지에서 {water_dist} m 떨어진 샘물 근처에 있어요. 준비한 물을 한 번씩 나눠 마시고도 {leftover_ml} mL가 남습니다. 구조 불빛이 {best_view} km로 가장 멀리 보이는 '{best_spot}'에서 기다리고 있으니 구조해 주세요.",
            solution="세 가지 단서(거리, 남는 식수량, 구조 신호 장소와 근거)가 빠짐없이 정확하게 들어가면 잘 쓴 편지예요.",
            lines=4,
        ),
        Block(
            type="reflection",
            title="스스로 점검하기",
            items=[
                "지도와 눈금실린더, 그래프에서 필요한 숫자를 정확히 읽었어요.",
                "앞 미션에서 찾은 단서를 다음 미션의 계산과 글쓰기에 연결했어요.",
                "구조 장소를 고른 까닭을 자료의 수치로 설명했어요.",
            ],
        ),
    ]
    return (
        "🏝️ 무인도에서 살아남기 · 융합 미션",
        ["지도·측정 도구·표·그래프의 단서를 연결해 무인도 생존 및 구조 계획을 세울 수 있어요."],
        blocks,
    )


# =====================================================================
# 미션 2: 🎡 놀이공원 현장체험학습 계획
# =====================================================================
def _mission_park(grade: int, difficulty: str, streams: list[Random]) -> tuple[str, list[str], list[Block]]:
    rng = streams[0]
    scale_m = 100 if grade == 3 else 200
    places = [("🚪", "정문"), ("🎢", "롤러코스터"), ("🎡", "대관람차"), ("🍔", "식당"), ("🏥", "의무실")]
    map_fig, coords, dists = _place_grid(rng, places, scale_m=scale_m, min_first_dist=1)
    # 단서 1: 정문에서 가장 가까운 시설
    near_i = min(range(4), key=lambda k: dists[k])
    near_name = places[near_i + 1][1]
    near_dist = dists[near_i] * scale_m

    # 단서 2: 시간별 기온 꺾은선그래프 (가장 시원한 시간대 찾기)
    times = ["오전 10시", "낮 12시", "오후 2시", "오후 4시"]
    rng = streams[1]
    temps = [rng.randint(18, 21), rng.randint(24, 27), rng.randint(28, 31), rng.randint(22, 25)]
    if rng.choice([True, False]):
        temps[0], temps[-1] = temps[-1], temps[0]
    cool_i = min(range(4), key=lambda k: temps[k])
    cool_time, cool_temp = times[cool_i], temps[cool_i]

    # 단서 3: 모둠 예산 계산 (표)
    rng = streams[2]
    members = rng.choice([3, 4] if grade == 3 else [4, 5])
    ticket = rng.choice([500, 800] if grade == 3 else [4500, 5000])
    lunch = rng.choice([900, 1000] if grade == 3 else [3500, 4000])
    per_person = ticket + lunch
    total_cost = per_person * members
    budget = 9000 if grade == 3 else ((total_cost // 10000) + 1) * 10000
    change = budget - total_cost

    # 단서 4: 놀이기구 대기 시간 막대그래프 (가장 짧은 놀이기구 + 차이)
    rides = ["회전목마", "바이킹", "범퍼카", "물보트"]
    rng = streams[3]
    waits = rng.sample([10, 15, 20, 25, 30, 35, 40], 4)
    fast_i = min(range(4), key=lambda k: waits[k])
    slow_i = max(range(4), key=lambda k: waits[k])
    wait_diff = waits[slow_i] - waits[fast_i]

    blocks = [
        Block(
            type="reading",
            title="🎡 모험 시작: 우리 모둠 현장체험학습 계획 세우기",
            body=(
                f"우리 모둠 **{members}명**은 놀이공원으로 현장체험학습을 갑니다. "
                f"총 예산은 **{budget:,}원**입니다. 지도로 동선을 확인하고, 기온 그래프와 가격표, "
                "놀이기구 대기 시간 자료를 분석해 가장 알차고 안전한 체험학습 계획서를 완성해 보세요!"
            ),
        ),
        Block(type="section", title="미션 1 · [사회] 놀이공원 지도와 거리 확인"),
        _choice(
            f"놀이공원 지도에서 격자 선을 따라 이동할 때, **정문**에서 **가장 가까운 곳**은 어디인가요? (한 칸 = {scale_m} m)",
            near_name,
            [places[k + 1][1] for k in range(4) if k != near_i],
            f"정문에서 {near_name}까지가 {dists[near_i]}칸({near_dist} m)으로 가장 가까워요.",
            streams[0],
            figure=map_fig,
        ),
        Block(type="section", title="미션 2 · [과학] 기온 변화를 보고 야외 활동 시간 정하기"),
        _choice(
            "놀이공원의 시간대별 기온 변화 그래프입니다. 야외에서 줄을 서기 가장 시원한(기온이 가장 낮은) 시간은 언제인가요?",
            cool_time,
            [t for t in times if t != cool_time],
            f"{cool_time}의 기온이 {cool_temp} °C로 조사한 시각 중 가장 낮아 야외 활동하기에 가장 시원해요.",
            streams[1],
            figure={"kind": "line_chart", "title": "놀이공원 시간대별 기온 변화", "labels": times, "values": temps, "unit": "°C"},
        ),
        Block(type="section", title="미션 3 · [수학] 모둠 예산과 남는 돈 계산하기"),
        Block(
            type="table",
            title="체험학습 1인당 비용 및 모둠 예산표",
            rows=[
                ["항목", "금액"],
                ["학생 입장권 (1명)", f"{ticket:,}원"],
                ["점심 식사 (1명)", f"{lunch:,}원"],
                ["모둠 인원", f"{members}명"],
                ["모둠 전체 예산", f"{budget:,}원"],
            ],
        ),
        Block(
            type="short_answer",
            body=f"모둠원 **{members}명**의 입장권과 점심 식사비를 모두 내고 나면, 전체 예산 **{budget:,}원**에서 **남는 돈은 얼마**인가요?",
            answer=f"{change:,}원",
            solution=(
                f"1인당 비용은 {ticket:,} + {lunch:,} = {per_person:,}원이고, "
                f"{members}명의 총 비용은 {per_person:,} × {members} = {total_cost:,}원입니다. "
                f"따라서 남는 돈은 {budget:,} − {total_cost:,} = {change:,}원입니다."
            ),
            lines=2,
        ),
        Block(type="section", title="미션 4 · [수학·자료] 놀이기구 대기 시간 비교하기"),
        Block(
            type="short_answer",
            body="놀이기구별 예상 대기 시간 막대그래프를 보고, **가장 오래 기다리는 놀이기구**와 **가장 적게 기다리는 놀이기구**의 대기 시간 차이는 몇 분인지 구하세요.",
            figure={"kind": "bar_chart", "title": "놀이기구별 예상 대기 시간", "labels": rides, "values": waits, "unit": "분"},
            answer=f"{wait_diff}분",
            solution=f"가장 긴 {rides[slow_i]}({waits[slow_i]}분)에서 가장 짧은 {rides[fast_i]}({waits[fast_i]}분)을 빼면 {waits[slow_i]} − {waits[fast_i]} = {wait_diff}분입니다.",
            lines=1,
        ),
        Block(type="section", title="최종 미션 · [국어] 우리 모둠 체험학습 계획서 완성"),
        Block(
            type="essay",
            body=(
                "앞선 미션의 단서(**① 정문에서 가장 가까운 첫 방문지, ② 가장 시원한 활동 시간, ③ 남는 예산 활용 방법, ④ 대기 시간이 가장 짧은 놀이기구**)를 "
                "모두 넣어 우리 모둠의 체험학습 계획서를 3~4문장으로 작성하세요."
            ),
            answer=f"예시 답안: 정문에서 가장 가까운 {near_name}({near_dist} m)부터 들르고, 가장 시원한 {cool_time}({cool_temp} °C)에 대기 시간이 {waits[fast_i]}분으로 가장 짧은 {_eul(rides[fast_i])} 탑니다. 입장권과 점심을 해결하고 남은 {change:,}원은 모둠 간식을 사는 데 쓰겠습니다.",
            solution="지도·기온·예산·대기 시간 4가지 단서가 모두 자연스럽게 연결되면 완성도 높은 계획서예요.",
            lines=4,
        ),
        Block(
            type="reflection",
            title="스스로 점검하기",
            items=[
                "지도와 기온·대기 시간 그래프에서 핵심 정보를 찾아냈어요.",
                "예산표의 금액을 정확히 계산하고 남는 돈을 구했어요.",
                "조사한 자료를 근거로 모둠의 체험학습 계획서를 완성했어요.",
            ],
        ),
    ]
    return (
        "🎡 놀이공원 현장체험학습 계획 · 융합 미션",
        ["지도·기온·예산·대기 시간 자료를 종합해 합리적인 현장체험학습 계획을 세울 수 있어요."],
        blocks,
    )


# =====================================================================
# 미션 3: 🚀 우주 기지 보급선 탐험 (4~6학년)
# =====================================================================
def _mission_space(grade: int, difficulty: str, streams: list[Random]) -> tuple[str, list[str], list[Block]]:
    rng = streams[0]
    scale_m = 200 if grade == 4 else 500
    places = [("🚀", "착륙장"), ("🛰️", "기지"), ("☀️", "태양광"), ("🌱", "온실"), ("📡", "통신탑")]
    map_fig, coords, dists = _place_grid(rng, places, scale_m=scale_m)
    base_cells = dists[0]
    base_dist = base_cells * scale_m

    # 미션 2: 6학년은 전기 회로 점검, 4~5학년은 기지 온도계 측정
    use_circuit = grade == 6
    rng = streams[1]
    temp_val = rng.choice([18, 20, 22, 24, 26])

    # 미션 3: 보급품 무게 계산 (표)
    rng = streams[2]
    crew = rng.choice([4, 5, 6])
    box_kg = rng.choice([12, 15, 18, 20])
    boxes_per = rng.choice([2, 3])
    total_boxes = crew * boxes_per
    total_kg = total_boxes * box_kg
    limit_kg = total_kg + rng.choice([20, 40, 50, 60])
    extra_kg = limit_kg - total_kg

    # 미션 4: 토양 수분 막대그래프
    zones = ["A 구역", "B 구역", "C 구역", "D 구역"]
    moisture_unit = "%" if grade == 6 else "mL"
    rng = streams[3]
    moist = rng.sample([12, 18, 24, 30, 36, 42, 48], 4)
    best_i = max(range(4), key=lambda k: moist[k])
    best_zone, best_moist = zones[best_i], moist[best_i]

    blocks = [
        Block(
            type="reading",
            title="🚀 모험 시작: 화성 기지 보급 임무",
            body=(
                f"여러분은 화성 기지 대원 **{crew}명**에게 식량과 장비를 전달하는 우주 보급선 팀입니다. "
                "보급 차량으로 기지까지 이동할 거리를 계산하고, 기지 장비 상태를 점검한 뒤, "
                "적재 한도에 맞춰 보급품을 싣고 식물을 키울 최적의 토양 구역을 지구 본부에 보고해야 합니다."
            ),
        ),
        Block(type="section", title="미션 1 · [사회] 우주 기지 이동 경로와 거리 계산"),
        Block(
            type="short_answer",
            body=f"우주 기지 지도에서 **착륙장**에서 **기지**까지 격자 선을 따라 가장 짧게 이동하면 실제 거리는 몇 m인가요? (한 칸 = {scale_m} m)",
            figure=map_fig,
            answer=f"{base_dist} m",
            solution=f"착륙장에서 기지까지 모두 {base_cells}칸이므로 {base_cells} × {scale_m} = {base_dist} m입니다.",
            lines=1,
        ),
        Block(type="section", title="미션 2 · [과학] 기지 안전 상태 점검하기"),
    ]
    if use_circuit:
        blocks.append(_choice(
            "기지 비상등 전기 회로 점검 그림입니다. 이 회로의 전구에 불이 켜질지 바르게 판단한 것을 고르세요.",
            "스위치가 닫혀 회로가 이어졌으므로 전구에 불이 켜진다.",
            [
                "스위치가 열려 있어 전구에 불이 켜지지 않는다.",
                "전지가 하나뿐이라 전구에 불이 켜지지 않는다.",
                "전구 위치 때문에 전류가 흐르지 않는다.",
            ],
            "전지·닫힌 스위치·전구가 끊김 없이 이어져 전류가 흐르므로 비상등이 정상 작동해요.",
            streams[1],
            figure={"kind": "circuit", "parts": ["battery", "switch_on", "bulb"], "show_light": False},
        ))
        clue2_desc = "비상등 회로 정상 작동 확인"
    else:
        blocks.append(Block(
            type="short_answer",
            body="기지 온실 내부의 온도계입니다. 액체 기둥이 가리키는 온도는 몇 °C인지 읽어 쓰세요.",
            figure={"kind": "thermometer", "min": 0, "max": 40, "step": 10, "value": temp_val, "unit": "°C", "show_reading": False},
            answer=f"{temp_val} °C",
            solution=f"온도계의 눈금을 읽으면 온실 기온은 {temp_val} °C입니다.",
            lines=1,
        ))
        clue2_desc = f"온실 기온 {temp_val} °C"

    blocks.extend([
        Block(type="section", title="미션 3 · [수학] 보급 차량 적재 무게 계산하기"),
        Block(
            type="table",
            title="우주 보급품 적재 기준표",
            rows=[
                ["항목", "수치"],
                ["기지 대원 수", f"{crew}명"],
                ["대원 1명당 필요 상자", f"{boxes_per}상자"],
                ["상자 1개의 무게", f"{box_kg} kg"],
                ["보급 차량 최대 적재 무게", f"{limit_kg} kg"],
            ],
        ),
        Block(
            type="short_answer",
            body=f"대원 **{crew}명**에게 필요한 보급 상자를 모두 실었을 때, 차량의 최대 적재 무게({limit_kg} kg)까지 **더 실을 수 있는 여유 무게는 몇 kg**인가요?",
            answer=f"{extra_kg} kg",
            solution=(
                f"필요한 상자는 {crew} × {boxes_per} = {total_boxes}상자이고, "
                f"총 무게는 {total_boxes} × {box_kg} = {total_kg} kg입니다. "
                f"따라서 여유 무게는 {limit_kg} − {total_kg} = {extra_kg} kg입니다."
            ),
            lines=2,
        ),
        Block(type="section", title="미션 4 · [과학] 식물 재배 후보 구역 선정하기"),
        _choice(
            "네 구역에서 같은 양의 흙을 채취해 물이 얼마나 들어 있는지 조사했어요. 식물을 키우기에 수분이 **가장 풍부한 구역**은 어디인가요?",
            best_zone,
            [z for z in zones if z != best_zone],
            f"{best_zone}의 토양 수분이 {best_moist} {moisture_unit}로 가장 높아 식물 재배 후보지로 가장 알맞아요.",
            streams[3],
            figure={"kind": "bar_chart", "title": "탐사 구역별 토양 수분 함량", "labels": zones, "values": moist, "unit": moisture_unit},
        ),
        Block(type="section", title="최종 미션 · [국어] 지구 본부 탐사 보고서 쓰기"),
        Block(
            type="essay",
            body=(
                "미션 1~4에서 확인한 단서(**① 기지 이동 거리, ② 기지 점검 결과, ③ 보급품 총 무게와 여유 무게, ④ 선정한 식물 재배 구역**)를 "
                "모두 포함하여 지구 본부에 보낼 보고서를 3~4문장으로 작성하세요."
            ),
            answer=f"예시 답안: 착륙장에서 {base_dist} m 떨어진 기지로 이동해 점검 결과({clue2_desc})를 확인했습니다. 보급품 {total_kg} kg을 실어 여유 무게 {extra_kg} kg을 남겼으며, 수분이 {best_moist} {moisture_unit}로 가장 높은 {best_zone}을 식물 재배 구역으로 추천합니다.",
            solution="네 가지 탐사 단서가 수치와 함께 빠짐없이 정리되었는지 확인하세요.",
            lines=4,
        ),
        Block(
            type="reflection",
            title="스스로 점검하기",
            items=[
                "지도 축척과 과학 측정 자료를 정확하게 읽었어요.",
                "표의 조건으로 총 무게와 여유 무게를 차례대로 계산했어요.",
                "모든 단서를 근거로 명확한 탐사 보고서를 작성했어요.",
            ],
        ),
    ])
    return (
        "🚀 우주 기지 보급선 탐험 · 융합 미션",
        ["지도·과학 측정·무게 계산·그래프 분석을 연결해 우주 탐사 보고서를 완성할 수 있어요."],
        blocks,
    )


# =====================================================================
# 미션 4: 🎪 학교 축제 부스 운영 대작전
# =====================================================================
def _mission_festival(grade: int, difficulty: str, streams: list[Random]) -> tuple[str, list[str], list[Block]]:
    rng = streams[0]
    scale_m = 100
    places = [("🚪", "교문"), ("🎪", "우리부스"), ("🎤", "무대"), ("🏥", "보건실"), ("🚰", "식수대")]
    map_fig, coords, dists = _place_grid(rng, places, scale_m=scale_m)
    booth_cells = dists[0]
    booth_dist = booth_cells * scale_m

    # 미션 2: 재료 예산 계산
    rng = streams[1]
    packs = rng.choice([4, 5, 6])
    unit_price = rng.choice([1200, 1500, 2000] if grade >= 4 else [500, 800])
    deco_cost = rng.choice([2000, 3000])
    total_cost = packs * unit_price + deco_cost
    budget = 9000 if grade == 3 else ((total_cost // 10000) + 1) * 10000
    change = budget - total_cost

    # 미션 3: 사전 선호도 막대그래프
    booths = ["책갈피 만들기", "보드게임", "과학 슬라임", "전통 놀이"]
    rng = streams[2]
    votes = rng.sample([6, 9, 12, 15, 18, 21, 24], 4)
    top_i = max(range(4), key=lambda k: votes[k])
    low_i = min(range(4), key=lambda k: votes[k])
    top_name, vote_diff = booths[top_i], votes[top_i] - votes[low_i]

    # 미션 4: 홍보 포스터 바른 맞춤법 고르기
    rng = streams[3]
    spell_q = _choice(
        "축제 홍보 포스터에 넣을 안내 문장입니다. 맞춤법이 **바르게 쓰인 문장**을 고르세요.",
        "누구든지 우리 반 부스에 와서 즐겁게 참여해도 돼요!",
        [
            "누구던지 우리 반 부스에 와서 즐겁게 참여해도 되요!",
            "누구든지 우리 반 부스에 와서 즐겁게 참여해도 되요!",
            "누구던지 우리 반 부스에 와서 즐겁게 참여해도 돼요!",
        ],
        "선택에 상관없을 때는 '-든지', '되어요'의 준말은 '돼요'가 바른 맞춤법이에요.",
        rng,
    )

    blocks = [
        Block(
            type="reading",
            title="🎪 모험 시작: 우리 반 축제 부스 준비 위원회",
            body=(
                f"다음 주 학교 축제에서 우리 반 체험 부스를 열기로 했습니다. 학급 예산은 **{budget:,}원**입니다. "
                "운동장 지도에서 부스 위치를 확인하고, 재료 예산과 사전 설문 그래프를 분석한 뒤, "
                "맞춤법에 맞는 멋진 초대장을 완성해 친구들을 초대해 보세요!"
            ),
        ),
        Block(type="section", title="미션 1 · [사회] 운동장 배치도에서 부스 위치와 거리 찾기"),
        Block(
            type="short_answer",
            body=f"운동장 배치도에서 **교문**에서 **우리부스**까지 격자 선을 따라 가장 짧게 걸어가면 몇 m인가요? (한 칸 = {scale_m} m)",
            figure=map_fig,
            answer=f"{booth_dist} m",
            solution=f"교문에서 우리부스까지 {booth_cells}칸이므로 {booth_cells} × {scale_m} = {booth_dist} m입니다.",
            lines=1,
        ),
        Block(type="section", title="미션 2 · [수학] 부스 준비 예산 계산하기"),
        Block(
            type="table",
            title="우리 반 부스 재료 가격표",
            rows=[
                ["준비물", "가격 및 수량"],
                ["체험 재료 묶음", f"1묶음 {unit_price:,}원 × {packs}묶음"],
                ["안내판 꾸미기 용품", f"{deco_cost:,}원"],
                ["학급 지원 예산", f"{budget:,}원"],
            ],
        ),
        Block(
            type="short_answer",
            body=f"표의 준비물을 모두 사고 나면 학급 예산 **{budget:,}원**에서 **남는 돈은 얼마**인가요?",
            answer=f"{change:,}원",
            solution=(
                f"재료 묶음은 {unit_price:,} × {packs} = {packs * unit_price:,}원이고, "
                f"꾸미기 용품을 더하면 {total_cost:,}원입니다. "
                f"남는 돈은 {budget:,} − {total_cost:,} = {change:,}원입니다."
            ),
            lines=2,
        ),
        Block(type="section", title="미션 3 · [수학·과학] 친구들의 선호도 그래프 분석하기"),
        Block(
            type="short_answer",
            body="우리 학교 친구들이 가장 해 보고 싶은 체험을 조사한 그래프입니다. **가장 표를 많이 받은 체험**과 **가장 적게 받은 체험**의 표 차이는 몇 표인가요?",
            figure={"kind": "bar_chart", "title": "체험 부스 사전 선호도 조사", "labels": booths, "values": votes, "unit": "표"},
            answer=f"{vote_diff}표",
            solution=f"가장 많은 '{top_name}'({votes[top_i]}표)에서 가장 적은 '{booths[low_i]}'({votes[low_i]}표)을 빼면 {votes[top_i]} − {votes[low_i]} = {vote_diff}표입니다.",
            lines=1,
        ),
        Block(type="section", title="미션 4 · [국어] 홍보 포스터 맞춤법 점검하기"),
        spell_q,
        Block(type="section", title="최종 미션 · [국어] 학교 축제 부스 초대장 쓰기"),
        Block(
            type="essay",
            body=(
                "앞선 미션의 단서(**① 교문에서 우리 부스까지의 거리, ② 가장 인기 있는 체험 이름, ③ 남는 예산으로 준비할 작은 선물이나 안내 약속**)를 "
                "넣어 바른 맞춤법으로 축제 초대장(3~4문장)을 작성하세요."
            ),
            answer=f"예시 답안: 교문에서 {booth_dist} m만 걸어오면 우리 반 부스를 만날 수 있어요! 친구들이 가장 기대하는 '{top_name}' 체험을 준비했고, 남은 예산 {change:,}원으로 작은 기념품도 마련했습니다. 누구든지 와서 즐겁게 참여해도 돼요!",
            solution="부스 거리, 인기 체험, 예산 활용과 바른 맞춤법이 잘 반영되었는지 확인하세요.",
            lines=4,
        ),
        Block(
            type="reflection",
            title="스스로 점검하기",
            items=[
                "배치도와 설문 그래프에서 필요한 수치를 정확히 찾았어요.",
                "예산표의 곱셈·덧셈·뺄셈을 실수 없이 계산했어요.",
                "바른 맞춤법으로 친구들이 오고 싶은 초대장을 썼어요.",
            ],
        ),
    ]
    return (
        "🎪 학교 축제 부스 운영 대작전 · 융합 미션",
        ["지도·예산표·설문 그래프·맞춤법 점검을 종합해 학급 축제 부스 운영 초대장을 만들 수 있어요."],
        blocks,
    )


# =====================================================================
# 미션 5: 🌿 우리 동네 환경 지킴이
# =====================================================================
def _mission_eco(grade: int, difficulty: str, streams: list[Random]) -> tuple[str, list[str], list[Block]]:
    rng = streams[0]
    scale_m = 100 if grade == 3 else 200
    places = [("🏫", "학교"), ("🏞️", "공원"), ("🌊", "하천"), ("♻️", "분리장"), ("🏪", "상가")]
    map_fig, coords, dists = _place_grid(rng, places, scale_m=scale_m)
    park_cells = dists[0]
    park_dist = park_cells * scale_m

    # 미션 2: 구역별 쓰레기 수거량 막대그래프
    areas = ["공원 입구", "하천 산책로", "상가 앞", "놀이터"]
    rng = streams[1]
    trash = rng.sample([8, 12, 16, 20, 24, 28, 32], 4)
    worst_i = max(range(4), key=lambda k: trash[k])
    worst_area, worst_kg = areas[worst_i], trash[worst_i]

    # 미션 3: 재활용 포인트 계산표
    rng = streams[2]
    pet_n = rng.choice([5, 6, 8, 10])
    can_n = rng.choice([4, 6, 8])
    pet_pt = 20 if grade == 3 else 30
    can_pt = 10 if grade == 3 else 20
    total_pt = pet_n * pet_pt + can_n * can_pt

    # 미션 4: 주민 인터뷰 대화 (문제 원인 파악)
    dialog_fig = {
        "kind": "dialogue",
        "names": ["지킴이", "마을 주민"],
        "emojis": ["🧒", "👩"],
        "texts": [
            f"{worst_area}에 쓰레기가 가장 많이 쌓이는 까닭은 무엇일까요?",
            "분리배출함이 멀리 있어서 산책하다가 빈 병을 그냥 두고 가는 경우가 많아요.",
        ],
        "hide": [],
    }

    blocks = [
        Block(
            type="reading",
            title="🌿 모험 시작: 우리 동네 환경 지킴이 조사단",
            body=(
                "우리 반 환경 지킴이 모둠은 깨끗한 동네를 만들기 위해 현장 조사에 나섰습니다. "
                "동네 지도로 활동 거리를 확인하고, 구역별 쓰레기 수거량 그래프와 재활용 포인트, "
                "마을 주민 인터뷰를 정리해 동네를 바꿀 **환경 캠페인 제안서**를 완성해 보세요!"
            ),
        ),
        Block(type="section", title="미션 1 · [사회] 동네 지도에서 정화 활동 거리 확인"),
        Block(
            type="short_answer",
            body=f"동네 지도에서 **학교**에서 **공원**까지 격자 선을 따라 가장 짧게 이동하면 실제 거리는 몇 m인가요? (한 칸 = {scale_m} m)",
            figure=map_fig,
            answer=f"{park_dist} m",
            solution=f"학교에서 공원까지 모두 {park_cells}칸이므로 {park_cells} × {scale_m} = {park_dist} m입니다.",
            lines=1,
        ),
        Block(type="section", title="미션 2 · [과학·사회] 쓰레기 수거량 그래프 분석하기"),
        _choice(
            "우리 모둠이 네 구역에서 주운 쓰레기 양을 나타낸 막대그래프입니다. 환경 정화가 **가장 시급한 구역**은 어디인가요?",
            worst_area,
            [a for a in areas if a != worst_area],
            f"{worst_area}에서 쓰레기가 {worst_kg} kg으로 가장 많이 나왔으므로 가장 먼저 정화가 필요해요.",
            streams[1],
            figure={"kind": "bar_chart", "title": "구역별 쓰레기 수거량", "labels": areas, "values": trash, "unit": "kg"},
        ),
        Block(type="section", title="미션 3 · [수학] 재활용 실천 포인트 계산하기"),
        Block(
            type="table",
            title="재활용 수거 포인트 기준표",
            rows=[
                ["재활용품", "1개당 포인트", "우리 모둠 수거량"],
                ["투명 페트병", f"{pet_pt}점", f"{pet_n}개"],
                ["알루미늄 캔", f"{can_pt}점", f"{can_n}개"],
            ],
        ),
        Block(
            type="short_answer",
            body="우리 모둠이 모은 투명 페트병과 알루미늄 캔으로 얻을 수 있는 **재활용 포인트는 모두 몇 점**인가요?",
            answer=f"{total_pt}점",
            solution=f"페트병 {pet_pt} × {pet_n} = {pet_pt * pet_n}점, 캔 {can_pt} × {can_n} = {can_pt * can_n}점이므로 모두 {total_pt}점입니다.",
            lines=2,
        ),
        Block(type="section", title="미션 4 · [국어] 마을 주민 인터뷰에서 원인 찾기"),
        _choice(
            "마을 주민과의 대화를 읽고, 쓰레기가 많이 쌓이는 **가장 직접적인 원인**으로 알맞은 것을 고르세요.",
            "분리배출함이 멀리 있어 빈 병을 그대로 두고 가는 경우가 많다.",
            [
                "동네에 산책하는 사람이 전혀 없다.",
                "학교에서 공원까지 거리가 너무 가깝다.",
                "재활용 포인트 제도가 없기 때문이다.",
            ],
            "주민이 '분리배출함이 멀리 있어서 빈 병을 그냥 두고 가는 경우가 많다'고 직접 이유를 말해 주었어요.",
            streams[3],
            figure=dialog_fig,
        ),
        Block(type="section", title="최종 미션 · [국어] 마을 환경 캠페인 제안서 쓰기"),
        Block(
            type="essay",
            body=(
                "조사한 단서(**① 쓰레기가 가장 많은 구역과 양, ② 주민 인터뷰에서 찾은 원인, ③ 우리가 모은 재활용 포인트와 실천 제안**)를 "
                "담아 마을 신문에 실을 환경 보호 제안서(3~4문장)를 작성하세요."
            ),
            answer=f"예시 답안: 조사 결과 '{worst_area}'에서 쓰레기가 {worst_kg} kg으로 가장 많이 나왔습니다. 분리배출함이 멀어 생기는 문제이므로 {worst_area} 근처에 분리배출함을 늘릴 것을 제안합니다. 우리 모둠도 재활용 포인트 {total_pt}점을 모으며 깨끗한 마을 만들기에 앞장서겠습니다.",
            solution="조사 수치, 원인, 구체적인 해결 제안이 모두 연결되어 있는지 확인하세요.",
            lines=4,
        ),
        Block(
            type="reflection",
            title="스스로 점검하기",
            items=[
                "지도와 수거량 그래프, 인터뷰 대화에서 핵심 단서를 찾았어요.",
                "재활용 포인트 계산을 정확하게 마쳤어요.",
                "조사한 근거를 바탕으로 실천 가능한 환경 제안서를 썼어요.",
            ],
        ),
    ]
    return (
        "🌿 우리 동네 환경 지킴이 · 융합 미션",
        ["지도·그래프·표·인터뷰 단서를 연결해 우리 동네 환경 문제 해결 제안서를 쓸 수 있어요."],
        blocks,
    )


_BUILDERS = {
    "island": _mission_island,
    "park": _mission_park,
    "space": _mission_space,
    "festival": _mission_festival,
    "eco": _mission_eco,
}


def make(
    mission_id_or_name: str,
    grade: int = 4,
    difficulty: str = "보통",
    mode: str = MODES[0],
    *,
    seed: int | None = None,
    design: dict | None = None,
    seeds: tuple[int, ...] | None = None,
) -> dict[str, Worksheet]:
    """스토리 기반 융합 미션 학습지(한 장 / 난이도별 세 장 / A·B형 두 장)를 만든다."""
    mid = id_of(mission_id_or_name)
    if mid == "custom":
        design = validate_design(**(design or {}))
        valid_grades = GRADES
        subj_label = " · ".join(dict.fromkeys([*(SUBJECT[a] for a in design["activities"]), "수학", "국어"]))
    else:
        _, _name, valid_grades, subj_label, _desc = MISSION_BY_ID[mid]
    if grade not in valid_grades or difficulty not in LEVELS or mode not in MODES:
        raise ValueError("학년과 미션 조건을 다시 확인해 주세요.")
    rng = Random(seed)
    if seeds is None:
        seeds = new_seeds(rng)

    if mode == MODES[2]:
        specs = [("A형", difficulty), ("B형", difficulty)]
    elif mode == MODES[1]:
        specs = [(lv, lv) for lv in LEVELS]
    else:
        specs = [("미션", difficulty)]

    sheets: dict[str, Worksheet] = {}
    for i, (label, lv) in enumerate(specs):
        streams = [Random(value * 3 + i) for value in seeds]
        if mid == "custom":
            title, goals, blocks = _family(grade, lv, streams, **design)
        else:
            title, goals, blocks = _BUILDERS[mid](grade, lv, streams)
        for block in blocks:
            if block.figure.get("kind") in ("bar_chart", "line_chart"):
                if grade == 3:
                    block.figure = normalize({**block.figure, "kind": "pictograph", "emoji": "⭐"})
                    block.body = block.body.replace("막대그래프", "그림그래프")
                else:
                    block.figure["show_values"] = True
        full_title = title if label == "미션" else f"{title} ({label})"
        sheets[label] = Worksheet(
            kind="inquiry",
            subject=subj_label,
            unit=f"{grade}학년 융합 프로젝트",
            lesson="융합 미션",
            title=full_title,
            goals=goals,
            blocks=blocks,
        )
    return sheets


def new_seeds(rng=None):
    """단서별로 따로 뽑아, 한 단서를 바꿔도 나머지는 그대로 재현한다."""
    rng = rng or Random()
    return tuple(rng.getrandbits(64) for _ in ACTIVITIES)


def suggestions(theme):
    for words, place, item in (
        (("공룡", "화석", "박물관"), "박물관", "탐험 수첩"),
        (("야구", "축구", "운동"), "경기장", "응원 깃발"),
        (("바다", "해변"), "해변", "모래 삽"),
        (("우주", "별자리"), "천문대", "별자리 지도"),
        (("동물", "사파리"), "동물원", "동물 카드"),
        (("놀이공원", "놀이동산"), "놀이공원", "간식"),
        (("도서관", "책"), "도서관", "책갈피"),
        (("캠핑", "숲", "산책"), "숲 입구", "물병"),
    ):
        if any(word in theme for word in words):
            return place, item
    return "공원", "간식"


def validate_design(theme="주말 가족 나들이", activities=ACTIVITIES, count=5, people=3,
                    destination="공원", supply="간식"):
    activities = tuple(activities)
    if not 2 <= len(activities) <= 4 or len(set(activities)) != len(activities) or not set(activities) <= set(ACTIVITIES):
        raise ValueError("함께 풀 활동을 두 가지 이상 골라 주세요.")
    if type(count) is not int or not len(activities)+1 <= count <= min(12, 3*len(activities)+1):
        raise ValueError("활동마다 1~3문제와 마지막 가족 미션 한 문제를 넣어 주세요.")
    if type(people) is not int or not 2 <= people <= 6:
        raise ValueError("참여 인원은 2~6명 중에서 골라 주세요.")
    for text, limit in ((theme, 32), (destination, 8), (supply, 12)):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= limit or any(c in text for c in "[]*\n\r"):
            raise ValueError("주제와 장소, 준비물을 짧게 입력해 주세요. 대괄호와 별표는 빼 주세요.")
    if destination.strip() in ("출발점", "쉼터"):
        raise ValueError("목적지는 지도에 있는 출발점, 쉼터와 다른 이름으로 적어 주세요.")
    return dict(theme=theme.strip(), activities=activities, count=count, people=people,
                destination=destination.strip(), supply=supply.strip())


def _family(grade, difficulty, streams, *, theme, activities, count, people, destination, supply):
    """가족 활동별 자료를 한 번 계산하고 질문과 마지막 판단에 같은 값을 쓴다."""
    level = LEVELS.index(difficulty)
    blocks = [Block(type="reading", title=f"오늘의 도전 · {theme}",
                    body=f"우리 가족 {people}명이 ‘{theme}’ 계획을 세웠어요. 목적지는 ‘{destination}’입니다. "
                         "단서를 하나씩 찾아보고 이대로 떠나도 될지 가족에게 알려 주세요.")]
    checks = []
    for i, task in enumerate(activities):
        rng = streams[i]
        n = 1 + (count - 2 - i) // len(activities)
        blocks.append(Block(type="section", title=f"미션 {i+1} · {task}"))
        questions = []

        def ask(body, answer, why, fig=None):
            questions.append(Block(type="short_answer", body=body, answer=answer, solution=why, figure=fig or {}))

        if task == "지도와 거리":
            scale = (10, 50, 100)[level]
            fig, positions, distances = _place_grid(
                rng, [("🏠", "출발점"), ("📍", destination), ("🌳", "쉼터")], scale_m=scale)
            cells = distances[0]
            dist = cells*scale
            y, x = positions[0]
            r, c = positions[1]
            ask(f"출발점에서 ‘{destination}’까지 가로와 세로로만 움직여요. 가장 짧은 거리는 몇 m인가요?",
                f"{dist} m", f"가로 {abs(x-c)}칸, 세로 {abs(y-r)}칸이므로 {cells} × {scale} = {dist} m입니다.", fig)
            ask("같은 길로 출발점까지 돌아오면 오가는 거리는 모두 몇 m인가요?",
                f"{2*dist} m", f"갈 때와 올 때의 거리를 더해요. {dist} + {dist} = {2*dist} m")
            sy, sx = positions[2]
            via = (distances[1]+abs(sy-r)+abs(sx-c))*scale
            ask(f"출발점에서 쉼터를 거쳐 ‘{destination}’까지 가는 가장 짧은 거리는 몇 m인가요?",
                f"{via} m", f"쉼터까지 {distances[1]*scale} m에 남은 {via-distances[1]*scale} m를 더해요.")
            checks.append((f"가는 길의 가장 짧은 거리가 {4*scale} m를 넘지 않기", dist <= 4*scale, f"편도 {dist} m"))
        elif task == "준비물과 예산":
            price = rng.choice(((100, 200, 300), (300, 400, 500, 600), (350, 450, 550, 650))[level])
            total = people*price
            budget = total + rng.choice([100, 200, 400, 500])
            blocks.append(Block(type="table", title=f"{theme} 준비 비용", rows=[
                ["준비물", "한 개 가격", "참여 인원", "쓸 수 있는 돈"],
                [supply, f"{price}원", f"{people}명", f"{budget}원"]]))
            ask(f"가족 수에 맞춰 ‘{supply}’ 한 개씩을 사면 몇 원이 남나요?", f"{budget-total}원",
                f"{price} × {people} = {total}원, {budget} − {total} = {budget-total}원입니다.")
            ask("한 사람당 100원씩 할인받으면 모두 얼마를 내나요?", f"{total-100*people}원",
                f"한 개에 {price-100}원씩 {people}개를 사요.")
            ask("할인 없이 한 개를 더 사려면 처음 예산에 얼마를 더 보태야 할까요? 충분하면 0원이라고 쓰세요.",
                f"{max(0,total+price-budget)}원", f"한 개 더 사면 {total+price}원이에요. 처음 예산 {budget}원과 비교해요.")
            checks.append(("한 개씩 사고 적어도 300원 남기기", budget-total >= 300, f"남은 돈 {budget-total}원"))
        elif task == "날씨 관찰":
            temp = rng.randrange(16, 31, (5, 2, 1)[level])
            delta = rng.randint(2, 6)
            ask(f"‘{destination}’에서 오전에 잰 기온입니다. 몇 °C인가요?", f"{temp} °C",
                f"온도계의 기둥 끝이 {temp} °C 눈금에 있어요.",
                {"kind":"thermometer", "min":0, "max":40, "step":10, "value":temp, "show_reading":False})
            ask(f"낮에는 오전보다 {delta} °C 올랐어요. 낮 기온은 몇 °C인가요?", f"{temp+delta} °C",
                f"오전 기온에 오른 만큼 더해요. {temp} + {delta} = {temp+delta}")
            ask("저녁에는 낮보다 3 °C 낮아졌어요. 저녁 기온은 몇 °C인가요?", f"{temp+delta-3} °C",
                f"낮 기온에서 3을 빼요. {temp+delta} − 3 = {temp+delta-3}")
            checks.append(("오전 기온이 25 °C를 넘지 않기", temp <= 25, f"오전 기온 {temp} °C"))
        else:
            from .subjects import _NUMBERS
            hour = rng.choice([8, 9, 10, 11])
            duration = rng.choice([1, 2] if hour < 11 else [1])
            ask(f"‘{destination}’의 안내문을 읽어 보세요. “We open at {_NUMBERS[hour]}.” 오전 몇 시에 문을 여나요?",
                f"오전 {hour}시", f"open은 ‘문을 열다’라는 뜻이에요. {_NUMBERS[hour]} = {hour}이므로 오전 {hour}시에 열어요.")
            ask(f"문을 연 뒤 {duration}시간 후에 체험이 시작돼요. 몇 시인가요?",
                f"{hour+duration}시", f"문을 여는 {hour}시에서 {duration}시간 뒤를 찾아요.")
            ask("체험 시작 30분 전에 모이려면 몇 시 몇 분에 만나야 하나요?",
                f"{hour+duration-1}시 30분", f"{hour+duration}시보다 30분 이른 시각을 구해요.")
            checks.append(("늦어도 오전 9시에 문 열기", hour <= 9, f"문 여는 시각 오전 {hour}시"))
        blocks.extend(questions[:n])
    failed = [rule for rule, ok, _ in checks if not ok]
    verdict = "계획을 바꿔요." if failed else "그대로 진행해요."
    details = ", ".join(value for _, _, value in checks)
    reason = "지키지 못한 조건은 ‘" + "’, ‘".join(failed) + "’입니다." if failed else "모든 조건이 맞아요."
    blocks.extend([
        Block(type="section", title="마지막 미션 · 우리 가족의 결정"),
        Block(type="table", title="우리 가족이 정한 조건", rows=[["활동", "지킬 조건"]] +
              [[a, rule] for a, (rule, _, _) in zip(activities, checks)]),
        Block(type="essay", body=f"‘{theme}’ 계획을 그대로 진행할까요? 조건을 하나라도 못 지키면 계획을 바꿔야 해요. "
              "앞에서 찾은 단서를 조건마다 하나씩 넣어 가족에게 설명하세요.",
              answer=f"예시 답안: {verdict} {details}. {reason}",
              solution="각 조건에 맞는지 하나씩 비교하고, 결정을 내린 까닭을 함께 확인해요.", lines=len(checks)+1),
    ])
    return f"{theme} · 가족 융합 미션", ["여러 단서를 모아 우리 가족의 계획을 결정해요."], blocks


def linked_questions(ws, topic, picked):
    """같은 자료를 쓰는 질문들을 미션 단위로 묶는다. 마지막 글쓰기는 자동으로 따라간다."""
    groups = {}
    group = -1
    for b in ws.blocks:
        if b.type == "section":
            group += 1
        elif b.type in QUESTION_TYPES and b.type != "essay":
            groups[len(groups)+1] = group
    if id_of(topic) == "island" and 3 in groups:
        groups[3] = 1  # 물통 측정과 식수 계산
    if id_of(topic) == "eco" and 4 in groups:
        groups[4] = 1  # 조사 구역과 주민 인터뷰
    if not picked or not set(picked) <= groups.keys():
        raise ValueError("바꿀 단서의 문제 번호를 골라 주세요.")
    selected = {groups[q] for q in picked}
    return selected, [q for q in groups if groups[q] in selected]


def replace_clues(ws, picked, *, topic, grade, difficulty, mode, active, seeds, design=None):
    """원래 단서를 재현해 달라진 칸만 교체한다. 다른 장과 부모가 고친 칸을 보호한다."""
    def build(values):
        return make(topic, grade, difficulty, mode, seeds=values, design=design)[active]

    original = build(seeds)
    if [b.type for b in original.blocks] != [b.type for b in ws.blocks]:
        raise ValueError("문제 구성이 달라졌어요. 직접 편집한 미션은 단서를 자동으로 바꿀 수 없어요.")
    selected, _ = linked_questions(original, topic, picked)
    questions = [i for i, b in enumerate(original.blocks) if b.type in QUESTION_TYPES]
    changed = list(seeds)
    rng = Random()
    for group in selected:
        targets = [questions[q-1] for q in picked if group in linked_questions(original, topic, [q])[0]]
        for _ in range(32):
            changed[group] = rng.getrandbits(64)
            updated = build(changed)
            if any(updated.blocks[i] != original.blocks[i] for i in targets):
                break
        else:
            raise ValueError("이 조건에서 다른 단서를 찾지 못했어요. 다른 문제를 골라 주세요.")
    out = ws.model_copy(deep=True)
    for i, (before, after) in enumerate(zip(original.blocks, updated.blocks)):
        if before != after:
            if ws.blocks[i] != before:
                raise ValueError("직접 고친 내용이 있어 그대로 두었어요. 편집한 내용을 확인해 주세요.")
            out.blocks[i] = after
    return out, tuple(changed)
