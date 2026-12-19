# 3단계 상세 계획: 그림 종류 늘리기 (과학·사회·국어·영어)

> **실행하는 AI에게:** superpowers:executing-plans(이 대화에서 직접) 또는 superpowers:subagent-driven-development(할 일마다 새 AI)를 쓴다. 할 일은 체크 상자(`- [ ]`)로 표시한다. 할 일마다 시험을 먼저 쓰고 실패를 확인한 뒤 구현한다(superpowers:test-driven-development).
> 상위 문서: `docs/superpowers/plans/2026-12-19-hanjang-worksheet-quality-roadmap.md`의 '3단계'. 이 문서는 그 범위를 실제로 만들 수 있게 바꾼 것이다. 로드맵과 다른 점은 아래 '로드맵과 달라진 결정'에 모았다.

**목표:** 지금 도식 12종은 수학 위주이고, 나머지 과목은 이모지 그림 카드뿐이다. 과학(온도계·눈금실린더·저울·전기 회로·순환), 사회(방위표·격자 지도·연표), 국어·영어(말풍선 대화·만화 칸) 그림 10종을 프로그램이 정확히 그리게 해서, 이 과목들에서도 문항에 맞는 그림이 문항 안에 들어가게 한다.

**구조 방향:** 2단계와 같다. AI는 `diagram_json`·`figure_json`에 *무엇을 그릴지*(종류와 값)만 고르고, `diagrams.normalize`가 값을 안전한 범위로 바로잡은 뒤 `_draw_<kind>`가 흑백 SVG를 그린다. 정답과 이어지는 판단(전구가 켜지는지, 저울이 어느 쪽으로 기우는지)은 가능한 한 프로그램이 정한다.

**기술:** Python 3.12, Pydantic, Jinja2, 흑백 SVG, Streamlit(편집 화면), `unittest`, 크롬 헤드리스(화면 확인).

**시작 상태:** `dev` 갈래 `d587572`(2단계 커밋). 자동 검사 187개 통과. 점검용 키(`GEMINI_API_KEY_AUDIT`)는 아직 없다.

---

## 0. 조사에서 확인한 사실 (계획의 근거)

| 사실 | 위치 | 계획에 주는 영향 |
|---|---|---|
| 편집 화면은 값이 *평평할 때만* 칸을 만든다: 고르기(`CHOICES`), 켜고 끄기(bool), 숫자(int), 쉼표 목록(list), 글(str) | `app._diagram_editor` (495줄 부근) | 로드맵의 `{emoji, label}` 같은 중첩 목록을 쓰지 않는다. `scene`처럼 **같은 길이의 평평한 목록 여러 개**(emojis·labels…)로 받는다. |
| 쉼표 목록 칸은 쉼표로 나눈다 | 같은 곳 | 대화·만화 글, 연표 사건처럼 쉼표가 들어갈 수 있는 글은 **줄마다 하나씩 쓰는 칸**이 필요하다 → `diagrams.MULTILINE` |
| `PARAM_LABELS`는 값 이름 하나에 이름표 하나다. `show_value`는 '각도 숫자 보이기'로 이미 쓰인다 | `diagrams.py` 68줄 | 새 종류는 이름이 겹치지 않게 `show_reading`, `hide` 같은 새 값 이름을 쓴다. |
| **단일과목 '문제 해결 탐구'(inquiry)는 활동 설계 JSON을 거치며, 그 문항 형식에 그림 칸이 없다**(자료는 reading·table뿐) | `activity.py` 29~41줄, `to_worksheet` | 완료 기준의 대상 10개 중 E09(사회)·E13(과학)·E17(국어) 3개가 inquiry다. 이 경로에 `figure_json`을 넣지 않으면 그 3개는 그림 비율이 오를 수 없다 → 할 일 3-6 |
| `'위 대화'`를 가리키는 문항은 reading·text·quote 블록이 없으면 '자료 없음'으로 걸린다 | `verify._SOURCES`, `missing_sources` | 말풍선 대화·만화 그림도 '대화' 자료로 인정해야 한다 → 할 일 3-4 |
| 영어 답 노출 검사는 그림의 `labels`만 본다 | `verify.answer_shown` | 대화·만화의 글(`texts`), 이름(`names`), 연표 사건(`events`)도 보게 넓힌다. 가린(`hide`) 칸의 글은 보이지 않으므로 빼고 센다. |
| 그림을 가리키는 낱말 목록이 수학 그림 위주다 | `llm._FIGURE_REF`, `_ABOVE_FIGURE`, `review_worksheet`의 `about_figure`, `verify._SOURCES` | 새 그림 이름(온도계·눈금실린더·저울·회로·방위표·지도·연표·말풍선·만화)을 넣는다 → 할 일 3-5 |
| 생성 지시 세 곳은 "수·도형·측정·자료를 다루는 내용이면 도식을 1~3개" | `llm.py` 1033·1118·1288줄 부근 | 과목별로 어떤 그림을 쓸지 한 문장을 더한다. 그림 개수 규칙(1~3개)은 4단계에서 측정하고 정하므로 바꾸지 않는다. |

## 로드맵과 달라진 결정

1. **값 모양:** 중첩 목록 대신 평평한 목록 여러 개를 쓴다(예: `balance`는 `left: [...]` 대신 `left_emoji, left_count`). 이유는 위 표 첫 줄과 같다.
2. **대화·만화의 '가리기':** 숨긴 말풍선은 □ 대신 **빈 말풍선**으로 그린다. "빈 말풍선에 알맞은 말을 쓰세요"처럼 학생이 그 안에 쓰기 때문이다. 나머지 종류는 로드맵대로 □를 그린다.
3. **전기 회로:** 직렬만 그린다. 병렬은 배치가 복잡해서 뺀다. 다시 측정해 필요하면 따로 추가한다.
4. **새 할 일 3-6:** 탐구형 설계 경로에 문항 그림 칸을 추가한다. 로드맵에는 없었다.
5. **그림이 정답 숫자를 보여 주는 경우:** 온도계·눈금실린더에 '읽은 값 보이기'가 켜져 있고 문항 정답이 그 값과 같으면 `figure_issues`가 지적한다. 로드맵에는 없었다.

## 전체 규칙 (이 단계 모든 할 일)

- AI는 JSON 값만 준다. HTML·CSS·색·크기 값을 AI가 만들게 하지 않는다. 그림 색은 기존 `INK`·`SHADE`만 쓴다(흑백 인쇄).
- SVG 안의 모든 글자는 `_text`(escape)로, 이모지는 `_emoji`로 넣는다. 사용자·AI 글을 f-string으로 SVG에 직접 넣지 않는다.
- `normalize`는 어떤 값을 받아도 예외를 내지 않는다. 그릴 수 없으면 `{}`를 돌려준다(그림 없이 문항만 나온다).
- 저장 형식은 바뀌지 않는다(`figure`·`diagram`은 이미 dict). `FORMAT_VERSION`은 5 그대로다. 새 종류가 든 파일을 v1.6.1 인터넷판에서 열면 그 그림만 빠진다 — `CHANGELOG`에 적는다.
- 시험 명령: 프로젝트 폴더에서 `.venv/bin/python -m unittest discover -s tests`. 한 파일만: `-p test_diagram_kinds.py`.
- 커밋은 사용자가 승인한 범위에서만 한다. 할 일마다 커밋할지, 단계 끝에 한 번 할지는 실행 전에 사용자에게 묻는다.

## 위험한 경우 (시험으로 꼭 막을 것)

1. **글자에 꺾쇠·따옴표**: `names`·`texts`·`events`·`labels`·`scale_label`에 `<script>`·`"`·`&`가 들어가도 SVG가 깨지지 않고 글자로만 보인다.
2. **목록 길이가 서로 다름**: `emojis` 3개, `labels` 1개처럼 짝이 맞지 않아도 예외 없이 짧은 쪽에 맞추거나 빈 글자로 채운다(종류별 규칙은 아래 표).
3. **범위 밖 숫자**: 온도 `value`가 `max`보다 크면 `max`로, 격자 위치가 칸 밖이면 그 장소를 뺀다.
4. **가린 글이 답 노출 검사에 섞임**: 빈 말풍선의 원래 글은 '보이는 글'로 세지 않는다.
5. **예전 그림**: 기존 12종의 SVG 출력이 바뀌지 않는다(기존 시험과 `examples/sample.json` 렌더 결과로 확인).

---

## 새 종류 10가지 — 받는 값과 그리는 규칙

`기본값`은 `KINDS`의 세 번째 칸이 되며 편집 화면의 칸 순서이기도 하다. 목록 값의 "쉼표"는 편집 화면에서 쉼표로 나누는 칸, "줄마다"는 `MULTILINE`(한 줄에 하나) 칸이다.

### 과학

| kind (이름) | 기본값 | 정리 규칙 (`normalize`) | 그리기 | 배치 |
|---|---|---|---|---|
| `thermometer` (온도계) | `{"min": 0, "max": 40, "step": 10, "value": 25, "unit": "°C", "show_reading": False}` | `min` -50~100, `max`는 `min`+5~`min`+150, `step`은 (max-min)/20 이상이며 (max-min)을 나누어떨어지게 맞춘다(안 되면 (max-min)/4), `value`는 min~max로 자름, `unit` 4자 | 세로 유리관 + 아래 구, 큰 눈금(step)에 숫자, 작은 눈금은 step/5(정수일 때만), 액체 기둥은 `SHADE` 채움. `show_reading`이 꺼지면 기둥 끝 옆에 □, 켜지면 `25 °C` | side |
| `cylinder` (눈금실린더) | `{"max": 100, "step": 10, "value": 60, "unit": "mL", "show_reading": False}` | `max` 10~1000, `step`은 max를 나누어떨어지게(안 되면 max/10), `value` 0~max, `unit` 4자 | 세로 원통 + 받침, 큰 눈금 숫자, 액체 윗면은 **오목한 곡선**(눈높이에서 읽기 지도용), 채움 `SHADE`. 가리기는 온도계와 같음 | side |
| `balance` (저울) | `{"left_emoji": "🍎", "left_count": 2, "left_label": "", "right_emoji": "🍐", "right_count": 1, "right_label": "", "tilt": "even"}` | 이모지는 `_is_emoji`가 아니면 기본값, 개수 0~8, 이름표 8자, `tilt`는 `left`·`right`·`even`만 | 받침 기둥 + 가로대 + 양쪽 접시. `tilt=left`면 왼쪽 접시가 아래(가로대 약 8° 기울기). 접시 위에 이모지를 개수만큼, 접시 아래 이름표 | below |
| `circuit` (전기 회로) | `{"parts": ["battery", "switch_on", "bulb"], "show_light": False}` | `parts`는 `battery`·`bulb`·`switch_on`·`switch_off`만, 2~5개, **전지가 하나도 없으면 `{}`**. 한국어 이름표(`전지`·`전구`·`닫힌 스위치`·`열린 스위치`)도 받아 바꾼다 | 직사각형 고리 도선 위에 부품을 차례로 놓는다. 전지는 긴 선·짧은 선 기호, 전구는 둥근 유리 + 필라멘트, 스위치는 열림·닫힘 칼날. `show_light`가 켜져 있고 **열린 스위치가 없을 때만** 전구에 빛줄기를 그린다(켜지는지는 프로그램이 정함) | below |
| `cycle` (순환·차례) | `{"labels": ["알", "애벌레", "번데기", "어른벌레"], "emojis": ["🥚", "🐛", "", "🦋"], "loop": True, "hide": []}` | `labels` 2~6개·12자, `emojis`는 짧으면 빈 칸으로 채우고 이모지가 아닌 칸은 비움, `hide`는 1부터의 차례 번호(범위 밖은 버림) | `loop`가 켜지면 원 둘레에 단계를 놓고 시계 방향 화살표, 꺼지면 왼쪽→오른쪽 한 줄 화살표. 칸마다 이모지(있으면) + 이름. 가린 칸의 이름은 □ | below |

### 사회

| kind (이름) | 기본값 | 정리 규칙 | 그리기 | 배치 |
|---|---|---|---|---|
| `compass` (방위표) | `{"directions": 4, "hide": []}` | `directions`는 4·8만, `hide`는 `북 동 남 서 북동 북서 남동 남서` 중 그림에 있는 것만 | 십자(8방위면 대각선 짧게) 화살표, 북쪽 화살촉만 검게. 가린 방위는 □ | side |
| `map_grid` (격자 지도) | `{"rows": 4, "cols": 5, "emojis": ["🏫", "🏥", "🏞️"], "labels": ["학교", "병원", "공원"], "at_rows": [1, 3, 4], "at_cols": [2, 4, 1], "compass": True, "scale_label": ""}` | `rows`·`cols` 2~8, 장소는 최대 8개이며 `emojis`·`labels`·`at_rows`·`at_cols`를 짝지어 **넷 다 있고 칸 안인 것만** 남김(같은 칸 두 번째는 버림), `scale_label` 14자 | 가는 선 격자, 위쪽에 열 번호 1, 2, 3…, 왼쪽에 줄 이름 가, 나, 다…. 칸 가운데 이모지 + 아래 작은 이름. `compass`면 오른쪽 위 작은 북쪽 화살표, `scale_label`이 있으면 아래 막대자와 글 | below |
| `timeline` (연표) | `{"events": ["훈민정음 창제", "임진왜란"], "whens": ["1443년", "1592년"], "hide": []}` | `events`(줄마다) 2~8개·16자, `whens`(쉼표) 10자, 짧은 쪽에 맞춤, `hide`는 차례 번호 | 가로 화살표 선 위에 같은 간격 눈금, 눈금 아래 `when`, 위에 사건(겹치지 않게 위·아래 번갈아). 가린 사건은 □. **차례는 받은 순서 그대로**이며 시대 순 검사는 하지 않는다 | below |

### 국어·영어

| kind (이름) | 기본값 | 정리 규칙 | 그리기 | 배치 |
|---|---|---|---|---|
| `dialogue` (말풍선 대화) | `{"emojis": ["🧒", "👧"], "names": ["민수", "지아"], "texts": ["안녕? 어디 가?", "도서관에 가."], "hide": []}` | `texts`(줄마다) 1~4개·60자 기준으로 줄 수 결정, `emojis`·`names`는 짧으면 빈 칸(이모지가 아니면 🙂), 이름 8자, `hide`는 차례 번호 | 줄마다 한 사람: 인물 이모지 + 이름, 옆에 둥근 말풍선과 꼬리. 홀수 줄은 왼쪽 인물, 짝수 줄은 오른쪽 인물. 글은 `_wrap`으로 말풍선 너비에 맞춰 최대 3줄. 가린 말풍선은 **빈 말풍선**(글 없음, 쓰기 공간) | below |
| `comic` (만화 칸) | `{"emojis": ["🧒", "🐶", "🧒🐶"], "texts": ["강아지야!", "멍멍!", "같이 놀자."], "hide": []}` | 칸 2~4개(`emojis`와 `texts` 중 긴 쪽 기준, 4개까지), 칸 이모지는 이모지 글자 1~3개만(아니면 빈 칸), 글 40자, `hide`는 칸 번호 | 가로 한 줄 네모 칸, 칸 위쪽 말풍선(글 최대 3줄), 아래쪽 큰 이모지, 칸 왼쪽 위 작은 칸 번호(1, 2, 3…). 가린 칸은 빈 말풍선 | below |

### 편집 화면 이름표 (`PARAM_LABELS`에 더할 것)

`min` 가장 낮은 눈금, `max` 가장 높은 눈금, `value` 눈금 값, `show_reading` 읽은 값 보이기 (끄면 □), `left_emoji` 왼쪽 접시 그림, `left_count` 왼쪽 개수, `left_label` 왼쪽 이름, `right_emoji`·`right_count`·`right_label`(오른쪽), `tilt` 기울기, `parts` 부품 (쉼표로, 차례대로), `show_light` 켜지는 전구 빛 보이기, `loop` 돌아오는 순환, `hide` □로 가릴 번호 (쉼표로), `directions` 방위 수, `at_rows` 줄 번호 (쉼표로), `at_cols` 열 번호 (쉼표로), `compass` 방위표 넣기, `scale_label` 축척 글, `events` 사건 (한 줄에 하나), `whens` 때 (쉼표로), `names` 이름 (쉼표로), `texts` 말 (한 줄에 하나).

`CHOICES`에 더할 것: `tilt` {left: 왼쪽이 무거움, right: 오른쪽이 무거움, even: 수평}, `directions` {4: 4방위, 8: 8방위}, `parts` {battery: 전지, bulb: 전구, switch_on: 닫힌 스위치, switch_off: 열린 스위치}.

`SIDE_KINDS`에 더할 것: `thermometer`, `cylinder`, `compass`.

---

## 할 일 3-0: 공통 바탕 (줄바꿈·목록 고르기·편집 칸)

**파일:** 수정 `worksheet_maker/diagrams.py`, `app.py` / 시험 `tests/test_diagram_kinds.py`(새 파일), `tests/test_figure_editor.py`

**넘기는 것:**
- `diagrams.MULTILINE: frozenset[str]` — 줄마다 하나씩 쓰는 목록 값 이름(`texts`, `events`)
- `diagrams._wrap(s: str, width: float, max_lines: int = 3) -> list[str]` — 한글·전각은 1, 그 밖은 0.55로 세어 줄을 나눈다. 넘치면 마지막 줄 끝을 `…`로.
- `diagrams._choice_list(v, name: str) -> list[str]` — 목록 값을 `CHOICES[name]`의 값으로 바꾼다. 영어 값과 한국어 이름표 둘 다 받고, 모르는 값은 버린다.
- `diagrams._steps(v, n: int) -> list[int]` — `hide` 목록을 1~n의 겹치지 않는 정수로.

- [ ] **실패하는 시험**
  - `_wrap("안녕하세요 반갑습니다 오늘은 날씨가 좋네요", 8)`은 3줄 이하이고 각 줄의 너비가 8 이하
  - `_wrap("", 8) == []`, 아주 긴 글은 마지막 줄이 `…`로 끝남
  - `_choice_list(["전지", "bulb", "모름"], "parts") == ["battery", "bulb"]`
  - `_steps([2, "3", 9, 2, "x"], 4) == [2, 3]`
  - 편집 화면(AppTest): 대화 그림이 있는 문항을 열면 `texts` 칸이 **여러 줄 입력칸**(text_area)이고, "안녕, 친구야\n잘 가" 두 줄을 넣으면 `texts == ["안녕, 친구야", "잘 가"]`(쉼표에서 나뉘지 않음)
  - 편집 화면: 회로의 `parts` 칸에 `전지, 전구`가 한국어로 보이고, 그대로 저장하면 `["battery", "bulb"]`
- [ ] 구현
  - `diagrams.py`에 위 네 가지 추가
  - `app._diagram_editor`: `name in diagrams.MULTILINE`이면 `st.text_area`(줄로 나눔), 목록이면서 `name in CHOICES`면 칸에 `CHOICES` 이름표를 보여 준다. 값 되돌리기는 `normalize`가 `_choice_list`로 한다.
- [ ] 통과 확인 → (승인 범위에 따라) 커밋 `도식 공통 바탕: 줄바꿈·여러 줄 칸·목록 고르기`

## 공통 시험 묶음 (할 일 3-1~3-4에서 종류마다 같은 틀로)

`tests/test_diagram_kinds.py`에 종류 이름 목록을 받아 돌리는 시험을 두고, 종류를 만들 때마다 목록에 이름을 더한다.

- `render_svg({"kind": k})`(기본값)의 결과에 `<svg`가 있다
- `normalize`가 받은 값을 범위 안으로 바로잡는다(종류마다 범위 밖 값 하나씩)
- 글자 칸 전부에 `<script>alert(1)</script>"&`를 넣어도 SVG에 `<script`와 따옴표 원문이 없고 `&lt;script` 형태로 나온다
- 가리기를 켜면(`hide`·`show_reading: False`) 원래 글이 SVG에 없고 □(또는 빈 말풍선)가 있다
- `KINDS[k][2]`의 모든 값 이름이 `PARAM_LABELS`에 있다. 고르기 값은 `CHOICES`에 있다
- 이상한 값(`"엉망"`, 숫자 대신 글, 빈 목록)으로도 예외가 없다
- 그린 SVG가 XML로 읽힌다(`xml.etree.ElementTree.fromstring`) — 따옴표·꺾쇠로 SVG가 깨지지 않았는지 확인

## 할 일 3-1: 과학 측정 그림 (온도계·눈금실린더·저울)

**파일:** 수정 `worksheet_maker/diagrams.py`, `worksheet_maker/verify.py` / 시험 `tests/test_diagram_kinds.py`, `tests/test_question_figure.py`

- [ ] **실패하는 시험** (공통 묶음 + 아래)
  - 온도계 `min 0, max 40, value 55` → `value == 40`. `step 7` → 40을 나누어떨어지는 값으로 바뀜
  - 온도계 `show_reading: False`면 SVG에 `□`가 있고 `25 °C` 글은 없다. `True`면 `25` 글이 있다
  - 눈금실린더 액체 윗면이 곡선이다(`path`에 `Q` 또는 `C` 명령)
  - 저울 `tilt: "left"`면 왼쪽 접시의 y가 오른쪽보다 크다(SVG 좌표로 확인할 수 있게 접시에 `data-side` 대신 순서를 고정하고 좌표를 비교)
  - `figure_issues`: `figure`가 온도계(`value 25, show_reading: True`)인 단답형의 정답이 `25 °C`나 `25`면 "그림에 정답 숫자가 적혀 있어요" 지적. `show_reading: False`면 지적 없음
- [ ] 구현: `KINDS`·`PARAM_LABELS`·`CHOICES`·`SIDE_KINDS` 추가, `normalize` 분기, `_draw_thermometer`·`_draw_cylinder`·`_draw_balance`, `verify.figure_issues`에 측정 그림 검사
- [ ] 통과 확인 → 커밋 `과학 측정 그림: 온도계·눈금실린더·저울`

## 할 일 3-2: 과학 구조 그림 (전기 회로·순환)

- [ ] **실패하는 시험** (공통 묶음 + 아래)
  - `parts: ["bulb", "switch_on"]`(전지 없음) → `normalize == {}`
  - `parts: ["전지", "전구", "열린 스위치"]` → `["battery", "bulb", "switch_off"]`
  - `show_light: True` + 열린 스위치 → 빛줄기 없음, 닫힌 스위치만 → 빛줄기 있음(빛줄기에 정해진 표시 class, 예: `class="ray"`)
  - 순환 `loop: False`면 마지막 단계에서 첫 단계로 가는 화살표가 없다(화살표 개수 = 단계 수 − 1)
  - 순환 `labels` 4개, `emojis` 2개 → 그림이 그려지고 `emojis`가 빈 칸으로 채워진다
- [ ] 구현: `_draw_circuit`(부품 기호는 작은 보조 함수로 나눔), `_draw_cycle`
- [ ] 통과 확인 → 커밋 `과학 구조 그림: 전기 회로·순환`

## 할 일 3-3: 사회 그림 (방위표·격자 지도·연표)

- [ ] **실패하는 시험** (공통 묶음 + 아래)
  - 방위표 `directions: 4, hide: ["북동", "동"]` → `hide == ["동"]`
  - 격자 지도 `rows: 3`, 장소 `at_rows: [5]` → 그 장소는 빠진다. 같은 칸 두 장소 → 첫 장소만
  - 격자 지도 줄 이름이 `가`, `나`, `다`로 그려진다
  - 연표 `events` 3개·`whens` 2개 → 2개로 맞춘다. `hide: [1]`이면 첫 사건 글이 SVG에 없다
- [ ] 구현: `_draw_compass`, `_draw_map_grid`(작은 방위 화살표는 `_draw_compass`와 같은 보조 함수), `_draw_timeline`
- [ ] 통과 확인 → 커밋 `사회 그림: 방위표·격자 지도·연표`

## 할 일 3-4: 국어·영어 그림 (말풍선 대화·만화 칸)과 검사 연결

**파일:** 수정 `diagrams.py`, `verify.py` / 시험 `tests/test_diagram_kinds.py`, `tests/test_question_figure.py`

- [ ] **실패하는 시험** (공통 묶음 + 아래)
  - 대화 `texts` 5개 → 4개. 60자가 넘는 말은 말풍선 안 3줄로 줄고 `…`로 끝남
  - 대화 `hide: [2]` → 둘째 말이 SVG에 없고 말풍선 모양(path)은 그대로 4개 중 2번째도 있다
  - 만화 칸 이모지에 글자(`"abc"`)를 넣으면 그 칸 이모지는 비지만 칸은 그려진다
  - `missing_sources`: 대화 그림(diagram 블록 또는 문항 `figure`) 뒤의 "위 대화를 읽고"는 지적하지 않는다. 그림 카드(`scene`) 뒤의 "위 대화를 읽고"는 지금처럼 지적한다
  - `answer_shown`: 대화 `texts`에 `"I like apples."`가 보이고 빈칸 문항이 `[[apples]]`면 지적. 같은 말이 `hide`된 말풍선에만 있으면 지적하지 않는다
- [ ] 구현
  - `_draw_dialogue`, `_draw_comic`(말풍선 그리기는 공통 보조 함수 `_bubble(x, y, w, lines, tail)`)
  - `verify._TEXT_KINDS = frozenset({"dialogue", "comic"})` — 이 종류의 그림은 `missing_sources`에서 `"text"` 자료로도 센다(블록 그림이면 그 뒤 문항 모두, 문항 그림이면 그 문항만)
  - `answer_shown`의 '보이는 낱말' 모으기를 보조 함수 `_visible_words(spec)`로 묶고 `labels`·`names`·`texts`·`events`에서 가리지 않은 것만 센다
- [ ] 통과 확인 → 커밋 `국어·영어 그림: 말풍선 대화·만화 칸, 자료·답 노출 검사 연결`

## 할 일 3-5: AI 지시와 그림 가리키는 말

**파일:** 수정 `worksheet_maker/schema.py`, `worksheet_maker/llm.py`, `worksheet_maker/verify.py` / 시험 `tests/test_question_figure.py`(또는 새 `tests/test_diagram_prompts.py`)

- [ ] **실패하는 시험**
  - `schema.component_guide()`에 새 종류 10개의 kind 이름이 모두 있다(`diagrams.guide()`가 자동으로 넣는지 확인하는 시험)
  - 생성 지시 세 곳(단일과목·융합·머리말에서 새로 만들기)의 프롬프트 글에 `thermometer`·`map_grid`·`dialogue`가 들어간다. 프롬프트를 만드는 함수를 AI 호출 없이 불러 글만 확인한다(기존 `test_interest_prompt.py`의 방식)
  - `_attach_figures`: `[diagram(온도계), short_answer("위 온도계가 가리키는 온도는?")]` → 문항 안 그림으로 합쳐지고 글이 "다음 온도계가 …"로 바뀐다
  - `_attach_figures`: `[diagram(대화), short_answer("위 대화에서 민수가 한 말은?")]` → 합쳐진다
  - `missing_sources`: 앞에 그림 없이 "위 연표를 보고"·"위 지도에서" → 지적한다
- [ ] 구현
  - `schema.py` 33줄 diagram 설명: "수학 개념을 보여 주는 정확한 그림(…)" → 과학 측정·회로·순환, 사회 방위·지도·연표, 국어·영어 대화·만화를 덧붙인다
  - `llm.py` 생성 지시 세 곳: 기존 수학 문장 다음에 한 문장 — "과학 측정·실험이면 thermometer·cylinder·balance·circuit·cycle, 사회 위치·역사면 compass·map_grid·timeline, 국어·영어 대화·장면이면 dialogue·comic을 쓴다. 정답이 될 값·말·방위는 show_reading:false·hide로 가린다." 세 곳이 같은 문장이므로 상수 `_SUBJECT_FIGURE_RULE` 하나로 묶는다.
  - `_FIGURE_REF`·`_ABOVE_FIGURE`·`review_worksheet`의 `about_figure`·`verify._SOURCES` 그림 줄에 `온도계|눈금실린더|실린더|저울|회로|방위표|지도|연표|만화|말풍선`을 더한다. `대화`는 그림 줄에 넣지 않는다(`'대화'`는 글 자료 줄이 맡고, 할 일 3-4의 `_TEXT_KINDS`가 그림을 인정한다). 단, `_FIGURE_REF`에는 대화 그림을 옮기기 위해 `대화|말풍선`을 넣되 **바로 앞 블록이 `dialogue`·`comic` 그림일 때만** 대화로 인정한다.
- [ ] 통과 확인 → 커밋 `새 그림 종류를 생성·검토 지시에 연결`

## 할 일 3-6: 탐구형 설계에 문항 그림 칸

**파일:** 수정 `worksheet_maker/activity.py`, `worksheet_maker/partial_repair.py`(필요한 경우) / 시험 `tests/test_activity_design.py`, `tests/test_partial_repair.py`

- [ ] **실패하는 시험**
  - 활동 설계 응답 스키마의 문항 항목에 `figure_json`(문자열, 필수 — 그림이 없으면 빈 문자열)이 있다. 필수로 두는 이유: 선택 칸이면 가벼운 모델이 늘 비운다(`CLAUDE.md`의 '내용·정답 칸은 필수' 규칙과 같은 이유)
  - `to_worksheet`: 문항의 `figure_json`이 온도계면 그 문항 블록의 `figure["kind"] == "thermometer"`. `"엉망"`이면 `figure == {}`이고 학습지는 그대로 만들어진다(설계를 거절하지 않음)
  - 예전 설계 dict(`figure_json` 없음)도 그대로 변환된다(보관한 초안 재개 호환)
  - 부분 수정(`question_edits`)으로 문항 글만 고친 응답이 와도 원래 `figure_json`이 남는다
  - `activity.review_prompt`가 보여 주는 문항 줄에 그림 설계도가 들어간다(검토 AI가 그림-문항 불일치를 볼 수 있게)
- [ ] 구현: `build_prompt` 규칙에 "한 문항만 보는 그림은 그 문항의 figure_json에(형식은 아래 도식 형식)" 한 줄과 `diagrams.guide()`를 넣는다. 공동 자료(materials)에 그림을 넣는 것은 이번에 하지 않는다 — 자료 형식이 바뀌면 검토·수정 규칙이 함께 바뀌어 범위가 커진다.
- [ ] 통과 확인 → 커밋 `탐구형 설계 문항에 그림 칸 추가`

> 이 할 일은 프롬프트 길이를 늘린다(도식 형식 설명 약 30줄). 다시 측정할 때 탐구형의 생성 시간과 210초 예산 초과 여부를 따로 본다.

## 할 일 3-7: 예시·화면 확인·개발노트

- [ ] `examples/sample.json`에 새 종류 예시를 문항 그림으로 넣는다: 온도계(오른쪽), 전기 회로(아래), 격자 지도(아래), 말풍선 대화(빈 말풍선 하나, 아래). 2단계 때처럼 원래 들여쓰기를 지키며 글로 넣는다(`json.dump`로 다시 쓰지 않는다).
- [ ] 새 종류 10개를 모두 담은 확인용 학습지를 임시 파일로 만들어(커밋하지 않음) 기본·활동지형·시험지형 세 모양과 2단 평가지로 렌더링하고, 크롬 헤드리스로 A4 화면을 찍어 본다:
  `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --screenshot=<png> --window-size=900,1300 <html>`
  확인할 것: 글자가 그림 밖으로 넘치지 않음, 말풍선 글 줄바꿈, 오른쪽 그림(온도계·눈금실린더·방위표)이 2단에서 칸을 넘치지 않음, 흑백으로 구분됨(회색 면이 넓지 않음), 이모지가 흑백 글꼴로 나옴.
- [ ] 편집 화면에서 새 종류 하나씩 골라 값 칸이 나오고 미리보기가 바뀌는지 확인한다(AppTest + 필요하면 로컬 앱 실행).
- [ ] `CHANGELOG.md` '작업 중'에 선생님이 읽는 말로: 새 그림 10가지와 과목, 빈 말풍선 쓰기, 탐구형에서도 그림, **v1.6.1 인터넷판에서는 새 그림이 빠짐**.
- [ ] `CLAUDE.md`의 `diagrams.py` 설명 줄을 바꿀 초안을 채팅으로 보여 주고, 사용자가 확정하면 프로젝트 지침 수정 절차로 넣는다(직접 고치지 않음).
- [ ] 전체 시험 통과 → 마지막에 새 AI 한 명에게 3단계 전체 검토(superpowers:requesting-code-review)를 받고, 중요한 지적은 실패하는 시험부터 붙여 고친다.

## 할 일 3-8: 다시 측정 (관문, 점검용 키 필요)

- [ ] `.env`에 `GEMINI_API_KEY_AUDIT`가 있는지 값을 보지 않고 확인한다.
- [ ] 1단계 기준 측정을 아직 안 했다면 **먼저 `d587572`(2단계) 상태로 기준을 잰다.** 3단계 코드로만 재면 비교할 수 없다. 방법: 임시 작업 폴더(`git worktree add ../hanjang-phase2 d587572`)에서 `tools/run_eval.py --out eval_runs/phase2`.
- [ ] 3단계 코드로 `tools/run_eval.py --out eval_runs/phase3`.
- [ ] **관문:** E03·E06·E07·E09·E10·E13·E14·E16·E17·E18의 `figure_ratio` 평균이 phase2보다 높고, `program_issues` 평균이 늘지 않는다. 선생님 채점의 '그림-문항 일치' 평균이 phase2보다 낮지 않다.
- [ ] 결과를 `docs/quality-baseline.md`에 열로 추가한다. 관문을 못 넘으면 4단계로 가기 전에 원인(그림을 안 씀 / 잘못 씀 / 가리기를 안 함)을 결과 HTML에서 세어 보고 사용자와 다음 수를 정한다.

---

## 순서와 크기

```
3-0 공통 바탕 ─▶ 3-1 과학 측정 ─▶ 3-2 과학 구조 ─▶ 3-3 사회 ─▶ 3-4 국어·영어 ─▶ 3-5 AI 지시 ─▶ 3-6 탐구형 ─▶ 3-7 확인 ─▶ 3-8 측정
```

- 3-1~3-4는 서로 독립이라 순서를 바꿔도 된다. 3-5는 3-1~3-4의 kind 이름이 정해진 뒤에 한다.
- 키 없이 할 수 있는 것: 3-0~3-7 전부. 3-8만 키가 필요하다.
- 예상 크기: 2단계보다 크다. `diagrams.py`가 약 550줄에서 1,000줄 안팎으로 늘 것으로 본다. 너무 커지면 `diagrams_science.py` 같은 파일로 나누는 것을 3-7 검토 때 판단한다.

## 확인하지 못한 것

- 흑백 Noto Emoji 글꼴에 `🧪`·`🌡️`·`🏞️` 같은 이모지가 다 있는지(없으면 다른 글꼴로 컬러가 나올 수 있다). 3-7 화면 확인에서 본다.
- 가벼운 모델(3.5 Flash Lite)이 새 종류의 값 형식을 정확히 지키는지. 3-8 측정 전에는 모른다.
- 말풍선 글 줄바꿈 너비 계산(한글 1, 그 밖 0.55)이 실제 글꼴과 맞는지. 3-7에서 본다.
- 탐구형에 도식 형식 설명을 넣었을 때 생성 시간이 얼마나 늘어나는지.
