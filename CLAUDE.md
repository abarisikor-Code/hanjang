# 한장 (hanjang) — 개발 원칙

교사가 자료를 넣거나 직접 편집하면 **항상 같은 규격의 A4 HTML 학습지**가 나오는 Streamlit 앱.

## 핵심 원칙 (절대 깨지 말 것)
- **AI는 구조와 선택만, 코드는 모양만.** Gemini는 `Worksheet` JSON·활동 설계 JSON과 `Theme` 선택지 값만 반환한다.
  AI가 HTML/CSS/색상/크기 값을 만들게 하지 않는다. 참고 학습지의 스타일도 `THEME_OPTIONS` 안에서 고르게 한다.
- 디자인 규칙은 `worksheet_maker/templates/worksheet.css` 한 곳에 둔다. 값은 CSS 변수(학년 `--base` 등 — 초등 1~2 lower / 3~4 elementary / 5~6 upper, 예전 middle·high는 upper로, 테마 `--b1~4` 등),
  모양 차이는 `<body>`의 `hd-* sec-* qn-* tag-*` 클래스로만 만든다.
- 번호(문항 1, 2… / 활동 1, 2… / 선택지 ①②…)는 `render.py`가 붙인다. AI 출력의 번호는 지운다.
- 컬러 위주 + 흑백 프린터 호환 기준: 5단계부터 컬러 팔레트(`palette`: 과목 자동/7색/흑백)와 3종 꾸밈(`style`: `modern` 교과서 모던 기본 · `classroom` 따뜻한 교실 · `stripe` 시원한 스트라이프, 예전 단색 틀 `classic` 보존)을 쓴다. 바탕 색조는 아주 연하게 두어 흑백 레이저로 인쇄해도 넓은 회색 면 없이 선명하게 읽히도록 한다.
- 사용자·AI 입력은 전부 Jinja 자동 이스케이프를 거친다. `**굵게**`와 `[[빈칸]]` 외의 마크업은 허용하지 않는다.
  그래서 미리보기를 `st.iframe`에 넣어도 안전하다. 이 전제를 깨는 변경(`|safe` 남용 등)을 하지 않는다.

## 구조
- `worksheet_maker/schema.py` — 구성요소 목록(`BLOCK_TYPES`), Pydantic 모델, Gemini JSON 스키마
- `worksheet_maker/partial_repair.py` — 새 생성의 검토 후 수정 응답. 전체 학습지 대신 고칠 조각과 위치만 받는다.
  Worksheet는 block_edits, 활동 설계는 question_edits·material_edits를 쓰며 각 조각은 at(수정 전 배열의0기준 위치)·delete·values다.
  header에는 실제로 바꿀 머리말 필드만 받는다. 프롬프트에는 배열 위치와 인쇄 문항 번호를 따로 표시하며 연결 자료·질문·보기·정답·해설을 함께 고치게 한다.
  모든 위치·중복·겹침·허용 머리말 필드를 먼저 검사하고, 깊은 사본에 뒤쪽부터 적용한다. 원본과 수정하지 않은 조각은 유지한다.
  기존 Worksheet/활동 변환 검사와 전체 AI 재검토를 통과해야 완성하며, 수정 최대2회·초안 보관·재개·대기 예산은 그대로다.
  적용할 수 없는 수정 응답은 기존 응답 오류 처리로 보내고 원본 초안을 보관한다. 예전 checkpoint도 같은 draft 구조라 이어 쓸 수 있다.
- `worksheet_maker/theme.py` — 스타일 선택지(`THEME_OPTIONS`), CSS 변수·클래스 변환, `themes/*.json` 저장·불러오기
- `worksheet_maker/llm.py` — 프롬프트와 Gemini 호출. Interactions API(`client.interactions.create`),
  이미지는 `{"type":"image"}`, PDF는 `{"type":"document"}`로 base64 첨부. 구버전 SDK는 generate_content로 대체
- `worksheet_maker/render.py` — JSON(+테마) → HTML 조판. `python -m worksheet_maker.render examples/sample.json --theme themes/활동지형.json`
- `worksheet_maker/interactive.py` · `templates/interactive.html.j2` — 태블릿·PC 직접 풀기·연습장(Canvas)·자동 채점 오프라인 단일 HTML 생성기
- `worksheet_maker/weekly_pack.py` — AI 키 없이 월~금 5일치 공부 꾸러미 + 도장판 표지 + 학부모 보관용 통합 정답지 단일 HTML 생성기
- `worksheet_maker/playpack.py` — AI 키 없이 주말용 A4 가로 주사위 보드게임판·A4 세로 16장 짝맞추기 카드(+2쪽 부모님용 정답표) 생성기
- `worksheet_maker/clinic.py` — 틀린 문제 번호 기반 오프라인 오답 클리닉 1장 생성기 (AI 학습지는 `llm.generate_clinic`, 사진 기반 변형은 `llm.generate_twin_problems`)
- `worksheet_maker/daily_mix.py` — 첫 화면 '오늘 10분 추천 1장' 원클릭 다과목 종합 학습지 생성기 (AI 키 불필요)
- `worksheet_maker/vault.py` — 로그인 없이 브라우저 `localStorage`에 최근 학습지(최대 12장)와 주간 공부 도장판을 보관하는 컴포넌트 (`hanjang_vault`)
- `worksheet_maker/extract.py` — PDF·이미지는 첨부로, DOCX/HWPX/TXT는 텍스트로 준비
- `worksheet_maker/images.py` — 올린 그림을 긴 변 1600px 이하로 줄여 data URI로 만든다. `Block.image`는
  `data:image/(png|jpeg|webp|gif);base64,…`만 통과시킨다(외부 주소·SVG 차단). AI 응답 스키마에는 image·size가 없다.
  대신 AI는 image 블록에 file·page·box([ymin,xmin,ymax,xmax], 0~1000)를 주고, `llm.fill_images`가
  `images.PageSource`로 원본(이미지, 또는 pypdfium2로 렌더링한 PDF 쪽)에서 잘라 넣은 뒤 그 필드를 지운다.
- Gemini 호출은 `llm._generate_with_retry`: 503·연결 오류는 2초·4초 간격을 두고 다음 모델, 429·404는 바로 다음 모델,
  키 오류는 즉시 안내. 사용한 모델은 `AnalyzeResult.model_used`.
  새 생성의 초안·필수 검토·수정은 첫 모델이503이면 2~3초 무작위 대기 후 같은 모델을 딱 한 번 더 시도할 수 있다.
  요청당 제한60초와 대기3초를 합친 시간 이상 남으면503에 걸린 시간과 관계없이 허용한다. 15초 이내503·남은30초 이상인 기존 빠른 회복도 유지한다.
  이후 다른 모델로 전환하며 단계당 최대 네 번이다. 504/통신 시간 초과·401/403·429·응답 형식 오류에는 같은 모델 회복을 하지 않는다.
- `worksheet_maker/diagnostics.py` — 새 학습지 생성 작업의 세션별 진단 기록. `app._run`에서 수집 범위를 열고,
  `llm._with_retry`가 초안·검토·수정의 요청 시작/종료, 모델, 오류 분류·상태 번호, 소요/남은 시간과 전환 대기를 기록한다.
  `_generate`는 요청 글자 수·첨부 개수·추론 수준·실제 제한 시간만 기록한다. 키·요청 원문·응답 본문·예외 문자열·자료 이름은 받지 않는다.
  보관 초안 재개는 같은 작업 번호에 시도 번호를 늘려 이어 쓰고, 새 생성은 별도 기록으로 바꾼다. 최근 1000개 사건만 보관하고 누락 개수를 표시한다.
  실패·검토 대기 화면의 ‘진단 기록 내려받기’, 그 밖 화면의 ‘최근 생성 작업의 진단 기록’에서 JSON으로 받는다.
  자동 외부 전송·구글시트·서버 파일 저장은 없으며 현재 접속 세션이 끝나면 기록도 사라질 수 있다.
  기록 수집은 생성 프롬프트·검토 조건·대기 시간·호출 횟수를 바꾸지 않는다. 자료 분석·부분 편집 등 모든 기능의 통합 로그는 아니다.
- `data/curriculum_elementary.json` — 2022 개정 초등 성취기준(국어·수학 1~6, 영어·사회·과학 3~6, 399개).
  **손으로 고치지 말 것.** `python tools/build_curriculum.py`가 NCIC 원문에서 다시 만들고, 원문 코드 수와 다르면 저장하지 않는다.
  `worksheet_maker/curriculum.py`가 읽는다. 성취기준은 학년군 단위(1-2, 3-4, 5-6)이며 학년·학기 배치는 교과서마다 다르다.
  `curriculum.limits`는 선택한 성취기준의 해설(explain)도 생성·검토·수정의 고정 조건에 넣는다. 본문의 범위 허용이 해설의 제외 조건을 덮지 않게 한다.
- `data/guide/<과목>.json` — 성취기준별 학년 배치(`grades`, `when`)와 학부모용 쉬운 설명(`easy`). 사람이 작성한 데이터.
  고친 뒤에는 `python tools/check_guide.py`로 검사한다(빠진 코드, 학년군 밖 학년, 과학·사회 단원 규칙 위반을 잡는다).
- `worksheet_maker/kinds.py` — 새로 고르는 유형(`ACTIVE_KINDS`)은 네 가지: standard 개념 익히기(설명·풀이 예시 → 직접 풀기 → 적용),
  inquiry 문제 해결 탐구(자료 → 비교·판단 → 해결안 완성), test 배운 내용 확인(독립 문항·2단·점수·배점), drill 반복 연습(짧은 기능 연습).
  `KINDS`·기존 render/CSS·저장 형식에는 note/game을 남겨 예전 HTML을 계속 읽는다. 새 생성 요청의 note→standard, game→drill은 `for_generation`으로 바꾼다.
  `rule`은 유형별 구성 지시다. drill은 묶음 items 한 줄이 한 문제이며 입력한 문항 수 그대로 만든다(예전의 두 배/최소16개 확대 없음).
  새 만들기는 네 가지 문제 구성 방식을 보여 준다. 완성 화면은 ‘다시 만들기’에서 다른 구성 방식 버튼을 누르면 즉시 새 생성을 시작하며 기존 학습지의 kind만 바꾸지 않는다.
  기본 모양 선택은 기본(교과서 모던)·따뜻한 교실·시원한 스트라이프 세 가지와 색상 빠른 선택기, 사용자 저장 모양으로 둔다(예전 모양 파일은 `classic`으로 보존).
  test는 `theme.exam_theme()` 한 가지 공통 모양을 app.current_theme와 유형 미리보기·설정 화면에 적용한다. 내 양식은 계속 우선하며 모양 세부 조정은 평가에서 숨긴다.
- **정확성 3단계** (교사·학부모가 그대로 쓰므로 실수가 없어야 한다):
  1. 학년 범위: `curriculum.limits(grade, subject, chosen)`가 고른 성취기준(범위 안이라고 명시 — 다음 학년 내용과 낱말이
     겹쳐 보여도 쓸 수 있다), 그 학년 범위(`data/guide`의 `scope`), `GRADE_NOTES`(학년별 수의 범위·용어·영어 문장 길이),
     '아직 배우지 않은 내용'(다음 두 학년)을 만들어 생성·검토 프롬프트에 넣는다.
     분수는 `llm.fraction_rule`: 약분·통분은 5학년부터(4학년까지는 4/6을 약분하지 않는다).
  2. 프로그램 검산 `verify.check`: 식이 분명한 계산 문제(연습 문제·빈칸 '식 = [[답]]'·식 하나인 단답형·선택형)를 `Fraction`으로
     다시 계산해 바로잡는다. 비례식 'a : b = c : [[d]]'는 외항의 곱 = 내항의 곱으로 검산하고, '='의 왼쪽이 연산 없는 수 하나거나
     ':'가 붙어 있으면 식으로 보지 않는다. `check_number_words`는 '4050200 → 사백오만 이백' 같은 수 읽기·쓰기를 검산한다.
     수 읽기·쓰기 정답을 고치면 해설도 검증된 읽기·숫자로 맞춘다. '잘못 읽은 것'을 고르는 부정형은 읽기 선택형 자동 교정에서 제외한다.
     `verify.resolve_reading_issues`는 '7080000을 바르게 읽은 것을 골라 보세요'처럼 한 수를 바로 읽는 선택형만 다룬다.
     보기 2~5개가 모두 정수로 해석되고 서로 다르며 정답이 유일하고 현재 정답이 이미 맞으면, AI의 answer 지적 대신 계산으로 증명한 정답·해설을 유지한다.
     나머지 문항·정답이 틀린 경우·복수 정답·학년 범위·자료 등 다른 지적은 그대로 재검토·수정한다. 적용 사실은 진단 기록에 개수만 남긴다.
     `verify.strip_numbers`: AI가 쓴 '1번 문항' 지우기('2번 문제에서' 같은 참조와 '2번 묶음' 같은 사물 이름은 보존), O/X 진술 끝에 붙은 '(O)'·'[[X]]'·'( [[X]] )'·' O' 지우기(정답 칸이 비면
     그 표시나 해설의 '(1) O:'를 정답으로), 선택형·단답형 글에서 정답과 상관없는 [[말]]은 강조로 보고 **굵게**, 묻는 말이 없는
     안내 문장은 설명 글로. `drop_empty_tables`(생성 뒤처리): 내용 없는 표를 뺀다.
     `missing_sources`('위 대화'인데 대화가 없음 — '대화 태도'는 제외), `answer_shown`(영어 글자·낱말 답이 문제 글이나 바로 위
     그림 카드 이름표에 보임 — '대문자 D의 소문자'는 제외), `figure_issues`(빈 표를 보라는 문항, 수 모형이 정답을 보여 줌,
     선택형 보기 겹침 — 띄어쓰기 문제를 위해 공백 차이는 다른 보기로 본다)는 AI가 놓쳐도 프로그램이 잡는다.
  3. AI 검토 `llm.review_worksheet`: 문항을 다시 풀어 정답이 틀리면 고치고, 범위 밖·애매·자료 없음·그림이 정답을 보여 줌·
     정답이 드러남은 그 문항만(그림이 문제면 앞 도식도) `revise_block`으로 다시 쓴다. 설명 글(개념·읽기·표)은 [설명 101]처럼
     번호를 붙여 보여 주고 틀린 사실(`fact`, 예: '비율 = 비율 × 100')만 바로잡는다. 문항 절반 넘게 '범위 밖'이라 하면 성취기준
     자체를 잘못 본 것이므로 범위 지적을 버린다. 고친 뒤 프로그램 검사를 다시 하고 한 번 더.
     앱은 3단계 설정의 토글(새 설정의 기본 끔)로 생성 뒤에 한 번 더 돌리고, 고친 내용은 완성 화면 '🔍 검토하며 바로잡은 것'에 보인다.
  - 2026-10 실측: 11가지(1~6학년·5과목·5유형) 생성에서 검토가 틀린 정답 3개, 보기에 정답 없음 1개, 자료 없는 문항,
    정답이 드러난 문항을 찾아 고쳤다. 오탐을 줄이려고 검토 글에서 빈칸은 '(    )'로 보여 준다.
  - 2026-10 전수 점검(성취기준 × 학년 540장, 검토 끔): 수학 계산 정답은 프로그램 검산으로 거의 맞았고, 남은 실수는 용어·범위,
    빈 표, 그림-문항 불일치, 수 읽기, 비례식 검산 오작동이었다(모두 위 검사로 막음). 국어는 계산 실수 대신 문장 짜임·
    띄어쓰기처럼 정답이 둘이거나 틀린 문법 문항이 몇 장에 하나 꼴 — AI 검토가 맡는다(오류가 있던 6장으로 시험해 모두 잡음).
    영어는 그림 카드 이름표(cat)가 철자 문제(c[[a]]t)의 답을 보여 주는 일이 80장 중 15장, 의문사 의문문 억양을 '올라간다'로 틀린
    일이 4장 — 앞의 것은 answer_shown, 뒤의 것은 `GRADE_NOTES['영어']['억양']`(학년과 상관없는 사실)로 생성·검토에 알려 준다.
    사회·과학은 사실 오류가 드물었다.
  - 대량 생성·점검 스크립트는 `.env`의 `GEMINI_API_KEY_AUDIT`(다른 프로젝트의 키)를 쓴다 — 무료 키 한도는 프로젝트·모델별 하루
    한도라 앱 키(`GEMINI_API_KEY`)를 다 쓰면 선생님이 그날 앱을 못 쓴다. 생성이 실패 기록 없이 멈추면 먼저 429를 의심한다.
- 수식: `render._math`가 AI의 LaTeX(`\frac{a}{b}`, `$…$`, `\times`)와 `2/6`을 쌓은 분수(`.frac`)·기호로 바꾼다.
  프롬프트에는 '분수는 2/6처럼'(schema.component_guide)이라고 쓴다.
- **말로 주문하기**(처음 화면, `app._apply_request`): `llm.understand_request`가 `curriculum.catalog()`(399개 한 줄씩) 안에서
  학년·과목·코드·과제 형태(`separate`=과목별로 나눠서 포함)·남은 바람만 고른다. 앱이 코드를 그 학년군·과목으로 걸러
  `ss.sel`에 넣고 '배울 내용' 화면(s2/f2)으로 보내 확인하게 한다. 남은 바람·과제 형태는 `ss.nl`로 3단계 칸에 미리 채운다.
- 만들기 방식(`ss.mode`): `single` 단일과목형(기본) / `fusion` 과목융합형(`llm.generate_integrated`) / `tools` 자료·직접 만들기.
- 문제 수: `app.question_count`(막대 + 숫자 칸, 1~30, `ss.n_questions`). 만들기 설정 폼 밖에 둔다(폼 안 입력칸은 서로 맞출 수
  없다). 프롬프트는 '꼭 N개' — '안팎'이라고 하면 25개를 부탁해도 16개쯤 만든다(2026-10 실측).
- AI 호출: 예전 자료 분석 경로의 기본 모델은 `gemini-3.5-flash-lite`, `THINKING="high"`, 요청당 `REQUEST_TIMEOUT` 100초다. 새 생성 화면은 기본3.5 Flash Lite·선택3.6/3.8과 아래 대기 예산을 쓴다.
  빠른 503만 위의 조건부 1회 회복 후 다른 모델로 전환한다. 끊긴 JSON(`_BrokenOutput`)도 다음 모델로. 화면 진행 표시는 `llm.progress`(ContextVar) → `app.ai_status`.
  응답 스키마에서 내용·정답 칸(title, body, items, answer, solution)은 필수여야 한다 — 선택이면 lite 모델이 통째로 비운다.
- 단일과목형(`app.single_wizard`) → `llm.generate_for_standards`: 성취기준(+해설)으로 새 학습지를 만들고 모든 문항에
  `answer`·`solution`을 채운다. 정답 쪽은 `render(show_answers=True)` → 새 쪽(`.answer-sheet`). 빈칸 채우기 정답은 `[[ ]]`에서 뽑는다.
- 관심사·주제: `llm._interest_rule`을 단일과목·융합·머리말에서 새로 만들기 프롬프트에 함께 넣는다.
  좋아하는 대상의 이름만 바꾸지 않고, 그 관심사 안의 목적·자료·비교·선택에 배울 내용이 쓰이게 한다.
  학년·난이도·학습지 유형이 우선이며, 반복 연습·과목별 나누기 형식은 유지한다. 원본 자료를 옮기는 분석에는 넣지 않는다.
  단일과목 탐구형은 `llm._generate_for_request` → `activity.build_prompt`로 상황과 문항을 함께 설계한다.
  단일과목 탐구형은 별도 관심사 문장이 없어도 공동 상황을 설계한다. 개념형·평가형은 탐구 설계를 강요하지 않고 각 유형의 Worksheet를 직접 생성한다.
  새 생성의 기본 설계·검토 순서는 3.5-flash-lite → 3.6-flash → 3.8-flash다. 화면에서 세 모델을 고를 수 있고 직접 고른 모델을 먼저 쓴다.
  2026-10-25 실제 요청에서 3.6의 혼잡(503)을 확인해 3.5를 다시 기본 선택지로 열었다. 모델이 달라도 필수 내용 검토·수정·실패 시 중단 규칙은 같다. 모델 변경 자체로 내용 품질을 보증하지 않는다.
  상황의 인원·장소·기간·규모(`situation`)와 주요 양·단위·선정 근거(`quantity_choices`)를 먼저 설계한다. 이 메모는 학습지에 표시하지 않는다.
  `activity.to_worksheet`가 자료·질문·정답을 기존 reading·table·문항 블록으로 옮긴다. 검토를 통과한 설계는 조판을 위한 AI 재작성 없이 그대로 쓴다.
  구조 검사 뒤 별도 AI 호출로 `activity.review_prompt`의 내용 검토를 한다. action 이름·수량 선정 근거를 그대로 믿지 않고 실제 자료·문항·답을 읽는다.
  검토 항목은 수량/단위의 현실성·목적/과목 연결·반복·뒤 문항의 답 노출·학년 범위·정답·자료 일치다. 문제별 근거와 수정 지시를 받는다.
  문제를 찾으면 같은 학년·성취기준·문항 수·주제·유형 안에서 관련 자료·조건·질문·선택지·정답·해설을 함께 수정하고 다시 검토한다(수정 최대 1회).
  초안 직후와 부분 수정 직후에는 프로그램 자동 검산(`verify.check`)과 번호·선택지 정리를 먼저 적용해 불필요한 재검토 지적을 줄인다.
  한 과목과 융합 모두 연결·반복(`linkage`·`repetition`) 지적은 참고 안내로 분리하며, 수정 1회 후에도 필수 지적이 남으면 중단하지 않고 `LAST_GENERATION_WARNINGS`(`ss.generation_warnings`)로 경고 표시를 붙여 완성 화면에 보여 준다. 검토 자체가 통신·형식 오류로 실패한 경우만 중단한다.
  정상 시 생성+검토 2회, 수정 1회면 재작성+재검토까지 4회의 성공 호출이 필요하다(모델 혼잡 시 대체 요청 추가). 기존 정답 AI 검토와 별개의 생성 단계다.
  생성·검토·수정은 `generation_budget` ContextVar로 전체 210초 예산을 공유한다. `_generate_for_request`와 꾸미기 추천은 자체 예산을 만들고,
  app._run의 바깥 예산은 선택한 추가 정답 검토까지 이어진다. 중첩 호출에서 시간을 다시 시작하지 않는다.
  새 생성은 초안 최대90초를 최초 작업 시작 기준으로 제한하고, 이후 필수 검토·수정은 전체210초 중 남은 시간을 모두 이어 쓴다.
  `_review_saved_draft(use_remaining_budget=True)`는 초안이 빨리 끝났을 때 남은 시간을120초로 잘라 버리지 않는다. 예: 초안15초면 검토·수정은 남은195초다.
  단계 예산은 바깥 전체 제한을 연장하지 않는다. 수정·재검토 때 시간을 새로 주지 않으며 초안 보관 뒤 수동 재개는 기존120초다.
  검토·수정에 성공한 모델을 checkpoint.preferred에 남겨 다음 단계에서 우선 사용한다. 실패하면 기존 대체 순서를 따른다.
  checkpoint.requested_model은 사용자가 고른 모델이다. 수동 재개 때 선택을 바꾸지 않았다면 직전 성공 모델을 유지하고, 선택을 바꾸면 새 선택을 우선한다. 예전 checkpoint도 읽는다.
  예산 안의 `_generate`는 공개 `models.generate_content`를 사용한다. JSON 응답 조건은 유지한다.
  새 생성의 초안·검토·수정 구간은 `_draft_thinking` ContextVar로 `DRAFT_THINKING="medium"`을 적용한다. 대체·조건부 회복 요청과 수동 검토 재개도 medium이다.
  새 생성 구간을 벗어나면 finally로 추론 설정을 복원해 기존 자료 분석과 추가 검토(`review_worksheet`)는 `THINKING="high"`를 유지한다.
  진단 기록에는 실제 적용한 추론 수준을 남긴다.
  요청별 http_options의 일반 제한은 min(60초, 남은 예산)이며 마지막 대체 모델은 min(90초, 남은 예산)이다.
  `_request_timeout_limit` ContextVar를 해당 호출에서만 바꾸고 finally로 복원한다. 다음 일반 요청은 다시60초다.
  retry_options.attempts=1로 SDK의 숨은 재시도를 막고 앱이 대체·회복 횟수를 관리한다. 전체210초와 수동 재개120초 제한은 연장하지 않는다.
  통신·검토 응답 오류나 대기 예산 부족으로 검토/수정이 멈추면 `ReviewInterrupted`에 깊은 사본의 checkpoint를 담는다. 최초 생성 자체의 실패와 구분한다.
  `_review_saved_draft`는 activity 설계와 일반 Worksheet를 공통으로 검토·수정한다(수정 최대 1회).
  checkpoint에는 초안/마지막 수정본·수업 조건·원래 생성 지시·모델·미처리 지적·현재 단계·수정 횟수만 담고 API 키/클라이언트는 넣지 않는다.
  `llm.checkpoint_progress`는 별도 ContextVar 콜백이다. 검토 시작과 수정 시작 전에 현재 checkpoint의 깊은 사본을 app 세션에 전달한다.
  통신 오류뿐 아니라 Streamlit 화면 갱신으로 실행이 끊겨도 마지막 초안·미처리 지적·수정 횟수를 남긴다. API 키·클라이언트·외부 로그에는 넣지 않는다.
  app은 `pending_generation`을 세션에 보관하고 `review_pending` 화면에서 재개 버튼과 `경고 표시와 함께 보관한 초안 바로 열기`(`open_saved_draft`) 버튼을 함께 보여 준다.
  새 클릭에서 `resume_generation`이 새 검토·수정 120초 예산으로 재개한다. 초기 초안을 다시 생성하지 않으며 수정 횟수도 초기화하지 않는다.
  수정1회를 소진한 뒤에도 필수 오류 지적이 남으면 보관 재개나 실패로 버리지 않고 완성 화면 상단에 경고(`⚠️ 꼭 확인해 주세요`)를 붙여 보여 준다. API 키를 비워도 보관한 초안은 유지한다.
  설정으로 돌아가도 보관 초안에 다시 갈 수 있다. 새 생성은 이전 대기 초안을 교체한다. 서버 디스크 저장·새로고침 뒤 복구·외부 로그 수집은 하지 않는다.
  모델 전환 대기도 전체 예산에 포함한다. 남은 시간이 1초 미만이면 새 통신을 보내지 않는다. 요청 도중 예산 만료도 앞 모델의 오류 기록과 함께 안내한다.
  예산은 요청 전후에 확인한다. 통신의 연결·읽기 단계나 후처리 시간까지 정확히 210초 벽시계를 보장하는 강제 프로세스 종료 장치는 아니다.
  제한을 넘기거나 필수 검토에 실패하면 검토하지 못한 초안을 반환하지 않는다. 대기를 끊고 남은 요청을 백그라운드에서 계속 돌리는 스레드는 만들지 않는다.
  시간 초과·서버 혼잡/연결·한도·모델 없음·JSON 형식 오류를 구분하고 진행 표시에는 초안/검토/수정 단계와 모델을 바꾼 이유를 쓴다.
  표시한 초는 실시간 타이머가 아니라 해당 요청을 시작/전환한 시점임을 명시한다. 원시 SDK 오류·영문 상세는 최종 사용자 메시지에 붙이지 않는다.
  `_with_retry`의 최종 실패에는 단계·각 모델의 실패 종류·HTTP 상태 번호·소요 시간을 함께 남긴다. 마지막 시간 초과가 앞선 한도 초과를 가리지 않게 한다. 전체 예산 만료 때도 앞선 실패 기록을 보존하며 예외 원문이나 요청 내용은 넣지 않는다.
  실제 SDK 통신을 가로채 503/ReadTimeout/정상 JSON이 각각 HTTP1회인지, 남은 시간·추론 설정이 전달되는지 검사한다.
  탐구형은 문항의 `stage`로 예상·조사·비교·결론 소제목을 만들고 끝에 자기 점검을 둔다. 요청 문항 수가 탐구 과정 전체의 수다.
  평가는 도입을 읽기 자료 하나로 합치고, 소제목·별도 활동·자기 점검·목표 없이 기존 2단 평가 모양으로 그린다.
  문항 수·비교/선택/완성/이유 설명의 action 수·마지막 해결 판단/완성·선택지/정답·빈 칸을 검사하고, 구조가 맞지 않으면 다음 모델로 대체한다.
  action은 모델이 붙인 분류라서 그 수만으로 실제 의미 있는 판단을 보증하지 못한다. 실제 평가 생성에서 분류만 결정이고 내용은 단순 계산인 사례가 있었다.
  O/X items가 진술문 대신 정답 조합 목록이고 body에 번호가 붙은 실제 진술문이 있으면, 진술문을 items로 옮긴다. 복구할 진술이 없으면 거절한다.
  `activity.context_issues`는 소수 원 가격·가격 열의 물품 양·공동 자료에서 떨어진 맨 식 계산 편중·식 선택/계산 쌍 반복을 검사한다.
  이 프로그램 검사는 활동의 의미까지 보증하지 않으므로 별도 AI 내용 검토와 실제 출력 확인을 병행한다. 관심사가 없다고 판단하면 원래 생성 경로로 간다.
  개념 익히기·배운 내용 확인·반복 연습 및 과목별 나누기, 머리말로 새 만들기는 `_generate_reviewed_worksheet`를 거친다.
  `content_review.py`는 실제 Worksheet를 읽는 유형별 검토와 문항 수/필수 구성 검사를 담당한다. 기존 전체 재작성 지시 함수는 호환용으로 남기며 새 생성은 partial_repair를 쓴다.
  이 경로도 선택한 모델로 생성→검토→필요한 조각 수정→전체 재검토(수정 최대2회)를 하며 실패한 검토를 통과로 취급하지 않는다.
  `content_review.prompt`는 학생에게 인쇄되는 빈칸 모양으로 본문·보기·표를 보내고, answer·solution은 교사용 검산 정보임을 명시한다. 저장용 [[정답]]을 답 노출로 오해해 재수정하는 일을 줄인다. 원본과 정답은 보존한다.
  융합 검토에는 task_type·subjects를 전달한다. 세 통합 과제 형태에는 일반 inquiry의 관찰·그리기 블록 틀을 섞지 않고, 과목별 나누기에서만 고른 학습지 유형 규칙을 함께 쓴다.
  주제 입력 여부와 무관하게 수량·단위·범위·정답·자료·답 노출을 공통 검사한다. 반복 연습의 기능 반복은 허용하고, 개념형은 설명·예시·적용,
  평가형은 독립성·개념/적용/이유 설명을 확인한다. 모든 유형에 탐구형의 절반 이상 판단·결과물 완성을 요구하지 않는다.
  원본 자료 분석·그대로 옮기기, 손 편집·부분 AI 수정은 이 새 생성 검토의 대상이 아니다. 기존 정답 AI 검토는 선택 가능한 추가 검사이며 새 설정의 기본값은 끔이다(필수 내용 검토는 항상 실행).
  새 의미 구조는 `worksheet_maker/activity.py`에 모으며 HTML·CSS·외부 그림은 만들지 않는다.
  `understand_request.extra`는 관심사와 원하는 활동을 축약해 버리지 않고 보존한다.
  외부 호출 없는 전달 검사는 `python -m unittest discover -s tests -v`. 실제 생성 품질 검사는 별도로 여러 학년의 문항·정답을 읽는다.
- `worksheet_maker/exemplars.py` · `data/exemplars/<유형>.json` — 새 생성 4유형(`standard`·`test`·`drill`은 Worksheet JSON, `inquiry`는 activity JSON)의 짧은 모범 구성 예시. `exemplars.for_prompt(kind)`가 빈 기본값을 뺀 참고 JSON(`figure`→`figure_json`)을 생성 프롬프트에 넣는다(융합은 `separate`일 때만). `llm._figure_rule(kind)`와 `schema.component_guide(kind)`로 중복·모순 규칙(장식 `scene` 권유)과 `drill`의 불필요한 도식 목록을 정리했다.
- `worksheet_maker/diagrams.py` — 도식(diagram 블록). AI는 `diagram_json`(문자열)으로 설계도만 주고 `Block`이 dict로 바꿔
  `normalize`로 범위를 바로잡는다. `render_svg`가 흑백 SVG를 그린다(글자는 escape). 새 도식은 `KINDS`·`_draw_<kind>` 추가.
- Gemini 그림 모델은 쓰지 않는다(무료 키 한도 0, 결제 키 사용자 없음).
- 고른 배울 내용은 체크박스와 따로 `ss.sel["<prefix>|<과목>"]`(코드 목록)에 기억한다(영역을 바꿔도 유지).
  체크박스 `on_change=_toggle_code`, 사이드바 `selection_box`와 만들기 버튼 위에 요약. 단일과목형 여러 내용 → `mix`(separate/combined).
- **쪽 나누기**(초등학생 풀 공간): `render(per_page=PER_PAGE=10)` — 쪽 높이를 재야 하므로 HTML 안의 스크립트 `paginate()`가
  .ws-body의 블록 높이(offsetTop 차이, 100mm 탐침으로 mm 환산 — 화면과 인쇄에서 같다)로 쪽을 짜고(본문 260mm, 첫 쪽은 머리말만큼 뺌),
  넘치거나 문제가 10개 차면 새 쪽(`.pg-break`). 문제를 이끄는 소제목·그림은 함께 넘긴다(쪽의 40%까지). 남는 높이는 그 쪽 문제
  블록의 padding-bottom으로 나눈다(쪽마다 45mm, 마지막 쪽 25mm까지). 연습 문제지·놀이(drill·game)는 하지 않고, 양식 흐름 스크립트는
  담은 문제 수(`PER_PAGE`)로 새 쪽을 연다. 앱 토글 `ss.per_page_on`. 2단(단원평가지 test)은 높이로 짤 수 없고 2단 안의
  `break-before: page`는 인쇄에서 무시되므로, 문제 10개마다 .ws-body를 새 2단 상자(`data-split`, `.pg-break`)로 나눈다(벌리기 없음).
- O/X 문항: AI가 진술문을 body(O/X 틀에서 안 보임)에 넣고 items에 정답 표시만 두는 일이 있다(점검 626개 중 5개).
  `verify.repair_ox`가 정답 표시뿐인 줄을 빼고 body의 진술문→items, 지시문→title로 옮긴다(생성 뒤처리 `strip_numbers`, 완성 화면
  `_repair_blocks`로 예전 학습지도). 진술문이 없으면 `figure_issues`가 알려 AI 검토가 다시 쓴다.
- 손으로 고친 문항의 정답·해설: 질문·선택지(`_CONTENT_FIELDS` body·items, 정답 칸이 있는 `_ANSWER_TYPES`)를 고치면
  `_content_changed`가 `ss.answer_pending`에 넣고, 완성 화면 끝(왼쪽 편집기가 새 글을 저장한 뒤)에 `_refresh_answers`가
  `revise_block(_ANSWER_ONLY)`의 answer·solution만 가져다 쓰고(문제 글은 AI 결과를 버린다) `verify.check`로 한 번 더 검산한다.
  `ss.auto_answer`(더 많은 설정 토글, 기본 켬). 그 자리 고치기(`text` 동작)도 같다.
- 고치기 '✨ AI 도움'(`app._ai_help`) → `llm.revise_block`(스키마는 `schema.block_schema`): 추천안을 `ss["<id>_sugg"]`에 두고
  '적용'을 눌러야 바뀐다. 적용 시 그 구성요소의 위젯 키(`<id>_*`)를 지워 입력칸이 새 값으로 다시 그려지게 한다.
- 학습지 모양 고르기는 `render(..., thumbnail=True)`(125mm 좁은 종이) 미리보기를 `st.iframe`으로 보여 준다.
- 그림을 AI로 그리거나 외부에서 찾아오는 기능은 없앴다(무료로 쓸 수 있는 서비스가 없고 가입이 어려움). 그림은 프로그램이 그리는
  도식·그림 카드, 사용자가 올린 그림 파일, 따라 만들기에서 원본을 잘라 온 그림뿐이다. 생성 프롬프트는 image 컴포넌트를 쓰지 않게 한다.
- `worksheet_maker/forms.py` — **내 학습지 양식**. 올린 PDF(앞 4쪽)·사진을 쪽 그림(JPEG, 긴 변 2000px)으로 바꾸고,
  `llm.find_form_regions`가 쪽마다 칸(`title`/`content`, box 0~1000, `erase`)만 찾는다. `forms.snap`이 칸 끝을 테두리 선 안쪽으로
  당긴다(지울 때 테두리가 지워지지 않게). render(form=…)는 `#form-src`에 내용을 숨겨 그린 뒤, HTML 안의 스크립트가
  `template.form-tpl` 쪽을 복제해 칸에 블록을 차례로 담는다(넘치면 다음 칸·쪽, 양식 쪽 수를 넘으면 글자 1→0.93→0.86배를 시도하고
  그래도 넘치면 마지막 쪽 반복, 제목 칸은 쪽마다). 쪽 그림은 `hanjang-data` JSON에서 스크립트가 넣는다(HTML에 한 번만 들어가게).
  인쇄는 `@page form { margin: 0 }`. 앱 상태는 `ss.form`(dict) — `set_form()`으로 바꾼다. 저장해 둔 양식은 `forms/*.json`.
- `worksheet_maker/hwpx.py` — 한글(HWPX) 파일 읽기(AI 없음): 문단·표(칸 위치·합친 칸·크기·테두리·칠·배경 그림)·글자·그림을
  `Doc`으로 꺼내고 원본에 가깝게 HTML로 그린다(`para_html`/`table_html`, 글은 escape, 공백은 pre-wrap). 단위 HWPUNIT=1/7200인치.
  `to_dict`/`from_dict`로 저장하며, `from_dict`가 색(#rrggbb)·그림(data URI)·정렬·선 모양·숫자 범위를 다시 검사한다(저장 파일은
  사용자가 고칠 수 있으므로 — style 속성에 그대로 들어가는 값은 반드시 이 검사를 거친다). `units`는 위에서부터의 조각(문단 하나,
  또는 글이 든 줄 묶음이 셋 이상인 큰 표의 줄 묶음 — rowspan으로 이어진 줄은 함께).
- `worksheet_maker/docform.py` — **한글 양식**(`forms.Form.doc`): 조각을 머리 `[0, head)` / 문제 자리 / 꼬리 `[foot, 끝)`로 나눈다
  (`guess_split`: 이름 칸·'공부할 내용' 이름표가 있는 마지막 조각까지 머리, 첫 '1.' 문제부터는 머리 아님, 끝의 '※'는 꼬리).
  `derive_style`이 문제 자리에서 짜임(lines 답 줄 표 / table 이름표 칸 / boxes 그림 조각 둥근 상자)·글꼴·번호 모양·칸 색·선을 읽어
  `DocStyle`로. `_slots`가 머리의 제목(가장 큰 글씨 묶음의 마지막, 그 앞은 단원)·'공부할 내용' 옆 칸·'단원' 옆 칸을 찾아
  `fill`이 학습지 제목·목표·단원을 넣는다(사용자가 고친 글 `edits`가 먼저). render는 `parts()`로 첫 쪽 틀(머리 + 문제 칸)과
  다음 쪽 틀을 만들고, 그림 양식과 같은 스크립트가 문제를 칸에 흘려 담는다(한글 양식은 글자를 줄이지 않고 쪽을 늘린다).
  모양 차이는 worksheet.css의 `.df-*`·`dn-*`·`dsec-*`와 `--df-*` 변수로만. 앱 편집 화면은 `app._doc_editor`.
  **PDF·사진 양식**(`DocForm.img: ImgSource`): `llm.analyze_form_page`가 첫 쪽에서 위치(head_end·body·foot_end, 0~1000)·
  머리·꼬리의 글 줄(box·text·role)·짜임 선택지(layout·number·section·question_bold·serif)·이름표 칸 위치만 고른다.
  `from_image`가 `_snap_text`로 글 상자를 실제 글자에 맞추고(AI 좌표는 한 줄쯤 어긋남 — 줄·낱말 묶음 가운데 읽은 글의 너비와
  맞는 것), 바탕색·글자색·빈 곳(room)을 재고, `derive_img_style`이 가로선에서 선 색·굵기·답 줄 간격, 이름표 칸에서 칸 색을 잰다.
  그리기는 가로띠(`.img-band`, 배경 그림은 `parts()['css']`로 한 번만): 고친 글·자동 칸만 바탕색으로 덮고 새로 쓴다(`.img-text`,
  글자 크기는 스크립트 `fitText`가 줄인다). 첫 쪽만 쓰고 다음 쪽은 같은 폭으로 문제만. 앱은 `_img_split`(막대)·📐(글 상자 위치).
  예전 그림 위 칸 방식(`Form.pages`, `find_form_regions`)은 올릴 때 고를 수 있게 남겨 두었다.
  .hwp는 `forms.hwp_preview`(olefile)로 첫 쪽 미리보기 그림만 꺼내 그림 양식으로 쓴다.
- `worksheet_maker/fusion.py` — 프로젝트·이야기·탐구·과목별의 생성/검토 규칙을 공유한다. 융합은 과제 형태를 먼저 고르고,
  과목별 나누기에서만 네 학습지 유형을 고른다. 나머지 세 형태는 inquiry 배치에 연결하되 일반 탐구형의 예상·관찰·그리기 틀을 강요하지 않는다.
  `generate_integrated`는 과제 형태를 생성·내용 검토·수정에 전달하고 일반 Worksheet를 직접 만든다(활동 설계 공통 단계가 과제 형태를 덮지 않게).
  이야기·프로젝트·탐구는 `reading`·`table`·`diagram`에 실제 비교할 후보 목록과 구체적 조건·단서·수치를 제시하고, 뒤따르는 각 과목 문항이 그 공통 자료의 후보·수치를 이어서 쓰게 안내한다(지문 밖 임의 숫자로 따로 계산하거나, 한 문장을 그대로 옮겨 단어 하나만 `[[빈칸]]`으로 뚫거나, 마지막을 막연한 느낀 점 쓰기로 끝내지 않게 함).
  이야기는 장면과 사건의 해결, 프로젝트는 결과물, 탐구는 자료에 근거한 결론, 과목별은 자료·문항의 연속 묶음을 검토한다.
  `content_review.structure_issues(task_type=...)`는 이야기4문항 이상에서 도입 reading/text와 문항 사이의 후속 reading/text가 있는지도 검사한다.
  소제목이나 질문 안의 한 문장만으로는 후속 장면으로 세지 않는다. 누락은linkage 참고 안내이며 생성 중단이나 추가 수정 호출의 이유로 쓰지 않는다.
  이 검사는 자료 배치의 최소 조건이며 이야기의 인과관계·단서 연결·사실 정확성을 보증하지 않는다. 다른 과제 형태나1~3문항에는 이 추가 배치 조건을 강요하지 않는다.
  한 과목과 융합 과제 모두 linkage·repetition을 참고 안내로 분리한다. 연결이 약하거나 같은 유형이 반복되어도 학습지를 완성한다.
  정답·범위·자료 누락·답 노출·비현실적 수량(realism/answer/scope/material/leakage)은 계속 필수 수정·재검토하되, 1회 수정 후에도 남으면 `LAST_GENERATION_WARNINGS`로 경고를 붙여 완성한다.
  진단 기록(`diagnostics.py`)의 `review_findings` 사건에는 검토 단계마다 분류별 개수(`categories`)와 필수/참고/미해결 지적 수만 남긴다.
  checkpoint.advisories와`LAST_GENERATION_NOTES`로 안내를 전달하며, app은set_worksheet 뒤generation_notes에 보관해 완성 화면의 ‘이야기·구성 참고 사항’으로 표시한다.
  참고 안내는 자동 수정·API 호출을 추가하지 않으며 정답 검토 결과와 분리한다. 새 학습지를 만들거나 열면 이전 안내를 지운다.
  예전 checkpoint가연결·반복만으로repair 대기 중이면 이미 받은 검토에 따라 추가 호출 없이 완성한다. 필수 지적이 함께 있으면 필수 지적만 수정하고 전체를 재검토한다.
- `worksheet_maker/illustration.py` — ‘삽화로 더 예쁘게 — 문제는 그대로’. 외부 ChatGPT에서는 글자 없는 가로 대표 삽화 한 장만 만든다.
  완성 화면의 별도 시작 카드에서 `result_view="illustration"`로 들어간다. `art_step` 1~4는 요청문 준비 → ChatGPT 안내 → 그림 업로드 → 미리보기·저장의 전용 화면이다.
  단계마다 담당 앱과 다음 행동을 밝히고 ChatGPT에서 이 탭으로 돌아오도록 안내한다. 그림이 없으면 마지막 단계로 가지 못하며, 이미 그림이 있으면 업로드로 바로 갈 수 있다.
  마지막 화면에서 색감·삽화 크기·답지 포함 여부를 고르고 바로 HTML을 저장한다. 문제를 더 고치러 돌아가도 삽화·설정은 유지한다.
  `art_concept_value`는 위젯과 별도로 기억해 단계 이동 뒤에도 분위기 입력이 남는다. 새 학습지를 만들거나 열면 편집 화면과 첫 단계부터 시작한다. 화면/단계가 바뀌면 위로 스크롤한다.
  기본 요청문은 키 없이 현재 자료(정답·해설·이미지 원본 제외)와 선생님이 적은 분위기를 넣는다. `llm.suggest_styling_prompt(output="illustration")`는 선택적인 맞춤 삽화 요청문만 만든다.
  완성 학습지 전체를 이미지로 다시 그리는 선택은 화면에서 없앴다. 기존 `handoff.fixed_instructions`·전달 사본 함수는 예전 호출 호환을 위해 남긴다.
  `STYLING_PROMPT_VERSION=4`와 현재 자료·분위기로 이전 요청문을 무효화한다. 자동 첨부·전송이나 앱 내부 그림 생성은 하지 않는다.
  `Decoration`은 안전한 data URI·정해진 색감·삽화 크기·답지 적용 여부만 담는다. Worksheet의 문항·정답·도식과 별도로 저장한다.
  사용자가 올린 삽화는 `images.to_data_uri`로 검사·축소한다. render는 첫 쪽 상단의 별도 영역에 넣고, 문제·수식·선택지·표·도식·번호는 기존 템플릿 그대로 출력한다.
  문제 수와 무관하게 실제 높이로 쪽을 늘린다. 글꼴·이미지 로드 뒤와 인쇄 직전 다시 쪽을 계산한다. 꾸민 시험지는 높이 계산을 위해 1단으로 배치하되 문제·배점은 그대로다.
  색감 규칙은 worksheet.css의 .illustrated와 정해진 팔레트에만 둔다. 답지 꾸미기는 기본 끔이며 답지 자체의 포함 여부는 기존 설정을 따른다.
  내 양식 사용 중에는 꾸미기를 잠시 적용하지 않는다. 별도의 파일로 원문이나 양식 이미지를 덮어쓰지 않는다. 새 학습지를 열거나 만들 때 전 학습지의 삽화를 지운다.
  삽화 안에 글자·정답 단서가 없는지 사용자가 확인한다. 외부 이미지의 의미를 자동 검증하는 기능은 아니다.
- `worksheet_maker/saved.py` — 저장한 HTML 안의 `<script type="application/json" id="hanjang-data">`에 구조·테마·학년·꼬리말을 담고(`pack`), 다시 꺼낸다(`unpack`).
  저장 형식을 바꿀 때는 `FORMAT_VERSION`을 올리고 예전 파일도 열리게 유지한다. (2: `form` 추가, 3: `form.doc` 한글 양식, 4: `decoration` 장식 삽화)
- **배포**(키는 각자): `app.LOCAL`(`HANJANG_LOCAL=1`, `run.bat`·포터블·`.claude/launch.json`의 app만 준다)일 때만 서버 `.env` 키를
  읽고, '이 컴퓨터에 키 기억하기'(`_remember_key` → `.env`), 양식·모양 디스크 저장을 쓴다. 그 밖(Streamlit Cloud 인터넷판)은 키를
  세션에만 두고(사용자가 '이 브라우저에 키 기억하기'를 켜면 브라우저 localStorage `hanjang_key`에만 — 사이드바 맨 위의
  `st.components.v2` 컴포넌트(`_browser_key_sync`)가 저장·삭제하고 접속할 때 저장된 키를 setStateValue로 한 번 넘긴다. 값은 키 모양
  `[A-Za-z0-9._~+/=:-]{20,200}`일 때만(점이 든 키도 있다 — 예전 모양 검사가 그런 키를 조용히 건너뛰어 v1.2~1.3.4 동안 저장이 안 됐다).
  사이드바 키 칸은 접지 않고 바로 아래 '💾 이 브라우저에 키 저장' 버튼(`_save_browser_key`). 버전 표시 `APP_VERSION`은 CHANGELOG의 첫 '## vX'. 쿠키 + `st.context.cookies`는 Streamlit Cloud 중간 서버 때문에 읽히지 않아 버렸다(v1.2~1.3.1).
  서버 디스크에는 두지 않는다), 양식은 `.hanjang-form.json` 내려받기·파일 열기, 모양 저장은 끈다(여러 사람이 한 서버를 쓰므로). 포터블은
  `tools/build_portable.py`(임베디드 파이썬 + `pip --target`, `psutil` 추가) → `dist/`. 포터블 실행은
  `tools/portable_launcher.py`(→ `app/launcher.py`, pythonw로 창 없이): 서버를 8517번에 켜거나 이미 켜진 것을 쓰고, 엣지(없으면
  크롬) `--app` 창을 한장 전용 프로필(`%LOCALAPPDATA%/hanjang/window`)로 열어, 그 창이 모두 닫히면 서버를 끈다. 실행 .bat은 CP949로 쓴다. `.gitignore`는 `.env`·`forms/*.json`·직접 저장한 모양을 뺀다.
- `app.py` — Streamlit 화면. 초보자용 **단계형 흐름**(`ss.page`):
  `home`(카드 3개) → 한 과목 `s1`→`s2`→`s3` / 융합 `f1`→`f2`→`f3` / 내 자료 `tools` → 완성 `result`.
  새 만들기는 `generation_running`(진행) → `result` / `review_pending`(초안 보관) / `generation_failed`(초안 없이 실패)로 간다.
  - 화면을 옮겨도 남아야 하는 값은 위젯 키가 아닌 별도 키에 둔다: `ss.grade`, `ss.subject`, `ss.fusion_subjects`,
    `ss.doc_level`(학년: `render.level_key`·`grade_level`), `ss.footer_text`, `ss.answers_on`, 고른 성취기준 `ss.sel`. 위젯은 `w_*` 키 + `on_change=_sync`.
    (Streamlit은 그 화면에 그려지지 않은 위젯의 값을 지운다.) 학년마다 과목 목록이 달라 과목 위젯 키에 학년을 붙인다.
  - 만들기는 `_run(req)` 하나로: 요청을 `ss.generation_task`에 깊은 사본으로 보관하고 전용 진행 화면으로 먼저 이동한다.
    `page_generation_running`은 queued 요청만 `_run_generation`으로 실행하고, 실행 흔적만 남은 작업을 자동으로 중복 호출하지 않는다.
    버튼 제출 값이 다음 화면 갱신에서 사라져도 보관한 요청으로 진행한다. 성공한 요청은 `ss.last_req`에 저장해 '🔄 다시 만들기'에 쓴다.
    진행 화면에서는 브라우저 키 동기화 컴포넌트를 잠시 그리지 않고 키 저장/삭제·모델 변경·화면 이동을 비활성화한다. 자동 동기화나 설정 변경이 실행을 끊을 기회를 줄이며 키 저장 작업은 종료 후 이어서 처리한다.
    예상한 생성 실패는 `ss.generation_failure`와 전용 실패 화면에 남기며 다음 갱신에서 지우지 않는다. 같은 설정으로 재시도하거나 설정을 복원해 돌아갈 수 있다.
    생성 도중 화면 갱신/중단은 diagnostics.capture의 interrupted 상태를 finally에서 확인해, 초안이 있으면 검토 대기 화면, 없으면 실패 화면으로 보낸다.
    예상하지 못한 앱 오류도 예외 원문 대신 한국어 안내를 표시한다. 백그라운드 생성 스레드나 화면 갱신 시 무조건 자동 재호출은 만들지 않는다.
  - 완성 화면: 위쪽은 인쇄·저장용 파일 받기와 다시 만들기 두 동작만 둔다. 다시 만들기 팝오버에 같은 설정·다른 구성 방식·설정 바꾸기·새 학습지를 모은다.
    저장한 학습지 열기·삽화 꾸미기는 편집기와 미리보기 아래에 둔다. 왼쪽 탭(내용 고치기 `block_list` / 인쇄 디자인 `theme_gallery` / 제목·목표 `header_panel`+AI 채우기 / 더 많은 설정,
    `st.tabs(key="res_tab")`라 코드로 탭을 고를 수 있다), 오른쪽 미리보기 `preview_editor`.
  - **학습지 위에서 바로 고치기**: `render(edit=True)`가 블록마다 `data-bi`(blocks.html.j2의 `{{ ed }}`)를 달고
    `templates/edit.html.j2`(도구 막대·끌어서 옮기기·Ctrl+Z, 인쇄 때 숨김)를 넣는다 — 저장·인쇄용 HTML에는 넣지 않는다.
    미리보기는 `st.components.v2` 컴포넌트(`_PREVIEW_JS`)가 sandbox iframe으로 그리고, 틀 안의 postMessage를 `setTriggerValue('action')`로
    앱에 넘긴다. `_preview_action`이 값을 다시 검사해 적용(옮기기·빼기·⋯는 그 칸 펼치기·🔄는 `ss.ai_pending` → `_ask_ai` 추천안,
    `text`는 그 자리 고치기 창의 글 — 그 칸 종류의 `FIELDS` 글 칸만(`_inline_fields`), `lines`는 답 칸 손잡이 — 1~20줄).
    칸마다 고칠 원래 글·답 줄 수는 `_edit_data`가 컴포넌트 data로 넘기고, 틀이 'ready'를 보내면 postMessage('fields')로 넣는다
    (틀 안에서는 textarea.value로만 쓴다). 틀을 다시 그릴지는 HTML + fields의 md5로 정한다.
    구조를 바꾸는 편집(`_move`·`_copy`·`_delete`·`_apply_suggestion`·끌기)은 `_snapshot()`으로 `ss.ws_hist`(30개)에 앞 상태를 두고
    `_undo()`가 되살리며 그 칸들의 입력칸 키를 지운다. 펼침 칸 키는 `{bid}_exp{exp_rev}` — 이미 그려진 expander는 expanded 값을
    무시하므로 ✏️ 때 `exp_rev`를 올려 새로 만든다. 실제 앱 시험은 헤드리스 엣지 + DevTools(틀은 OOPIF라 Target.setAutoAttach). 화면이 바뀌면 `st.html(..., unsafe_allow_javascript=True)`로 맨 위로 스크롤한다.
  - 상태: `ss.ws`(dict, 블록마다 편집용 `_id`), `ss.theme`(dict). 통째로 바꿀 때는 `set_worksheet()`/`set_theme()`을 써서
    `rev`를 올려야 입력칸이 새 값으로 다시 그려진다.
- 테마 선택지에 `style`(전체 꾸밈: modern 기본/classroom/stripe/classic), `palette`(색상: auto 과목 자동/blue/teal/coral/indigo/amber/navy/mono), frame(쪽 테두리: 인쇄 시 `.page-frame`이 position:fixed로 쪽마다 반복), qstyle(문항 꾸밈), deco(소제목 아이콘),
  size(글자 크기)가 있다. 기본 제공 모양 순서는 `theme.PRESET_ORDER`.
- 그림 카드(`scene`)·그림그래프(`pictograph`)·묶음 그림의 이모지 `item`은 컬러 이모지 글꼴 우선(`Apple Color Emoji`·`Segoe UI Emoji`·`Noto Color Emoji`·`Noto Emoji`, `class="dg-emoji"`)으로 SVG에 그린다(`pal-mono` 흑백 단색일 때는 CSS 그레이스케일).
  SVG 속성 안 글꼴 이름은 작은따옴표로 써야 한다(큰따옴표면 style 속성이 깨진다).

## 버전·배포 (롤백할 수 있게)
- 새 작업은 `dev` 갈래에 커밋한다. `main`은 인터넷판(Streamlit Cloud가 main을 자동 배포)이므로 사용자가 배포하라고 할 때만
  dev → main 합치기 + `vX.Y` 태그 + push. 되돌리기는 main을 이전 태그로 (사용자 확인 후).
- 바뀐 점은 `CHANGELOG.md`(개발노트, 선생님이 읽는 말로)의 '작업 중'에 적고, 배포할 때 그 칸에 버전 번호·날짜를 붙인다.

## 새 구성요소 추가 순서 (예: 선 잇기)
1. `schema.BLOCK_TYPES`에 type, 이름, AI용 설명, 사용 필드를 추가 (문항이면 `QUESTION_TYPES`에도)
2. `app.FIELDS`에 편집 칸(필드, 라벨)을 추가
3. `worksheet.html.j2`에 `{% elif b.type == "..." %}` 분기, `worksheet.css`에 스타일 추가 (테마 변수 사용)
4. `examples/sample.json`에 예시 블록을 넣고 세 가지 테마로 렌더링해 A4 인쇄 미리보기로 확인

## 새 스타일 선택지 추가 순서
1. `theme.THEME_OPTIONS`의 해당 항목에 값과 설명 추가 (새 항목이면 `Theme` 모델 필드도)
2. `worksheet.css`에 해당 클래스(예: `.hd-새값 ...`) 규칙 추가
