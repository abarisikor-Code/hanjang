# 한장 학습지 품질·그림·외관 개선 로드맵 (1~6단계)

> **실행하는 AI에게:** 단계별로 superpowers:executing-plans 또는 superpowers:subagent-driven-development를 쓴다. 할 일은 체크 상자(`- [ ]`)로 표시한다.
> 1·2단계는 바로 실행할 수 있게 자세히 적었다. 3~6단계는 앞 단계의 측정 결과에 따라 결정이 달라지므로, 그 단계를 시작할 때 이 문서의 '범위·결정·완료 기준'을 바탕으로 따로 상세 계획을 쓴다.

**목표:** 교사가 성취기준만 고르면 *문항에 맞는 그림이 문항 안에 들어간, 완성된 느낌의 A4 학습지*가 나오게 하고, 문제 품질을 숫자로 재며 개선한다.

**구조 방향:** AI는 계속 '구조와 선택'만 하고 그림은 프로그램이 그린다(정답과 이어진 그림은 숫자가 정확해야 하므로). 개선할 때마다 같은 시험 요청 20개로 품질을 재서, 규칙을 덧붙이는 대신 측정으로 판단한다.

**기술:** Python 3.12, Streamlit, Pydantic, Jinja2, 흑백 SVG(`diagrams.py`), Gemini(`google-genai`), `unittest`.

**근거(스펙):** 2026-12-19 대화의 구조 분석. 요지는 이 문서 0장에 옮겨 두었다. 별도 스펙 파일은 없다.

---

## 0. 왜 이렇게 하는가 (분석 요약)

| 문제 | 원인 | 이 로드맵의 대응 |
|---|---|---|
| 문항이 얕고 비슷하다 | 가벼운 모델 한 번이 흐름·문항·숫자·그림·정답을 한꺼번에 만든다 | 4단계: 설계도 → 문항 쓰기 두 단계 |
| 고치면 다른 데서 터진다 | 실수마다 규칙을 덧붙여 `CLAUDE.md` 301줄, `llm.py` 1,763줄 | 1단계: 측정 기준, 4단계: 규칙 정리 |
| 나아졌는지 모른다 | 자동 검사 124개는 프로그램 동작만 확인하고 품질은 재지 않는다. 예전 대량 점검 스크립트는 `tools/`에 남아 있지 않다 | 1단계 |
| 그림이 문항과 따로 논다 | 지시가 "도식은 별도 블록, 질문은 그 뒤 별도 문항" | 2단계 |
| 과학·사회·국어·영어 그림이 빈약하다 | 도식 12종이 수학 위주이고 나머지는 이모지 그림 카드뿐 | 3단계 |
| 밋밋하다 | 흑백·선 위주 원칙, 문항 카드에 그림 자리가 없다 | 5단계 |
| AI 그림을 못 쓴다 | 무료 키의 그림 모델 한도는 공식상 0으로 보인다(확인 필요). AI 그림은 개수·글자가 정확하지 않다 | 6단계(선택, 유료 키 사용자만) |

## 전체 규칙 (모든 단계에 적용)

- `CLAUDE.md`의 핵심 원칙을 지킨다: AI는 JSON 구조와 선택지 값만 반환하고 HTML·CSS·색·크기 값을 만들지 않는다. 디자인 규칙은 `worksheet_maker/templates/worksheet.css` 한 곳에 둔다.
- 사용자·AI 입력은 전부 Jinja 자동 이스케이프를 거친다. SVG 안의 글자는 `diagrams._text`처럼 escape한다. `|safe`를 새로 늘리지 않는다.
- 번호(문항·활동·선택지)는 `render.py`가 붙인다.
- 흑백 레이저·갱지 인쇄가 기본이다. 컬러는 선택 사항으로만 둔다.
- 저장 형식을 바꾸면 `saved.FORMAT_VERSION`을 올리고, 예전 파일도 열리게 유지한다.
- 점검용 대량 생성은 `.env`의 `GEMINI_API_KEY_AUDIT`만 쓴다. 앱 키(`GEMINI_API_KEY`)는 쓰지 않는다. 키 값은 출력하거나 기록하지 않는다.
- 작업은 `dev` 갈래에서 한다. 단계마다 `CHANGELOG.md` '작업 중'에 선생님이 읽는 말로 적는다. 커밋·푸시·배포는 사용자 승인을 받은 범위에서만 한다.
- 단계를 마칠 때마다 `.venv/bin/python -m unittest discover -s tests -v` 전체 통과를 확인한다.

## 위험한 경우 (테스트로 꼭 막을 것)

1. **예전 학습지 HTML 열기**: `figure` 칸이 없는 v4 파일을 열어도 그대로 보이고, 다시 저장하면 v5가 된다. → 2단계 할 일 2-1
2. **AI가 이상한 그림 설계도를 보냄**: 모르는 kind, 범위 밖 숫자, JSON이 아닌 문자열이면 그림 없이 문항만 그린다. 예외를 내지 않는다. → 2-1, 3단계 공통 시험
3. **그림 속 글자에 꺾쇠·따옴표**: `<script>`, `"` 같은 글자가 SVG를 깨거나 실행되지 않는다. → 3단계 공통 시험
4. **시험 중 429(하루 한도)**: 평가 스크립트가 같은 요청을 계속 재시도하지 않고, 그때까지 결과를 저장한 뒤 멈추며 이유를 알려 준다. → 1-3
5. **문항 안 그림이 정답을 보여 줌**: 문항 안으로 옮긴 그림도 `verify.figure_issues`와 AI 검토 글에 들어간다. → 2-3

---

## 단계 순서와 관문

```
1 품질 측정 ─▶ 2 그림을 문항 안으로 ─▶ 3 그림 종류 늘리기 ─▶ [다시 측정]
                                                      │
                     ┌────────────────────────────────┘
                     ▼
             4 설계 두 단계 + 규칙 정리 ─▶ [다시 측정] ─▶ 5 디자인 새로 짜기 ─▶ 6 (선택) AI 삽화
```

| 단계 | 크기 | 들어가는 조건 | 끝나는 조건 |
|---|---|---|---|
| 1 | 작음 | 점검용 키 `GEMINI_API_KEY_AUDIT` 준비 | 기준 점수표 `docs/quality-baseline.md` 작성 |
| 2 | 중간 | 1단계 기준 점수 | 그림 붙은 문항 비율이 기준보다 오르고, 프로그램 검사 지적 수가 늘지 않음 |
| 3 | 큼 | 2단계 완료 | 과학·사회·국어·영어 시험 요청에서 그림 붙은 문항 비율이 오름 |
| 4 | 큼 | 3단계 뒤 다시 잰 점수 | 교사 채점 평균이 오르고, 평균 생성 시간이 210초 예산 안 |
| 5 | 중간 | 2단계 완료(4단계와 순서 바꿔도 됨) | 기본 모양 세 가지로 A4 흑백 인쇄 확인 |
| 6 | 중간 | 그림 모델 사용 가능 여부를 AI Studio에서 직접 확인 | 유료 키에서만 켜지고, 무료 키에서는 보이지 않음 |

---

## 1단계: 품질 측정 기준 만들기

**파일:**
- 새로 만듦: `worksheet_maker/quality.py` — API 없이 Worksheet를 읽어 숫자로 재는 순수 함수
- 새로 만듦: `tools/eval_cases.json` — 고정 시험 요청 20개
- 새로 만듦: `tools/run_eval.py` — 시험 요청을 실제로 생성하고 결과·점수를 저장
- 새로 만듦: `docs/quality-rubric.md` — 교사 채점 기준
- 새로 만듦: `docs/quality-baseline.md` — 기준 점수(실행 뒤 작성)
- 수정: `.gitignore` — `eval_runs/` 추가
- 시험: `tests/test_quality.py`, `tests/test_eval_cases.py`

**만들어서 뒤 단계에 넘기는 것:**
- `quality.measure(ws: Worksheet) -> QualityReport`
- `QualityReport` (dataclass): `questions: int`, `with_figure: int`, `figure_ratio: float`, `question_types: int`, `program_issues: int`, `empty_answers: int`, `repeated_openings: int`
- `quality.has_figure(ws: Worksheet, index: int) -> bool` — 이 문항에 그림이 붙었는지. 1단계는 "바로 앞 블록이 `diagram`"만 본다. 2단계에서 "문항의 `figure` 칸"을 더한다.
- `tools/run_eval.py --cases tools/eval_cases.json --out eval_runs/<이름> [--only E01,E04] [--model gemini-3.5-flash-lite]`
- 결과 폴더: `eval_runs/<이름>/<id>.json`(worksheet·model_used·warnings·seconds·report), `<id>.html`(정답 쪽 포함), `summary.csv`, `teacher_scores.csv`(빈 채점표)

### 할 일 1-1: `quality.measure`

- [ ] **실패하는 시험 쓰기** — `tests/test_quality.py`

```python
from worksheet_maker.schema import Worksheet
from worksheet_maker.quality import measure

def ws(blocks):
    return Worksheet.model_validate({"title": "t", "blocks": blocks})

def test_counts_figure_before_question():
    r = measure(ws([
        {"type": "diagram", "diagram": {"kind": "array", "rows": 3, "cols": 4}},
        {"type": "short_answer", "body": "모두 몇 개인가요?", "answer": "12"},
        {"type": "short_answer", "body": "3 × 5 = ?", "answer": "15"},
    ]))
    assert (r.questions, r.with_figure) == (2, 1)
    assert r.figure_ratio == 0.5

def test_question_types_and_empty_answers():
    r = measure(ws([
        {"type": "short_answer", "body": "가", "answer": ""},
        {"type": "multiple_choice", "body": "나", "items": ["1", "2"], "answer": "1"},
    ]))
    assert r.question_types == 2 and r.empty_answers == 1

def test_repeated_openings():
    # 문항 글 앞 8글자가 같은 문항이 3개 → 처음 것을 뺀 2개를 반복으로 센다
    body = "다음 계산을 해 보세요. "
    r = measure(ws([{"type": "short_answer", "body": body + str(n), "answer": "1"} for n in range(3)]))
    assert r.repeated_openings == 2

def test_empty_worksheet_has_zero_ratio():
    assert measure(ws([])).figure_ratio == 0.0
```

- [ ] **실패 확인** — `.venv/bin/python -m unittest tests.test_quality -v` → `ModuleNotFoundError: worksheet_maker.quality`
- [ ] **구현** — `worksheet_maker/quality.py`에 `QualityReport`, `measure`, `has_figure`. `program_issues`는 `len(verify.missing_sources(ws)) + len(verify.answer_shown(ws)) + len(verify.figure_issues(ws))`이며, 받은 ws를 바꾸지 않도록 깊은 사본에서 잰다. `empty_answers`는 `drawing`을 빼고 `answer_text()`가 빈 문항 수다. 반복 판단은 `[[...]]`를 지우고 공백을 줄인 문항 글의 앞 8글자다.
- [ ] **통과 확인** — 같은 명령, 4개 통과
- [ ] **커밋**(사용자가 커밋을 맡긴 경우) — `품질 측정 함수 quality.measure 추가`

### 할 일 1-2: 고정 시험 요청 20개

- [ ] **실패하는 시험 쓰기** — `tests/test_eval_cases.py`: 파일을 읽어 ① id가 E01~E20으로 20개이고 겹치지 않는다 ② 모든 `codes`가 `curriculum.find(codes)`로 같은 개수만큼 찾아진다 ③ `kind`는 `kinds.ACTIVE_KINDS` 안에 있다 ④ 융합 요청의 `task_type`은 `fusion.TASK_TYPES` 안에 있다 ⑤ `n_questions`는 1~30이다.
- [ ] **실패 확인** — 파일이 없어 실패
- [ ] **`tools/eval_cases.json` 작성** — 형식: `{"id", "grade", "subject", "codes", "kind", "n_questions", "extra"}`. 융합은 `"subject": "융합"`, `"picks": {"수학": [...], "사회": [...]}`, `"task_type"`을 쓴다. 내용:

| id | 학년 | 과목 | 코드 | 유형 | 문항 수 |
|---|---|---|---|---|---|
| E01 | 1 | 수학 | 2수01-04 | standard | 8 |
| E02 | 2 | 수학 | 2수01-06 | drill | 12 |
| E03 | 2 | 국어 | 2국01-01 | standard | 6 |
| E04 | 3 | 수학 | 4수01-03 | test | 10 |
| E05 | 3 | 수학 | 4수01-05 | inquiry | 6 |
| E06 | 3 | 과학 | 4과01-03 | standard | 8 |
| E07 | 3 | 영어 | 4영01-01 | drill | 10 |
| E08 | 4 | 수학 | 4수01-02 | standard | 8 |
| E09 | 4 | 사회 | 4사05-02 | inquiry | 6 |
| E10 | 4 | 국어 | 4국01-02 | test | 8 |
| E11 | 5 | 수학 | 6수01-03 | standard | 8 |
| E12 | 5 | 수학 | 6수01-01 | drill | 12 |
| E13 | 5 | 과학 | 6과01-03 | inquiry | 6 |
| E14 | 5 | 영어 | 6영01-03 | standard | 8 |
| E15 | 6 | 수학 | 6수01-11 | test | 10 |
| E16 | 6 | 사회 | 6사08-01 | standard | 8 |
| E17 | 6 | 국어 | 6국01-02 | inquiry | 6 |
| E18 | 6 | 과학 | 6과09-02 | test | 8 |
| E19 | 4 | 융합(수학+사회) | 4수01-02 + 4사05-02 | project | 6 |
| E20 | 5 | 융합(과학+수학) | 6과01-03 + 6수01-03 | story | 6 |

  `extra`는 E05·E09·E13·E17에만 관심사 한 줄(예: "축구를 좋아하는 반")을 넣고 나머지는 빈 문자열이다.
- [ ] **통과 확인** — `.venv/bin/python -m unittest tests.test_eval_cases -v`
- [ ] **커밋** — `품질 시험 요청 20개 추가`

### 할 일 1-3: `tools/run_eval.py`

- [ ] **실패하는 시험 쓰기** — `tests/test_eval_cases.py`에 추가. 실제 API는 부르지 않는다. `run_eval.run_case(case, api_key, model, generate=가짜함수)`가 단일과목은 `generate_for_standards`에, 융합은 `generate_integrated`에 맞는 인자를 넘기는지 확인한다. 가짜 함수가 `AnalyzeError("...429...")`를 내면 `run_eval.main`이 그때까지의 `summary.csv`를 쓰고 종료 코드 2로 끝나는지 확인한다.
- [ ] **실패 확인**
- [ ] **구현** — `run_case(case: dict, *, api_key: str, model: str, generate=None) -> dict`와 `main(argv: list[str] | None = None) -> int`.
  - 키는 `dotenv_values(".env").get("GEMINI_API_KEY_AUDIT")`로 읽는다. 없으면 한국어 안내 후 종료 코드 1. 앱 키로 대신하지 않는다.
  - 요청 사이에 5초를 쉰다. 429·한도 오류는 재시도하지 않고 멈춘다(종료 코드 2).
  - 저장: `render(ws, level=render.grade_level(grade), show_answers=True)` HTML과 JSON. JSON에 키·프롬프트 원문은 넣지 않는다.
  - `summary.csv` 열: `id, grade, subject, kind, model_used, seconds, questions, with_figure, figure_ratio, question_types, program_issues, empty_answers, repeated_openings, warnings`
  - `teacher_scores.csv`: `id`와 채점 항목 5개 빈칸, `메모`.
- [ ] **통과 확인** — 단위 시험과 전체 시험 통과
- [ ] `.gitignore`에 `eval_runs/` 추가
- [ ] **커밋** — `품질 시험 실행 도구 추가`

### 할 일 1-4: 채점 기준과 기준 점수

- [ ] `docs/quality-rubric.md` 작성. 항목마다 1(고쳐야 씀)·2(조금 고치면 씀)·3(그대로 씀):
  1. **정확성** — 정답·해설·사실이 맞다
  2. **수준** — 그 학년 범위이고 너무 쉽거나 어렵지 않다
  3. **문항 다양성** — 같은 틀이 반복되지 않고 이해·적용·이유 설명이 섞여 있다
  4. **그림-문항 일치** — 그림이 필요한 곳에 있고 문항과 숫자·내용이 맞다
  5. **완성도** — 손대지 않고 인쇄해 나눠 줄 만하다
- [ ] **실제 실행**(사용자 확인 뒤, 점검용 키 사용) — `.venv/bin/python tools/run_eval.py --cases tools/eval_cases.json --out eval_runs/baseline`
- [ ] 선생님이 `teacher_scores.csv`를 채운 뒤 `docs/quality-baseline.md`에 프로그램 지표 평균·과목별 그림 비율·채점 평균·눈에 띈 실수 유형을 적는다. **이 표가 이후 모든 단계의 비교 기준이다.**
- [ ] **커밋** — `품질 기준 점수 기록`

---

## 2단계: 그림을 문항 안으로

**결정:**
- 문항 블록(`QUESTION_TYPES`)에 `figure: dict` 칸을 추가한다. 형식은 `diagram`과 같고 `diagrams.normalize`를 거친다.
- 한 문항만 보는 그림은 `figure`에 넣는다. 여러 문항이 함께 보는 자료만 `diagram` 블록으로 둔다.
- 문항 안 그림에는 `[그림 n]` 번호와 설명 줄을 붙이지 않는다.
- 배치: 그림 너비가 좁은 kind(`clock, angle, fraction, shape, base_ten, array, groups`)는 문항 글 오른쪽, 넓은 kind(`number_line, bar_chart, line_chart, pictograph, scene`)는 문항 글 아래에 둔다. 3단계에서 새로 만드는 kind도 이 표 중 하나에 넣는다.
- `FORMAT_VERSION`을 5로 올린다.

**파일:**
- 수정: `worksheet_maker/schema.py` — `Block.figure`, AI 스키마 `figure_json`, `component_guide` 설명
- 수정: `worksheet_maker/diagrams.py` — `SIDE_KINDS: frozenset[str]`(오른쪽 배치 kind)
- 수정: `worksheet_maker/llm.py` — `_attach_figures(ws)`(뒤처리), 생성 지시 세 곳(996~998, 1081~1083, 1251~1253줄 부근)의 도식 규칙, `_review_text`에 문항 안 그림 표시, `revise_block`이 `figure`를 다룰 수 있게
- 수정: `worksheet_maker/verify.py` — `figure_issues`가 `b.figure`를 `last_fig`보다 먼저 본다
- 수정: `worksheet_maker/quality.py` — `has_figure`가 `figure` 칸도 센다
- 수정: `worksheet_maker/templates/blocks.html.j2` — `q_head` 매크로 옆에 그림 자리
- 수정: `worksheet_maker/templates/worksheet.css` — `.q-fig`, `.q-fig.side`, `.q-fig.below`(테마 변수 사용)
- 수정: `worksheet_maker/saved.py` — `FORMAT_VERSION = 5` 설명
- 수정: `app.py` — `FIELDS`의 문항 편집 칸에 도식 편집기 재사용
- 수정: `examples/sample.json`, `CLAUDE.md`, `CHANGELOG.md`
- 시험: `tests/test_question_figure.py`

**넘기는 것:** `Block.figure: dict`, `diagrams.SIDE_KINDS`, `llm._attach_figures(ws: Worksheet) -> Worksheet`

### 할 일 2-1: 칸 추가와 안전한 읽기

- [ ] **실패하는 시험** — `tests/test_question_figure.py`
  - `Block(type="short_answer", figure_json='{"kind":"clock","hour":3,"minute":30}')`의 `figure["kind"] == "clock"`
  - `figure_json="엉망"`, `{"kind":"unknown"}`, `{"kind":"array","rows":999}` → 앞의 둘은 `figure == {}`이고 셋째는 정해진 범위 안으로 바로잡힌다(예외 없음)
  - `saved.unpack`으로 v4 예시(`figure` 없음)를 열면 문항이 그대로이고 `figure == {}`
  - `pack` 결과의 버전은 5
- [ ] 실패 확인 → 구현 → 통과 확인 → 커밋(`문항 안 그림 칸 figure 추가`)

### 할 일 2-2: 그리기

- [ ] **실패하는 시험** — `render`한 HTML에서
  - `figure`가 clock인 문항은 `class="q-fig side"` 안에 `<svg`가 있고, `[그림`이라는 글자가 그 문항에 없다
  - bar_chart인 문항은 `class="q-fig below"`
  - `figure` 없는 문항의 HTML은 바꾸기 전과 같다(기존 시험이 깨지지 않음)
  - `show_answers=True`인 정답 쪽에도 그림이 나온다
- [ ] 구현: `blocks.html.j2`에 `{% if b.figure %}<div class="q-fig {{ 'side' if b.figure.kind in SIDE_KINDS else 'below' }}">{{ b.figure|svg }}</div>{% endif %}`. `SIDE_KINDS`는 render의 Jinja 전역에 넘긴다. CSS는 `side`면 flex 오른쪽 최대 38%, `below`면 가운데 최대 80%.
- [ ] `examples/sample.json`에 figure 문항 두 개를 넣고 `python -m worksheet_maker.render examples/sample.json --theme themes/활동지형.json`으로 기본·활동지형·시험지형 세 모양을 A4 인쇄 미리보기로 확인한다(헤드리스 브라우저 화면 캡처). 2단 시험지에서 오른쪽 그림이 칸을 넘치지 않는지 본다.
- [ ] 커밋(`문항 안 그림 그리기`)

### 할 일 2-3: AI 출력 옮기기와 검사 연결

- [ ] **실패하는 시험**
  - `_attach_figures`: `[diagram, short_answer("위 그림…")]` → 문항 하나로 합쳐지고 `figure`에 설계도가 들어간다
  - `[diagram, 문항, 문항]`처럼 뒤 문항 두 개가 모두 그림을 가리키면 합치지 않는다(공동 자료)
  - `[diagram, section]`은 그대로 둔다
  - `verify.figure_issues`: 문항 `figure`의 수 모형이 정답을 보여 주면 지적한다(기존 블록 방식 시험과 같은 값)
  - `_review_text` 결과에 문항 안 그림의 설계도 JSON이 그 문항 줄 바로 아래 `   그림:`으로 들어간다
- [ ] 구현: `_attach_figures`는 `_postprocess` 안에서 `_split_diagram_questions` 다음에 부른다. "가리킨다"는 문항 글에 `위|그림|도식|수직선|시계|그래프|모형` 중 하나가 있는지로 판단한다.
- [ ] 생성 지시 세 곳의 문장을 "한 문항만 보는 그림은 그 문항의 figure_json에, 여러 문항이 함께 보는 자료만 diagram 블록으로"로 바꾸고 `schema.component_guide`에 `figure_json` 설명을 추가한다.
- [ ] 전체 시험 통과 → 커밋(`AI 도식을 문항 안 그림으로 옮기기`)

### 할 일 2-4: 편집 화면과 측정

- [ ] `app.FIELDS`의 문항 종류에 도식 편집기를 붙인다(기존 diagram 편집 위젯 재사용, 위젯 키는 `<id>_fig_*`). 편집 화면에서 그림을 넣고 빼기를 헤드리스 브라우저로 확인한다.
- [ ] `run_eval.py --out eval_runs/phase2`로 다시 재서 `docs/quality-baseline.md`에 2단계 열을 추가한다. **관문:** `figure_ratio` 평균이 기준보다 높고, `program_issues` 평균이 기준보다 높지 않아야 한다.
- [ ] `CLAUDE.md` 구조 설명과 `CHANGELOG.md` 작업 중 갱신 → 커밋

---

## 3단계: 그림 종류 늘리기 (시작할 때 상세 계획 작성)

**범위 — 새 kind와 받는 값:**

| kind | 과목 | 값 | 배치 |
|---|---|---|---|
| `thermometer` | 과학 | `min, max, step, value, hidden` | side |
| `cylinder` | 과학 | `max(mL), step, value, hidden` | side |
| `balance` | 과학·수학 | `left: [이모지·개수], right: [...], tilt(left/right/even)` | below |
| `circuit` | 과학 | `parts: [battery, bulb, switch(on/off), wire]` 직렬 2~5개 | below |
| `cycle` | 과학·국어 | `steps: [{emoji, label}] 2~6, loop(true/false), hidden` | below |
| `compass` | 사회 | `show(8방위/4방위), hidden` | side |
| `map_grid` | 사회 | `rows, cols(≤8), places: [{emoji, label, row, col}], compass, scale_label` | below |
| `timeline` | 사회 | `events: [{label, when}] 2~8, hidden` | below |
| `dialogue` | 국어·영어 | `lines: [{emoji, name, text}] 1~4`(말풍선) | below |
| `comic` | 국어·영어 | `panels: [{emoji, text}] 2~4` | below |

**결정:**
- 새 그림 묶음(아이콘 세트)은 들이지 않는다. 이미 쓰는 Noto Emoji(흑백)와 선으로 그린다. 3단계를 마친 뒤 다시 재서 부족하면 그때 사용 허락이 분명한 선 그림 아이콘 세트를 검토한다.
- 모든 글자는 `_text`로 escape하고, `hidden`은 □로 그린다(답 가리기).
- `verify.answer_shown`은 `dialogue`·`comic` 글이 문항의 영어 정답을 보여 주는 경우도 잡는다.

**공통 시험(kind마다):** 기본값으로 그리면 `<svg`가 나온다. 범위 밖 값은 `normalize`가 바로잡는다. 글자에 `<script>`와 `"`를 넣어도 SVG에 그대로 나오지 않는다. `hidden`이면 값 대신 □가 나온다. `PARAM_LABELS`·`CHOICES`에 편집 칸 이름이 있다.

**완료 기준:** 다시 잰 점수에서 과학·사회·국어·영어(E03·E06·E07·E09·E10·E13·E14·E16~E18)의 `figure_ratio` 평균이 2단계보다 높고, 교사 채점 '그림-문항 일치'가 떨어지지 않는다.

---

## 4단계: 설계 두 단계와 규칙 정리 (시작할 때 상세 계획 작성)

**범위:**
1. `worksheet_maker/blueprint.py` — 학습지 설계도: 문항마다 `goal`(무엇을 확인), `qtype`, `level`(기억·이해·적용·이유 설명), `figure_kind`(없으면 ""), `context`(상황 한 줄). 설계도는 학습지에 인쇄하지 않는다.
2. 생성 흐름: 설계도(1회) → 설계도대로 문항 쓰기(1회) → 기존 프로그램 검산·필수 검토. 탐구형은 이미 `activity.py`에 설계 단계가 있으므로 그 구조를 넓혀 쓰고 따로 만들지 않는다.
3. 좋은 예시: `data/exemplars/<kind>.json` 네 개. 1~3단계 측정에서 교사 채점이 가장 높은 결과를 사람이 다듬어 만든다(AI가 새로 짓지 않는다).
4. 규칙 정리: 생성 지시의 규칙을 하나씩 "프로그램 검사가 이미 막는가?"로 나눠, 이미 막는 규칙은 지시에서 뺀다. 지울 때마다 측정해 나빠지면 되돌린다.
5. 설계도 단계에만 더 좋은 모델(3.6/3.8 Flash, 추론 high)을 쓰는 방안을 측정해 비교한다.

**결정할 것(시작 시):** 설계도 호출이 하나 늘어난 만큼 210초 예산을 어디서 아낄지(예: 설계도가 좋으면 필수 검토를 가볍게). 무료 키 하루 한도로 하루에 몇 장까지 만들 수 있는지.

**완료 기준:** 교사 채점 평균이 3단계보다 높고, 20개 시험의 평균 생성 시간이 210초 안이며, 실패(검토 중단) 수가 늘지 않는다.

---

## 5단계: 디자인 새로 짜기 (시작할 때 상세 계획 작성)

**범위:**
- 문항 카드: 그림 자리(2단계)를 기준으로 카드 테두리·번호 배지·답 칸을 다시 디자인한다.
- 머리 부분: 제목 띠, 학습 목표 상자, 이름 칸 배치.
- 소제목 아이콘: 기존 `deco` 선택지를 넓힌다.
- 컬러 모드: 테마 선택지 `ink: mono | color`. 기본은 `mono`. `color`일 때만 `--b1~4`에 색을 쓴다. ('새 스타일 선택지 추가 순서'를 따른다.)
- impeccable 디자인 스킬로 시안을 만들고 사용자가 고른 뒤 적용한다.

**완료 기준:** 기본·활동지형·시험지형 세 모양에서 `examples/sample.json`과 1단계 결과 5장을 A4로 출력(PDF)해 흑백에서 넓은 회색 면 없이 읽히고, 쪽 나누기(`paginate`)가 깨지지 않는다. 교사 채점 '완성도'가 오른다.

---

## 6단계: (선택) AI 삽화 (시작할 때 상세 계획 작성)

**들어가는 조건:** 그때 시점의 Gemini 그림 모델을 무료·유료 키로 쓸 수 있는지 AI Studio에서 직접 확인한다. 2026-12 조사에서는 공식 쪽 정보가 "무료 등급 한도 0"을 가리켰고, 무료라는 주장은 제3자 블로그뿐이었다.

**범위:** 유료 키에서만 보이는 선택 기능. 숫자·글자·정답 단서가 없는 장면 삽화(읽기 자료·이야기 도입)에만 쓴다. 기존 `Decoration`·`illustration.py`의 안전 검사(`images.to_data_uri`, data URI만)를 그대로 쓴다. 정답과 이어진 그림은 절대 AI 그림으로 바꾸지 않는다.

**완료 기준:** 무료 키 사용자 화면에는 기능이 보이지 않는다. 삽화가 실패해도 학습지는 삽화 없이 완성된다.

---

## 확인하지 못한 것

- 실제 생성 결과는 이 계획을 쓰며 돌려 보지 않았다(이 Mac에 `.env`가 없다). 1단계 기준 점수가 나와야 2단계 이후의 관문 숫자를 정할 수 있다.
- 2단계 오른쪽 배치가 2단 시험지(test)에서 충분한 너비를 갖는지는 실제 렌더링으로 확인해야 한다.
- 무료 키 하루 한도로 20개 시험을 하루에 다 돌릴 수 있는지는 1-4 실행 때 확인한다.
