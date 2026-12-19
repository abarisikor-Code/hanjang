# 한장 4단계 — 설계도 먼저, 그림은 문항마다 정하기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 문항을 쓰기 전에 문항마다 목표·형식·수준·그림을 정한 설계도를 먼저 만들고, 그림이 실제로 들어가고 문항과 맞는지 프로그램이 필수 검토에서 확인하게 한다.

**Architecture:** 새 `worksheet_maker/blueprint.py`가 설계도의 JSON 스키마·프롬프트·검사·문항 쓰기 지시·준수 검사를 맡는다. `llm._generate_reviewed_worksheet`(개념·평가·과목융합)는 초안 앞에 설계도 호출을 한 번 넣고, 실패하면 설계도 없이 예전대로 쓴다. 탐구형(`activity.py`)은 설계 단계가 이미 있으므로 최소 그림 수만 같은 규칙으로 알린다. 지금은 선택 검토에서만 돌던 프로그램 그림 검사(`verify.figure_issues`·`missing_sources`·영어 `answer_shown`)를 새 생성의 필수 검토에 넣는다.

**Tech Stack:** Python 3.12, Pydantic, google-genai(Gemini JSON 응답), unittest.

**Spec:** `docs/superpowers/plans/2026-12-19-hanjang-worksheet-quality-roadmap.md`의 "4단계" + 아래 0절의 측정 근거.

## 0. 측정 근거 (2026-12-19, 점검용 키, 시험 요청 20개)

| | 2단계(기준) | 3단계 |
|---|---|---|
| 그림 붙은 문항 | 1/113 (1%) | 6/119 (5%) — 학습지마다 최대 1개 |
| 그림-문항 불일치 | – | 6개 중 2개 틀림(E01 묶음 5개인데 문제는 6), 1개 약함 |
| 평균 생성 시간 | 약 20초 (최대 31초, 실패 제외) | 약 18초 |
| 하루 한도 | 시험 약 70장 + 시험 호출 40여 회에서 429 없음 | |

- 생성은 210초 예산보다 훨씬 빠르다 → 설계도 호출 하나(약 5~10초)를 더할 여유가 있다. 로드맵의 "어디서 시간을 아낄지"는 결정 불필요: 아끼지 않는다.
- `verify.figure_issues`는 `review_worksheet`(선택 검토, 기본 끔)에서만 불린다. 새 생성의 필수 검토(`_review_saved_draft_in_budget`)는 부르지 않는다 → E01 불일치가 그대로 나갔다.
- 탐구형 4장은 `figure_json`을 모두 빈 글자로 냈다.

## Global Constraints

- AI는 구조와 선택만(JSON). 그림은 `diagrams.render_svg`가 그린다. 설계도도 학습지에 인쇄하지 않는다.
- 새 생성 전체 210초(`GENERATION_TIME_BUDGET`), 초안 최대 90초(`DRAFT_TIME_BUDGET`, 작업 시작 기준)는 늘리지 않는다. 설계도는 초안 예산 안에서 쓴다.
- checkpoint에는 키·클라이언트를 넣지 않는다. 예전 checkpoint(새 키 없음)도 이어 쓸 수 있어야 한다.
- 진단 기록에는 개수·단계·모델만, 요청 원문·응답 본문은 넣지 않는다.
- 사용자 메시지에 원시 SDK 오류·영문 상세를 붙이지 않는다.
- 자동 검사: `.venv/bin/python -m unittest discover -s tests` 전체 통과. 실제 생성은 `GEMINI_API_KEY_AUDIT`만.
- 바뀐 점은 `CHANGELOG.md` '작업 중'에 선생님 말로. `CLAUDE.md`는 고치지 않고 마지막에 초안을 채팅으로 보인다.
- 커밋은 할 일마다 `dev`에. 푸시·배포 없음.

## Review Focus

1. 설계도 호출이 시간 초과·형식 오류로 실패해도 학습지는 설계도 없이 완성된다(예전보다 실패가 늘면 안 된다). → 할 일 4-3 시험 `test_blueprint_failure_falls_back_to_plain_draft`.
2. 설계도가 그림을 정했는데 AI가 그 문항 바로 앞 diagram 블록으로 그렸거나 다른 종류로 그렸다 → 그림이 있는 것으로 본다(종류는 강요하지 않는다). → 4-2 `test_planned_figure_satisfied_by_diagram_block_before`.
3. 묶음·배열 그림 불일치 검사가 곱셈 문제(그림 4개씩 3묶음, 정답 12)를 틀렸다고 하지 않는다. → 4-1 `test_groups_matching_factors_or_answer_is_not_flagged`.
4. 예전 checkpoint(`blueprint`·`subject` 키 없음)로 재개해도 오류 없이 검토가 이어진다. → 4-3 `test_old_checkpoint_without_blueprint_resumes`.
5. 반복 연습(drill)은 설계도·최소 그림 규칙 없이 예전과 같다. → 4-3 `test_drill_skips_blueprint`.

---

### Task 1: (할 일 4-0) 측정 도구 결함 세 가지

**Files:**
- Modify: `tools/run_eval.py`, `worksheet_maker/quality.py`
- Test: `tests/test_quality.py`, `tests/test_eval_cases.py`(run_eval 시험이 있는 파일)

**Interfaces:**
- Produces: `quality.score(...)`의 `questions`가 drill 묶음의 items 줄 수를 센다. `summary.csv`에 열 `figure_mismatch`(최종 학습지에 남은 `verify.figure_issues` 개수) 추가.

- [ ] **Step 1: 실패하는 시험**
  - `test_drill_items_count_as_questions`: concept 1 + drill(items 6) 2 → `questions == 12`.
  - `test_only_run_keeps_rows_of_other_cases`: `summary.csv`에 E01 행이 있는 폴더에 `--only E02`(가짜 generate)로 돌리면 E01·E02 두 행, 같은 id는 새 행으로 바뀐다. `teacher_scores.csv`도 같다.
  - `test_failed_case_keeps_full_error_message`: 두 줄짜리 AnalyzeError → json의 `error`에 두 번째 줄('확인 기록: …')까지 남는다.
  - `test_summary_has_figure_mismatch_column`: E01처럼 묶음 5개 + "6은 2와 [[4]]" 학습지 → `figure_mismatch == 1` (4-1 이후 통과; 이 할 일에서는 열과 0 값만 확인).
- [ ] **Step 2: 실패 확인** — `.venv/bin/python -m unittest tests.test_quality tests.test_eval_cases -v` → 위 시험 FAIL.
- [ ] **Step 3: 구현** — `quality`의 문항 수는 `content_review.question_count`와 같은 규칙. run_eval은 시작할 때 기존 `summary.csv`·`teacher_scores.csv`를 읽어 id로 합치고, `error`는 `str(e)` 전체(줄바꿈 유지)를 저장한다.
- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 전체 검사 PASS.
- [ ] **Step 5: 커밋** — `측정 도구: 반복 연습 문항 수·일부 재실행 합치기·실패 이유 전체 저장`

### Task 2: (할 일 4-1) 그림-문항 불일치 검사 넓히기

**Files:**
- Modify: `worksheet_maker/verify.py` (`figure_issues`)
- Test: `tests/test_question_figure.py`

**Interfaces:**
- Produces: `verify.figure_issues(ws) -> list[tuple[int, str]]`가 묶음(groups)·배열(array) 그림의 수도 본다. 문항 안 `figure`와, 바로 앞 diagram 블록 → 다음 문항 두 경우 모두.

규칙: 그림의 전체 수 `total`(groups×per_group, rows×cols)과 인수(groups·per_group / rows·cols)를 문항의 body·items·answer·solution과 빈칸 `[[…]]` 안의 수 집합과 비교한다. `total`이 집합에 있거나 두 인수가 모두 집합에 있으면 맞음. 문항에 수가 하나도 없으면 검사하지 않는다. 틀리면 `"그림의 수({total})가 문제의 수와 맞지 않습니다."`.

- [ ] **Step 1: 실패하는 시험**
  - `test_groups_total_not_in_question_is_flagged`: diagram groups 5×1 다음 fill_blank "6은 2와 [[4]](으)로 가를 수 있어요." → 그 문항 번호와 '그림의 수(5)'가 든 지적 1개.
  - `test_groups_matching_factors_or_answer_is_not_flagged`: figure groups 3×4 + "사탕이 4개씩 3묶음 있어요. 모두 몇 개인가요?" answer "12개" → 지적 없음. groups 2×3 + body "모두 몇 개인지 쓰세요." answer "6" → 지적 없음.
  - `test_array_total_checked_in_question_figure`: figure array 3×5 + "의자가 모두 몇 개인가요?" answer "12개" → 지적 1개.
  - `test_figure_without_numbers_in_question_is_skipped`: groups 그림 + "묶음은 몇 개인지 세어 보세요." answer "" → 지적 없음.
- [ ] **Step 2: 실패 확인** — `.venv/bin/python -m unittest tests.test_question_figure -v`.
- [ ] **Step 3: 구현** — 기존 base_ten 검사 옆에 같은 방식으로 추가.
- [ ] **Step 4: 통과 확인** — 위 + 전체 검사 PASS.
- [ ] **Step 5: 커밋** — `그림 검사: 묶음·배열 그림의 수가 문항과 맞는지 확인`

### Task 3: (할 일 4-2) 설계도 모듈 `blueprint.py`

**Files:**
- Create: `worksheet_maker/blueprint.py`
- Test: `tests/test_blueprint.py`

**Interfaces:**
- Produces:
  - `LEVELS = ("기억", "이해", "적용", "이유 설명")`
  - `min_figures(grade: int, subject: str, kind: str, n: int) -> int` — drill 0. 그 밖: 1~2학년 또는 수학 `max(1, n // 3)`, 과학·사회·융합 `max(1, n // 4)`, 국어·영어 `1 if n >= 4 else 0`.
  - `response_schema() -> dict` — `{"questions": [{"goal", "qtype", "level", "context", "figure_kind", "figure_note"}]}` 모두 필수 문자열. `qtype` enum은 생성에 쓰는 문항 형식(`short_answer, multiple_choice, fill_blank, ox, essay`), `level` enum은 `LEVELS`, `figure_kind` enum은 `[""] + list(diagrams.KINDS)`.
  - `build_prompt(context: str, request: str, kind: str, n: int, minimum: int) -> str` — 문항 수 꼭 n개, 그림이 필요한 문항 최소 `minimum`개, 그림은 그 문항 하나만 보고 푸는 것만, `figure_note`에는 그림에 들어갈 수·이름·가릴 칸(정답과 맞게)을 짧게. `diagrams.guide()` 포함. 학습지 본문·정답은 쓰지 않는다고 명시.
  - `parse(data: dict, n: int, minimum: int) -> tuple[list[dict], list[str]]` — (문항 목록, 부족 사유). 문항 수 ≠ n이면 `ValueError`. 부족 사유: 그림 수 < minimum → `"그림 문항 {k}/{minimum}"`; kind가 standard·test이고 n ≥ 4인데 `적용`이나 `이유 설명`이 없음 → `"수준 부족"`; 같은 qtype이 n의 2/3 초과 → `"형식 편중"`.
  - `instruction(plan: list[dict]) -> str` — 문항 쓰기 프롬프트 끝에 붙일 "## 설계도 (이 순서와 계획대로 쓴다)" 절. 문항마다 `i. [qtype·level] goal — 상황: context — 그림: figure_kind (figure_note)` 또는 `그림 없음`. 그림이 있는 문항은 그 문항의 figure_json(또는 바로 앞 diagram 블록)에 그 종류로 그리고 수를 문항·정답과 맞춘다고 쓴다.
  - `compliance_issues(ws: Worksheet, plan: list[dict] | None, minimum: int) -> list[dict]` — 리뷰 이슈 dict(`category="figure"`, `question`, `evidence`, `fix`). plan이 있으면 그림을 정한 문항 중 그림이 없는 문항마다 하나(`quality.has_figure` 규칙: 문항 안 figure 또는 바로 앞 diagram 블록). plan이 없으면 그림 문항 수 < minimum일 때 `question=0` 하나.

- [ ] **Step 1: 실패하는 시험** (`tests/test_blueprint.py`)
  - `test_min_figures_rules`: `(1,'국어','standard',8)→2`, `(4,'수학','test',10)→3`, `(5,'과학','standard',8)→2`, `(6,'국어','test',8)→1`, `(6,'영어','standard',3)→0`, `(3,'수학','drill',12)→0`.
  - `test_schema_figure_kinds_match_diagrams`: enum이 `[""] + list(diagrams.KINDS)`.
  - `test_parse_counts_and_shortfalls`: 문항 수 다르면 ValueError; 그림 1개·minimum 2 → 사유에 '그림 문항 1/2'; 모든 level이 '기억' → '수준 부족'; 6개 중 5개 multiple_choice → '형식 편중'; 조건 충족 → 사유 [].
  - `test_instruction_lists_every_question_and_figure`: 3문항(그림 1개) → 문항 1~3이 모두 있고 figure_kind와 figure_note 글자가 들어 있고, 그림 없는 문항에 '그림 없음'.
  - `test_planned_figure_missing_is_a_figure_issue`: plan 2번 문항 figure_kind 'clock', 학습지 2번 문항 figure 없음 → category 'figure', question 2.
  - `test_planned_figure_satisfied_by_diagram_block_before`: 같은 plan, 2번 문항 바로 앞 diagram(clock 아닌 number_line) → 이슈 없음.
  - `test_shortfall_without_plan`: plan None, minimum 2, 그림 문항 1개 → question 0 이슈 1개. 2개면 없음.
  - `test_prompt_mentions_count_minimum_and_no_answers`: `build_prompt(..., n=8, minimum=3)`에 '8', '3', 'figure_kind'가 있고 HTML을 만들지 말라는 말이 있다.
- [ ] **Step 2: 실패 확인** — `.venv/bin/python -m unittest tests.test_blueprint -v` → ImportError.
- [ ] **Step 3: 구현** — 위 Interfaces 그대로. 외부 호출 없음.
- [ ] **Step 4: 통과 확인** — PASS + 전체 검사.
- [ ] **Step 5: 커밋** — `설계도 모듈: 문항마다 목표·형식·수준·그림 계획과 검사`

### Task 4: (할 일 4-3) 설계도를 새 생성 흐름에 연결하고 그림 검사를 필수 검토에 넣기

**Files:**
- Modify: `worksheet_maker/llm.py` (`_generate_reviewed_worksheet`, `_review_saved_draft_in_budget`, `generate_for_standards`·`generate_integrated`·`generate_from_outline`의 '도식 1~3개' 줄, 탐구형 `_generate_for_request` 호출부), `worksheet_maker/activity.py` (`build_prompt`에 `min_figures` 인자)
- Test: `tests/test_blueprint_flow.py` (가짜 `_generate`로 호출 순서·내용 확인 — `tests/test_activity_design.py`의 `passing_generation` 방식)

**Interfaces:**
- Consumes: 4-1 `verify.figure_issues`, 4-2 `blueprint.*`.
- Produces:
  - `_generate_reviewed_worksheet(..., grade: int = 0, subject: str = "")` — 새 키워드. 호출부(`_generate_for_request`)가 context의 'N학년'·과목을 넘긴다(`generate_for_standards`·`generate_integrated`는 이미 grade·subject를 안다 → `_generate_for_request`에 같은 키워드 추가).
  - checkpoint 새 키: `blueprint`(list[dict] | None), `min_figures`(int), `subject`(str). 읽을 때는 `.get`으로 기본값(None, 0, "").
  - 새 이슈 분류 `figure`: `attempt == 0`이면 필수(부분 수정으로 그림 추가), `attempt >= 1`이면 경고로 올리지 않고 조용히 버린다(진단 `review_findings.categories`에는 센다).
  - `content_review.program_issues(ws, subject: str) -> list[dict]` — `verify.missing_sources` → category `material`, `verify.figure_issues` → `material`, `"영어" in subject`면 `verify.answer_shown` → `leakage`. evidence는 verify 문구, fix는 "그림·자료·문항·정답을 서로 맞게 함께 고친다."

흐름(`_generate_reviewed_worksheet`, kind ≠ drill):
1. `minimum = blueprint.min_figures(grade, subject, kind, n)`.
2. `generation_phase_budget(30)` 안에서 `_with_retry(order, plan_call, stage="1단계 · 설계도")`. `plan_call`은 `blueprint.response_schema()`로 `_generate` → `blueprint.parse`. 부족 사유가 있으면 같은 모델로 한 번만 다시 묻는다(프롬프트 끝에 사유를 붙임); 그래도 부족하면 그대로 쓴다. 진단: `diagnostics.emit('blueprint', planned_figures=k, minimum=minimum, retried=bool)`.
3. 설계도 단계가 `AnalyzeError`면 `plan=None`으로 계속(진단 `blueprint` `failed=True`).
4. 초안 프롬프트 = 원래 프롬프트 + (plan이 있으면) `blueprint.instruction(plan)`. 나머지는 지금과 같다.
5. 검토(mode worksheet·activity 모두): AI 검토 이슈 앞에 `content_review.program_issues(ws, state.get("subject",""))`, mode worksheet면 `blueprint.compliance_issues(ws, state.get("blueprint"), state.get("min_figures", 0))`도 더한다.
   탐구형(activity)은 `activity.build_prompt(..., min_figures=minimum)`로 "그림이 필요한 문항 최소 N개"를 알리고, 검토에서 `compliance_issues(ws, None, minimum)`을 더한다.

'도식 1~3개' 줄(세 프롬프트): "수·도형·측정·자료를 다루는 문항은 그림으로 확인하면 좋은 곳에 도식을 넣는다. 아래에 설계도가 있으면 설계도의 그림 계획을 따른다."로 바꾼다.

- [ ] **Step 1: 실패하는 시험** (`tests/test_blueprint_flow.py`)
  - `test_blueprint_called_before_draft_and_injected`: 가짜 generate가 받은 스키마 순서 = [설계도, 학습지, 검토]; 학습지 프롬프트에 '## 설계도'와 설계도 문항의 goal 글자.
  - `test_blueprint_failure_falls_back_to_plain_draft`: 설계도 호출이 매번 잘못된 JSON → 학습지는 완성되고 학습지 프롬프트에 '## 설계도' 없음.
  - `test_blueprint_shortfall_retried_once_then_used`: 첫 설계도 그림 0개(minimum 2) → 두 번째 호출 프롬프트에 '그림 문항 0/2'; 두 번째도 부족하면 세 번째 설계도 호출 없이 그 설계도로 초안.
  - `test_drill_skips_blueprint`: kind drill → 설계도 스키마 호출 없음.
  - `test_planned_figure_missing_triggers_one_repair_then_dropped`: 설계도 2번 그림, 초안 2번 그림 없음, AI 검토 이슈 없음 → 부분 수정 호출 1회; 수정본도 그림 없고 재검토 이슈 없음 → 완성, `LAST_GENERATION_WARNINGS` 비어 있음.
  - `test_program_figure_mismatch_enters_required_review`: 초안에 E01형 불일치(묶음 5개 / 6은 2와 [[4]]), AI 검토 이슈 없음 → 부분 수정 프롬프트에 '그림의 수(5)'.
  - `test_old_checkpoint_without_blueprint_resumes`: `blueprint`·`min_figures`·`subject` 키 없는 checkpoint로 `_review_saved_draft` → 예외 없이 완성.
  - `test_activity_prompt_states_min_figures`: `activity.build_prompt(..., min_figures=2)`에 '최소 2'.
- [ ] **Step 2: 실패 확인** — `.venv/bin/python -m unittest tests.test_blueprint_flow -v`.
- [ ] **Step 3: 구현** — 위 흐름. `partial_repair.prompt`는 이미 figure_json을 보여 주고 받으므로 바꾸지 않는다(시험에서 확인).
- [ ] **Step 4: 통과 확인** — 위 + 전체 검사 PASS(기존 시간 예산·checkpoint 시험 포함).
- [ ] **Step 5: CHANGELOG** '작업 중'에 한 줄: 설계도를 먼저 만들어 문항마다 그림을 정하고, 그림 수가 문제와 다르면 고친다.
- [ ] **Step 6: 커밋** — `새 생성: 설계도 먼저 만들고 그림 계획·그림 검사를 필수 검토에 넣음`

### Task 5: (할 일 4-4) 다시 측정하고 설계도 모델 비교

**Files:**
- Modify: `tools/run_eval.py` (`--blueprint-model` 선택: 주면 설계도 단계만 그 모델을 먼저 쓴다 — `llm.BLUEPRINT_MODEL` 모듈 값, 기본 None=선택 모델)
- Create: `docs/quality-phase4.md` (결과표)

- [ ] **Step 1: 실패하는 시험** — `test_blueprint_model_flag_sets_override`: `--blueprint-model gemini-3.6-flash`로 main(가짜 generate) → 실행 중 `llm.BLUEPRINT_MODEL == 'gemini-3.6-flash'`, 끝나면 None으로 복원.
- [ ] **Step 2~4: 구현·통과** — `_generate_reviewed_worksheet`의 설계도 `order`는 `_design_order(BLUEPRINT_MODEL or model)`.
- [ ] **Step 5: 측정** — `.venv/bin/python tools/run_eval.py --out eval_runs/phase4` 그리고 `--out eval_runs/phase4-bp36 --blueprint-model gemini-3.6-flash`.
- [ ] **Step 6: 관문 확인** (`docs/quality-phase4.md`에 3단계와 나란히):
  - 그림 붙은 문항 ≥ 20% (3단계 5%), 수학과 1~2학년 ≥ 30%
  - 최종 학습지의 `figure_mismatch` 합 0
  - 실패 수 ≤ 3단계(2), 평균 생성 시간 ≤ 60초, 최대 ≤ 150초
  - 관문을 못 넘으면 원인(설계도가 그림을 정했는데 초안이 안 그렸는지 / 설계도부터 적은지)을 진단 기록으로 나눠 적고 멈춰 보고한다.
- [ ] **Step 7: 커밋** — `측정: 4단계 결과와 설계도 모델 비교`

## 이번 계획에서 뺀 것 (로드맵 4단계의 나머지)

- **좋은 예시 학습지(`data/exemplars/`)**: 교사 채점에서 점수가 높은 결과를 사람이 다듬어 만들어야 한다. 채점표가 아직 비어 있어 시작할 수 없다. 채점 뒤 별도 계획.
- **규칙 정리(지시문 줄이기)**: 규칙을 하나씩 빼고 매번 측정해야 해서 호출이 많이 든다. 4-4 결과가 관문을 넘은 뒤 별도 계획.
- **3.6·3.8 대체 모델의 90초 시간 초과**: 4-4 측정에서 대체가 실제로 일어나는지 본 뒤 판단.

## 확인하지 못한 것

- 가벼운 모델이 `figure_kind` enum(23개)과 figure_note를 지키는지, 설계도대로 figure_json을 실제로 그리는지는 4-4에서 처음 확인한다.
- 그림 수가 늘면 2단 시험지의 쪽 수가 늘 수 있다. 4-4 결과 HTML에서 본다.
