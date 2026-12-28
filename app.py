"""한장 — 누구나 쉽게 만드는 일관된 A4 학습지 (Streamlit 화면).

실행: python -m streamlit run app.py

화면 흐름 (컴퓨터가 익숙하지 않은 학부모·선생님 기준: 한 화면에 한 가지씩)
- 🏠 처음 화면: 큰 카드 3개 — 한 과목 학습지 / 여러 과목 융합 과제 / 내 자료로 만들기
- 📘 한 과목: ① 학년·과목 → ② 배울 내용 → ③ 꾸미기 → ④ 완성
- 🔗 융합 과제: ① 학년·과목들 → ② 배울 내용(선택) → ③ 과제·꾸미기 → ④ 완성
- 📂 내 자료: 파일·글로 / 학습지 따라 만들기 / 빈 학습지 / 저장한 학습지 열기
- ✅ 완성: 큰 미리보기 + 저장·인쇄·다시 만들기, 옆에서 내용 고치기(✨ AI 도움)·모양 바꾸기
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import streamlit as st
from dotenv import load_dotenv


def _fresh_worksheet_modules() -> None:
    """새 버전을 받으면(인터넷판은 GitHub에서 파일만 바뀐다) Streamlit은 app.py만 다시 읽고 이미 불러온 worksheet_maker 모듈은
    그대로 쓴다 → 옛 모듈과 새 app.py가 섞여 ImportError가 난다(v1.3 배포 때). 파일이 바뀌었으면 모듈을 버리고 새로 불러오게 한다."""
    import sys

    loaded = sys.modules.get("worksheet_maker")
    if loaded is None:
        return  # 처음 불러온다
    stamp = max(f.stat().st_mtime for f in (Path(__file__).resolve().parent / "worksheet_maker").rglob("*.py"))
    # 패키지는 불러올 때 자기 판(_hanjang_stamp)을 적어 둔다. 없거나(v1.3 이전 판) 다르면 버리고 새로 불러온다.
    if getattr(loaded, "_hanjang_stamp", None) != stamp:
        for name in [n for n in sys.modules if n == "worksheet_maker" or n.startswith("worksheet_maker.")]:
            del sys.modules[name]


_fresh_worksheet_modules()

from worksheet_maker import arithmetic, classroom, clinic, curriculum, daily_mix, diagnostics, diagrams, docform, extract, forms, hwpx, images, illustration, inspect_ws, interactive, kinds, llm, missions, playpack, progress_card, recovery, scenery, subjects as subject_engine, vault, verify, weekly_pack
from worksheet_maker import family, photo_check
from worksheet_maker.render import LEVELS, PER_PAGE, grade_level, level_key, render
from worksheet_maker.saved import LoadError, unpack
from worksheet_maker.schema import BLOCK_TYPES, IMAGE_SIZES, QUESTION_TYPES, Block, Worksheet
from worksheet_maker.theme import THEME_OPTIONS, ACTIVE_PRESETS, PRESET_ORDER, Theme, exam_theme, list_themes, save_theme

ENV_FILE = Path(__file__).parent / ".env"
SAMPLE = Path(__file__).parent / "examples" / "sample.json"
# 이 컴퓨터에서 혼자 쓰는 실행(run.bat·포터블)만 HANJANG_LOCAL=1을 준다. 그 밖(인터넷 배포)은 여러 사람이 한 서버를 쓰므로
# 키를 서버 .env에서 읽지 않고, 양식·모양을 서버 디스크에 저장하지 않는다(다른 사람에게 보이지 않게) — 내려받기로 대신한다.
LOCAL = os.getenv("HANJANG_LOCAL") == "1"
if LOCAL:
    load_dotenv(ENV_FILE)

PRIVACY = ("아이 이름·얼굴·성적·답안 등 개인을 알아볼 수 있는 정보는 빼 주세요. "
           "AI 기능을 쓰면 요청과 관련 자료가 Google Gemini로 전송돼요. 무료 서비스에서는 "
           "제품 개선에 쓰이거나 사람이 검토할 수 있어요. [구글 약관](https://ai.google.dev/gemini-api/terms#unpaid-services)")
KEY_URL = "https://aistudio.google.com/apikey"


def _app_version() -> str:
    """개발노트(CHANGELOG.md)의 첫 '## vX.Y' 제목 = 가장 최근에 배포한 버전. 배포할 때 개발노트에 번호를 붙이므로 따로 고칠 것이 없다."""
    try:
        m = re.search(r"^## v(\d+(?:\.\d+)*)", (Path(__file__).resolve().parent / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    except OSError:
        return ""
    return m.group(1) if m else ""


APP_VERSION = _app_version()


def _remember_key(key: str) -> None:
    """이 컴퓨터의 .env에 키를 적어 둔다 (LOCAL일 때만). 다음 실행부터 자동으로 채워진다."""
    lines = [ln for ln in (ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else [])
             if not ln.startswith("GEMINI_API_KEY=")]
    if key:
        lines.append(f"GEMINI_API_KEY={key}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.environ["GEMINI_API_KEY"] = key
    st.session_state["w_api_key"] = key


# 인터넷판: '이 브라우저에 키 기억하기'를 켜면 키를 그 브라우저의 저장소(localStorage)에만 둔다(서버에는 저장하지 않는다).
# 페이지 안의 작은 컴포넌트가 저장·삭제하고, 접속할 때 저장된 키를 앱에 한 번 넘긴다. (v1.2~1.3은 쿠키로 했는데 인터넷판의
# 중간 서버를 거치면 앱이 쿠키를 읽지 못해 매번 지워졌다 — 그 쿠키는 이 컴포넌트가 지운다.) 키 모양일 때만 쓰고 받는다.
_KEY_SHAPE = re.compile(r"[A-Za-z0-9._~+/=:\-]{20,200}")
_KEY_STORE_JS = """
export default function (component) {
  const { data, setStateValue, parentElement } = component;
  const host = parentElement;
  let store = null;
  try { store = window.localStorage; } catch (e) { store = null; host.__hjErr = (e && e.name) || "error"; }
  if (data && data.op && host.__hjOp !== data.n) {
    host.__hjOp = data.n;
    let result = "saved";
    try {
      if (!store) throw { name: host.__hjErr || "NoStorage" };
      if (data.op === "save") {
        if (!data.key) throw { name: "empty" };  // 넘겨받은 키가 없으면 저장했다고 하지 않는다
        store.setItem("hanjang_key", data.key);
        if (store.getItem("hanjang_key") !== data.key) result = "savefail:readback";
      }
      if (data.op === "forget") { store.removeItem("hanjang_key"); result = "forgot"; }
    } catch (e) { result = "savefail:" + ((e && e.name) || "error"); }
    setStateValue("saved", result + "#" + data.n);  // 저장한 뒤 다시 읽어 확인한 결과
  }
  if (!host.__hjRead) {
    host.__hjRead = true;
    try { document.cookie = "hanjang_key=; path=/; max-age=0; secure; samesite=strict"; } catch (e) {}
    let probe = "ok", saved = "";
    try {
      if (!store) throw { name: host.__hjErr || "NoStorage" };
      store.setItem("hanjang_probe", "1");
      if (store.getItem("hanjang_probe") !== "1") probe = "readback";
      store.removeItem("hanjang_probe");
      saved = store.getItem("hanjang_key") || "";
    } catch (e) { probe = "blocked:" + ((e && e.name) || "error"); }
    setStateValue("probe", probe);  // 이 브라우저가 이 사이트에 저장을 허락하는지
    setStateValue("stored", saved);
  }
}
"""
_key_store = st.components.v2.component("hanjang_key_store", js=_KEY_STORE_JS)


def _browser_key_sync() -> None:
    """인터넷판: 저장·삭제 요청을 넘기고, 저장된 키를 받으면 입력칸에 채운다. 사이드바 밖(본문 맨 위, 보이지 않게)에 둔다 —
    사이드바가 접혀 있으면 그 안의 것은 펼칠 때까지 돌지 않는다. 키 입력칸보다 먼저 불러야 칸에 채울 수 있다."""
    op = ss.pop("key_op", None)
    data = {}
    if op:
        ss.key_op_n = ss.get("key_op_n", 0) + 1
        data = {"op": op[0], "key": op[1] if op[0] == "save" and _KEY_SHAPE.fullmatch(op[1]) else "", "n": ss.key_op_n}
    res = _key_store(key="key_store", data=data, on_stored_change=lambda: None, on_probe_change=lambda: None,
                     on_saved_change=lambda: None)
    probe, saved = getattr(res, "probe", None), getattr(res, "saved", None)
    if isinstance(probe, str):
        ss.key_probe = probe[:60]
    if isinstance(saved, str) and saved != ss.get("key_saved_raw"):
        ss.key_saved_raw = saved
        ss.key_saved = saved.split("#")[0][:60]
        if ss.key_saved.startswith("savefail"):
            ss.key_remembered = False  # 저장이 안 됐으면 '기억해 두었어요'라고 하지 않는다 (체크칸도 다시 꺼진다)
    stored = getattr(res, "stored", None)
    # 키 칸이 비어 있으면 저장된 키를 채운다 — 한 번만이 아니라 언제든(새로 고침 뒤 앞 세션을 이어 쓰는 경우에도).
    # 사용자가 '기억한 키 지우기'를 눌렀으면 채우지 않는다.
    if isinstance(stored, str) and _KEY_SHAPE.fullmatch(stored) and not ss.get("key_forgot"):
        ss.key_remembered = True
        if not str(ss.get("w_api_key") or "").strip():
            ss.w_api_key = stored


def _save_browser_key() -> None:
    """'💾 이 브라우저에 키 저장' 버튼. 저장 결과(다시 읽어 확인)는 컴포넌트가 알려 준다."""
    key = str(ss.get("w_api_key") or "").strip()
    if not _KEY_SHAPE.fullmatch(key):
        ss.key_saved = "savefail:format"
        return
    ss.key_remembered, ss.key_forgot = True, False
    ss.key_op = ("save", key)


def _key_typed() -> None:
    if ss.get("key_remembered"):  # 기억해 둔 상태에서 키를 바꾸면 저장한 키도 바꾼다
        key = str(ss.get("w_api_key") or "").strip()
        ss.key_op = ("save", key) if key else ("forget", "")
        if not key:  # 칸을 직접 비우면 기억한 키도 지운 것으로 (다시 채우지 않게)
            ss.key_forgot, ss.key_remembered = True, False


def _forget_browser_key() -> None:
    ss.key_forgot = True
    ss.key_remembered = False
    ss.w_api_key = ""
    ss.key_op = ("forget", "")


def key_help() -> None:
    """API 키 받는 방법 (처음 쓰는 분용)."""
    st.markdown(
        f"1. [{KEY_URL}]({KEY_URL}) 에 들어가 구글 계정으로 로그인합니다.\n"
        "2. 처음이면 약관 동의 창이 나옵니다. 확인하고 넘어갑니다.\n"
        "3. **Create API key**(API 키 만들기)를 누르고, 만들어진 키(AIza로 시작)를 복사합니다.\n"
        "4. 왼쪽 **🔑 Gemini API 키** 칸에 붙여 넣습니다. 인터넷판은 바로 아래 **💾 이 브라우저에 키 저장**을 누르면 "
        "다음에도 자동으로 채워져요.\n\n"
        "무료로 쓸 수 있어요. 하루에 만들 수 있는 양에 한도가 있어서, 많이 만든 날은 다음 날 다시 채워집니다.")

_ICON = Path(__file__).parent / "assets" / "icon.png"  # 바탕화면·작업 표시줄·브라우저 탭에 같은 아이콘
st.set_page_config(page_title="한장 · 학습지 만들기", page_icon=str(_ICON) if _ICON.exists() else "📝", layout="wide")

# 앱 화면(학습지 아님) 꾸밈: 버튼·글자를 조금 크게, 카드를 보기 좋게
st.markdown(
    """<style>
.block-container { padding-top: 2.2rem; max-width: 1350px; }
div[data-testid="stButtonGroup"] button { min-height: 2.6rem; padding: .35rem 1.1rem; }
div[data-testid="stButtonGroup"] button p { font-size: 1.08rem; }
div[data-testid="stButton"] button p { font-size: 1rem; }
.hj-step { display:flex; gap:.4rem; flex-wrap:wrap; margin:.2rem 0 1.2rem; }
.hj-step span { padding:.35rem .9rem; border-radius:99px; background:#eef0f4; color:#667; font-size:.95rem; }
.hj-step span.on { background:#ff4b4b; color:#fff; font-weight:700; }
.hj-step span.done { background:#ffe3e3; color:#c33; }
.hj-card-emoji { font-size: 2.6rem; line-height: 1.1; }
.hj-flow {
    display: flex; align-items: center; gap: .55rem .75rem; flex-wrap: wrap;
    padding: .65rem .95rem; margin: .25rem 0 .6rem;
    border-radius: 12px; border: 1px solid rgba(15, 118, 110, 0.22);
    background: rgba(15, 118, 110, 0.06); font-size: .95rem; line-height: 1.4;
}
.hj-flow-item { display: inline-flex; align-items: center; gap: .4rem; }
.hj-flow-num {
    display: inline-flex; align-items: center; justify-content: center;
    width: 1.35rem; height: 1.35rem; border-radius: 99px;
    background: #0f766e; color: #fff; font-size: .8rem; font-weight: 700; flex: 0 0 auto;
}
.hj-flow-sub { opacity: .75; font-size: .86rem; }
.hj-flow-arr { opacity: .45; font-weight: 700; }
""" + progress_card.CSS + "</style>",
    unsafe_allow_html=True,
)

# 구성요소별 편집 칸: type → [(필드, 라벨)]
FIELDS: dict[str, list[tuple[str, str]]] = {
    "section": [("title", "소제목")],
    "text": [("title", "작은 제목 (선택)"), ("body", "내용")],
    "concept": [("title", "상자 이름 (비우면 '핵심 개념')"), ("items", "용어: 설명 (한 줄에 하나)")],
    "reading": [("title", "자료 이름 (비우면 '읽기 자료')"), ("body", "내용"), ("source", "출처")],
    "quote": [("body", "인용문"), ("source", "말한 사람·출처")],
    "table": [("title", "표 제목 (선택)"), ("rows", "표 내용 (칸은 | 로 구분, 첫 줄은 머리글)")],
    "activity": [("title", "활동 이름"), ("body", "안내문"), ("items", "진행 순서 (한 줄에 하나)")],
    "short_answer": [("body", "질문"), ("lines", "답 줄 수"), ("answer", "정답 (선택)"), ("solution", "해설 (선택)"), ("figure", "문항 옆 그림 (선택)")],
    "essay": [("body", "질문"), ("lines", "답 줄 수"), ("answer", "예시 답안 (선택)"), ("solution", "해설 (선택)"), ("figure", "문항 옆 그림 (선택)")],
    "multiple_choice": [("body", "질문"), ("items", "선택지 (한 줄에 하나, 번호 없이)"), ("answer", "정답 (예: ③ 눈이 내린다)"), ("solution", "해설 (선택)"), ("figure", "문항 옆 그림 (선택)")],
    "fill_blank": [("body", "문장 — 빈칸 자리는 [[정답]]처럼 쓰세요"), ("solution", "해설 (선택)"), ("figure", "문항 옆 그림 (선택)")],
    "ox": [("title", "지시문 (비우면 기본 문구)"), ("items", "진술문 (한 줄에 하나)"), ("answer", "정답 (예: (1) O (2) X)"), ("solution", "해설 (선택)"), ("figure", "문항 옆 그림 (선택)")],
    "drawing": [("body", "지시문"), ("lines", "상자 높이 (줄 단위)"), ("solution", "해설 (선택)"), ("figure", "문항 옆 그림 (선택)")],
    "diagram": [("diagram", "도식"), ("size", "크기"), ("body", "그림 설명 (그림 아래 [그림 1]과 함께 표시)")],
    "image": [("image", "그림 파일"), ("size", "크기"), ("body", "그림 설명 (그림 아래 [그림 1]과 함께 표시)"), ("source", "출처 (선택)")],
    "reflection": [("title", "제목 (비우면 '스스로 점검하기')"), ("items", "점검 항목 (한 줄에 하나)")],
    "drill": [("title", "지시문 (예: 계산해 보세요.)"), ("items", "문제 (한 줄에 하나, 정답 자리는 [[정답]]처럼)"), ("figure", "문항 옆 그림 (선택)")],
    "cornell": [("title", "소주제"), ("items", "핵심어: 설명 (한 줄에 하나, 빈칸은 [[정답]]처럼)"), ("figure", "문항 옆 그림 (선택)")],
    "bingo": [("title", "제목 (비우면 '정답 빙고')"), ("items", "헷갈리는 오답 (한 줄에 하나) — 정답은 문항에서 자동으로 들어가요")],
}
TYPE_LABEL = {k: v[0] for k, v in BLOCK_TYPES.items()}
LEVEL_CHOICES = {k: v["label"] for k, v in LEVELS.items()}  # 초등 1~2 / 3~4 / 5~6학년


# ----- 상태 -----
def _new_id() -> str:
    return uuid4().hex[:8]


def set_worksheet(ws: Worksheet) -> None:
    st.session_state.pop("photo_report", None)
    st.session_state.pop("manual_answers", None)
    st.session_state.pop("math_set", None)
    st.session_state.pop("recovery_off", None)
    st.session_state.pop("ws_hist", None)
    st.session_state.pop("review_notes", None)  # 검토 결과는 그 학습지를 만든 직후에만 보여 준다
    st.session_state.pop("generation_notes", None)
    st.session_state.pop("generation_warnings", None)
    st.session_state.pop("decoration", None)
    st.session_state.pop("art_error", None)
    st.session_state.pop("scene_kept", None)
    st.session_state.result_view = "edit"
    st.session_state.art_step = 1
    st.session_state.art_epoch = st.session_state.get("art_epoch", 0) + 1
    data = ws.model_dump()
    for b in data["blocks"]:
        b["_id"] = _new_id()
    st.session_state.ws = data
    st.session_state.rev += 1  # 제목 등 입력칸을 새 값으로 다시 그리게 한다


def set_theme(theme: Theme) -> None:
    st.session_state.theme = theme.model_dump()
    st.session_state.theme_rev += 1


def current_worksheet() -> Worksheet:
    return Worksheet.model_validate(st.session_state.ws)


def current_theme() -> Theme:
    if st.session_state.get("ws", {}).get("kind") == "test":
        return exam_theme()
    return Theme.model_validate(st.session_state.theme)


def current_form() -> forms.Form | None:
    """내 학습지 양식 (없으면 기본 모양으로 조판)."""
    data = st.session_state.get("form")
    return forms.Form.model_validate(data) if data else None


def current_decoration() -> illustration.Decoration | None:
    data = st.session_state.get("decoration")
    return illustration.Decoration.model_validate(data) if data else None


def set_form(form: forms.Form | None) -> None:
    st.session_state.form = form.model_dump() if form else None
    st.session_state.form_rev = st.session_state.get("form_rev", 0) + 1  # 칸 고치기 입력칸을 새로 그린다


ss = st.session_state
if "ws" not in ss:
    ss.rev = ss.theme_rev = 0
    ss.open_id = None
    # 화면을 옮겨 다녀도 사라지지 않게, 위젯과 따로 기억하는 값들
    ss.doc_level = "elementary"  # 글자 크기·답 칸을 정하는 학년 (초등 1~2 / 3~4 / 5~6)
    ss.auto_answer = True  # 문제를 직접 고치면 정답·해설도 AI가 다시 맞춘다
    ss.per_page_on = True  # 한 쪽에 문제 10개까지 (풀 공간)
    ss.footer_text = ""
    ss.answers_on = True
    ss.wkind = "standard"  # 학습지 유형 (kinds.KINDS): 3단계에서 고르고 다음 학습지에도 이어 쓴다
    ss.form, ss.form_rev = None, 0  # 내 학습지 양식: 새 학습지를 만들어도 끌 때까지 계속 쓴다
    ss.grade, ss.subject, ss.fusion_subjects = 3, "국어", []
    # 주소 끝 ?mode=single|fusion|tools 로 바로 그 화면을 열 수 있다 (예전 parent/teacher도 받음).
    _q = st.query_params.get("mode", "")
    _q = {"parent": "single", "teacher": "tools"}.get(_q, _q)
    ss.page = {"single": "s1", "fusion": "f1", "tools": "tools"}.get(_q, "home")
    set_worksheet(Worksheet(title="새 학습지"))
    set_theme(Theme())


def go(page: str) -> None:
    ss.page = page


def _sync(target: str, widget: str) -> None:
    """위젯 값을 화면이 바뀌어도 남는 칸에 옮겨 둔다."""
    ss[target] = ss[widget]


def md(text: object) -> str:
    """화면 글(마크다운)에서 '1~2장 … 5~20초'처럼 ~가 두 번 나오면 그 사이가 취소선이 되므로 ~를 글자로 바꾼다."""
    return str(text).replace("~", "\\~")


@contextmanager
def ai_status(what: str):
    """AI 작업 중 진행 상황(어느 모델로 만드는 중인지, 모델을 바꿨는지)을 보여 준다."""
    box = st.status(md(f"{what}… 응답이 늦거나 혼잡하면 정한 대기 시간 안에서 멈춥니다"))
    token = llm.progress.set(lambda msg: box.update(label=md(f"{what} — {msg}")))
    try:
        yield box
    except Exception:
        box.update(label=f"{what} — 실패", state="error")
        raise
    else:
        box.update(label=f"{what} — 완료", state="complete")
    finally:
        llm.progress.reset(token)


@contextmanager
def generation_card(title: str, message: str, note: str, step: int = 0):
    """학습지를 만드는 동안 화면 전체를 덮고 가운데에 큰 진행 카드를 띄운다 (뒤 화면은 어차피 쓸 수 없다)."""
    box = st.empty()

    def show(msg: str) -> None:
        nonlocal step
        step = progress_card.step_of(msg, step)
        box.html(progress_card.html(title, msg, step, note))

    show(message)
    token = llm.progress.set(show)
    try:
        yield
    finally:
        llm.progress.reset(token)
        box.empty()


def _focus(bid: str) -> None:
    ss.open_id = bid


# 키: 이 컴퓨터(.env, LOCAL) 또는 이 브라우저에 기억해 둔 것. 사이드바의 키 입력칸보다 먼저.
if "w_api_key" not in ss:
    ss.w_api_key = os.getenv("GEMINI_API_KEY", "").strip() if LOCAL else ""  # 인터넷판은 서버 키를 절대 쓰지 않는다
generation_busy = ss.page == 'generation_running'
if not LOCAL and not generation_busy:
    _browser_key_sync()

# =====================================================================
# 사이드바: 처음으로 · 설정 (자주 안 쓰는 것은 접어 둔다)
# =====================================================================
with st.sidebar:
    st.markdown("## 📝 한장" + (f" :gray-badge[v{APP_VERSION}]" if APP_VERSION else "") + " :small[:gray[(made by 백)]]")
    st.caption("누구나 쉽게 만드는 A4 학습지")
    st.button("🏠 처음 화면으로", width="stretch", on_click=go, args=("home",), disabled=generation_busy)
    if ss.ws["blocks"] and ss.page != "result":
        st.button("✏️ 만들던 학습지로", width="stretch", on_click=go, args=("result",), disabled=generation_busy)
    st.divider()
    env_key = os.getenv("GEMINI_API_KEY", "").strip() if LOCAL else ""  # 인터넷판은 서버 키를 절대 쓰지 않는다
    # 키 칸은 접지 않는다: 키를 넣으면 바로 아래에서 저장할 수 있게
    api_key = st.text_input(
        "🔑 Gemini API 키", type="password", key="w_api_key", on_change=_key_typed, disabled=generation_busy,
        help=f"{KEY_URL} 에서 무료로 받을 수 있어요. 받는 방법은 아래 '키 받는 방법'을 보세요.",
    ).strip()
    st.link_button("🔑 API 키 발급받기 ↗", KEY_URL, width="stretch",
                   help="새 탭에서 Google AI Studio의 API 키 발급 페이지를 열어요.")
    if LOCAL:
        if api_key and api_key != env_key:
            st.button("💾 이 컴퓨터에 키 기억하기", on_click=_remember_key, args=(api_key,), width="stretch", type="primary", disabled=generation_busy,
                      help="다음에 열 때 키를 다시 넣지 않아도 돼요. 이 컴퓨터를 다른 사람과 같이 쓰면 누르지 마세요.")
        elif env_key:
            st.caption("🔑 이 컴퓨터에 기억해 둔 키를 쓰고 있어요.")
            st.button("기억한 키 지우기", on_click=_remember_key, args=("",), width="stretch", disabled=generation_busy)
    else:
        probe, saved = ss.get("key_probe", ""), ss.get("key_saved", "")
        if ss.get("key_remembered"):
            st.caption("🔑 이 브라우저에 저장해 두었어요. 다음에 열 때도 자동으로 채워져요." +
                       (" ✅ 저장하고 다시 읽어 확인했어요." if saved == "saved" else ""))
            st.button("저장한 키 지우기", on_click=_forget_browser_key, width="stretch", key="forget_browser_key", disabled=generation_busy,
                      help="여러 사람이 쓰는 컴퓨터라면 다 쓴 뒤에 지워 주세요.")
        elif api_key:
            st.button("💾 이 브라우저에 키 저장", on_click=_save_browser_key, width="stretch", type="primary", disabled=generation_busy,
                      key="save_browser_key",
                      help="다음에 접속할 때 키가 자동으로 채워져요. 키는 이 컴퓨터의 이 브라우저에만 남고 서버에는 저장되지 않아요.")
            st.caption("저장하지 않으면 새로 고침하거나 창을 닫을 때 지워져요. 여러 사람이 같이 쓰는 공용 컴퓨터에서는 저장하지 마세요.")
        if saved in ("savefail:format", "savefail:empty"):
            st.warning("⚠️ 키를 알아보지 못해 저장하지 못했어요. 키를 다시 복사해 붙여 넣은 뒤 저장해 주세요.")
        elif probe.startswith("blocked") or probe == "readback" or saved.startswith("savefail"):
            st.warning("⚠️ 이 브라우저가 이 사이트에 저장하는 것을 막고 있어서 키를 저장할 수 없어요. 브라우저 설정의 "
                       "'쿠키 및 사이트 데이터'에서 hanjang.streamlit.app을 허용하거나, 포터블판을 써 주세요. "
                       f"(확인 결과: {md(probe if probe != 'ok' else saved)})")
    if not api_key:
        with st.popover("키 받는 방법", width="stretch"):
            key_help()
    with st.expander("⚙️ AI 모델 고르기"):
        model = st.selectbox(
            "AI 모델", llm.GENERATION_MODELS, format_func=lambda m: llm.MODEL_LABELS.get(m, m), disabled=generation_busy,
            help="기본은 3.5 Flash Lite입니다. 모든 모델에서 같은 내용 검토를 거칩니다. 고른 모델이 붐비거나 오래 걸리면 다른 모델로 바꿔 시도합니다.",
        )
    st.caption(PRIVACY)
    st.caption("도움말: 막히면 🏠 처음 화면으로 돌아가 다시 시작해도 만들던 학습지는 남아 있어요.")

level = ss.doc_level = level_key(ss.doc_level)  # 예전 값(중·고등학교)은 5~6학년으로
show_answers = ss.answers_on
footer = ss.footer_text


def step_bar(steps: list[str], current: int) -> None:
    parts = []
    for i, name in enumerate(steps, 1):
        cls = "on" if i == current else ("done" if i < current else "")
        parts.append(f'<span class="{cls}">{"✓ " if i < current else ""}{i}. {name}</span>')
    st.html('<div class="hj-step">' + "".join(parts) + "</div>")


# =====================================================================
# 고치기 (구성요소 편집기)
# =====================================================================
def _text_value(b: dict, field: str) -> str:
    if field == "items":
        return "\n".join(b.get("items", []))
    if field == "rows":
        return "\n".join(" | ".join(r) for r in b.get("rows", []))
    return b.get(field, "")


def _store(b: dict, field: str, value) -> None:
    if field == "items":
        b["items"] = [line.strip() for line in value.splitlines() if line.strip()]
    elif field == "rows":
        b["rows"] = [[c.strip() for c in line.split("|")] for line in value.splitlines() if line.strip()]
    else:
        b[field] = value


def _snapshot() -> None:
    """되돌리기용: 구조를 바꾸기 바로 앞의 학습지를 기억한다 (최근 30번)."""
    hist = ss.setdefault("ws_hist", [])
    hist.append(copy.deepcopy(ss.ws))
    del hist[:-30]


def _undo() -> bool:
    hist = ss.get("ws_hist") or []
    if not hist:
        return False
    old = ss.ws
    ss.ws = hist.pop()
    # 되살린 칸의 입력칸이 기억된 옛 값이 아니라 되살린 값으로 다시 그려지게 한다
    ids = {b["_id"] for b in old["blocks"] + ss.ws["blocks"]}
    for k in [k for k in list(ss.keys()) if isinstance(k, str) and k.split("_", 1)[0] in ids]:
        del ss[k]
    return True


def _move(i: int, d: int) -> None:
    blocks = ss.ws["blocks"]
    j = i + d
    if 0 <= j < len(blocks):
        _snapshot()
        blocks[i], blocks[j] = blocks[j], blocks[i]
        ss.open_id = blocks[j]["_id"]


def _copy(i: int) -> None:
    _snapshot()
    b = {**ss.ws["blocks"][i], "_id": _new_id()}
    ss.ws["blocks"].insert(i + 1, b)
    ss.open_id = b["_id"]


def _delete(i: int) -> None:
    _snapshot()
    ss.ws["blocks"].pop(i)


def _set_image(bid: str) -> None:
    """그림 파일을 올리면 인쇄에 알맞은 크기로 줄여 학습지에 넣는다."""
    f = ss.get(f"{bid}_imgup")
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    ss.open_id = bid
    if f is None or b is None:
        return
    try:
        b["image"] = images.to_data_uri(f.getvalue())
    except images.ImageError as e:
        ss[f"{bid}_imgerr"] = str(e)


def _clear_image(bid: str) -> None:
    for x in ss.ws["blocks"]:
        if x["_id"] == bid:
            x["image"] = ""
    ss.pop(f"{bid}_imgup", None)  # 올렸던 파일 칸도 비운다
    ss.open_id = bid


def _diagram_editor(b: dict, bid: str, field: str = "diagram", prefix: str = "dg") -> None:
    """도식: 종류를 고르면 그 종류에 맞는 칸이 나온다. 그림은 오른쪽 미리보기에서 바로 보인다.
    field="figure"면 문항 안 그림을 고친다(위젯 키는 prefix로 구분)."""
    spec = b.get(field) or {}
    kinds = list(diagrams.KINDS)
    kind = st.selectbox(
        "그림 종류", kinds, index=kinds.index(spec["kind"]) if spec.get("kind") in kinds else 0,
        format_func=lambda k: f"{diagrams.KINDS[k][0]} — {diagrams.KINDS[k][1].split('.')[0]}",
        key=f"{bid}_{prefix}_kind", on_change=_focus, args=(bid,),
    )
    defaults = diagrams.KINDS[kind][2]
    cur = {**defaults, **(spec if spec.get("kind") == kind else {})}
    new = {"kind": kind}
    shown, got = {}, {}  # 칸에 처음 보인 값과 지금 값 — 아무 칸도 바꾸지 않았으면 원래 그림을 그대로 둔다

    def items(text: str, sep: str | None) -> list[str]:
        """목록 칸의 글 → 값 목록. 가운데 빈 칸은 자리를 지키려고 남기고(빈 말풍선·그림 없는 단계), 끝의 빈 칸만 뺀다."""
        out = [t.strip() for t in text.replace("\r", "").split("\n" if sep is None else sep)]
        while out and not out[-1] and sep is not None:  # 여러 줄 칸의 끝 빈 줄은 빈 말풍선일 수 있어 남긴다(정리는 normalize가)
            out.pop()
        return out

    cols = st.columns(2)
    for n, (name, default) in enumerate(defaults.items()):
        label = diagrams.PARAM_LABELS.get(name, name)
        key = f"{bid}_{prefix}_{kind}_{name}"
        col = cols[n % 2]
        if name in diagrams.CHOICES and not isinstance(default, list):
            opts = list(diagrams.CHOICES[name])
            if name == "item" and cur[name] not in opts:
                opts.append(cur[name])  # 이모지 그림
            shown[name] = cur[name] if cur[name] in opts else opts[0]
            new[name] = got[name] = col.selectbox(label, opts, index=opts.index(shown[name]),
                                                  format_func=lambda v, n=name: diagrams.CHOICES[n].get(v, v),
                                                  key=key, on_change=_focus, args=(bid,))
        elif isinstance(default, bool):
            shown[name] = bool(cur[name])
            new[name] = got[name] = col.checkbox(label, value=shown[name], key=key, on_change=_focus, args=(bid,))
        elif isinstance(default, int) and name in diagrams.DECIMAL:  # 36.5 °C처럼 소수 눈금 값
            shown[name] = float(cur[name])
            new[name] = got[name] = col.number_input(label, value=shown[name], step=0.5, format="%g", key=key,
                                                     on_change=_focus, args=(bid,))
        elif isinstance(default, int):
            shown[name] = int(cur[name])
            new[name] = got[name] = col.number_input(label, value=shown[name], step=1, key=key, on_change=_focus, args=(bid,))
        elif isinstance(default, list) and name in diagrams.MULTILINE:  # 말·사건·때: 쉼표가 들어갈 수 있어 한 줄에 하나
            shown[name] = "\n".join(str(x) for x in cur[name])
            got[name] = col.text_area(label, value=shown[name], key=key, on_change=_focus, args=(bid,))
            new[name] = items(got[name], None)
        elif isinstance(default, list):
            names = diagrams.CHOICES.get(name, {})  # 회로 부품처럼 정해진 값은 한국어 이름으로 보여 준다
            shown[name] = ", ".join(str(names.get(x, x)).removesuffix(".0") for x in cur[name])
            got[name] = col.text_input(label, value=shown[name], key=key, on_change=_focus, args=(bid,))
            new[name] = items(got[name], ",")
        else:
            shown[name] = str(cur[name])
            new[name] = got[name] = col.text_input(label, value=shown[name], key=key, on_change=_focus, args=(bid,))
    if kind == "groups":
        st.caption("모양에 🌰 ⚽ 🍎 같은 그림(이모지)을 쓰려면 아래 칸에 붙여 넣으세요.")
        shown["_emoji"] = cur["item"] if len(str(cur["item"])) <= 3 else ""
        emo = got["_emoji"] = st.text_input("그림으로 바꾸기 (이모지 하나)", value=shown["_emoji"],
                                            key=f"{bid}_{prefix}_groups_emoji", on_change=_focus, args=(bid,))
        if emo.strip():
            new["item"] = emo.strip()
    untouched = spec.get("kind") == kind and shown == got and diagrams.normalize(new) != spec
    if not (untouched and diagrams.normalize(spec)):  # 화면을 다시 그리기만 했는데 그림이 바뀌면 안 된다
        b[field] = diagrams.normalize(new)
    if not b[field]:
        st.warning("이 값으로는 그릴 수 없어요. 숫자와 항목 수를 확인해 주세요.")


def _figure_editor(b: dict, bid: str) -> None:
    """문항 안 그림: 켜면 도식 칸이 나오고, 그림이 문항 글 옆(좁은 그림)이나 아래(넓은 그림)에 붙는다."""
    on = st.checkbox("이 문항에 그림 넣기", value=bool(b.get("figure")), key=f"{bid}_fig_on", on_change=_focus, args=(bid,),
                     help="시계·각도·도형처럼 좁은 그림은 문항 오른쪽에, 그래프·수직선은 문항 아래에 붙어요.")
    if on:
        _diagram_editor(b, bid, field="figure", prefix="fig")
    else:
        b["figure"] = {}


def _add(kind: str) -> None:
    b = {
        "type": kind, "title": "", "body": "", "items": [], "source": "", "rows": [], "lines": 0,
        "image": "", "size": "m", "_id": _new_id(),
    }
    if kind == "table":
        b["rows"] = [["항목", "내용"], ["", ""]]
    if kind == "diagram":
        b["diagram"] = diagrams.normalize({"kind": "groups"})
    ss.ws["blocks"].append(b)
    ss.open_id = b["_id"]


def _start_blank() -> None:
    set_worksheet(Worksheet(title="새 학습지"))
    ss.last_req = None
    ss.page = "result"


def _load_sample() -> None:
    set_worksheet(Worksheet.model_validate_json(SAMPLE.read_text(encoding="utf-8")))


def _open_saved(widget_key: str) -> None:
    """저장한 HTML(또는 예전 JSON)을 올리면 내용·모양·학년·꼬리말을 그대로 되살린다."""
    f = ss.get(widget_key)
    if f is None:
        return
    try:
        saved = unpack(f.name, f.getvalue())
    except LoadError as e:
        ss.open_msg = ("error", str(e))
        return
    _apply_saved(saved)


def _apply_saved(saved) -> None:
    set_worksheet(saved.worksheet)
    if saved.theme:
        set_theme(saved.theme)
    if saved.level:
        ss.doc_level = level_key(saved.level)
    if saved.footer is not None:
        ss.footer_text = saved.footer
    if saved.show_answers is not None:
        ss.answers_on = saved.show_answers
    set_form(saved.form)  # 양식에 넣어 저장한 파일이면 그 양식도 되살린다
    ss.decoration = saved.decoration.model_dump() if saved.decoration else None
    ss.last_req = None
    ss.p_msg = ("warning", f"'{saved.worksheet.title}'을(를) 열었어요. 더 새 버전의 한장에서 저장한 파일이라 이 버전이 모르는 내용"
                "(예: 새 그림 기능)은 빠졌을 수 있어요. 내용을 확인한 뒤 고치고 저장하세요.") if saved.newer else \
        ("success", f"'{saved.worksheet.title}'을(를) 열었어요. 이어서 고치고 저장하세요.")
    ss.page = "result"


_tab_copy = st.components.v2.component("hanjang_tab_copy", js=recovery.JS)
_vault_comp = st.components.v2.component("hanjang_vault", js=vault.JS)


def vault_box(mode: str = "home") -> None:
    """이 기기 브라우저 보관함(localStorage · 최대 12장)과 이번 주 공부 도장판."""
    if mode == "save":
        entry = vault.make_entry(
            current_worksheet(), current_theme(), ss.doc_level, ss.footer_text,
            ss.answers_on, current_form(), current_decoration(),
            warnings=ss.get("generation_warnings", []), per_page=ss.per_page_on,
            manual=ss.get("manual_answers", False) or not ss.auto_answer,
        )
        _vault_comp(key="vault_save", data={"mode": "save", "entry": entry}, on_pref_change=lambda: None)
        return
    ev = _vault_comp(key="vault_home", data={"mode": "home"}, on_open_change=lambda: None)
    if data := getattr(ev, "open", None):
        try:
            doc, warnings, per_page, manual = recovery.restore(data)
        except (ValueError, TypeError, LoadError, RecursionError):
            st.error("보관함 학습지를 읽지 못했어요. 내려받은 파일이 있다면 파일로 열어 주세요.")
            return
        _apply_saved(doc)
        ss.generation_warnings = warnings
        ss.manual_answers = manual
        ss.per_page_on = per_page
        ss.p_msg = ("success", f"이 기기 보관함에서 '{doc.worksheet.title}'을(를) 열었어요.")
        st.rerun()


def tab_copy(save=False):
    if save and ss.get("recovery_off"):
        st.button("이 탭에 임시 저장 다시 켜기", on_click=ss.pop, args=("recovery_off", None))
        return
    raw = None
    if save:
        raw = recovery.snapshot(current_worksheet(), current_theme(), ss.doc_level, ss.footer_text,
                                ss.answers_on, current_form(), current_decoration(),
                                warnings=ss.get("generation_warnings", []), per_page=ss.per_page_on,
                                manual=ss.get("manual_answers", False) or not ss.auto_answer)
    event = _tab_copy(key="tab_save" if save else "tab_open", data={"sheet": raw},
                      on_open_change=lambda: None, on_cleared_change=lambda: None)
    if getattr(event, "cleared", False):
        ss.recovery_off = True
        st.rerun()
    if not save and (data := getattr(event, "open", None)):
        try:
            doc, warnings, per_page, manual = recovery.restore(data)
        except (ValueError, TypeError, LoadError, RecursionError):
            st.error("임시본을 읽지 못했어요. 따로 받은 학습지 파일을 열어 주세요.")
            return
        _apply_saved(doc)
        ss.generation_warnings = warnings
        ss.manual_answers = manual
        ss.per_page_on = per_page
        ss.p_msg = ("warning", "임시본을 열었어요. 정답과 검토 안내를 다시 확인해 주세요.")
        st.rerun()


def _snippet(b: dict) -> str:
    """고치기 목록에서 구성요소를 알아보기 쉽게 내용 앞부분을 보여 준다."""
    t = b.get("title") or b.get("body") or (b.get("items") or [""])[0]
    if not t and b["type"] == "diagram" and b.get("diagram"):
        t = diagrams.KINDS[b["diagram"]["kind"]][0]
    t = re.sub(r"\s+", " ", re.sub(r"\[\[(.*?)\]\]", "□", t)).strip()
    return md(t[:30] + "…" if len(t) > 30 else t)


def _context() -> dict:
    ws = ss.ws
    who = f"초등 {ss.grade}학년" if ss.get("last_req") else LEVELS[level]["label"]
    return {"title": ws["title"], "subject": ws["subject"], "unit": ws["unit"], "goals": ws["goals"], "level": who}


def _describe(b: dict) -> str:
    """AI 추천안을 읽기 쉬운 글로."""
    lines = [f"**{TYPE_LABEL.get(b['type'], b['type'])}**"]
    if b.get("title"):
        lines.append(f"제목: {b['title']}")
    if b.get("body"):
        lines.append(re.sub(r"\[\[(.*?)\]\]", r"(빈칸: \1)", b["body"]))
    for k, it in enumerate(b.get("items") or [], 1):
        lines.append(f"{'①②③④⑤⑥⑦⑧⑨⑩'[k - 1] if b['type'] == 'multiple_choice' and k <= 10 else '-'} {it}")
    for fkey in ("diagram", "figure"):
        if b.get(fkey):
            lines.append(f"그림: {diagrams.KINDS[b[fkey]['kind']][0]} {json.dumps({k: v for k, v in b[fkey].items() if k != 'kind'}, ensure_ascii=False)}")
    if b.get("answer"):
        lines.append(f"✅ 정답: {b['answer']}")
    if b.get("solution"):
        lines.append(f"💡 해설: {b['solution']}")
    return md("  \n".join(lines))


def _apply_suggestion(bid: str) -> None:
    sugg = ss.pop(f"{bid}_sugg", None)
    ss.pop(f"{bid}_sugg_instr", None)
    if not sugg:
        return
    _snapshot()
    for blk in ss.ws["blocks"]:
        if blk["_id"] == bid:
            blk.clear()
            blk.update(sugg)
            blk["_id"] = bid
    # 이 구성요소의 입력칸들이 새 값으로 다시 그려지도록 기억된 입력값을 지운다.
    for k in [k for k in list(ss.keys()) if isinstance(k, str) and k.startswith(f"{bid}_") and not k.startswith(f"{bid}_exp")]:
        del ss[k]
    ss.open_id = bid


def _drop_suggestion(bid: str) -> None:
    ss.pop(f"{bid}_sugg", None)
    ss.pop(f"{bid}_sugg_instr", None)


def _ask_ai(b: dict, bid: str, instruction: str) -> None:
    try:
        with ai_status("AI가 고칠 안을 만드는 중"):
            new = llm.revise_block(api_key=api_key, block=b, instruction=instruction, context=_context(), model=model)
    except llm.AnalyzeError as e:
        st.error(str(e))
        return
    ss[f"{bid}_sugg"] = new.model_dump()
    ss[f"{bid}_sugg_instr"] = instruction
    ss.open_id = bid
    st.rerun()


_CONTENT_FIELDS = {"body", "items"}  # 이 칸을 고치면 정답·해설이 달라질 수 있다
_ANSWER_TYPES = {"short_answer", "essay", "multiple_choice", "fill_blank", "ox", "drawing"}  # 정답·해설 칸이 있는 문항
_ANSWER_ONLY = ("선생님이 이 문항의 문제 글·선택지를 직접 고쳤다. 문제 글·선택지·진술문은 한 글자도 바꾸지 말고 그대로 두고, "
                "고친 문제에 맞는 정답(answer)과 해설(solution)만 새로 정확히 쓴다. 계산은 반드시 다시 확인한다. "
                "선택형 정답은 '③ 눈이 내린다'처럼 번호와 선택지를, O/X는 '(1) O (2) X'처럼 쓴다.")


def _content_changed(bid: str) -> None:
    """문제 글·선택지를 손으로 고치면: 그 칸을 펼쳐 두고, 켜져 있으면 정답·해설 다시 맞추기를 예약한다(값이 저장된 뒤에 한다)."""
    ss.open_id = bid
    if ss.get("auto_answer", True) and not ss.get("manual_answers"):
        pending = ss.setdefault("answer_pending", [])
        if bid not in pending:
            pending.append(bid)


def _refresh_answers(bids: list[str]) -> None:
    """고친 문항의 정답·해설만 AI가 다시 쓰고(문제 글은 그대로), 계산 문제는 프로그램이 한 번 더 검산한다."""
    blocks = {b["_id"]: b for b in ss.ws["blocks"]}
    todo = [blocks[b] for b in bids if b in blocks and blocks[b]["type"] in _ANSWER_TYPES]
    if not todo:
        return
    if not api_key:
        ss.preview_msg = "API 키가 없어 정답·해설을 다시 맞추지 못했어요. 왼쪽 API 키 칸에 키를 넣어 주세요."
        return
    grade = ss.grade if ss.get("last_req") else {"lower": 2, "elementary": 4, "upper": 6}[level]
    done, notes = 0, []
    with ai_status("고친 문제에 맞게 정답·해설을 다시 맞추는 중"):
        for b in todo:
            try:
                new = llm.revise_block(api_key=api_key, block=b, instruction=_ANSWER_ONLY, context=_context(), model=model)
            except llm.AnalyzeError as e:
                notes.append(f"{TYPE_LABEL[b['type']]}: 정답·해설을 다시 맞추지 못했어요 ({str(e).splitlines()[0]})")
                continue
            if b["type"] != "fill_blank":  # 빈칸 채우기 정답은 본문의 [[정답]]에서 바로 나온다
                b["answer"] = new.answer
            b["solution"] = new.solution
            one = Worksheet(blocks=[Block.model_validate({k: v for k, v in b.items() if k != "_id"})])
            fixes = verify.check(one, reduce=grade >= 5)  # 계산 문제는 정답을 프로그램이 다시 계산
            if fixes:
                fixed = one.blocks[0]
                b["body"], b["items"], b["answer"] = fixed.body, fixed.items, fixed.answer
                notes += fixes
            _forget_widgets(b["_id"])
            done += 1
    msg = f"고친 문제에 맞게 정답·해설을 다시 맞췄어요 ({done}개)." if done else ""
    ss.preview_msg = " ".join([msg] + notes).strip()


def _ai_help(b: dict, bid: str) -> None:
    """선택한 문항 바로 위의 '✨ AI에게 부탁하기' 카드: 팝오버에 숨기지 않고 바로 노출한다."""
    if b["type"] == "image":
        return
    sugg = ss.get(f"{bid}_sugg")
    if sugg:
        with st.container(border=True):
            st.markdown("**✨ AI 추천안** — 마음에 들면 '이대로 적용'을 눌러 주세요")
            st.markdown(_describe(sugg))
            c1, c2, c3 = st.columns(3)
            c1.button("✅ 이대로 적용", key=f"{bid}_sg_ok", type="primary", width="stretch", on_click=_apply_suggestion, args=(bid,))
            if c2.button("🔄 다른 안", key=f"{bid}_sg_again", width="stretch"):
                _ask_ai(b, bid, ss.get(f"{bid}_sugg_instr", "") + "\n(앞 추천과 다른 새로운 안으로)")
            c3.button("취소", key=f"{bid}_sg_no", width="stretch", on_click=_drop_suggestion, args=(bid,))
        return
    is_question = b["type"] in QUESTION_TYPES
    actions = ["easier", "harder", "another", "polish"]
    if b["type"] in ("section",):
        actions = ["polish", "another"]
    with st.container(border=True):
        st.markdown("**✨ AI에게 이 칸만 부탁하기**")
        st.caption("누르면 추천안을 먼저 보여 드려요. 마음에 들 때만 바뀌어요.")
        cols = st.columns(2)
        for n, key in enumerate(actions):
            label, instr = llm.REVISE_ACTIONS[key]
            if key == "another" and not is_question:
                label = "🔄 다른 내용으로"
            if cols[n % 2].button(label, key=f"{bid}_ai_{key}", width="stretch"):
                _ask_ai(b, bid, instr)
        with st.form(f"{bid}_ai_form", border=False):
            c1, c2 = st.columns([3.2, 1], vertical_alignment="bottom")
            wish = c1.text_input("직접 부탁하기", key=f"{bid}_ai_wish", label_visibility="collapsed",
                                 placeholder="예: 숫자를 100보다 작게 / 축구 이야기로 바꿔 줘")
            asked = c2.form_submit_button("부탁", type="primary", width="stretch")
        if asked and wish.strip():
            _ask_ai(b, bid, wish)


def _selected_block_index() -> int | None:
    """오른쪽 1문항 집중 편집 패널에 열 블록의 인덱스를 돌려준다. 비어 있으면 첫 문항(없으면 0번)을 고른다."""
    blocks = ss.ws["blocks"]
    if not blocks:
        return None
    oid = ss.get("open_id")
    for idx, blk in enumerate(blocks):
        if blk["_id"] == oid:
            return idx
    pick = next((idx for idx, blk in enumerate(blocks) if blk["type"] in QUESTION_TYPES), 0)
    ss.open_id = blocks[pick]["_id"]
    return pick


def _select_block(bid: str) -> None:
    ss.open_id = bid
    ss.preview_scroll_sel = True


def _mc_correct_index(b: dict) -> int:
    """객관식 정답 문자열('② 523명' 등)에서 현재 정답 보기 번호(0-based)를 찾는다. 못 찾으면 -1."""
    from worksheet_maker.render import CIRCLED
    ans = (b.get("answer") or "").strip()
    if ans and ans[0] in CIRCLED:
        idx = CIRCLED.index(ans[0])
        return idx if idx < len(b.get("items") or []) else -1
    m = re.match(r"^\(?(\d{1,2})[).번]?", ans)
    if m:
        idx = int(m.group(1)) - 1
        return idx if 0 <= idx < len(b.get("items") or []) else -1
    return -1


def _mc_set_correct(bid: str, opt_idx: int) -> None:
    from worksheet_maker.render import CIRCLED
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    if not b or not (0 <= opt_idx < len(b.get("items") or [])):
        return
    _snapshot()
    mark = CIRCLED[opt_idx] if opt_idx < len(CIRCLED) else f"{opt_idx + 1}."
    b["answer"] = f"{mark} {b['items'][opt_idx]}"
    ss.pop(f"{bid}_answer", None)
    ss.open_id = bid


def _mc_add_opt(bid: str) -> None:
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    if not b or len(b.get("items") or []) >= 10:
        return
    _snapshot()
    b.setdefault("items", []).append("새 보기")
    _forget_widgets(bid)
    ss.open_id = bid


def _mc_del_opt(bid: str, opt_idx: int) -> None:
    from worksheet_maker.render import CIRCLED
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    items = b.get("items") or [] if b else []
    if not b or len(items) <= 2 or not (0 <= opt_idx < len(items)):
        return
    _snapshot()
    cur = _mc_correct_index(b)
    items.pop(opt_idx)
    if cur >= 0:
        new_idx = min(cur if cur < opt_idx else max(0, cur - 1), len(items) - 1)
        b["answer"] = f"{CIRCLED[new_idx]} {items[new_idx]}"
    _forget_widgets(bid)
    ss.open_id = bid


def _mc_items_editor(b: dict, bid: str) -> None:
    """객관식 보기 편집: 한 줄씩 입력 + 왼쪽 동그라미 버튼 한 번으로 정답 지정."""
    from worksheet_maker.render import CIRCLED
    items = list(b.get("items") or [])
    cur_ans = _mc_correct_index(b)
    st.caption("보기 — 왼쪽 번호를 누르면 정답으로 바로 지정돼요")
    changed_any = False
    for k, opt in enumerate(items):
        mark = CIRCLED[k] if k < len(CIRCLED) else str(k + 1)
        is_ok = k == cur_ans
        c1, c2, c3 = st.columns([0.9, 4.5, 0.7], vertical_alignment="center")
        c1.button(f"✓{mark}" if is_ok else mark, key=f"{bid}_mcok_{k}",
                  type="primary" if is_ok else "secondary",
                  help="이 보기를 정답으로 지정", on_click=_mc_set_correct, args=(bid, k), width="stretch")
        new_val = c2.text_input(f"보기 {k + 1}", value=opt, key=f"{bid}_mcopt_{k}",
                                label_visibility="collapsed", on_change=_content_changed, args=(bid,))
        if new_val != opt:
            items[k] = new_val
            changed_any = True
        c3.button("✕", key=f"{bid}_mcdel_{k}", disabled=len(items) <= 2,
                  help="이 보기 지우기", on_click=_mc_del_opt, args=(bid, k), width="stretch")
    if changed_any:
        b["items"] = items
        if 0 <= cur_ans < len(items):
            mark = CIRCLED[cur_ans] if cur_ans < len(CIRCLED) else f"{cur_ans + 1}."
            b["answer"] = f"{mark} {items[cur_ans]}"
            ss.pop(f"{bid}_answer", None)
    if len(items) < 5:
        st.button("＋ 보기 추가", key=f"{bid}_mcadd", on_click=_mc_add_opt, args=(bid,))


def _ox_add_item(bid: str) -> None:
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    if not b:
        return
    _snapshot()
    b.setdefault("items", []).append("새 O/X 문장을 적어 주세요.")
    _forget_widgets(bid)
    ss.open_id = bid


def _ox_del_item(bid: str, idx: int) -> None:
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    items = b.get("items") or [] if b else []
    if not b or len(items) <= 1 or not (0 <= idx < len(items)):
        return
    _snapshot()
    items.pop(idx)
    _forget_widgets(bid)
    ss.open_id = bid


def _ox_items_editor(b: dict, bid: str) -> None:
    """O/X 진술문 편집: 한 문장씩 깔끔하게."""
    items = list(b.get("items") or [])
    st.caption("O / X 문장")
    changed = False
    for k, stmt in enumerate(items):
        c1, c2 = st.columns([5.2, 0.7], vertical_alignment="center")
        new_val = c1.text_input(f"문장 ({k + 1})", value=stmt, key=f"{bid}_oxit_{k}",
                                label_visibility="collapsed", on_change=_content_changed, args=(bid,))
        if new_val != stmt:
            items[k] = new_val
            changed = True
        c2.button("✕", key=f"{bid}_oxdel_{k}", disabled=len(items) <= 1,
                  help="문장 지우기", on_click=_ox_del_item, args=(bid, k), width="stretch")
    if changed:
        b["items"] = items
    st.button("＋ 문장 추가", key=f"{bid}_oxadd", on_click=_ox_add_item, args=(bid,))


def _append_blank(bid: str) -> None:
    b = next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)
    if not b:
        return
    _snapshot()
    cur = (b.get("body") or "").rstrip()
    b["body"] = (cur + " [[정답]]").strip()
    ss.pop(f"{bid}_body", None)
    ss.open_id = bid


def _render_field(b: dict, bid: str, field: str, label: str) -> None:
    """구성요소 필드 하나를 알맞은 입력 위젯으로 그린다."""
    key = f"{bid}_{field}"
    if field == "diagram":
        _diagram_editor(b, bid)
    elif field == "figure":
        _figure_editor(b, bid)
    elif field == "image":
        if b.get("image"):
            st.image(images.data_uri_bytes(b["image"]), width=220)
            st.button("그림 빼기", key=f"{bid}_imgclr", on_click=_clear_image, args=(bid,))
        st.file_uploader(
            "그림 파일 넣기 (사진·그림)" if not b.get("image") else "다른 그림으로 바꾸기", type=images.ACCEPT,
            key=f"{bid}_imgup", on_change=_set_image, args=(bid,),
        )
        if f"{bid}_imgerr" in ss:
            st.error(ss.pop(f"{bid}_imgerr"))
    elif field == "size":
        sizes = list(IMAGE_SIZES)
        b["size"] = st.radio(
            label, sizes, index=sizes.index(b.get("size", "m")), horizontal=True,
            format_func=lambda k: IMAGE_SIZES[k][0], key=key, on_change=_focus, args=(bid,),
        )
    elif field == "lines":
        b["lines"] = st.number_input(
            label, min_value=0, max_value=20, value=int(b.get("lines") or 0),
            key=key, help="0이면 기본값", on_change=_focus, args=(bid,),
        )
    elif field == "items" and b["type"] == "multiple_choice":
        _mc_items_editor(b, bid)
    elif field == "items" and b["type"] == "ox":
        _ox_items_editor(b, bid)
    elif field in ("body", "items", "rows"):
        height = 150 if field == "body" and b["type"] in ("reading", "text") else 100
        changed = _content_changed if field in _CONTENT_FIELDS and b["type"] in _ANSWER_TYPES else _focus
        _store(b, field, st.text_area(label, value=_text_value(b, field), key=key, height=height,
                                      on_change=changed, args=(bid,)))
        if field == "body" and b["type"] == "fill_blank":
            st.button("＋ 빈칸 넣기 ([[정답]])", key=f"{bid}_addblank", on_click=_append_blank, args=(bid,))
    else:
        _store(b, field, st.text_input(label, value=_text_value(b, field), key=key, on_change=_focus, args=(bid,)))


def block_list() -> None:
    """1문항 집중 편집 패널: 왼쪽 학습지에서 고른 1개 문항만 깔끔하게 보여 주고, 나머지는 목차·접이식으로 정돈한다."""
    ws = ss.ws
    blocks = ws["blocks"]
    if not blocks:
        st.info("아직 내용이 없어요. 아래에서 넣을 것을 골라 ＋ 추가를 누르거나, '📝 제목·목표' 탭에서 **✨ AI로 내용 채우기**를 해 보세요.")
    else:
        idx = _selected_block_index()
        assert idx is not None
        b = blocks[idx]
        bid = b["_id"]
        q_num = sum(1 for x in blocks[: idx + 1] if x["type"] in QUESTION_TYPES) if b["type"] in QUESTION_TYPES else 0
        q_total = sum(1 for x in blocks if x["type"] in QUESTION_TYPES)
        head_text = (f"<b>{q_num}번 문항</b> · {TYPE_LABEL[b['type']]}"
                     if q_num else f"<b>{idx + 1}번째 칸</b> · {TYPE_LABEL[b['type']]}")

        # 상단 이전/다음 내비게이션
        n1, n2, n3 = st.columns([1.2, 2.3, 1.2], vertical_alignment="center")
        n1.button("◀ 이전", key="nav_prev", disabled=idx == 0, width="stretch",
                  on_click=_select_block, args=(blocks[idx - 1]["_id"],) if idx > 0 else (bid,))
        n2.markdown(f"<div style='text-align:center;font-size:13.5px;line-height:1.3'>{head_text}"
                    f"<div style='font-size:11.5px;color:#64748b'>{idx + 1} / {len(blocks)}칸</div></div>",
                    unsafe_allow_html=True)
        n3.button("다음 ▶", key="nav_next", disabled=idx >= len(blocks) - 1, width="stretch",
                  on_click=_select_block, args=(blocks[idx + 1]["_id"],) if idx < len(blocks) - 1 else (bid,))

        # 접이식 전체 목차 (한 번 눌러 원하는 문항으로 점프)
        with st.expander(f"☰ 전체 목차 ({len(blocks)}칸 · 문항 {q_total}개) — 눌러서 이동", expanded=False):
            q_seen = 0
            for j, blk in enumerate(blocks):
                if blk["type"] in QUESTION_TYPES:
                    q_seen += 1
                    tag = f"{q_seen}번 {TYPE_LABEL[blk['type']]}"
                else:
                    tag = TYPE_LABEL[blk["type"]]
                snip = _snippet(blk)
                label = f"{'▶ ' if j == idx else ''}{tag}" + (f" · {snip}" if snip else "")
                st.button(label, key=f"toc_{blk['_id']}", width="stretch",
                          type="primary" if j == idx else "secondary",
                          on_click=_select_block, args=(blk["_id"],))

        # 1구역: AI 빠른 수정 카드 (바로 노출)
        _ai_help(b, bid)

        # 2구역: 핵심 글·보기(또는 도식/그림 블록의 주 내용)
        all_fields = FIELDS[b["type"]]
        ans_fields = [(f, lab) for f, lab in all_fields if f in ("answer", "solution", "lines")]
        fig_fields = [(f, lab) for f, lab in all_fields if f == "figure"]
        core_fields = [(f, lab) for f, lab in all_fields if f not in ("answer", "solution", "lines", "figure")]
        for field, label in core_fields:
            _render_field(b, bid, field, label)

        # 3구역: 접이식 보조 설정 (정답·해설 / 그림 / 종류·순서·삭제)
        if ans_fields:
            auto_tag = " · 자동 맞춤 켜짐" if ss.get("auto_answer", True) and not ss.get("manual_answers") and b["type"] in _ANSWER_TYPES else ""
            with st.expander(f"✅ 정답 · 해설 · 답 칸{auto_tag}", expanded=False):
                for field, label in ans_fields:
                    _render_field(b, bid, field, label)
        if fig_fields:
            fig_kind = diagrams.KINDS[b["figure"]["kind"]][0] if b.get("figure") and b["figure"].get("kind") in diagrams.KINDS else ""
            fig_title = f"🖼️ 이 문항의 그림 · {fig_kind}" if fig_kind else "🖼️ 이 문항의 그림 (없음)"
            with st.expander(fig_title, expanded=False):
                for field, label in fig_fields:
                    _render_field(b, bid, field, label)

        with st.expander("🔁 문항 종류 바꾸기 · 순서 · 삭제", expanded=False):
            b["type"] = st.selectbox(
                "이 칸의 종류", list(BLOCK_TYPES), index=list(BLOCK_TYPES).index(b["type"]),
                format_func=lambda k: f"{TYPE_LABEL[k]} — {BLOCK_TYPES[k][1]}",
                key=f"{bid}_type", on_change=_focus, args=(bid,), label_visibility="collapsed",
            )
            c1, c2, c3, c4 = st.columns(4)
            c1.button("▲ 위로", key=f"{bid}_up", on_click=_move, args=(idx, -1), disabled=idx == 0, width="stretch")
            c2.button("▼ 아래로", key=f"{bid}_down", on_click=_move, args=(idx, 1), disabled=idx == len(blocks) - 1, width="stretch")
            c3.button("복사", key=f"{bid}_copy", on_click=_copy, args=(idx,), width="stretch")
            c4.button("🗑 삭제", key=f"{bid}_del", on_click=_delete, args=(idx,), width="stretch")

    with st.container(border=True):
        st.markdown("**＋ 새 문항·칸 추가**")
        c1, c2 = st.columns([3, 1])
        kind = c1.selectbox(
            "넣을 것", list(BLOCK_TYPES), format_func=lambda k: f"{TYPE_LABEL[k]} — {BLOCK_TYPES[k][1]}",
            label_visibility="collapsed", key="add_kind",
        )
        c2.button("＋ 추가", on_click=_add, args=(kind,), type="primary", width="stretch")


def header_panel() -> None:
    """제목·과목·단원·학습 목표·꼬리말 + (내용이 비었거나 직접 만들 때) AI로 내용 채우기."""
    ws = ss.ws
    r = ss.rev
    ws["title"] = st.text_input("학습지 제목", value=ws["title"], key=f"title_{r}")
    c1, c2, c3 = st.columns([1, 2, 1])
    ws["subject"] = c1.text_input("과목", value=ws["subject"], key=f"subject_{r}")
    ws["unit"] = c2.text_input("단원", value=ws["unit"], key=f"unit_{r}")
    ws["lesson"] = c3.text_input("차시", value=ws["lesson"], key=f"lesson_{r}", placeholder="3차시")
    goals = st.text_area("학습 목표 (한 줄에 하나)", value="\n".join(ws["goals"]), key=f"goals_{r}", height=80)
    ws["goals"] = [g.strip() for g in goals.splitlines() if g.strip()]
    st.text_input("꼬리말 (쪽 아래 왼쪽, 선택)", value=ss.footer_text, key="w_footer",
                  placeholder="예: ○○초등학교 3학년 / 우리 집 수학 공부", on_change=_sync, args=("footer_text", "w_footer"))
    st.divider()
    cur_coupon = ws.get("coupon", "")
    coupon_on = st.checkbox("🎟️ 맨 아래에 ‘다 풀면 칭찬 쿠폰’ 붙이기", value=bool(cur_coupon), key=f"coupon_on_{r}",
                            help="인쇄 학습지 하단과 태블릿 칭찬 상장에 점선으로 오려 쓰는 보상 쿠폰을 함께 넣어 줘요.")
    if coupon_on:
        presets = ("🍪 간식 1개", "🎲 보드게임 15분", "⭐ 칭찬 스티커 1개", "📺 자유시간 15분")
        pcols = st.columns(len(presets))
        for col, preset in zip(pcols, presets):
            if col.button(preset, key=f"cp_{r}_{preset}", width="stretch"):
                ws["coupon"] = preset
                ss[f"coupon_txt_{r}"] = preset
                st.rerun()
        ws["coupon"] = st.text_input(
            "쿠폰에 적을 약속", value=cur_coupon or presets[0], max_chars=40,
            key=f"coupon_txt_{r}", placeholder="예: 다 풀면 간식 1개!",
        ).strip()
    else:
        ws["coupon"] = ""
    ai_fill_panel(ws)


N_MIN, N_MAX = 1, 30  # 문제 수


def _set_count(prefix: str, key: str) -> None:
    n = int(max(N_MIN, min(N_MAX, ss[key] or 8)))
    ss.n_questions = n
    ss[f"{prefix}_n_sl"] = ss[f"{prefix}_n_num"] = n  # 막대와 숫자 칸을 서로 맞춘다


def question_count(prefix: str) -> None:
    """몇 문제: 막대로 끌거나 숫자를 적는다. 둘은 같은 값(ss.n_questions)을 쓴다.
    만들기 설정 폼 밖에 둔다 — 폼 안의 입력칸은 서로 맞춰 줄 수 없다."""
    ss.setdefault("n_questions", 8)
    for k in (f"{prefix}_n_sl", f"{prefix}_n_num"):
        ss.setdefault(k, ss.n_questions)
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    c1.slider("몇 문제?", N_MIN, N_MAX, key=f"{prefix}_n_sl", on_change=_set_count, args=(prefix, f"{prefix}_n_sl"),
              help="막대를 끌거나 오른쪽 칸에 숫자를 적으세요. 그만큼 안팎으로 만들어요.")
    c2.number_input("직접 적기", N_MIN, N_MAX, step=1, key=f"{prefix}_n_num",
                    on_change=_set_count, args=(prefix, f"{prefix}_n_num"))


def ai_fill_panel(ws: dict) -> None:
    """머리말을 보고 AI가 구성요소를 채운다."""
    with st.expander("✨ AI로 내용 채우기 — 위 제목·목표만 적고 누르면 문제를 만들어 줘요", expanded=not ws["blocks"]):
        question_count("t")
        with st.form("t_form", border=False):
            difficulty = st.segmented_control("난이도", list(llm.DIFFICULTY), default="standard", key="t_diff",
                                              format_func=lambda k: llm.DIFFICULTY[k][0]) or "standard"
            n_questions = ss.n_questions
            extra = st.text_input("더 바라는 점 (선택)", key="t_extra", placeholder="예: 모둠 활동 하나를 넣어 주세요")
            replace = bool(ws["blocks"]) and st.checkbox(
                f"지금 있는 내용 {len(ws['blocks'])}칸을 지우고 새로 만들기", key="t_replace", help="끄면 뒤에 이어서 붙입니다.")
            go_fill = st.form_submit_button("✨ AI로 내용 채우기", type="primary", width="stretch")
        if go_fill:
            try:
                with ai_status("학습지 내용을 만드는 중"):
                    result = llm.generate_from_outline(
                        api_key=api_key, title=ws["title"], subject=ws["subject"], unit=ws["unit"], goals=ws["goals"],
                        level_label=LEVELS[level]["label"], difficulty=difficulty, n_questions=n_questions,
                        extra=extra, model=model,
                    )
            except llm.AnalyzeError as e:
                st.error(str(e))
                return
            new = result.worksheet
            # 적어 둔 머리말은 그대로 두고, 비어 있는 칸만 AI 제안으로 채운다.
            merged = Worksheet(
                kind=ws.get("kind", "standard"),
                title=ws["title"] if ws["title"].strip() and ws["title"] != "새 학습지" else new.title,
                subject=ws["subject"] or new.subject, unit=ws["unit"] or new.unit, lesson=ws["lesson"],
                goals=ws["goals"] or new.goals,
                blocks=([] if replace else current_worksheet().blocks) + new.blocks,
            )
            set_worksheet(merged)
            ss.open_id = None
            ss.answers_on = True
            ss.p_msg = ("success", f"내용 {len(new.blocks)}칸을 만들었어요. 오른쪽 학습지를 확인하고 고칠 곳은 '✏️ 내용 고치기'에서 고쳐 주세요.")
            st.rerun()


# =====================================================================
# 학습지 모양: 예시 학습지를 작게 그려 보여 주고 눌러서 고른다
# =====================================================================
THUMB_WS = Worksheet(
    subject="수학", unit="곱셈", lesson="2차시", title="곱셈 탐험대",
    goals=["(두 자리 수)×(한 자리 수)를 계산할 수 있어요."],
    blocks=[
        Block(type="section", title="개념 익히기"),
        Block(type="concept", items=["곱셈: 같은 수를 여러 번 더하는 것", "올림: 10을 넘으면 윗자리로"]),
        Block(type="section", title="문제 풀기"),
        Block(type="short_answer", body="한 상자에 연필이 12자루씩 있어요. 3상자에는 모두 몇 자루일까요?"),
        Block(type="multiple_choice", body="계산 결과가 가장 큰 것은?", items=["21 × 3", "14 × 4", "32 × 2", "18 × 3"]),
    ],
)
THEME_DISPLAY = {"기본": "교과서 모던 (기본)"}
THEME_BLURB = {
    "기본": "상단 컬러 띠·둥근 카드·원형 번호, 교재처럼 단정한 기본 모양",
    "따뜻한 교실": "파스텔 머리말·점선 목표·알약 소제목, 포근한 초등 교실 느낌",
    "시원한 스트라이프": "굵은 제목 배너·넓은 여백·점선 구분, 문제가 많아도 시원하게",
    "교과서형": "명조체·가운데 제목, 예전 흑백 교과서 느낌",
    "활동지형": "검은 띠 소제목, 회색 카드 문제 (예전 흑백)",
    "시험지형": "네이비 2단 시험지, 점수 칸과 배점",
    "저학년 놀이형": "둥근 이름표·큰 글씨·아이콘 (예전 흑백)",
    "노트형": "공책 여백선과 번호 소제목 (예전 흑백)",
}


@st.cache_data(show_spinner=False)
def _thumb(theme_json: str) -> str:
    return render(THUMB_WS, level="elementary", theme=Theme.model_validate_json(theme_json), thumbnail=True)


@st.cache_data(show_spinner=False)
def _kind_thumb(kind: str, theme_json: str) -> str:
    ws = Worksheet.model_validate({**kinds.SAMPLES[kind], "kind": kind})
    return render(ws, level="elementary", theme=exam_theme() if kind == "test" else Theme.model_validate_json(theme_json), thumbnail=True)


def _pick_kind(kind: str, apply_now: bool) -> None:
    ss.wkind = kind
    if apply_now:  # 완성 화면: 지금 학습지의 배치도 바로 바꾼다
        ss.ws["kind"] = kind


def kind_gallery(cols_n: int = 3, height: int = 300, apply_now: bool = False) -> None:
    """학습지 유형 예시를 보여 주고 누르면 고른다. 유형마다 짜임새와 배치가 다르다."""
    cur = ss.ws.get("kind", "standard") if apply_now else ss.get("wkind", "standard")
    if cur not in kinds.ACTIVE_KINDS:
        st.caption("예전 문제 구성 방식은 그대로 열었어요. 새로 만들 때는 아래 네 가지 중에서 골라 주세요.")
    theme_json = current_theme().model_dump_json()
    cols = st.columns(cols_n)
    for i, k in enumerate(kinds.ACTIVE_KINDS):
        icon, name, desc = kinds.KINDS[k]
        with cols[i % cols_n]:
            with st.container(border=True):
                st.iframe(_kind_thumb(k, theme_json), height=height)
                st.caption(desc)
                st.button(("✅ " if k == cur else "") + f"{icon} {name}", key=f"kind_pick_{k}", width="stretch",
                          type="primary" if k == cur else "secondary", on_click=_pick_kind, args=(k, apply_now))


def _pick_theme(name: str) -> None:
    for t in list_themes():
        if t.name == name:
            set_theme(t)


# =====================================================================
# 내 학습지 양식: 올린 양식 그림 위의 칸에 문제를 넣는다
# =====================================================================
def _region_change(pi: int, ri: int, field: str, key: str) -> None:
    form = current_form()
    if not form:
        return
    r = form.pages[pi].regions[ri]
    value = ss[key]
    if field == "kind":
        r.kind = value
    elif field == "erase":
        r.erase = bool(value)
    else:  # 위·왼쪽·아래·오른쪽 (%): box는 [ymin, xmin, ymax, xmax] 0~1000
        box = list(r.box)
        box[{"top": 0, "left": 1, "bottom": 2, "right": 3}[field]] = round(float(value) * 10)
        r.box = forms.Region._clean_box(box)
    ss.form = form.model_dump()  # 입력칸 번호가 그대로라 form_rev는 올리지 않는다


def _region_add(pi: int) -> None:
    form = current_form()
    if form:
        form.pages[pi].regions.append(forms.Region())
        set_form(form)


def _region_delete(pi: int, ri: int) -> None:
    form = current_form()
    if form:
        form.pages[pi].regions.pop(ri)
        set_form(form)


def _region_editor(form: forms.Form) -> None:
    rev = ss.get("form_rev", 0)
    st.caption("빨간 칸에 문제가, 파란 칸에 제목이 들어가요. 칸이 어긋나면 아래 숫자를 고치세요 — "
               "종이 맨 위(왼쪽)에서 몇 % 떨어졌는지예요.")
    for pi, page in enumerate(form.pages):
        if len(form.pages) > 1:
            st.markdown(f"**{pi + 1}쪽**" + (" — 내용이 많으면 이 쪽 양식이 반복돼요" if pi == len(form.pages) - 1 else ""))
        st.image(forms.preview(page), width=320)
        for ri, r in enumerate(page.regions):
            k = f"fr{rev}_{pi}_{ri}"
            with st.container(border=True):
                c1, c2, c3 = st.columns([1.4, 1.4, 0.8], vertical_alignment="bottom")
                region_kinds = list(forms.REGION_KINDS)
                c1.selectbox(f"{ri + 1}번 칸", region_kinds, index=region_kinds.index(r.kind), format_func=forms.REGION_KINDS.get,
                             key=f"{k}_kind", on_change=_region_change, args=(pi, ri, "kind", f"{k}_kind"))
                c2.checkbox("원래 글 지우기", value=r.erase, key=f"{k}_erase",
                            help="양식에 예전 문제·제목이 인쇄돼 있으면 켜세요. 그 칸을 흰색으로 덮고 새 내용을 넣어요.",
                            on_change=_region_change, args=(pi, ri, "erase", f"{k}_erase"))
                c3.button("빼기", key=f"{k}_del", on_click=_region_delete, args=(pi, ri), width="stretch")
                cols = st.columns(4)
                for col, (field, label, idx) in zip(cols, (("top", "위 %", 0), ("bottom", "아래 %", 2),
                                                           ("left", "왼쪽 %", 1), ("right", "오른쪽 %", 3))):
                    col.number_input(label, 0.0, 100.0, r.box[idx] / 10, step=0.5, format="%.1f", key=f"{k}_{field}",
                                     on_change=_region_change, args=(pi, ri, field, f"{k}_{field}"))
        st.button("＋ 문제 칸 더하기", key=f"fr{rev}_{pi}_add", on_click=_region_add, args=(pi,))


def _doc_change(field: str, key: str, original: str = "") -> None:
    """양식(한글·그림) 고치기: 나누는 곳 / 자동 칸 / 머리·꼬리 글과 그 위치 / 문제 자리 모양."""
    form = current_form()
    if not form or not form.doc:
        return
    d, value = form.doc, ss[key]
    if field == "head":
        d.head = int(value)
        d.foot = max(d.foot, d.head)
    elif field == "foot":
        d.foot = max(int(value), d.head)
    elif field.startswith("img.") and d.img:  # 그림 양식의 띠 (화면은 %, 저장은 0~1000)
        name = field[4:]
        if name == "x":
            d.img.left, d.img.right = (round(float(v) * 10) for v in value)
        else:
            setattr(d.img, name, round(float(value) * 10))
        d.img.ordered()
    elif field.startswith("box:") and d.img:  # 그림 양식 글 상자 위치
        _, i, idx = field.split(":")
        t = d.img.texts[int(i)]
        box = list(t.box)
        box[int(idx)] = round(float(value) * 10)
        t.box, t.room = docform._clean_box(box), []
    elif field in ("auto_title", "auto_goals", "repeat_head"):
        setattr(d, field, bool(value))
    elif field == "no_bg":
        d.style.label_bg = "" if value else "#EEEEEE"
    elif field.startswith("style."):
        d.style = docform.DocStyle.model_validate({**d.style.model_dump(), field[6:]: value})
    elif field.startswith("edit:"):
        k = field[5:]
        text = str(value).strip()
        if text and text != original:
            d.edits[k] = text
        else:
            d.edits.pop(k, None)  # 비우거나 원래 글로 돌리면 자동(또는 원래 글)으로
    ss.form = form.model_dump()  # 입력칸 번호가 그대로라 form_rev는 올리지 않는다


def _doc_reset(what: str) -> None:
    form = current_form()
    if not form or not form.doc:
        return
    d = form.doc
    if what == "edits":
        d.edits = {}
    elif d.img:  # 지금 나눈 곳으로 모양을 다시 잰다
        d.style = docform.derive_img_style(d.img)
    else:
        doc = d.parsed()
        d.style = docform.derive_style(doc, hwpx.units(doc), d.head, d.foot)
    set_form(form)


def _doc_editor(form: forms.Form) -> None:
    d = form.doc
    k = f"df{ss.get('form_rev', 0)}"
    if d.img:
        _img_split(d, k)
    else:
        _hwpx_split(d, k)
    _doc_texts(d, k)
    _doc_style(d, k)


def _hwpx_split(d: docform.DocForm, k: str) -> None:
    labels = docform.unit_labels(d)
    n = len(labels)
    st.markdown("**① 나누기** — 위에서부터 차례로 놓인 조각을 머리·문제 자리·꼬리로 나눠요.")
    c1, c2 = st.columns(2)
    c1.selectbox("머리는 여기까지", list(range(n + 1)), index=min(d.head, n), key=f"{k}_head",
                 format_func=lambda i: "머리 없음" if i == 0 else labels[i - 1],
                 on_change=_doc_change, args=("head", f"{k}_head"),
                 help="제목·이름 칸·학습 목표처럼 그대로 둘 부분의 마지막 조각")
    foot_opts = list(range(d.head, n + 1))
    c2.selectbox("꼬리는 여기부터", foot_opts, index=foot_opts.index(min(max(d.foot, d.head), n)), key=f"{k}_foot",
                 format_func=lambda i: "꼬리 없음" if i == n else labels[i],
                 on_change=_doc_change, args=("foot", f"{k}_foot"),
                 help="맨 아래 '※ 안내'처럼 문제 뒤에 그대로 붙일 부분의 첫 조각")
    st.caption("🟦 머리(그대로) · 🟥 문제 자리(원래 문제를 지우고 새 문제를 이 모양으로) · 🟩 꼬리(그대로)")
    st.iframe(docform.split_preview(d), height=460)


def _img_split(d: docform.DocForm, k: str) -> None:
    src = d.img
    st.markdown("**① 나누기** — 양식 첫 쪽을 위에서부터 머리·문제 자리·꼬리로 나눠요. 막대를 끌어 고치세요.")
    c1, c2 = st.columns([1, 1.2])
    c1.image(docform.img_preview(src), width="stretch")
    c1.caption("🟦 머리(그대로) · 🟥 문제 자리(새 문제로) · 🟩 꼬리(그대로) · 숫자 = 고칠 수 있는 글")
    with c2:
        st.slider("머리 끝 (위에서 %)", 0.0, 100.0, src.head_end / 10, step=0.5, key=f"{k}_he",
                  on_change=_doc_change, args=("img.head_end", f"{k}_he"),
                  help="제목·이름 칸·학습 목표 칸이 끝나는 곳")
        st.slider("문제 자리 끝 = 꼬리 시작 (%)", 0.0, 100.0, src.body_end / 10, step=0.5, key=f"{k}_be",
                  on_change=_doc_change, args=("img.body_end", f"{k}_be"))
        st.slider("꼬리 끝 (%)", 0.0, 100.0, src.foot_end / 10, step=0.5, key=f"{k}_fe",
                  on_change=_doc_change, args=("img.foot_end", f"{k}_fe"),
                  help="꼬리(※ 안내 등)가 없으면 문제 자리 끝과 같게 두세요")
        st.slider("문제 자리 왼쪽·오른쪽 끝 (%)", 0.0, 100.0, (src.left / 10, src.right / 10), step=0.5, key=f"{k}_x",
                  on_change=_doc_change, args=("img.x", f"{k}_x"))
        st.caption("새 문제는 첫 쪽의 빨간 곳에 들어가고, 넘치면 다음 쪽부터 같은 폭으로 이어져요.")


def _doc_texts(d: docform.DocForm, k: str) -> None:
    st.markdown("**② 머리·꼬리 글 고치기**")
    a1, a2 = st.columns(2)
    a1.checkbox("제목 칸에 학습지 제목 넣기", value=d.auto_title, key=f"{k}_at",
                on_change=_doc_change, args=("auto_title", f"{k}_at"))
    a2.checkbox("'공부할 내용' 칸에 학습 목표 넣기", value=d.auto_goals, key=f"{k}_ag",
                on_change=_doc_change, args=("auto_goals", f"{k}_ag"))
    slot_names = {"title": "학습지 제목", "unit": "단원", "goals": "학습 목표"}
    items = docform.editable(d)
    if not items:
        st.caption("머리·꼬리에 고칠 글이 없어요.")
    if d.img and items:
        st.caption("그림 양식은 고친 글만 원래 글 자리를 바탕색으로 덮고 새로 써요. 자리가 어긋나면 📐로 옮기세요.")
    for e in items:
        ek = f"{k}_e_{e['key']}"
        part = ("머리" if e["part"] == "head" else "꼬리") + (f" {e['n']}" if "n" in e else "")
        col = st.columns([5, 1], vertical_alignment="bottom") if d.img else [st.container()]
        if e["slot"]:
            col[0].text_input(f"{part} · 자동: {slot_names[e['slot']]}", value=d.edits.get(e["key"], ""), key=ek,
                              placeholder=f"비워 두면 {slot_names[e['slot']]}이(가) 들어가요 (원래: {e['text'][:30]})",
                              on_change=_doc_change, args=(f"edit:{e['key']}", ek, ""))
        else:
            col[0].text_input(part, value=d.edits.get(e["key"], e["text"]), key=ek,
                              on_change=_doc_change, args=(f"edit:{e['key']}", ek, e["text"]))
        if d.img:
            i = int(e["key"][1:])
            box = d.img.texts[i].box
            with col[1].popover("📐", help="이 글 자리 옮기기"):
                for idx, label in ((0, "위 %"), (2, "아래 %"), (1, "왼쪽 %"), (3, "오른쪽 %")):
                    bk = f"{k}_box_{i}_{idx}"
                    st.number_input(label, 0.0, 100.0, box[idx] / 10, step=0.2, format="%.1f", key=bk,
                                    on_change=_doc_change, args=(f"box:{i}:{idx}", bk))
    if d.edits:
        st.button("고친 글 모두 되돌리기", key=f"{k}_reset_edits", on_click=_doc_reset, args=("edits",))


def _doc_style(d: docform.DocForm, k: str) -> None:
    st.markdown("**③ 문제 자리 모양** — 양식에서 읽은 값이에요. 바꾸면 오른쪽 미리보기에 바로 보여요.")
    sty = d.style
    layouts = list(docform.LAYOUTS)
    st.radio("짜임", layouts, index=layouts.index(sty.layout), format_func=docform.LAYOUTS.get, key=f"{k}_layout",
             on_change=_doc_change, args=("style.layout", f"{k}_layout"))
    s1, s2, s3 = st.columns(3)
    nums, secs = list(docform.NUMS), list(docform.SECS)
    s1.selectbox("문제 번호", nums, index=nums.index(sty.num), format_func=docform.NUMS.get, key=f"{k}_num",
                 on_change=_doc_change, args=("style.num", f"{k}_num"))
    s2.selectbox("소제목", secs, index=secs.index(sty.sec), format_func=docform.SECS.get, key=f"{k}_sec",
                 on_change=_doc_change, args=("style.sec", f"{k}_sec"))
    s3.number_input("글자 크기(pt)", 7.0, 20.0, float(sty.size), step=0.5, key=f"{k}_size",
                    on_change=_doc_change, args=("style.size", f"{k}_size"))
    s1, s2, s3 = st.columns(3)
    s1.color_picker("번호 칸·소제목 칸 색", sty.label_bg or "#FFFFFF", key=f"{k}_bg",
                    on_change=_doc_change, args=("style.label_bg", f"{k}_bg"))
    s1.checkbox("칸 색 없음", value=not sty.label_bg, key=f"{k}_nobg", on_change=_doc_change, args=("no_bg", f"{k}_nobg"))
    s2.color_picker("칸 테두리 색", sty.border, key=f"{k}_bc", on_change=_doc_change, args=("style.border", f"{k}_bc"))
    s3.color_picker("답 줄 색", sty.line, key=f"{k}_lc", on_change=_doc_change, args=("style.line", f"{k}_lc"))
    s1, s2, s3 = st.columns(3)
    s1.number_input("답 줄 간격(mm)", 5.0, 20.0, float(sty.line_gap), step=0.5, key=f"{k}_gap",
                    help="줄 수는 '내용 고치기'에서 문항마다 정해요", on_change=_doc_change, args=("style.line_gap", f"{k}_gap"))
    s2.number_input("번호 칸 너비(mm)", 8.0, 60.0, float(sty.label_w), step=1.0, key=f"{k}_lw",
                    on_change=_doc_change, args=("style.label_w", f"{k}_lw"))
    s3.number_input("모서리 둥글기(mm)", 0.0, 8.0, float(sty.radius), step=0.5, key=f"{k}_r",
                    on_change=_doc_change, args=("style.radius", f"{k}_r"))
    b1, b2 = st.columns(2)
    b1.checkbox("문제 글 굵게", value=sty.q_bold, key=f"{k}_qb", on_change=_doc_change, args=("style.q_bold", f"{k}_qb"))
    b2.checkbox("둘째 쪽부터도 머리 넣기", value=d.repeat_head, key=f"{k}_rh",
                on_change=_doc_change, args=("repeat_head", f"{k}_rh"))
    st.button("🔄 양식에서 모양 다시 읽기", key=f"{k}_restyle", on_click=_doc_reset, args=("style",),
              help="나누는 곳을 바꾼 뒤 누르면 새 문제 자리에서 모양을 다시 읽어요")


def _use_saved_form(name: str) -> None:
    try:
        set_form(forms.load_form(name))
    except forms.FormError as e:
        ss.form_msg = ("error", str(e))


def form_panel() -> None:
    """📄 내 학습지 양식: 마음에 드는 학습지(PDF·사진)를 올리면 그 모양 그대로, 정해진 칸 안에 문제를 넣는다."""
    if "form_msg" in ss:
        kind, msg = ss.pop("form_msg")
        (st.success if kind == "success" else st.error)(msg)
    form = current_form()
    if form:
        if form.doc:
            kind = "그림(PDF·사진)" if form.doc.img else "한글"
            st.success(f"📄 **{md(form.name)}** {kind} 양식에 넣고 있어요 — 머리·꼬리는 그대로, 문제 자리에 새 문제를 담아요")
        else:
            st.success(f"📄 **{md(form.name)}** 양식에 넣고 있어요 ({len(form.pages)}쪽 · 문제 칸 {form.n_regions()}개)")
        c1, c2 = st.columns(2)
        c1.button("양식 끄기 (기본 모양으로)", on_click=set_form, args=(None,), width="stretch", key="form_off")
        if not LOCAL:  # 인터넷판: 서버에 두지 않고 내 컴퓨터로 내려받는다
            safe_name = re.sub(r'[\\/:*?"<>|]+', "_", form.name).strip() or "내 양식"
            c2.download_button("💾 이 양식 내 컴퓨터에 저장", data=form.model_dump_json(), width="stretch",
                               file_name=f"{safe_name}.hanjang-form.json",
                               mime="application/json", key="form_download",
                               help="다음에 '저장해 둔 양식 파일 열기'로 다시 쓸 수 있어요.")
        else:
            _form_save_popover(c2, form)
        if form.doc:
            with st.expander("✏️ 양식 나누기·글·모양 고치기", expanded=ss.pop("doc_editor_open", False)):
                _doc_editor(form)
        else:
            with st.expander("✏️ 칸 위치 확인·고치기", expanded=False):
                _region_editor(form)
    if not LOCAL:
        st.file_uploader("📂 저장해 둔 양식 파일 열기 (.hanjang-form.json)", type=["json"], key="form_file",
                         on_change=_open_form_file)
        saved = []
    else:
        saved = forms.list_forms()
    if saved:
        c1, c2 = st.columns([3, 1.2], vertical_alignment="bottom")
        pick = c1.selectbox("저장해 둔 양식", saved, key="form_pick")
        c2.button("이 양식 쓰기", on_click=_use_saved_form, args=(pick,), width="stretch", key="form_pick_go")
    _form_new_expander(form, saved)


def _open_form_file() -> None:
    up = ss.get("form_file")
    if not up:
        return
    try:
        set_form(forms.Form.model_validate_json(up.getvalue()))
        ss.form_msg = ("success", "저장해 둔 양식을 열었어요.")
    except ValueError:
        ss.form_msg = ("error", "한장에서 저장한 양식 파일(.hanjang-form.json)이 아니에요.")


def _form_save_popover(col, form: forms.Form) -> None:
    with col.popover("💾 이 양식 저장해 두기", width="stretch"):
        with st.form("form_save", border=False):
            name = st.text_input("양식 이름", value=form.name, key="form_save_name")
            if st.form_submit_button("저장", width="stretch"):
                form.name = name.strip() or form.name
                forms.save_form(form)
                set_form(form)
                ss.form_msg = ("success", f"'{form.name}' 양식을 저장했어요. 다음부터 '저장해 둔 양식'에서 고를 수 있어요.")
                st.rerun()


def _form_new_expander(form: forms.Form | None, saved: list[str]) -> None:
    with st.expander("➕ 새 양식 올리기", expanded=not form and not saved):
        st.caption("올린 양식을 🟦 머리(제목·이름 칸) / 🟥 문제 자리 / 🟩 꼬리(※ 안내)로 나누고, 문제 자리에 새 문제를 "
                   "그 양식 모양(번호·칸 색·답 줄)으로 넣어요. 쪽 수 제한 없이 이어져요. "
                   "**한글(HWPX)** 은 표·글꼴까지 그대로 읽어 가장 정확하고, PDF·사진은 AI가 첫 쪽을 살펴 나눠요. "
                   "HWP는 한글에서 '다른 이름으로 저장 → HWPX'로 바꿔 올리면 가장 좋아요.")
        st.caption(PRIVACY)
        up = st.file_uploader("양식 파일 (한글 HWPX·HWP·PDF·사진)", type=["hwpx", "hwp", "pdf", "png", "jpg", "jpeg", "webp"],
                              key="form_up")
        with st.form("form_new", border=False):
            name = st.text_input("양식 이름", placeholder="예: 우리 반 수학 익힘 양식", key="form_new_name")
            overlay = st.checkbox("PDF·사진: 나누지 않고 쪽 그림 위의 칸에 그대로 넣기 (예전 방식, 앞 4쪽까지)",
                                  key="form_overlay",
                                  help="양식 여러 쪽을 그대로 되풀이해 쓰고 싶을 때. 한글(HWPX)에는 쓰이지 않아요.")
            go_form = st.form_submit_button("✨ 양식 살펴보기 (10초쯤)", type="primary", width="stretch")
        if go_form and not up:
            st.warning("양식 파일을 먼저 올려 주세요.")
        if go_form and up:
            ext = up.name.rsplit(".", 1)[-1].lower()
            default_name = re.sub(r"\.[A-Za-z0-9]+$", "", up.name) or "내 양식"
            if ext == "hwpx":  # 한글 파일은 AI 없이 짜임을 그대로 읽는다
                try:
                    df = docform.from_hwpx(up.getvalue())
                except hwpx.HwpxError as e:
                    st.error(str(e))
                    return
                set_form(forms.Form(name=name.strip() or default_name, doc=df))
                ss.form_msg = ("success", "한글 양식을 읽었어요. 파란 곳(머리)·초록 곳(꼬리)은 그대로 두고, 빨간 곳(문제 자리)에 "
                                          "새 문제를 넣어요. 나누는 곳·글·모양은 '✏️ 양식 나누기·글·모양 고치기'에서 고칠 수 있어요.")
                ss.doc_editor_open = True
                st.rerun()
            data, mime = up.getvalue(), up.type or ""
            try:
                if ext == "hwp":  # 옛 한글 파일은 안에 든 첫 쪽 미리보기 그림만 쓸 수 있다
                    data, mime = forms.hwp_preview(data), "image/png"
                pages = forms.pages_from_upload(data, mime)
                if not overlay:
                    with ai_status("양식을 머리·문제 자리·꼬리로 나누는 중"):
                        found = llm.analyze_form_page(api_key=api_key, page=forms.page_bytes(pages[0]), model=model)
                    df = docform.from_image(pages[0].image, pages[0].width, pages[0].height, found)
                else:
                    with ai_status("양식에서 문제를 넣을 칸을 찾는 중"):
                        found = llm.find_form_regions(api_key=api_key, pages=[forms.page_bytes(p) for p in pages], model=model)
            except (forms.FormError, llm.AnalyzeError) as e:
                st.error(str(e))
            else:
                hwp_note = (" HWP 파일은 첫 쪽 미리보기 그림만 읽어서 흐릴 수 있어요 — 한글에서 HWPX로 저장해 올리면 "
                            "원본 그대로 쓸 수 있어요." if ext == "hwp" else "")
                if not overlay:
                    set_form(forms.Form(name=name.strip() or default_name, doc=df))
                    ss.form_msg = ("success", "양식을 나눠 봤어요. 파란 곳(머리)·초록 곳(꼬리)은 그대로 두고, 빨간 곳(문제 자리)에 "
                                              "새 문제를 넣어요. 나누는 곳·글·모양은 '✏️ 양식 나누기·글·모양 고치기'에서 고칠 수 있어요."
                                   + (" 여러 쪽 PDF는 첫 쪽 모양을 써요." if len(pages) > 1 else "") + hwp_note)
                    ss.doc_editor_open = True
                    st.rerun()
                for page, regions in zip(pages, found):
                    page.regions = [forms.Region(**r) for r in regions]
                    if not any(r.kind == "content" for r in page.regions):  # 못 찾았으면 본문 전체를 한 칸으로
                        page.regions.append(forms.Region())
                    forms.snap(page)
                set_form(forms.Form(name=name.strip() or default_name, pages=pages))
                ss.form_msg = ("success", "양식을 살펴봤어요. 오른쪽 미리보기를 확인하고, 칸이 어긋나면 '✏️ 칸 위치 확인·고치기'에서 "
                                          "고치세요." + hwp_note)
                st.rerun()


def _pick_palette(key: str) -> None:
    ss.theme["palette"] = ss[key]
    ss.theme_rev += 1


def _scene_toggle(key: str) -> None:
    """주제 그림 켜고 끄기. 끈 동안 고른 그림은 기억해 둔다."""
    ws = ss.ws
    if ss[key]:
        scene, art = ss.pop("scene_kept", None) or scenery.suggest(current_worksheet())
        ws["scene"], ws["art"] = scene, list(art)
    else:
        ss.scene_kept = (ws.get("scene", ""), list(ws.get("art", [])))
        ws["scene"] = ""
    ss.scene_rev = ss.get("scene_rev", 0) + 1


def _scene_set(field: str, key: str) -> None:
    ss.ws[field] = list(ss[key]) if field == "art" else ss[key]


def _scene_another() -> None:
    ss.ws["art"] = scenery.another(current_worksheet())
    ss.scene_rev = ss.get("scene_rev", 0) + 1


def scenery_panel() -> None:
    """첫 쪽 주제 그림: 켜기·배경·그림 고르기. 문제 내용은 바뀌지 않는다."""
    st.markdown("##### 🖼️ 주제 그림")
    ws = current_worksheet()
    if ws.kind == "test":
        st.caption("배운 내용 확인은 시험지라서 주제 그림을 넣지 않아요.")
        return
    art = current_decoration()
    reason = ("내 학습지 양식을 쓰는 동안에는" if current_form() else
              "직접 올린 삽화를 쓰는 동안에는" if art and art.image else
              "예전 단색 모양에서는" if current_theme().style == "classic" else "")
    if reason:
        st.caption(f"{reason} 주제 그림이 나오지 않아요.")
        return
    rev = f"{ss.rev}_{ss.get('scene_rev', 0)}_{len(ss.get('ws_hist') or [])}"
    on_key = f"scene_on_{rev}"
    st.toggle("첫 쪽에 주제 그림 넣기", value=bool(ws.scene), key=on_key, on_change=_scene_toggle, args=(on_key,),
              help="첫 쪽에 자리가 있으면 맨 위에 띠 그림을, 문제가 밀릴 것 같으면 제목 옆에 작은 그림을 넣어요.")
    if not ws.scene:
        return
    scene_key, art_key = f"scene_bg_{rev}", f"scene_art_{rev}"
    c1, c2 = st.columns([1, 1], vertical_alignment="bottom")
    c1.selectbox("배경", list(scenery.SCENES), index=list(scenery.SCENES).index(ws.scene), key=scene_key,
                 on_change=_scene_set, args=("scene", scene_key))
    c2.button("🎲 다른 그림으로", key="scene_another", width="stretch", on_click=_scene_another)
    st.multiselect(f"그림 ({scenery.MAX_ITEMS}개까지)", list(scenery.ITEMS), default=ws.art, max_selections=scenery.MAX_ITEMS,
                   key=art_key, on_change=_scene_set, args=("art", art_key), placeholder="그림 이름으로 찾기")
    shown = scenery.visible(ws)
    if hidden := [n for n in ws.art if n not in shown]:
        st.caption("정답 힌트가 될 수 있어 다른 그림으로 바꾸거나 뺐어요: " + ", ".join(hidden))


def theme_gallery(cols_n: int = 3, height: int = 330, kind: str | None = None) -> None:
    """모양 예시를 보여 주고 누르면 바로 바뀐다 (지금 학습지에도 적용)."""
    if (kind or ss.ws.get("kind")) == "test":
        st.info("배운 내용 확인은 시험지 모양 한 가지로 만들어요. 이름·점수 칸과 문항별 배점이 붙습니다.")
        st.iframe(_kind_thumb("test", exam_theme().model_dump_json()), height=height)
        return
    saved = [t for t in list_themes() if t.name in ACTIVE_PRESETS or t.name not in PRESET_ORDER]
    cur = current_theme().name
    cols = st.columns(cols_n)
    for i, t in enumerate(saved):
        label = THEME_DISPLAY.get(t.name, t.name)
        with cols[i % cols_n]:
            with st.container(border=True):
                st.iframe(_thumb(t.model_dump_json()), height=height)
                st.caption(THEME_BLURB.get(t.name, "저장해 둔 모양"))
                st.button(("✅ " if t.name == cur else "") + label, key=f"th_pick_{i}", width="stretch",
                          type="primary" if t.name == cur else "secondary", on_click=_pick_theme, args=(t.name,))
    pal_choices = THEME_OPTIONS["palette"][1]
    pal_opts = list(pal_choices)
    cur_pal = ss.theme.get("palette", "auto")
    if cur_pal not in pal_choices:
        cur_pal = pal_opts[0]
    pal_key = f"th_pal_quick_{ss.theme_rev}"
    st.selectbox("🎨 색상 바꾸기 (흑백 프린터로 뽑아도 또렷하게 나와요)", pal_opts,
                 index=pal_opts.index(cur_pal), format_func=pal_choices.get,
                 key=pal_key, on_change=_pick_palette, args=(pal_key,))


def style_editor() -> None:
    """모양 세부 조정·저장 (고급)."""
    if ss.ws.get("kind") == "test":
        st.caption("배운 내용 확인은 공통 시험지 모양을 사용해요. 글자 크기와 답 칸은 위에서 조절할 수 있어요.")
        return
    t = ss.theme
    r = ss.theme_rev
    cols = st.columns(2)
    for n, (key, (label, choices)) in enumerate(THEME_OPTIONS.items()):
        opts = list(choices)
        cur_val = t.get(key, opts[0])
        if cur_val not in choices:
            cur_val = opts[0]
        t[key] = cols[n % 2].selectbox(label, opts, index=opts.index(cur_val), format_func=choices.get, key=f"th_{key}_{r}")
    if not LOCAL:  # 인터넷판은 서버에 모양을 저장하지 않는다 (다른 사람에게 보이지 않게)
        st.caption("💡 고친 모양은 지금 학습지에 바로 적용돼요. 학습지를 💾 저장하면 모양도 함께 저장되고, "
                   "그 파일을 다시 열면 모양도 그대로 돌아와요.")
        return
    c1, c2 = st.columns([3, 1])
    t["name"] = c1.text_input("이 모양의 이름", value=t["name"], key=f"th_name_{r}")
    if c2.button("모양 저장", type="primary", width="stretch"):
        if t["name"].strip() in ("", "기본"):
            st.warning("'기본'이 아닌 이름을 붙여 주세요.")
        else:
            save_theme(current_theme())
            _thumb.clear()
            st.success(f"'{t['name']}' 모양을 저장했어요. 다음부터 모양 고르기에 나와요.")


# =====================================================================
# 배울 내용 고르기 (영역을 바꿔도 고른 것이 남는다: ss.sel["<prefix>|<과목>"] = 코드 목록)
# =====================================================================
def _picked_codes(prefix: str, subject: str) -> list[str]:
    return ss.setdefault("sel", {}).setdefault(f"{prefix}|{subject}", [])


def _toggle_code(prefix: str, subject: str, code: str) -> None:
    codes = _picked_codes(prefix, subject)
    if ss.get(f"{prefix}_std_{code}"):
        if code not in codes:
            codes.append(code)
    elif code in codes:
        codes.remove(code)


def _unpick(prefix: str, subject: str, code: str | None = None) -> None:
    codes = _picked_codes(prefix, subject)
    for c in ([code] if code else list(codes)):
        if c in codes:
            codes.remove(c)
        ss.pop(f"{prefix}_std_{c}", None)


def _picked(prefix: str, subject: str, grade: int) -> list:
    """지금 학년군에 맞는 고른 성취기준 (다른 학년군에서 고른 것은 빼고)."""
    top = curriculum.band_of(grade).split("-")[1]
    return curriculum.find([c for c in _picked_codes(prefix, subject) if c.startswith(top)])


def standard_picker(grade: int, subject: str, prefix: str) -> None:
    """영역 버튼을 누르고, 배울 내용을 체크한다. 내용마다 쉬운 설명과 배우는 시기를 함께 보여 준다."""
    show_all = st.toggle(
        f"{curriculum.band_label(grade)} 내용 모두 보기", key=f"{prefix}_all_{grade}_{subject}",
        help="교과서·학교마다 배우는 학년이 조금 다를 수 있어요. 아이 교과서에 있는데 목록에 없으면 켜 보세요.",
    )
    codes = _picked_codes(prefix, subject)
    area_names = curriculum.areas(grade, subject, this_grade_only=not show_all)
    counts = {a: sum(s.code in codes for s in curriculum.standards(grade, subject, a, this_grade_only=not show_all))
              for a in area_names}
    area = st.pills(
        "영역 — 눌러서 바꿔 보세요 (여러 영역에서 골라도 모두 남아요)", area_names, required=True,
        default=area_names[0], key=f"{prefix}_area_{grade}_{subject}_{show_all}",
        format_func=lambda a: f"{a} ✔{counts[a]}" if counts[a] else a,
    ) or area_names[0]
    topic = None
    for std in curriculum.standards(grade, subject, area, this_grade_only=not show_all):
        if std.topic and std.topic != topic:
            topic = std.topic
            st.markdown(f"**📍 {topic}**")
        with st.container(border=True):
            st.checkbox(f"**{md(std.easy or std.text)}**", value=std.code in codes, key=f"{prefix}_std_{std.code}",
                        on_change=_toggle_code, args=(prefix, subject, std.code))
            st.caption(md(f"교육과정: {std.text}" + (f"  \n🗓 {std.when}" if std.when else "")))


def basket(entries: list[tuple[str, str, int]], title: str = "🧺 고른 배울 내용") -> int:
    """고른 내용을 한쪽에 늘 보여 주고 ✕로 뺄 수 있게 한다. 고른 개수를 돌려준다."""
    total = sum(len(_picked(p, s, g)) for p, s, g in entries)
    with st.container(border=True):
        st.markdown(f"#### {title} ({total})")
        if not total:
            st.caption("아직 없어요. 왼쪽에서 체크하면 여기에 모여요.")
        for prefix, subject, grade in entries:
            picked = _picked(prefix, subject, grade)
            if picked and len(entries) > 1:
                st.markdown(f"**{subject}**")
            for std in picked:
                c1, c2 = st.columns([3, 1.2], vertical_alignment="center")
                c1.caption(md(f"**{std.area}** · {std.easy or std.text}"))
                c2.button("빼기", key=f"rm_{prefix}_{std.code}", on_click=_unpick, args=(prefix, subject, std.code))
        if total:
            st.button("모두 지우기", key=f"rm_all_{entries[0][0]}", width="stretch",
                      on_click=lambda: [_unpick(p, s) for p, s, _ in entries])
    return total


# =====================================================================
# 만들기 공통: 꾸미기 설정, AI 실행, 결과로 넘어가기
# =====================================================================
def settings_form(prefix: str, button_label: str, n_picked: int = 0, single: bool = True) -> dict | None:
    """① 모양(누르면 바로 바뀜) → ② 설정과 만들기 버튼.
    설정 칸은 폼으로 묶여 있어서 글을 쓰고 엔터 없이 바로 만들기를 눌러도 그대로 적용된다. 누르면 설정을 돌려준다."""
    task_type = "project"
    if not single:
        st.markdown("##### 📋 ① 융합 과제 형태 — 어떤 흐름으로 만들까요?")
        task_type = st.segmented_control(
            "과제 형태", list(llm.TASK_TYPES), default=ss.get("nl", {}).get("task", "project"),
            key=f"{prefix}_task", format_func=lambda k: llm.TASK_TYPES[k][0],
        ) or "project"
        st.info(llm.TASK_TYPES[task_type][1])
    if single or task_type == "separate":
        if not single:
            st.caption("과목마다 아래 유형의 짜임새로 만들어요.")
        else:
            st.markdown("##### 📋 ① 문제 구성 방식 — 어떤 흐름으로 배울까요?")
        st.caption("설명과 예시로 배우기, 자료를 비교하며 탐구하기, 배운 내용 확인하기, 반복 연습하기 중에서 골라요. AI가 만드는 설명과 문제 구성이 달라져요.")
        kind_gallery()
    else:
        st.caption("문제 해결 탐구 유형 안에서 고른 과제의 흐름을 적용해요. 유형을 중복으로 고르지 않아도 됩니다.")
    generation_kind = kinds.for_generation(ss.get("wkind", "standard")) if single or task_type == "separate" else "inquiry"
    st.markdown("##### 🎨 ② 인쇄 디자인 — 눌러서 고르세요 (문제 내용은 바뀌지 않아요)")
    with st.expander("📄 내 학습지 양식에 넣기 (선택)" + (" — 사용 중" if ss.get("form") else ""), expanded=bool(ss.get("form"))):
        form_panel()
    if ss.get("form"):
        st.caption("양식을 쓰는 동안 아래 모양은 문제 번호·소제목·글꼴 모양에만 쓰여요.")
    theme_gallery(kind=generation_kind)
    st.markdown("##### ⚙️ ③ 만들기 설정")
    question_count(prefix)
    with st.form(f"{prefix}_form"):
        theme_text = ""
        if not single:
            theme_text = st.text_input("주제·상황 (선택)", value=ss.get("nl", {}).get("theme", ""), key=f"{prefix}_theme_text",
                                       placeholder="예: 우리 동네 시장 조사, 가족 캠핑 계획 세우기, 우리 반 축구 대회")
        difficulty = st.segmented_control(
            "난이도", list(llm.DIFFICULTY), default="standard", key=f"{prefix}_diff",
            format_func=lambda k: llm.DIFFICULTY[k][0], help="  \n".join(f"{v[0]}: {v[1]}" for v in llm.DIFFICULTY.values()),
        ) or "standard"
        n_questions = ss.n_questions
        answers = st.toggle("정답·해설 쪽 포함", value=ss.answers_on, key=f"{prefix}_ans")
        st.caption("새 학습지는 유형별 구성과 수량·자료·정답을 자동으로 검토해요. 수정이 필요하면 몇 분 더 걸릴 수 있어요.")
        review = st.toggle("🔍 추가 정답 검토 (시간이 더 걸려요)",
                           value=ss.get("review_on", False), key=f"{prefix}_review",
                           help="수량·자료·정답·학년 범위를 살피는 필수 내용 검토와 계산 검산은 항상 실행해요. "
                                "기본 검토는 항상 해요. 이 선택을 켜면 정답·학년 범위를 한 번 더 검토하며 시간과 사용량이 추가돼요.")
        mix = "separate"
        if single and n_picked > 1:
            mix = st.segmented_control(
                f"문제 구성 — 고른 내용 {n_picked}개", list(llm.MIX_LABELS), default="separate", key=f"{prefix}_mix",
                format_func={"separate": "영역별 문제", "combined": "영역 융합 문제"}.get,
                help="영역별 문제: 고른 내용마다 소제목을 나눠 연습해요. · 영역 융합 문제: 둘 이상의 배운 내용을 함께 써서 해결해요. 4~7문항은 최소 2개, 8문항 이상은 최소 3개를 목표로 만들고 검토해요.",
            ) or "separate"
        unit = st.text_input("아이 교과서 단원명 (선택)", placeholder="예: 3. 나눗셈 — 적으면 단원 흐름에 맞춰 줘요",
                             key=f"{prefix}_unit") if single else ""
        extra = st.text_input("더 바라는 점 (선택)", placeholder="예: 공룡을 좋아하는 아이예요. 문제에 공룡이 나오게 해 주세요.",
                              value=ss.get("nl", {}).get("extra", ""), key=f"{prefix}_extra")
        st.caption("수학 도식과 아이콘 그림 카드는 필요한 곳에 들어가요. 직접 가진 그림은 완성한 뒤 넣을 수 있어요.")
        st.write("")
        submitted = st.form_submit_button(button_label, type="primary", width="stretch")
    if not submitted:
        return None
    ss.answers_on = answers
    ss.review_on = review
    return {"wkind": generation_kind, "review": review,
            "difficulty": difficulty, "n_questions": n_questions, "mix": mix, "unit": unit, "extra": extra,
            "task_type": task_type, "theme_text": theme_text}


def _run(req: dict, checkpoint: dict | None = None) -> None:
    if checkpoint and not api_key.strip():
        st.error("왼쪽에 API 키를 입력한 뒤 검토를 다시 시도해 주세요. 초안은 계속 보관하고 있어요.")
        return
    # 버튼의 일회성 제출 값에 장시간 작업을 매달지 않는다.
    ss.generation_task = {'request': copy.deepcopy(req), 'checkpoint': copy.deepcopy(checkpoint), 'status': 'queued'}
    ss.pop('generation_failure', None)
    ss.page = 'generation_running'
    st.rerun()


def _generation_failed(req: dict, message: str) -> None:
    ss.generation_failure = {'request': copy.deepcopy(req), 'message': message}
    ss.pop('pending_generation', None)
    ss.page = 'generation_failed'


def _return_generation_settings(req: dict) -> None:
    prefix = 'p' if req['kind'] == 'single' else 'f'
    ss.grade = req['grade']
    ss.n_questions = req['n_questions']
    ss.wkind = req.get('wkind', 'standard')
    for suffix, field in {'diff': 'difficulty', 'review': 'review', 'extra': 'extra',
                          'unit': 'unit', 'theme_text': 'theme_text', 'task': 'task_type', 'mix': 'mix'}.items():
        if field in req:
            ss[f'{prefix}_{suffix}'] = req[field]
    if prefix == 'p':
        ss.subject = req['subject']
        ss.sel[f"p|{req['subject']}"] = list(req['codes'])
    else:
        ss.fusion_subjects = list(req['picks'])
        for subject, codes in req['picks'].items():
            ss.sel[f'f_{subject}|{subject}'] = list(codes)
    go('s3' if prefix == 'p' else 'f3')
    st.rerun()


def _generation_interrupted(req: dict) -> None:
    message = '화면이 갱신되어 진행 중인 작업이 중단됐어요. 같은 요청을 자동으로 중복 실행하지 않았습니다.'
    if ss.get('pending_generation'):
        ss.pending_generation['error'] = message + ' 만들어 둔 초안의 검토·수정부터 이어갈 수 있어요.'
        ss.page = 'review_pending'
    else:
        _generation_failed(req, message + ' 아래 버튼으로 같은 설정에서 다시 시도해 주세요.')


def page_generation_running() -> None:
    job = ss.get('generation_task')
    if not job:
        st.info('진행할 만들기 요청이 없어요.')
        st.button('처음 화면으로', on_click=go, args=('home',))
        return
    req, checkpoint = job['request'], job['checkpoint']
    if job['status'] != 'queued':
        # 새 실행에서 이전 실행의 흔적만 남았으면 새 API 요청을 보내지 않는다.
        _generation_interrupted(req)
        job['status'] = 'interrupted'
        st.rerun()
    job['status'] = 'running'
    previous = ss.get('generation_diagnostics') if checkpoint else None

    def remember(state):
        ss.pending_generation = {'request': copy.deepcopy(req), 'checkpoint': state,
                                 'error': '초안의 검토·수정을 기다리고 있어요.'}

    token = llm.checkpoint_progress.set(remember)
    report = None
    try:
        with diagnostics.capture(APP_VERSION, previous) as report:
            ss.generation_diagnostics = report
            try:
                _run_generation(req, checkpoint)
            except Exception:
                # 예상하지 못한 앱 오류도 원문·키가 든 예외 문자열을 노출하지 않는다.
                diagnostics.finish('failed')
                _generation_failed(req, '앱에서 학습지를 처리하는 중 문제가 생겼어요. 진단 기록을 내려받아 보내 주세요.')
                st.rerun()
    finally:
        llm.checkpoint_progress.reset(token)
        if report is None or report.get('status') == 'interrupted':
            job['status'] = 'interrupted'
            _generation_interrupted(req)
        else:
            job['status'] = 'finished'


def page_generation_failed() -> None:
    failure = ss.get('generation_failure')
    if not failure:
        st.info('현재 보관한 실패 안내가 없어요.')
        st.button('처음 화면으로', on_click=go, args=('home',))
        return
    st.title('학습지를 완성하지 못했어요')
    st.error(failure['message'])
    _diagnostic_download('diagnostic_failed_page')
    req = failure['request']
    st.caption(f"초등 {req['grade']}학년 · 요청 문항 {req['n_questions']}개 · 만들기 설정은 보관했어요.")
    if st.button('같은 설정으로 다시 시도', type='primary', key='retry_generation'):
        _run(req)
    if st.button('설정 화면으로 돌아가기', key='failed_settings'):
        _return_generation_settings(req)


def _diagnostic_download(key: str) -> None:
    report = ss.get('generation_diagnostics')
    if not report or report.get('status') == 'running':
        return
    st.download_button('진단 기록 내려받기', data=diagnostics.dumps(report),
                       file_name=f"한장_진단_{report['work_id'][:12]}.json",
                       mime='application/json', key=key, on_click='ignore')
    st.caption('단계별 시간·모델·오류 번호만 담아요. API 키와 문제 원문은 포함하지 않아요. 파일을 보내 주시면 원인 분석에 사용할 수 있어요. 자동 전송하지 않아요.')


@llm.with_generation_budget
def _run_generation(req: dict, checkpoint: dict | None = None) -> None:
    """학습지를 만들고 완성 화면으로 넘어간다. req는 다시 만들기에 그대로 쓰도록 저장한다."""
    kind = req["kind"]
    if checkpoint and not api_key.strip():
        st.error("왼쪽에 API 키를 입력한 뒤 검토를 다시 시도해 주세요. 초안은 계속 보관하고 있어요.")
        return
    if checkpoint is None:
        ss.pop("pending_generation", None)
    note = ('보관한 초안의 검토·수정만 최대 2분 동안 해요. 끝나면 학습지 화면으로 넘어가요.' if checkpoint
            else '길어도 약 3분 30초 안에 끝나요. 끝나면 학습지 화면으로 넘어가요.')
    try:
        with generation_card("보관한 초안을 검토하고 있어요" if checkpoint else
                             ("학습지를 만들고 있어요" if kind == "single" else "융합 과제를 만들고 있어요"),
                             "AI에게 요청을 보내고 있어요…", note, step=1 if checkpoint else 0):
            if checkpoint:
                result = llm.resume_generation(api_key=api_key, checkpoint=checkpoint, grade=req["grade"], model=model)
            elif kind == "single":
                result = llm.generate_for_standards(
                    api_key=api_key, grade=req["grade"], subject=req["subject"], standards=curriculum.find(req["codes"]),
                    unit_name=req["unit"], difficulty=req["difficulty"], n_questions=req["n_questions"],
                    extra=req["extra"], model=model, mix=req["mix"], kind=req.get("wkind", "standard"),
                )
            else:
                result = llm.generate_integrated(
                    api_key=api_key, grade=req["grade"],
                    picks={s: curriculum.find(c) for s, c in req["picks"].items()},
                    candidates={s: curriculum.standards(req["grade"], s) for s in req["picks"]},
                    task_type=req["task_type"], theme=req["theme_text"], difficulty=req["difficulty"],
                    n_questions=req["n_questions"], extra=req["extra"], model=model, kind=req.get("wkind", "standard"),
                )
    except llm.ReviewInterrupted as e:
        diagnostics.finish('pending_review')
        ss.pending_generation = {"request": copy.deepcopy(req), "checkpoint": e.checkpoint, "error": str(e)}
        ss.page = "review_pending"
        st.rerun()
    except llm.AnalyzeError as e:
        diagnostics.finish('failed')
        _generation_failed(req, str(e))
        st.rerun()
    ss.pop("pending_generation", None)
    ws = result.worksheet
    fixes = list(llm.LAST_FIXES.get())  # 계산 문제: 프로그램이 다시 계산해 고친 정답
    review_warning = False
    if req.get("review", True):
        if kind == "single":
            subject, limits = req["subject"], curriculum.limits(req["grade"], req["subject"], curriculum.find(req["codes"]))
        else:
            subject = " · ".join(req["picks"])
            limits = "\n".join(curriculum.limits(req["grade"], s, curriculum.find(c)) for s, c in req["picks"].items())
        try:
            with generation_card("다 만든 학습지를 한 번 더 검토해요", "정답을 다시 확인하고 있어요…", note, step=1):
                ws, notes = llm.review_worksheet(api_key=api_key, ws=ws, grade=req["grade"], subject=subject,
                                                 limits=limits, model=model)
            fixes += notes
        except llm.AnalyzeError as e:
            review_warning = True
            fixes.append(f"AI 검토를 마치지 못했어요 — 문제와 정답을 한 번 더 확인해 주세요. ({str(e).splitlines()[0]})")
    set_worksheet(ws)
    ss.generation_notes = list(llm.LAST_GENERATION_NOTES.get())
    ss.generation_warnings = list(llm.LAST_GENERATION_WARNINGS.get())
    if ss.generation_warnings:
        review_warning = True
    ss.review_notes = (bool(req.get("review", True)), fixes)
    ss.doc_level = grade_level(req["grade"])
    ss.last_req = req
    ss.pop("nl_msg", None)
    ss.open_id = None
    ss.p_msg = ("success", f"'{ws.title}' 학습지를 만들었어요!")
    ss.page = "result"
    diagnostics.finish('success_with_review_warning' if review_warning else 'success')
    st.rerun()


def page_review_pending() -> None:
    pending = ss.get("pending_generation")
    if not pending:
        st.info("현재 보관한 검토 대기 초안이 없어요.")
        st.button("처음 화면으로", on_click=go, args=("home",))
        return
    st.title("🕒 초안은 보관했어요")
    st.write("내용 검토 또는 수정 요청이 멈췄어요. 만든 내용을 처음부터 다시 생성하지 않고 이어서 검토할 수 있어요.")
    st.error(pending["error"])
    _diagnostic_download('diagnostic_pending')
    req = pending["request"]
    st.caption(f"초등 {req['grade']}학년 · 요청 문항 {req['n_questions']}개 · 아직 검토를 마치지 않은 초안")
    st.info("잠시 후 아래 버튼을 눌러 주세요. 새 대기 시간으로 검토를 이어가며, 검토를 통과해야 완성본을 보여줘요. 수정 중 멈췄다면 남은 수정부터 이어가요.")
    if st.button("보관한 초안 검토만 다시 시도", type="primary", key="resume_review"):
        _run(req, checkpoint=pending["checkpoint"])
    if st.button("경고 표시와 함께 보관한 초안 바로 열기", key="open_saved_draft"):
        try:
            result = llm.open_saved_draft(checkpoint=pending["checkpoint"], grade=req["grade"])
        except llm.AnalyzeError as e:
            st.error(str(e))
            return
        ss.pop("pending_generation", None)
        set_worksheet(result.worksheet)
        ss.generation_notes = list(llm.LAST_GENERATION_NOTES.get())
        ss.generation_warnings = list(llm.LAST_GENERATION_WARNINGS.get())
        ss.review_notes = (False, list(llm.LAST_FIXES.get()))
        ss.doc_level = grade_level(req["grade"])
        ss.last_req = req
        ss.pop("nl_msg", None)
        ss.open_id = None
        ss.p_msg = ("success", f"'{result.worksheet.title}' 초안을 열었어요!")
        ss.page = "result"
        st.rerun()
    st.caption("초안은 현재 접속한 브라우저 세션에만 보관해요. 새로고침하거나 연결이 종료되면 사라질 수 있어요.")
    if st.button("설정 화면으로 돌아가기", key="pending_settings"):
        _return_generation_settings(req)


def nav(prev: str | None, next_page: str | None = None, next_label: str = "다음 →", disabled: bool = False,
        hint: str = "", stacked: bool = False) -> None:
    st.write("")
    if stacked:  # 좁은 칸: 다음 버튼을 크게 위에, 이전 버튼을 아래에
        if next_page:
            st.button(next_label, type="primary", width="stretch", on_click=go, args=(next_page,), disabled=disabled,
                      key=f"nav_next_{ss.page}")
            if disabled and hint:
                st.caption(hint)
        if prev:
            st.button("← 이전", width="stretch", on_click=go, args=(prev,), key=f"nav_prev_{ss.page}")
        return
    c1, _, c3 = st.columns([1, 2, 1.4])
    if prev:
        c1.button("← 이전", width="stretch", on_click=go, args=(prev,), key=f"nav_prev_{ss.page}")
    if next_page:
        c3.button(next_label, type="primary", width="stretch", on_click=go, args=(next_page,), disabled=disabled,
                  key=f"nav_next_{ss.page}")
        if disabled and hint:
            c3.caption(hint)


# =====================================================================
# 🏠 처음 화면
# =====================================================================
_SUBJECT_OF_CODE = {"국": "국어", "수": "수학", "영": "영어", "사": "사회", "과": "과학"}  # 4수01-03 → 수학


def _start(page: str) -> None:
    """처음 화면 카드로 새로 시작: 앞에서 말로 주문한 내용은 지운다."""
    ss.pop("nl", None)
    ss.pop("nl_msg", None)
    go(page)


def _apply_request(text: str) -> None:
    """말로 쓴 요청 → 학년·과목·배울 내용을 골라 두고 '배울 내용' 화면으로 보낸다. 만들기 전에 확인할 수 있게."""
    d = llm.understand_request(api_key=api_key, text=text, catalog=curriculum.catalog(), default_grade=ss.grade, model=model)
    grade = d.get("grade") if isinstance(d.get("grade"), int) and 1 <= d["grade"] <= 6 else 0
    told_grade = bool(re.search(r"[1-6]\s*학년|[일이삼사오육]\s*학년|초\s*[1-6]", text))
    guessed = grade and not told_grade
    grade = grade or ss.grade
    allowed = curriculum.subjects_for(grade)
    subjects = [x for x in dict.fromkeys(d.get("subjects") or []) if x in allowed]
    top = curriculum.band_of(grade).split("-")[1]
    codes: dict[str, list[str]] = {}
    for std in curriculum.find([c for c in d.get("codes") or [] if isinstance(c, str)]):
        subj = _SUBJECT_OF_CODE.get(std.code[1:2], "")
        if subj in allowed and std.code.startswith(top):  # 그 학년군의 성취기준만
            codes.setdefault(subj, []).append(std.code)
            if subj not in subjects:
                subjects.append(subj)
    if not subjects:
        raise llm.AnalyzeError("어떤 과목을 원하시는지 알아듣지 못했어요. 예: '3학년 수학 덧셈과 뺄셈'처럼 과목이나 배울 내용을 적어 주세요.")
    note = "" if told_grade else (f" (학년을 말하지 않으셔서 내용에 맞춰 {grade}학년으로 골랐어요)" if guessed
                                  else f" (학년을 말하지 않으셔서 {grade}학년으로 골랐어요)")
    if len(subjects) > 3:
        note += f" 과목은 3개까지라 {', '.join(subjects[3:])}은(는) 뺐어요."
        subjects = subjects[:3]
    for key in ("w_grade", f"w_subject_{grade}", f"w_fsubjects_{grade}"):
        ss.pop(key, None)  # 학년·과목 버튼이 새 값으로 다시 그려지게
    ss.grade = grade
    extra = str(d.get("extra") or "").strip()
    wkind = kinds.for_generation(d.get("kind"))
    ss.wkind = wkind
    if len(subjects) == 1:
        subj = subjects[0]
        ss.subject = subj
        _unpick("p", subj)
        _picked_codes("p", subj).extend(codes.get(subj, []))
        ss.nl = {"extra": extra, "kind": wkind}
        ss.page = "s2"
    else:
        ss.fusion_subjects = subjects
        for subj in subjects:
            _unpick(f"f_{subj}", subj)
            _picked_codes(f"f_{subj}", subj).extend(codes.get(subj, []))
        task = d.get("task_type") if d.get("task_type") in llm.TASK_TYPES else "separate"
        # 엮는 과제면 남은 말은 주제로, 나눠 만들 때는 바라는 점으로
        ss.nl = {"task": task, "theme": extra if task != "separate" else "", "extra": extra if task == "separate" else "",
                 "kind": wkind}
        ss.page = "f2"
    n = sum(len(v) for v in codes.values())
    ss.nl_msg = (f"💬 요청을 보고 **{grade}학년 {' · '.join(subjects)}**에서 배울 내용 {n}개를 골라 두었어요{note}. "
                 + (f"문제 구성 방식은 **{kinds.label(wkind)}**로 골라 두었어요. " if wkind != "standard" else "")
                 + "맞는지 확인하고, 고칠 것이 있으면 고친 뒤 **다음**을 누르세요."
                 + (" 과목이 여럿이라 한 장에 함께 담는 '여러 과목' 학습지로 만들어요." if len(subjects) > 1 else ""))


def _show_nl_msg() -> None:
    if ss.get("nl_msg"):
        st.info(md(ss.nl_msg))


def _open_math(sheets, settings, label):
    set_worksheet(sheets[label])
    ss.manual_answers = True
    ss.math_set = (sheets, settings, label)
    if "_seeds" in settings:
        ss.ws["_seeds"] = settings["_seeds"][label]
    ss.doc_level = grade_level(settings["grade"])
    ss.last_req = None
    ss.open_id = None
    go("result")


def _switch_math(label):
    sheets, settings, previous = ss.math_set
    sheets[previous] = current_worksheet()
    if "_seeds" in ss.ws:
        settings["_seeds"][previous] = ss.ws["_seeds"]
    _open_math(sheets, settings, label)


def _is_calculation(settings):
    return (settings.get("subject", "수학") == "수학"
            and settings["topic"] in arithmetic.TOPICS[settings["grade"]])


def _make_math(settings):
    subj = settings.get("subject", "수학")
    try:
        if _is_calculation(settings):
            arith_args = {k: v for k, v in settings.items() if k != "subject"}
            sheets = arithmetic.make(**arith_args)
        elif subj == "융합 미션":
            seeds = missions.new_seeds()
            sheets = missions.make(
                settings["topic"], grade=settings["grade"],
                difficulty=settings.get("difficulty", "보통"),
                mode=settings.get("mode", missions.MODES[0]), design=settings.get("design"), seeds=seeds,
            )
            settings = dict(settings, _seeds={name: seeds for name in sheets})
        else:
            sheets = subject_engine.make(
                subject=subj, grade=settings["grade"], topic=settings["topic"],
                count=settings["count"], difficulty=settings.get("difficulty", "보통"),
                mode=settings.get("mode", subject_engine.MODES[0]),
            )
    except ValueError as exc:
        st.error(str(exc))
        return
    ss.answers_on = True
    _open_math(sheets, settings, next(iter(sheets)))
    st.rerun()


def page_math():
    st.markdown("## ⚡ 과목별 바로 만들기")
    st.caption("아이의 학년과 이미 배운 내용을 고르세요. AI 키 없이 문제와 풀이를 함께 만들어요.")
    prev = ss.get("math_settings", {})
    def mode_index(modes):
        return modes.index(prev["mode"]) if prev.get("mode") in modes else 0

    all_subjects = ("수학", *subject_engine.SUBJECTS, "융합 미션", "📅 5일치 꾸러미", "🎲 보드게임·카드")
    with st.container(border=True):
        subj = st.radio("과목", all_subjects, horizontal=True,
                        index=all_subjects.index(prev.get("subject", "수학")) if prev.get("subject") in all_subjects else 0,
                        key="quick_subject")
        if subj == "수학":
            a, b = st.columns([1, 2])
            grade = a.selectbox("학년", range(1, 7), index=prev.get("grade", 3)-1, format_func=lambda g: f"{g}학년")
            topics = arithmetic.TOPICS[grade] + subject_engine.TOPICS["수학"][grade]
            topic = b.selectbox("배울 내용", topics, index=topics.index(prev["topic"]) if prev.get("topic") in topics else 0,
                                key=f"arith_topic_{grade}")
            calculation = topic in arithmetic.TOPICS[grade]
            problem_format = arithmetic.FORMATS[0]
            if calculation:
                formats = arithmetic.FORMATS
                problem_format = st.radio("문제 형식", formats, horizontal=True,
                                          index=formats.index(prev.get("problem_format", formats[0])))
                if problem_format == formats[1]:
                    st.caption("그림이나 대화를 읽고 생활 속 문제를 풀어요. 정답지에 풀이도 실려요.")
            mode = st.radio("만들 학습지", arithmetic.MODES, horizontal=True,
                            index=mode_index(arithmetic.MODES))
            cap = 30 if calculation else subject_engine.max_count("수학", grade, topic)
            count = st.number_input("한 장에 몇 문제씩 만들까요?", 1, cap, value=min(cap, prev.get("count", 10)))
            difficulty = "보통"
            if mode != arithmetic.MODES[1]:
                difficulty = st.radio("난이도", arithmetic.LEVELS, horizontal=True,
                                      index=arithmetic.LEVELS.index(prev.get("difficulty", "보통")))
            choices = arithmetic.options(grade, topic)
            condition = None
            if topic == arithmetic.DIV:
                condition = st.radio("나머지", choices, horizontal=True, index=int(prev.get("condition") == choices[1]))
            elif grade == 1 and calculation:
                st.caption("받아올림·받아내림 없는 덧셈과 뺄셈만 나와요.")
            elif choices and mode != arithmetic.MODES[1]:
                name = "받아올림" if topic == arithmetic.ADD else "받아내림"
                opts = [None, *choices]
                condition = st.radio(name, opts, horizontal=True, format_func=lambda n: "난이도에 맞게" if n is None else f"{n}번",
                                     index=opts.index(prev.get("condition")) if prev.get("condition") in opts else 0)
                if condition is not None:
                    st.caption("직접 고른 횟수를 난이도보다 먼저 적용해요.")
            if ss.get("form"):
                st.caption("현재 선택한 내 양식을 그대로 사용해요. 완성 화면의 디자인 탭에서 바꿀 수 있어요.")
            if ss.ws["blocks"]:
                st.caption("새로 만들면 이전 학습지와 임시본이 바뀌어요. 필요한 파일은 먼저 받아 두세요.")
            if st.button("🧮 문제와 정답 만들기", type="primary", width="stretch"):
                ss.math_settings = dict(subject="수학", grade=grade, topic=topic, count=count, difficulty=difficulty,
                                        mode=mode, condition=condition, problem_format=problem_format)
                _make_math(ss.math_settings)
        elif subj == "융합 미션":
            st.caption("아이와 함께 단서를 찾아 마지막 문제를 해결해 보세요.")
            a, b = st.columns([1, 2])
            grades = missions.GRADES
            prev_g = prev.get("grade") if prev.get("grade") in grades else grades[0]
            grade = a.selectbox("학년", grades, index=grades.index(prev_g), format_func=lambda g: f"{g}학년",
                                key="mission_grade")
            topics = missions.topics_for(grade)
            topic = b.selectbox("미션 주제", topics, index=topics.index(prev["topic"]) if prev.get("topic") in topics else 0,
                                key=f"mission_topic_{grade}")
            design = None
            ready = True
            if topic == missions.CUSTOM:
                old = prev.get("design") or {}
                theme = st.text_input("아이와 해 보고 싶은 활동", old.get("theme", "주말 가족 나들이"),
                                      max_chars=32, placeholder="예) 공룡 화석 탐험, 야구장 가는 날")
                tasks = st.multiselect("함께 풀 내용 (두 가지 이상)", missions.ACTIVITIES,
                                       default=old.get("activities", missions.ACTIVITIES))
                if len(tasks) < 2:
                    st.info("서로 다른 단서를 연결할 수 있게 두 가지 이상 골라 주세요.")
                    ready = False
                else:
                    lo, hi = len(tasks)+1, min(12, len(tasks)*3+1)
                    c, d = st.columns(2)
                    count = c.number_input("문제 수 (마지막 미션 포함)", lo, hi,
                                           value=max(lo, min(hi, old.get("count", 5))))
                    people = d.number_input("함께 가는 사람 수", 2, 6, old.get("people", 3))
                    dest, item = missions.suggestions(theme)
                    if old.get("theme") == theme:
                        dest, item = old["destination"], old["supply"]
                    c, d = st.columns(2)
                    dest = c.text_input("도착할 곳", dest, max_chars=8)
                    if "준비물과 예산" in tasks:
                        item = d.text_input("한 사람당 준비물 한 개", item, max_chars=12)
                    st.caption("입력한 장소와 준비물로 연습용 지도와 수치를 만들어요. 실제 가격이나 날씨와 달라요.")
                    try:
                        design = missions.validate_design(theme, tasks, count, people, dest, item)
                    except ValueError as exc:
                        st.info(str(exc))
                        ready = False
            else:
                meta = missions.MISSION_BY_ID[missions.id_of(topic)]
                st.caption(meta[4])
                st.caption("직접 주제와 문제 수를 정하려면 미션 주제에서 ‘우리 가족 미션 직접 만들기’를 고르세요.")
            mode = st.radio("만들 학습지", missions.MODES, horizontal=True,
                            index=mode_index(missions.MODES),
                            key="mission_mode")
            difficulty = "보통"
            if mode != missions.MODES[1]:
                difficulty = st.radio("난이도", missions.LEVELS, horizontal=True,
                                      index=missions.LEVELS.index(prev.get("difficulty", "보통")),
                                      key="mission_diff")
            if ss.get("form"):
                st.caption("현재 선택한 내 양식을 그대로 사용해요. 완성 화면의 디자인 탭에서 바꿀 수 있어요.")
            if ss.ws["blocks"]:
                st.caption("새로 만들면 이전 학습지와 임시본이 바뀌어요. 필요한 파일은 먼저 받아 두세요.")
            if st.button("🗺️ 융합 미션 학습지 만들기", type="primary", disabled=not ready, width="stretch"):
                ss.math_settings = dict(subject="융합 미션", grade=grade, topic=topic, design=design,
                                        difficulty=difficulty, mode=mode)
                _make_math(ss.math_settings)
        elif subj == "📅 5일치 꾸러미":
            st.caption("월~금 5일치 학습지와 도장판 표지, 학부모 보관용 통합 정답지를 한 파일로 묶어 드려요. AI 키 없이 바로 만들어요.")
            c1, c2, c3 = st.columns([1, 1.4, 1.4])
            wk_grade = c1.selectbox("학년", range(1, 7), index=prev.get("grade", 3) - 1,
                                    format_func=lambda g: f"{g}학년", key="wk_grade")
            wk_diff = c2.radio("난이도", ("쉬움", "보통", "어려움"), horizontal=True, index=1, key="wk_diff")
            wk_child = c3.text_input("아이 이름 (선택 · 표지 표시)", value="", max_chars=16,
                                     placeholder="비워 두면 이름 칸이 비어 나와요", key="wk_child")
            slot_opts = weekly_pack.slot_kinds_for(wk_grade)
            defaults = weekly_pack.default_plan(wk_grade)
            st.markdown("**요일별 공부 계획 (원하는 과목으로 바꿀 수 있어요)**")
            day_cols = st.columns(5)
            plan: list[str] = []
            for idx, (col, day_lbl, def_kind) in enumerate(zip(day_cols, weekly_pack.DAYS, defaults)):
                picked_slot = col.selectbox(
                    day_lbl, slot_opts,
                    index=slot_opts.index(def_kind) if def_kind in slot_opts else 0,
                    key=f"wk_day_{wk_grade}_{idx}",
                )
                plan.append(picked_slot)
            if st.button("📅 5일치 공부 꾸러미 만들기", type="primary", width="stretch", key="wk_build"):
                wk_html, days_items = weekly_pack.render_weekly_pack(
                    wk_grade, plan, difficulty=wk_diff, child_name=wk_child.strip(),
                    theme=current_theme(), footer=footer,
                )
                ss.weekly_pack_result = (
                    wk_html,
                    f"{wk_grade}학년_5일치_공부꾸러미.html",
                    [(d, k, ws_item.title) for d, k, ws_item in days_items],
                )
            if ss.get("weekly_pack_result"):
                wk_html, wk_fname, wk_summary = ss.weekly_pack_result
                st.success("🎉 5일치 공부 꾸러미(표지·도장판 + 월~금 학습지 + 학부모용 통합 정답지)를 만들었어요!")
                st.download_button(
                    "💾 5일치 꾸러미 파일 받기 (.html)", wk_html, file_name=wk_fname,
                    mime="text/html", type="primary", width="stretch",
                    help="저장한 파일을 크롬·엣지로 열어 ‘한 번에 인쇄하기’를 누르세요.",
                )
                st.markdown("\n".join(f"- **{d}** ({k}): {t}" for d, k, t in wk_summary))
        elif subj == "🎲 보드게임·카드":
            st.caption("주말에 가위로 오려 가족과 함께 노는 주사위 보드게임·짝맞추기 메모리 카드를 만들어요. 2쪽에는 부모님용 정답표가 들어 있어요.")
            c1, c2, c3 = st.columns([1, 1.2, 2.2])
            pp_grade = c1.selectbox("학년", range(1, 7), index=prev.get("grade", 3) - 1,
                                    format_func=lambda g: f"{g}학년", key="pp_grade")
            pp_subjs = playpack.available_subjects(pp_grade)
            pp_subj = c2.selectbox("과목", pp_subjs, key=f"pp_subj_{pp_grade}")
            pp_topics = playpack.topics_for(pp_grade, pp_subj)
            pp_topic = c3.selectbox("배울 내용", pp_topics, key=f"pp_topic_{pp_grade}_{pp_subj}")
            g1, g2 = st.columns([1.6, 1.2])
            pp_kind = g1.radio("놀이 종류", ("🎲 주사위 보드게임 (A4 가로)", "🃏 짝맞추기 카드 16장 (A4 세로)"),
                               horizontal=True, key="pp_kind")
            pp_diff = g2.radio("난이도", ("쉬움", "보통", "어려움"), horizontal=True, index=1, key="pp_diff")
            if st.button("🎲 주말 놀이 학습지 만들기", type="primary", width="stretch", key="pp_build"):
                if "보드게임" in pp_kind:
                    pp_html = playpack.render_board_game(pp_grade, pp_subj, pp_topic, difficulty=pp_diff, theme=current_theme())
                    pp_fname = f"{pp_grade}학년_{pp_subj}_주사위보드게임.html"
                    pp_label = f"{pp_grade}학년 {pp_subj} · {pp_topic} 주사위 보드게임 (1쪽 게임판 + 2쪽 부모님용 정답표)"
                else:
                    pp_html = playpack.render_match_cards(pp_grade, pp_subj, pp_topic, difficulty=pp_diff, theme=current_theme())
                    pp_fname = f"{pp_grade}학년_{pp_subj}_짝맞추기카드.html"
                    pp_label = f"{pp_grade}학년 {pp_subj} · {pp_topic} 짝맞추기 카드 16장 (1쪽 절취 카드 + 2쪽 짝 확인표)"
                ss.playpack_result = (pp_html, pp_fname, pp_label)
            if ss.get("playpack_result"):
                pp_html, pp_fname, pp_label = ss.playpack_result
                st.success(f"🎉 {pp_label}을(를) 만들었어요!")
                st.download_button(
                    "💾 주말 놀이 파일 받기 (.html)", pp_html, file_name=pp_fname,
                    mime="text/html", type="primary", width="stretch",
                    help="저장한 파일을 브라우저로 열어 인쇄하세요.",
                )
        else:
            a, b = st.columns([1, 2])
            grades = subject_engine.GRADES[subj]
            prev_g = prev.get("grade") if prev.get("grade") in grades else grades[0]
            grade = a.selectbox("학년", grades, index=grades.index(prev_g), format_func=lambda g: f"{g}학년",
                                key=f"subj_grade_{subj}")
            topics = subject_engine.TOPICS[subj][grade]
            topic = b.selectbox("배울 내용", topics, index=topics.index(prev["topic"]) if prev.get("topic") in topics else 0,
                                key=f"subj_topic_{subj}_{grade}")
            mode = st.radio("만들 학습지", subject_engine.MODES, horizontal=True,
                            index=mode_index(subject_engine.MODES),
                            key=f"subj_mode_{subj}")
            cap = subject_engine.max_count(subj, grade, topic)
            default_n = min(prev.get("count", 6), cap)
            count = st.number_input(f"한 장에 몇 문제씩 만들까요? (최대 {cap}문제)", 1, cap, value=default_n,
                                    key=f"subj_cnt_{subj}_{grade}_{topic}")
            difficulty = "보통"
            if mode != subject_engine.MODES[1]:
                difficulty = st.radio("난이도", subject_engine.LEVELS, horizontal=True,
                                      index=subject_engine.LEVELS.index(prev.get("difficulty", "보통")),
                                      key=f"subj_diff_{subj}")
            if ss.get("form"):
                st.caption("현재 선택한 내 양식을 그대로 사용해요. 완성 화면의 디자인 탭에서 바꿀 수 있어요.")
            if ss.ws["blocks"]:
                st.caption("새로 만들면 이전 학습지와 임시본이 바뀌어요. 필요한 파일은 먼저 받아 두세요.")
            if st.button(f"⚡ {subj} 문제와 정답 만들기", type="primary", width="stretch"):
                ss.math_settings = dict(subject=subj, grade=grade, topic=topic, count=int(count),
                                        difficulty=difficulty, mode=mode)
                _make_math(ss.math_settings)
    st.button("처음으로", on_click=go, args=("home",))


def math_panel():
    sheets, _, active = ss.math_set
    if len(sheets) > 1:
        for col, label in zip(st.columns(len(sheets)), sheets):
            col.button(label, key=f"math_{label}", disabled=label == active, width="stretch",
                       on_click=_switch_math, args=(label,))
        st.caption("아래에서 한 장씩 파일을 받으세요. 새로고침하면 마지막으로 본 한 장만 복구할 수 있어요.")
    st.caption("문제를 직접 고치면 그림과 정답·풀이도 확인해 주세요. 자동으로 바뀌지 않아요.")


def family_tools(grade):
    with st.expander("🎮 60초 콤보 · 📖 접는 미니북 · ✍️ 받아쓰기"):
        mode = st.radio("집에서 무엇을 해 볼까요?", ["60초 콤보", "8쪽 미니북", "받아쓰기"],
                        horizontal=True, key="family_mode")
        st.caption(f"위에서 고른 {grade}학년 기준이에요. 받은 HTML 파일을 브라우저로 열어 주세요.")
        if mode == "60초 콤보":
            topic = st.selectbox("연습할 내용", family.arcade_topics(grade), key=f"speed_{grade}")
            st.caption("보기 네 개 중 하나를 눌러요. 최고 기록은 저장을 허용하는 브라우저에만 남아요.")
            html = family.arcade(grade, topic)
        elif mode == "8쪽 미니북":
            topic = st.selectbox("책 종류", family.books(grade), key=f"book_{grade}")
            table = st.selectbox("몇 단?", range(2, 10)) if topic == "구구단" else 2
            st.caption("A4 가로 한 면에 인쇄해요. 접는 순서도 파일에 들어 있어요. 핵심 수첩은 기초 복습용이에요.")
            html = family.minibook(grade, topic, table)
        else:
            lines = st.text_area("연습할 문장 · 학년별 예시를 지우고 급수표를 붙여 넣어도 돼요",
                                 family.DICTATION[grade].replace("|", "\n"), height=220, key=f"dict_{grade}")
            st.caption("한 줄에 24자까지, 최대 10줄이에요. 이름 등 개인정보를 빼 주세요. 한국어 음성이 있는 기기에서 두 번씩 읽어 줘요.")
            try:
                html = family.dictation(grade, lines)
            except ValueError as exc:
                st.info(str(exc))
                return
        st.download_button(f"{mode} 파일 받기", html, file_name=f"한장_{grade}학년_{mode}.html",
                           mime="text/html", type="primary", width="stretch", on_click="ignore")


def _home_guide() -> None:
    """첫 화면 상단: 3단계 한 줄 흐름 띠 + 상황별 30초 간단 매뉴얼(접이식)."""
    st.html(
        '<div class="hj-flow" role="note" aria-label="한장 3단계 사용 흐름">'
        '<span class="hj-flow-item"><span class="hj-flow-num">1</span>'
        '<strong>학년 고르고 바로 만들기</strong> <span class="hj-flow-sub">(키 없이 10초)</span></span>'
        '<span class="hj-flow-arr">→</span>'
        '<span class="hj-flow-item"><span class="hj-flow-num">2</span>'
        '<strong>문제 확인·고치기</strong> <span class="hj-flow-sub">(그림·정답 자동)</span></span>'
        '<span class="hj-flow-arr">→</span>'
        '<span class="hj-flow-item"><span class="hj-flow-num">3</span>'
        '<strong>인쇄 · 태블릿 풀기 · 가족 대결</strong></span>'
        '</div>'
    )
    with st.expander("📖 처음 오셨나요? 30초 간단 사용법 (이럴 땐 이걸 누르세요)", expanded=False):
        st.markdown(
            "| 지금 하고 싶은 일 | 여기 누르세요 | AI 키 |\n"
            "|---|---|---|\n"
            "| ⏱️ **오늘 10분만** 가볍게 시키기 | **🎯 오늘 10분 추천 1장 바로 만들기** | 필요 없음 |\n"
            "| 📚 **과목·단원 · 융합 미션 · 5일치 · 보드게임** | **⚡ 과목·5일치·보드게임 고르기 →** | 필요 없음 |\n"
            "| 🎮 **60초 콤보 · 8쪽 미니북 · 받아쓰기** | **🎮 60초 콤보 · 📖 접는 미니북 · ✍️ 받아쓰기** | 필요 없음 |\n"
            "| ✨ **원하는 주제로 자유롭게** 만들기 | **💬 말로 주문하기** 또는 **📘 한 과목 · 🔗 융합** | 무료 키 필요 |\n"
            "| 📸 **틀린 문제 쌍둥이 · 종이 사진 채점** | **📂 내 자료로 만들기** · 완성 화면 **🏠 아이와 함께 풀기** | 무료 키 필요 |"
        )
        st.markdown(
            "**만든 다음에는 이렇게 써요**  \n"
            "- **🖨️ 종이 인쇄·PDF**: 완성 화면에서 **💾 인쇄·저장용 파일 받기** → 받은 HTML 파일을 열어 인쇄(`PDF로 저장` 가능)  \n"
            "- **📱 프린터 없이 활용**: 완성 화면의 **🏠 아이와 함께 풀기**에서 태블릿 직접 풀기·엄마 vs 아이 대결·오답 클리닉·사진 채점을 바로 쓸 수 있어요.  \n"
            "- **📚 다시 열기**: 만든 학습지는 이 브라우저의 **이 기기 보관함**(아래)에 최대 12장까지 자동 저장돼요."
        )


def page_home() -> None:
    st.markdown("# 📝 한장")
    st.caption("초등 1~6학년 아이와 집에서 바로 뽑아 푸는 A4 학습지와 정답지")
    _home_guide()
    tab_copy()
    with st.container(border=True):
        st.markdown("### ⚡ AI 키 없이 바로 만들기")
        st.caption("회원가입·API 키 없이 10초 만에 완성해요 · 1~6학년 수학(계산·그림 문장제)·국어·영어·사회·과학 · **융합 미션** · **5일치 공부 꾸러미** · **주말 보드게임·카드**")
        q1, q2, q3 = st.columns([0.9, 1.65, 1.45], vertical_alignment="bottom")
        quick_g = q1.selectbox("학년", range(1, 7), index=max(0, min(5, ss.grade - 1)),
                               format_func=lambda g: f"{g}학년", key="home_quick_grade")
        if q2.button(f"🎯 {quick_g}학년 오늘 10분 추천 1장 바로 만들기", key="home_daily_10min",
                     type="primary", width="stretch",
                     help="단원 고를 필요 없이 학년에 맞는 수학·국어·영어 핵심 6문제를 10분 분량으로 바로 만들어요."):
            ws_daily = daily_mix.make_daily_10min(int(quick_g))
            set_worksheet(ws_daily)
            ss.grade = int(quick_g)
            ss.doc_level = grade_level(int(quick_g))
            ss.answers_on = True
            ss.last_req = None
            ss.p_msg = ("success", f"{quick_g}학년 오늘의 10분 추천 학습지를 만들었어요! 바로 인쇄하거나 태블릿 직접 풀기로 풀어 보세요.")
            ss.page = "result"
            st.rerun()
        q3.button("⚡ 과목·5일치·보드게임 고르기 →", key="home_math", width="stretch",
                  on_click=go, args=("math",))
        family_tools(quick_g)
    st.markdown("#### ✨ AI로 자유 주제 학습지 만들기 (선택 · 무료 키 필요)")
    if not api_key:
        with st.expander("🔑 처음이신가요? 무료 Gemini API 키 넣는 방법 (한 번만 하면 돼요)", expanded=False):
            st.caption("말로 주문하기와 AI 자유 주제 만들기에만 필요해요. 넣은 키는 왼쪽 🔑 Gemini API 키 칸에 들어가요.")
            key_help()
    with st.container(border=True):
        st.markdown("### 💬 말로 주문하기")
        st.caption(PRIVACY)
        with st.form("nl_form", border=False):
            text = st.text_input("아이에게 필요한 학습지를 편하게 적어 주세요", key="nl_text",
                                 placeholder="예: 3학년 수학 덧셈과 뺄셈이랑 국어 발표 관련 내용으로 만들어 줘")
            asked = st.form_submit_button("✨ 알아서 골라 주기", type="primary", width="stretch")
        st.caption("학년·과목·배울 내용을 골라 둔 화면으로 넘어가요. 확인만 하고 만들면 돼요. (5초쯤)")
        if asked:
            try:
                with ai_status("요청을 읽고 배울 내용을 고르는 중"):
                    _apply_request(text)
            except llm.AnalyzeError as e:
                st.error(str(e))
            else:
                st.rerun()
    st.markdown("##### 또는 직접 골라서 만들기 (AI)")
    cards = [
        ("📘", "한 과목 학습지", "학년·과목·배울 내용만 고르면\n학습지와 정답지를 만들어요.", "s1", "가장 쉬워요 · 단원별 맞춤 연습"),
        ("🔗", "여러 과목 융합 과제", "수학+사회처럼 두세 과목을 엮어\n생활 속 주제로 푸는 과제를 만들어요.", "f1", "프로젝트·이야기 문제·탐구"),
        ("📂", "내 자료로 만들기", "틀린 문제 사진으로 쌍둥이 문제 만들기,\n교과서·학습지 사진으로 새 학습지 만들기", "tools", "틀린 문제 사진·가진 자료 활용"),
    ]
    cols = st.columns(3, gap="medium")
    for col, (emoji, title, desc, page, tag) in zip(cols, cards):
        with col.container(border=True):
            st.html(f'<div class="hj-card-emoji">{emoji}</div>')
            st.markdown(f"### {title}")
            st.markdown(desc.replace("\n", "  \n"))
            st.caption(tag)
            st.button("시작하기 →", key=f"home_{page}", width="stretch", on_click=_start, args=(page,))
    st.write("")
    with st.container(border=True):
        vault_box("home")
    st.write("")
    c1, c2 = st.columns(2, gap="medium")
    with c1.container(border=True):
        st.markdown("**📂 저장해 둔 학습지 다시 열기**")
        st.file_uploader("한장에서 저장한 HTML 파일을 올리면 이어서 고칠 수 있어요", type=["html", "htm", "json"],
                         key="home_open", on_change=_open_saved, args=("home_open",))
        if "open_msg" in ss:
            kind, msg = ss.pop("open_msg")
            (st.success if kind == "success" else st.error)(msg)
    with c2.container(border=True):
        st.markdown("**❓ 자주 묻는 질문**")
        st.markdown(
            "- **API 키가 꼭 필요한가요?** 아니요! 맨 위 **⚡ AI 키 없이 바로 만들기**와 **🎮 60초 콤보·미니북·받아쓰기**는 키 없이 바로 쓸 수 있어요.  \n"
            "- **종이 인쇄나 PDF는 어떻게 하나요?** 완성 화면에서 **💾 인쇄·저장용 파일 받기**로 받은 HTML을 열어 인쇄(`PDF로 저장`)하세요.  \n"
            "- **만든 학습지는 어디에 남나요?** 서버에는 저장되지 않고, 지금 쓰는 브라우저의 **이 기기 보관함**에만 최대 12장 보관돼요."
        )
        if ss.ws["blocks"]:
            st.button(f"✏️ 만들던 학습지 계속하기 — '{ss.ws['title']}'", width="stretch", on_click=go, args=("result",))


# =====================================================================
# 📘 한 과목 학습지 (s1 → s2 → s3)
# =====================================================================
SINGLE_STEPS = ["학년·과목", "배울 내용", "꾸미기", "완성"]


def _grade_subject(multi: bool) -> None:
    st.pills("학년", [1, 2, 3, 4, 5, 6], default=ss.grade, required=True, key="w_grade",
             format_func=lambda g: f"{g}학년", on_change=_sync, args=("grade", "w_grade"))
    subjects = curriculum.subjects_for(ss.grade)
    if multi:
        cur = [s for s in ss.fusion_subjects if s in subjects] or subjects[:2]
        wkey = f"w_fsubjects_{ss.grade}"  # 학년마다 고를 수 있는 과목이 달라서 칸을 따로 둔다
        ss.fusion_subjects = st.pills("엮을 과목 — 2~3개를 눌러 고르세요", subjects, selection_mode="multi", default=cur,
                                      key=wkey) or []
    else:
        if ss.subject not in subjects:
            ss.subject = subjects[0]
        ss.subject = st.pills("과목", subjects, default=ss.subject, required=True, key=f"w_subject_{ss.grade}") or subjects[0]
    if ss.grade <= 2:
        st.caption("영어·사회·과학은 3학년부터 배워요.")


def page_single(step: int) -> None:
    step_bar(SINGLE_STEPS, step)
    if step == 1:
        st.markdown("## 몇 학년, 어떤 과목인가요?")
        _grade_subject(multi=False)
        nav("home", "s2", "다음: 배울 내용 고르기 →")
    elif step == 2:
        st.markdown(f"## {ss.grade}학년 {ss.subject} — 무엇을 공부할까요?")
        _show_nl_msg()
        st.caption("하나만 골라도 되고, 약한 부분만 여러 개 골라도 돼요. 영역을 바꿔도 고른 것은 그대로 남아요.")
        left, right = st.columns([2.3, 1], gap="large")
        with left:
            standard_picker(ss.grade, ss.subject, "p")
        with right:
            n = basket([("p", ss.subject, ss.grade)])
            nav("s1", "s3", "다음: 꾸미기 →", disabled=not n, hint="배울 내용을 하나 이상 골라 주세요", stacked=True)
    else:
        picked = _picked("p", ss.subject, ss.grade)
        if not picked:
            st.warning("배울 내용을 먼저 골라 주세요.")
            nav("s2")
            return
        st.markdown("## 마지막으로, 어떻게 만들까요?")
        st.caption(md("고른 내용: " + " · ".join(s.easy or s.text for s in picked)))
        opts = settings_form("p", f"✨ 학습지 만들기 (배울 내용 {len(picked)}개)", len(picked), single=True)
        if opts:
            _run({"kind": "single", "grade": ss.grade, "subject": ss.subject, "codes": [s.code for s in picked], **opts})
        nav("s2")


# =====================================================================
# 🔗 여러 과목 융합 과제 (f1 → f2 → f3)
# =====================================================================
FUSION_STEPS = ["학년·과목", "배울 내용 (선택)", "과제·꾸미기", "완성"]


def page_fusion(step: int) -> None:
    step_bar(FUSION_STEPS, step)
    subjects = ss.fusion_subjects
    if step == 1:
        st.markdown("## 몇 학년, 어떤 과목들을 엮을까요?")
        _grade_subject(multi=True)
        n = len(ss.fusion_subjects)
        ok = 2 <= n <= 3
        if n > 3:
            st.warning("과목은 3개까지 엮을 수 있어요.")
        nav("home", "f2", "다음 →", disabled=not ok, hint="과목을 2~3개 골라 주세요")
    elif step == 2:
        st.markdown(f"## {ss.grade}학년 {' + '.join(subjects)} — 꼭 넣을 내용이 있나요?")
        _show_nl_msg()
        st.caption("고르지 않은 과목은 주제에 어울리는 내용을 AI가 그 학년 목록에서 골라요. 바로 '다음'을 눌러도 돼요.")
        left, right = st.columns([2.3, 1], gap="large")
        with left:
            tabs = st.tabs([f"{s}" for s in subjects])
            for tab, subj in zip(tabs, subjects):
                with tab:
                    standard_picker(ss.grade, subj, f"f_{subj}")
        with right:
            basket([(f"f_{s}", s, ss.grade) for s in subjects])
            nav("f1", "f3", "다음: 과제·꾸미기 →", stacked=True)
    else:
        st.markdown("## 어떤 과제로 만들까요?")
        opts = settings_form("f", f"✨ 융합 과제 만들기 ({' + '.join(subjects)})", single=False)
        if opts:
            picks = {s: [c.code for c in _picked(f"f_{s}", s, ss.grade)] for s in subjects}
            _run({"kind": "fusion", "grade": ss.grade, "picks": picks, **opts})
        nav("f2")


# =====================================================================
# 📂 내 자료로 만들기
# =====================================================================
TOOLS = {
    "twins": ("📸", "틀린 문제 쌍둥이 만들기", "문제집에서 틀린 문제 사진 1장을 올리면 핵심 요령과 쌍둥이 변형 문제를 만들어요."),
    "material": ("📄", "파일·글로 만들기", "교과서 본문, 공부 자료(PDF·사진·한글·워드)를 넣으면 학습지로 정리해요."),
    "reference": ("🖼️", "마음에 드는 학습지 따라 만들기", "학습지 사진·PDF를 올리면 내용과 모양을 가져와요."),
    "blank": ("✏️", "빈 학습지에서 직접 만들기", "제목·목표만 적고 AI로 채우거나, 한 칸씩 직접 만들어요."),
    "open": ("📂", "저장한 학습지 열기", "한장에서 저장한 HTML 파일을 다시 열어 고쳐요."),
}


def _model_note(used: str) -> None:
    if used and used != model:
        st.info(f"{model} 서버가 붐벼서 {used} 모델로 대신 만들었어요.")


def page_tools() -> None:
    st.markdown("## 📂 내 자료로 만들기")
    st.segmented_control("누구를 위한 학습지인가요?", list(LEVEL_CHOICES), default=ss.doc_level, key="w_level",
                         format_func=LEVEL_CHOICES.get, on_change=_sync, args=("doc_level", "w_level"))
    st.write("")
    tool = ss.get("tool")
    cols = st.columns(len(TOOLS), gap="small")
    for col, (key, (emoji, title, desc)) in zip(cols, TOOLS.items()):
        with col.container(border=True):
            st.markdown(f"### {emoji}")
            st.markdown(f"**{title}**")
            st.caption(desc)
            if key == "blank":
                st.button("시작 →", key=f"tool_{key}", width="stretch", type="primary", on_click=_start_blank)
            else:
                st.button("선택 ✅" if tool == key else "선택 →", key=f"tool_{key}", width="stretch",
                          type="primary" if tool == key else "secondary", on_click=lambda k=key: ss.update(tool=k))
    st.write("")
    if tool == "twins":
        with st.container(border=True):
            tool_twins()
    elif tool == "material":
        with st.container(border=True):
            tool_material()
    elif tool == "reference":
        with st.container(border=True):
            tool_reference()
    elif tool == "open":
        with st.container(border=True):
            st.file_uploader("한장에서 저장한 HTML 파일", type=["html", "htm", "json"], key="tools_open",
                             on_change=_open_saved, args=("tools_open",))
            if "open_msg" in ss:
                kind, msg = ss.pop("open_msg")
                (st.success if kind == "success" else st.error)(msg)


def tool_twins() -> None:
    st.markdown("#### 📸 틀린 문제 사진 1장 → 쌍둥이 변형 문제 만들기")
    st.caption("문제집에서 아이가 틀린 문제 사진(1~2문제)을 찍어 올리거나 내용을 적으면, 핵심 풀이 요령과 숫자·상황을 바꾼 쌍둥이 변형 문제 1장을 만들어요.")
    st.info(PRIVACY)
    uploads = st.file_uploader("틀린 문제 사진·PDF 올리기 (1~2문제만 보이게 찍으면 좋아요)", type=extract.VISUAL_TYPES,
                               accept_multiple_files=True, key="twins_files")
    if uploads:
        imgs = [u for u in uploads if not u.name.lower().endswith(".pdf")]
        if imgs:
            st.image([u.getvalue() for u in imgs[:4]], width=160)
    with st.form("twins_form", border=False):
        pasted = st.text_area("또는 틀린 문제 직접 적어 넣기 (사진만 올려도 돼요)", height=110, key="twins_text",
                              placeholder="예: 3학년 수학 — 사과 24개를 4명에게 똑같이 나누어 주면 한 명이 몇 개씩 가질 수 있나요?")
        c1, c2, c3 = st.columns(3)
        t_grade = c1.selectbox("아이 학년", range(1, 7), index=max(0, min(5, ss.get("grade", 3) - 1)),
                               format_func=lambda g: f"{g}학년", key="twins_grade")
        t_count = c2.selectbox("만들 변형 문제 수", (3, 4, 5), index=1,
                               format_func=lambda n: f"총 {n}문제 (쌍둥이 {n-1} + 도전 1)", key="twins_count")
        t_diff = c3.radio("난이도", ("쉬움", "보통", "어려움"), horizontal=True, index=1, key="twins_diff")
        extra = st.text_input("더 바라는 점 (선택)", key="twins_extra",
                              placeholder="예: 생활 속 이야기로 만들어 줘 / 객관식과 단답형을 섞어 줘")
        go_twins = st.form_submit_button("📸 쌍둥이 변형 문제 1장 만들기", type="primary", width="stretch")
    if go_twins:
        try:
            text, files = extract.prepare_many([(u.name, u.getvalue()) for u in uploads or []])
            with ai_status("틀린 문제를 분석하고 쌍둥이 변형 문제를 만드는 중"):
                result = llm.generate_twin_problems(
                    api_key=api_key, text=f"{text}\n\n{pasted}".strip(), files=files,
                    grade=int(t_grade), count=int(t_count), difficulty=t_diff, extra=extra, model=model,
                )
        except (extract.ExtractError, llm.AnalyzeError) as e:
            st.error(str(e))
            return
        _model_note(result.model_used)
        set_worksheet(result.worksheet)
        ss.doc_level = grade_level(int(t_grade))
        ss.answers_on = True
        ss.last_req = None
        ss.p_msg = ("success", f"틀린 문제의 핵심 요령과 쌍둥이 변형 문제 {t_count}개를 만들었어요.")
        ss.page = "result"
        st.rerun()


def tool_material() -> None:
    st.markdown("#### 📄 파일·글로 만들기")
    st.info(PRIVACY)
    uploads = st.file_uploader("파일 올리기 (PDF·사진·HWPX·DOCX·TXT, 여러 개 가능)", type=extract.SUPPORTED,
                               accept_multiple_files=True, key="mat_files")
    with st.form("mat_form", border=False):
        pasted = st.text_area("또는 내용 붙여넣기", height=150, key="mat_text", placeholder="교과서 본문이나 정리할 내용")
        extra = st.text_input("더 바라는 점 (선택)", key="mat_extra", placeholder="예: 마지막에 서술형 문항 2개를 넣어 줘")
        make_questions = st.checkbox("문제가 부족하면 AI가 더 만들기", value=True, key="mat_q", help="끄면 원문에 있는 문제만 옮겨요.")
        go_mat = st.form_submit_button("✨ 학습지로 만들기", type="primary", width="stretch")
    if go_mat:
        try:
            text, files = extract.prepare_many([(u.name, u.getvalue()) for u in uploads or []])
            with ai_status("자료를 분석하는 중"):
                result = llm.analyze(
                    api_key=api_key, text=f"{text}\n\n{pasted}".strip(), files=files,
                    model=model, level_label=LEVELS[level]["label"], make_questions=make_questions, extra=extra,
                )
        except (extract.ExtractError, llm.AnalyzeError) as e:
            st.error(str(e))
            return
        _model_note(result.model_used)
        set_worksheet(result.worksheet)
        ss.last_req = None
        ss.p_msg = ("success", f"자료를 학습지로 정리했어요 (내용 {len(result.worksheet.blocks)}칸).")
        ss.page = "result"
        st.rerun()


def tool_reference() -> None:
    st.markdown("#### 🖼️ 마음에 드는 학습지 따라 만들기")
    st.info(PRIVACY)
    uploads = st.file_uploader("참고할 학습지 사진·PDF", type=extract.VISUAL_TYPES, accept_multiple_files=True, key="ref_files")
    if uploads:
        imgs = [u for u in uploads if not u.name.lower().endswith(".pdf")]
        if imgs:
            st.image([u.getvalue() for u in imgs[:4]], width=140)
    with st.form("ref_form", border=False):
        c1, c2 = st.columns(2)
        want_content = c1.checkbox("내용 가져오기", value=True, key="ref_content", help="글·문제·그림·배치 순서를 옮겨요.")
        want_style = c2.checkbox("모양 가져오기", value=True, key="ref_style", help="머리말·소제목·번호 모양, 글꼴, 테두리 등을 비슷하게 골라요.")
        style_name = st.text_input("가져온 모양의 이름", value="참고 학습지 스타일", key="ref_style_name")
        go_ref = st.form_submit_button("✨ 학습지 분석하기", type="primary", width="stretch")
    if go_ref and not uploads:
        st.warning("참고할 학습지 사진이나 PDF를 먼저 올려 주세요.")
    if go_ref and uploads:
        try:
            _, files = extract.prepare_many([(u.name, u.getvalue()) for u in uploads or []])
            with ai_status("학습지를 분석하는 중"):
                result = llm.analyze(
                    api_key=api_key, files=files, want_content=want_content, want_style=want_style,
                    model=model, level_label=LEVELS[level]["label"], style_name=style_name.strip() or "참고 학습지 스타일",
                )
        except (extract.ExtractError, llm.AnalyzeError) as e:
            st.error(str(e))
            return
        _model_note(result.model_used)
        msgs = []
        if result.worksheet:
            set_worksheet(result.worksheet)
            pics = [b for b in result.worksheet.blocks if b.type == "image"]
            msgs.append(f"내용 {len(result.worksheet.blocks)}칸을 가져왔어요."
                        + (f" 원본에서 그림 {sum(bool(b.image) for b in pics)}개를 잘라 넣었어요." if pics else ""))
        elif not ss.ws["blocks"]:
            _load_sample()  # 빈 학습지에서는 모양이 안 보이므로 예시 내용에 입혀 보여 준다
        if result.theme:
            set_theme(result.theme)
            if LOCAL:
                save_theme(result.theme)
                _thumb.clear()
                msgs.append(f"모양 '{result.theme.name}'을(를) 가져와 저장했어요. 다음에도 모양 고르기에서 쓸 수 있어요.")
            else:
                msgs.append(f"모양 '{result.theme.name}'을(를) 가져와 입혔어요.")
        ss.last_req = None
        ss.p_msg = ("success", " ".join(msgs))
        ss.page = "result"
        st.rerun()


# =====================================================================
# 학습지 위에서 바로 고치기: 미리보기 안의 도구 막대·끌어서 옮기기 (render(edit=True)의 edit.html.j2)
# =====================================================================
RESULT_TABS = ["✏️ 문항", "🎨 디자인", "📝 제목", "⚙️ 설정"]
PREVIEW_H = 1150
# 미리보기 틀(iframe)을 만들고, 그 안의 편집 도구가 보낸 신호를 앱으로 넘긴다. 틀은 sandbox라 앱 화면에 손대지 못한다.
# 학습지 HTML은 render()가 만든 것이라 모든 글이 이스케이프되어 있다.
_PREVIEW_JS = """
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let s = parentElement.__hj;
  if (!s) {
    s = parentElement.__hj = { y: 0, v: null, sel: -1 };
    s.frame = document.createElement("iframe");
    s.frame.setAttribute("sandbox", "allow-scripts allow-modals allow-popups allow-downloads");
    s.frame.setAttribute("title", "학습지 미리보기");
    s.frame.style.cssText = "width:100%;border:0;display:block;background:#e8e8e6";
    parentElement.appendChild(s.frame);
  }
  s.send = setTriggerValue;
  if (!s.listening) {
    s.onmsg = (e) => {
      if (e.source !== s.frame.contentWindow || !e.data || e.data.hanjang !== "edit") return;
      const m = e.data;
      if (m.action === "scroll") { s.y = m.y || 0; return; }
      if (m.action === "ready") {
        s.frame.contentWindow.postMessage({ hanjang: "fields", fields: s.fields }, "*");
        s.frame.contentWindow.postMessage({ hanjang: "scrollTo", y: s.y }, "*");
        s.frame.contentWindow.postMessage({ hanjang: "select", i: s.sel, scroll: !!s.scrollSel }, "*");
        s.scrollSel = false;
        return;
      }
      s.send("action", { action: String(m.action), i: m.i, to: m.to, after: !!m.after, n: m.n,
                         values: m.values, t: Date.now() });
    };
    window.addEventListener("message", s.onmsg);
    s.listening = true;
  }
  s.fields = data.fields;
  const nextSel = typeof data.selected === "number" ? data.selected : -1;
  const selChanged = nextSel !== s.sel;
  s.sel = nextSel;
  s.scrollSel = !!data.scrollSelected;
  s.frame.style.height = data.height + "px";
  if (s.v !== data.v) {
    s.v = data.v;
    s.frame.srcdoc = data.html;
  } else if (selChanged || s.scrollSel) {
    try { s.frame.contentWindow.postMessage({ hanjang: "select", i: s.sel, scroll: s.scrollSel }, "*"); } catch (_) {}
    s.scrollSel = false;
  }
  return () => { window.removeEventListener("message", s.onmsg); s.listening = false; };
}
"""
_preview_component = st.components.v2.component("hanjang_preview", js=_PREVIEW_JS)
_EDIT_MSG = {"text": "고쳤어요. ↩ 되돌리기로 되돌릴 수 있어요.", "lines": "답 칸 크기를 바꿨어요.",
             "up": "한 칸 위로 옮겼어요.", "down": "한 칸 아래로 옮겼어요.", "move": "옮겼어요. 번호는 저절로 다시 매겨져요.",
             "delete": "뺐어요. ↩ 되돌리기로 살릴 수 있어요.", "edit": "오른쪽 '문항 고치기'에 이 칸을 열었어요."}


_INLINE_SKIP = {"diagram", "figure", "image", "size", "lines"}
_MULTI = {"body", "items", "rows", "solution"}
_LINE_TYPES = {"short_answer", "essay", "drawing"}


def _inline_fields(b: dict) -> list[tuple[str, str]]:
    return [(f, label) for f, label in FIELDS.get(b["type"], []) if f not in _INLINE_SKIP]


def _edit_data(ws: Worksheet) -> list[dict]:
    """미리보기 틀에 보낼 칸마다의 고칠 글(원래 표시 그대로)과 답 줄 수."""
    out = []
    for raw, b in zip(ss.ws["blocks"], ws.blocks):
        out.append({"fields": [{"name": f, "label": label, "value": _text_value(raw, f), "multi": f in _MULTI}
                               for f, label in _inline_fields(raw)],
                    "lines": b.answer_lines() if b.type in _LINE_TYPES else None})
    return out


def _forget_widgets(bid: str) -> None:
    """그 칸의 왼쪽 입력칸이 기억한 옛 값을 지운다 (새 값으로 다시 그려지게)."""
    for k in [k for k in list(ss.keys()) if isinstance(k, str) and k.startswith(f"{bid}_") and not k.startswith(f"{bid}_exp")]:
        del ss[k]


def _preview_action(a: dict) -> str:
    """미리보기에서 온 편집 신호를 학습지에 적용한다. 값은 모두 다시 검사한다."""
    blocks = ss.ws["blocks"]
    n, act, i = len(blocks), a.get("action"), a.get("i")
    if act == "undo":
        return "되돌렸어요." if _undo() else "되돌릴 것이 없어요."
    if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < n:
        return ""
    bid = blocks[i]["_id"]
    if act in ("up", "down"):
        j = i + (-1 if act == "up" else 1)
        if not 0 <= j < n:
            return ""
        _move(i, j - i)
    elif act == "move":
        to = a.get("to")
        if not isinstance(to, int) or isinstance(to, bool) or not 0 <= to < n or to == i:
            return ""
        _snapshot()
        b = blocks.pop(i)
        to = to - 1 if to > i else to
        blocks.insert(to + (1 if a.get("after") else 0), b)
    elif act == "delete":
        _delete(i)
    elif act == "text":
        values = a.get("values")
        allowed = {f for f, _ in _inline_fields(blocks[i])}
        if not isinstance(values, dict):
            return ""
        changes = {f: v for f, v in values.items()
                   if f in allowed and isinstance(v, str) and len(v) <= 20000 and v != _text_value(blocks[i], f)}
        if not changes:
            return ""
        _snapshot()
        for f, v in changes.items():
            _store(blocks[i], f, v)
        _forget_widgets(bid)
        if changes.keys() & _CONTENT_FIELDS and blocks[i]["type"] in _ANSWER_TYPES:
            _content_changed(bid)
    elif act == "lines":
        n = a.get("n")
        if blocks[i]["type"] not in _LINE_TYPES or not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 20:
            return ""
        _snapshot()
        blocks[i]["lines"] = n
        _forget_widgets(bid)
    elif act in ("select", "edit", "ai"):
        ss.open_id = bid
        ss.res_tab = RESULT_TABS[0]
        if act == "ai":
            ss.ai_pending = bid
            return ""
        if act == "select":
            return ""
    else:
        return ""
    return _EDIT_MSG.get(act, "")


def _per_page() -> int:
    return PER_PAGE if ss.get("per_page_on", True) else 0


def preview_editor(ws: Worksheet) -> None:
    if "preview_msg" in ss:
        st.toast(ss.pop("preview_msg"))
    c1, c2 = st.columns([2.9, 1.15], vertical_alignment="center")
    c1.caption("👆 **문제를 누르면** 오른쪽에 그 문제만 열려요 · **두 번 누르면** 종이 위에서 바로 고쳐요 · **⋮⋮** 끌어 순서 이동 · Ctrl+Z 되돌리기")
    hist = ss.get("ws_hist") or []
    if c2.button("↩ 되돌리기", width="stretch", key="undo_btn", help=f"되돌릴 수 있는 것 {len(hist)}개"):
        ss.preview_msg = "되돌렸어요." if _undo() else "되돌릴 것이 없어요."
        st.rerun()
    html = render(ws, level=level, footer=footer, theme=current_theme(), show_answers=show_answers,
                  form=current_form(), edit=True, per_page=_per_page(), decoration=current_decoration())
    fields = _edit_data(ws)
    sel_idx = _selected_block_index()
    scroll_sel = bool(ss.pop("preview_scroll_sel", False))
    version = hashlib.md5((html + json.dumps(fields, ensure_ascii=False)).encode("utf-8")).hexdigest()
    res = _preview_component(
        key="preview",
        data={"html": html, "v": version, "height": PREVIEW_H, "fields": fields,
              "selected": sel_idx if sel_idx is not None else -1, "scrollSelected": scroll_sel},
        on_action_change=lambda: None,
    )
    action = getattr(res, "action", None)
    if isinstance(action, dict):
        msg = _preview_action(action)
        if msg:
            ss.preview_msg = msg
        st.rerun()


# =====================================================================
# ✅ 완성: 큰 미리보기 + 저장·인쇄 + 고치기·모양 바꾸기
# =====================================================================
def _repair_blocks() -> None:
    """예전에 만든 학습지도 바로잡는다: O/X 진술문이 보이지 않는 본문에 들어가 '(1) O (2) X'만 보이던 문항 (verify.repair_ox)."""
    for raw in ss.ws["blocks"]:
        if raw.get("type") != "ox":
            continue
        b = Block.model_validate({k: v for k, v in raw.items() if k != "_id"})
        if verify.repair_ox(b):
            raw.update(title=b.title, body=b.body, items=b.items, answer=b.answer)
            _forget_widgets(raw["_id"])


def _upload_illustration(key: str) -> None:
    uploaded = ss.get(key)
    if uploaded is None:
        ss.decoration = None
        ss.pop("art_error", None)
        return
    try:
        uri = images.to_data_uri(uploaded.getvalue())
    except images.ImageError as exc:
        ss.art_error = str(exc)
        return
    data = (current_decoration() or illustration.Decoration()).model_dump()
    data["image"] = uri
    ss.decoration = data
    ss.pop("art_error", None)


def _art_option(field: str, key: str) -> None:
    data = (current_decoration() or illustration.Decoration()).model_dump()
    data[field] = ss[key]
    ss.decoration = illustration.Decoration.model_validate(data).model_dump()


def _art_go(step: int) -> None:
    ss.result_view = "illustration"
    ss.art_step = step


def _art_edit() -> None:
    ss.result_view = "edit"


def _art_request(ws: Worksheet) -> tuple[str, bool]:
    from worksheet_maker import handoff

    concept = ss.get("art_concept_value", "")
    signature = handoff.fingerprint(ws, False, False, "illustration") + hashlib.sha256(concept.encode()).hexdigest()
    cached = ss.get("art_prompt", {})
    matched = cached.get("signature") == signature
    return (cached["text"] if matched else illustration.prompt(ws, concept)), matched


def handoff_panel(ws: Worksheet) -> None:
    """내용 편집과 분리한, ChatGPT를 오가는 네 단계의 화면."""
    from worksheet_maker import handoff

    art = current_decoration()
    step = ss.get("art_step", 1)
    if step == 4 and not (art and art.image):
        step = ss.art_step = 3
    st.button("← 문제 내용 편집으로", key="art_back_editor", on_click=_art_edit)
    st.title("🎨 삽화로 학습지 꾸미기")
    names = ["요청문 준비", "ChatGPT에서 그림 만들기", "한장에 그림 올리기", "완성본 확인·저장"]
    st.markdown(" → ".join(f"**{i}. {name}**" if i == step else f"{i}. {name}" for i, name in enumerate(names, 1)))
    st.progress(step / 4, text=f"{step}/4 · {names[step - 1]}")
    st.caption("ChatGPT는 삽화를 만들고, 한장은 원본 문제·수식·보기·번호를 그대로 배치해요.")

    if step == 1:
        st.subheader("① 한장에서 삽화 요청문 준비하기")
        st.write("문제 내용 수정을 마쳤다면, 아래 요청문을 복사하세요. 현재 학습지 내용이 함께 들어 있어요.")
        st.text_input("원하는 삽화 분위기 (선택)", value=ss.get("art_concept_value", ""),
                      placeholder="예: 달빛 천문대에서 망원경을 보는 토끼", key="art_concept",
                      on_change=_sync, args=("art_concept_value", "art_concept"))
        with st.expander("✨ AI로 그림 콘셉트를 더 구체화하기 (선택)"):
            st.caption("기본 요청문도 바로 쓸 수 있어요. 아래 버튼은 API 사용량을 추가로 사용해요.")
            if st.button("현재 내용을 읽고 맞춤 삽화 요청문 만들기", key="handoff_make_prompt"):
                try:
                    concept = ss.get("art_concept_value", "")
                    with ai_status("삽화 요청문을 만드는 중"):
                        request = llm.suggest_styling_prompt(api_key=api_key, worksheet=ws, output="illustration", model=model, concept=concept)
                    signature = handoff.fingerprint(ws, False, False, "illustration") + hashlib.sha256(concept.encode()).hexdigest()
                    ss.art_prompt = {"signature": signature, "text": request}
                except llm.AnalyzeError as exc:
                    st.error(str(exc))
        request, matched = _art_request(ws)
        st.caption("맞춤 삽화 요청문" if matched else "기본 삽화 요청문 — 키 없이 바로 쓸 수 있어요.")
        st.code(request, language=None, wrap_lines=True, height=260)
        st.info("위 요청문 오른쪽 위의 복사 버튼을 누르세요. 다음 단계에서 ChatGPT에 붙여넣어요.")
        st.download_button("요청문을 파일로 보관하기", request, file_name="삽화_요청문.txt", mime="text/plain", key="art_prompt_download")
        st.button("요청문을 준비했어요 → ChatGPT 사용 안내", type="primary", key="art_next_2", on_click=_art_go, args=(2,))
        st.button("이미 그림이 있어요 → 바로 올리기", key="art_skip_upload", on_click=_art_go, args=(3,))

    elif step == 2:
        st.subheader("② ChatGPT에서 삽화 한 장 만들기")
        st.markdown("1. 아래 버튼으로 **ChatGPT를 열어요.**\n2. 복사한 요청문을 채팅창에 **붙여넣고 보내세요.**\n3. 완성된 그림을 **컴퓨터에 저장하세요.**")
        st.link_button("ChatGPT 열기 ↗", "https://chatgpt.com/", type="primary", width="stretch")
        st.info("그림을 저장한 뒤, 이 ‘한장’ 탭으로 돌아오세요. 다음 단계에서 그림을 올려요.")
        st.caption("글자 없는 가로 대표 삽화 한 장을 받아요. 학습지 내용은 요청문에 함께 들어 있어요.")
        with st.expander("요청문을 다시 복사하고 싶어요"):
            st.code(_art_request(ws)[0], language=None, wrap_lines=True, height=220)
        st.button("그림을 저장했어요 → 한장에 올리기", type="primary", key="art_next_3", on_click=_art_go, args=(3,))
        st.button("← 요청문 수정하기", key="art_prev_1", on_click=_art_go, args=(1,))

    elif step == 3:
        st.subheader("③ 한장에 삽화 올리기")
        st.write("ChatGPT에서 저장한 그림 파일을 선택하세요. 한장이 원본 문제와 함께 배치해요.")
        epoch = ss.get("art_epoch", 0)
        upload_key = f"art_upload_{epoch}"
        st.file_uploader("대표 삽화 파일 선택", type=images.ACCEPT, key=upload_key,
                         on_change=_upload_illustration, args=(upload_key,))
        if ss.get("art_error"):
            st.error(ss.art_error)
        if art and art.image:
            st.image(art.image, caption="올린 대표 삽화", width="stretch")
            st.success("삽화를 받았어요. 다음 단계에서 색감과 크기를 고르고 학습지 전체를 확인해요.")
        st.caption("그림에 글자나 정답을 암시하는 내용이 없는지 확인해 주세요.")
        if current_form():
            st.info("지금은 내 양식을 쓰고 있어요. 삽화로 꾸미려면 아래 버튼으로 일반 학습지 배치를 선택하세요. 원본 양식 파일은 그대로 남아요.")
            st.button("내 양식 대신 삽화 꾸미기 적용", key="art_disable_form", on_click=set_form, args=(None,))
        st.button("삽화를 넣은 학습지 확인하기 →", type="primary", key="art_next_4", on_click=_art_go, args=(4,),
                  disabled=not (art and art.image) or bool(current_form()))
        st.button("← ChatGPT 사용 안내", key="art_prev_2", on_click=_art_go, args=(2,))

    else:
        st.subheader("④ 완성본 확인하고 저장하기")
        if current_form():
            st.info("내 양식을 사용 중이에요. 그림 올리기 단계에서 삽화 배치로 바꿔 주세요.")
            st.button("그림 올리기 단계로", key="art_form_back", on_click=_art_go, args=(3,))
            return
        epoch = ss.get("art_epoch", 0)
        a, b = st.columns(2)
        palette_key, size_key, answers_key = (f"art_palette_{epoch}", f"art_size_{epoch}", f"art_answers_{epoch}")
        a.selectbox("학습지 색감", list(illustration.PALETTES), index=list(illustration.PALETTES).index(art.palette),
                    format_func=illustration.PALETTES.get, key=palette_key, on_change=_art_option, args=("palette", palette_key))
        b.selectbox("대표 삽화 크기", list(illustration.SIZES), index=list(illustration.SIZES).index(art.size),
                    format_func=illustration.SIZES.get, key=size_key, on_change=_art_option, args=("size", size_key))
        st.toggle("정답·해설 쪽 포함", value=ss.answers_on, key="art_export_answers",
                  on_change=_sync, args=("answers_on", "art_export_answers"))
        st.toggle("답지도 같은 삽화·컬러로 꾸미기", value=art.answers, key=answers_key,
                  on_change=_art_option, args=("answers", answers_key), disabled=not ss.answers_on)
        html = render(ws, level=level, footer=footer, theme=current_theme(), show_answers=ss.answers_on,
                      per_page=_per_page(), decoration=art)
        filename = re.sub(r'[\\/:*?"<>|\s]+', '_', ws.title).strip('_') or '학습지'
        st.download_button("💾 꾸민 학습지 저장", html, file_name=f"{filename}_삽화.html", mime="text/html",
                           type="primary", width="stretch", key="art_save")
        st.caption("아래 미리보기를 확인하고 저장하세요. 저장한 파일을 열어 ‘인쇄하기’를 누르면 돼요. PDF는 인쇄 창에서 ‘PDF로 저장’을 고르세요.")
        st.caption("저장 파일을 한장에서 다시 열면 문제와 삽화를 함께 수정할 수 있어요. 삽화와 풀 공간에 따라 쪽수가 늘어나요.")
        st.iframe(html, height=950)
        st.button("← 다른 삽화로 바꾸기", key="art_replace", on_click=_art_go, args=(3,))
        st.button("문제 내용을 더 고치기", key="art_edit_content", on_click=_art_edit)
        if st.button("삽화 꾸미기 빼고 내용 편집으로", key="art_remove"):
            ss.decoration = None
            ss.art_epoch = epoch + 1
            _art_edit()
            st.rerun()


def _current_grade() -> int | None:
    if ss.get("math_set"):
        return ss.math_set[1].get("grade")
    if ss.get("last_req") and ss.last_req.get("grade"):
        return int(ss.last_req["grade"])
    return None


def _apply_partial_ws(new_ws: Worksheet, *, cleared_questions: set[int] | None = None) -> None:
    """부분 교체·즉시 교정 결과를 적용한다. 되돌리기 이력과 수학 세트를 유지하고 바뀐 위젯 키를 비운다."""
    _snapshot()
    old_ids = {b["_id"] for b in ss.ws.get("blocks", []) if "_id" in b}
    for k in [k for k in list(ss.keys()) if isinstance(k, str) and k.split("_", 1)[0] in old_ids]:
        del ss[k]
    data = new_ws.model_dump()
    if "_seeds" in ss.ws:
        data["_seeds"] = ss.ws["_seeds"]
    for b in data["blocks"]:
        b["_id"] = _new_id()
    ss.ws = data
    ss.rev += 1
    ss.pop("selected_bid", None)
    if ss.get("math_set"):
        sheets, settings, active = ss.math_set
        sheets[active] = new_ws
    if cleared_questions and ss.get("generation_warnings"):
        kept = []
        for warn in ss.generation_warnings:
            m = re.search(r"(?:^|\s|\[)(\d{1,2})\s*번", str(warn))
            if m and int(m.group(1)) in cleared_questions:
                continue
            kept.append(warn)
        ss.generation_warnings = kept


def quality_panel(ws: Worksheet) -> None:
    """완성 화면 자동 품질검사 결과와 문제별 선택 교체 패널."""
    grade = _current_grade()
    report = inspect_ws.inspect_worksheet(
        ws, grade=grade, level=ss.doc_level, warnings=ss.get("generation_warnings") or (),
    )
    qmap = inspect_ws.question_block_map(ws)
    all_qs = list(qmap.keys())
    if not all_qs and report.ok:
        return

    ms_key = f"qa_pick_{ss.rev}_{len(report.findings)}"
    if report.ok:
        title = "✅ 학습지 점검 통과 · 문제 바꾸기"
        expanded = bool(ss.get(ms_key))
    else:
        n_q = len(report.problem_questions)
        badge = f"문항 {n_q}개·지적 {len(report.findings)}건" if n_q else f"{len(report.findings)}건"
        title = f"⚠️ 학습지 점검 결과 — 꼭 확인해 주세요 ({badge})"
        expanded = True

    with st.expander(title, expanded=expanded):
        # 1) 항목별 체크리스트
        lines = [f"{'✅' if c.ok else '⚠️'} **{c.label}**: {c.summary}" for c in report.categories]
        st.markdown("  \n".join(lines))

        # 2) 상세 지적 사항
        if report.findings:
            st.divider()
            for f in report.findings:
                st.markdown(f"- ⚠️ {md(f.message)}")

        # 3) AI 없이 바로잡기 (계산·수 읽기 검산 / 그림 카드 이름표 가리기)
        if report.local_fix_count > 0:
            if st.button(f"🔧 계산·이름표 오류 즉시 바로잡기 ({report.local_fix_count}건 · AI 없이)",
                         key=f"qa_local_fix_{ss.rev}", type="primary", width="stretch"):
                fixed, notes = inspect_ws.apply_local_fixes(ws, grade=grade, level=ss.doc_level)
                fixed_qs = {f.question for f in report.findings if f.fixable_locally and f.question > 0}
                _apply_partial_ws(fixed, cleared_questions=fixed_qs)
                ss.p_msg = ("success", f"프로그램 검산으로 {len(notes) or report.local_fix_count}곳을 바로잡았어요. 마음에 안 들면 ↩ 되돌리기로 복원할 수 있어요.")
                st.rerun()

        # 4) 문제 있는 문항만(또는 원하는 문항만) 골라서 교체
        if all_qs:
            st.divider()
            is_mission = bool(ss.get("math_set") and ss.math_set[1].get("subject") == "융합 미션")
            if is_mission:
                all_qs = [q for q in all_qs if ws.blocks[qmap[q]].type != "essay"]
            default_pick = [q for q in report.problem_questions if q in all_qs]
            picked = st.multiselect(
                "교체할 문항 고르기" + (" (확인 필요한 문항을 미리 골라 두었어요)" if default_pick else " (바꾸고 싶은 번호를 골라 보세요)"),
                options=all_qs,
                default=default_pick,
                format_func=lambda q: f"{q}번" + (" ⚠️" if q in report.problem_questions else ""),
                key=ms_key,
            )
            picked_indices = [qmap[q] for q in picked if q in qmap]
            is_math = bool(ss.get("math_set"))
            if is_mission:
                _, settings, active = ss.math_set
                st.caption("같은 단서를 쓰는 문제와 마지막 예시 답안도 함께 맞춰요. 다른 장은 그대로예요.")
                if picked and "_seeds" in ss.ws:
                    if any(ws.blocks[i].type == "essay" for i in list(qmap.values())[:-1]):
                        st.info("마지막 글쓰기 순서를 바꾸면 단서를 자동으로 교체할 수 없어요.")
                        return
                    _, linked = missions.linked_questions(ws, settings["topic"], picked)
                    nums = ", ".join(f"{q}번" for q in linked)
                    if st.button(f"🗺️ {nums} 단서 바꾸기", key=f"qa_mission_replace_{ss.rev}", width="stretch"):
                        try:
                            changed, seeds = missions.replace_clues(
                                ws, picked, topic=settings["topic"], grade=settings["grade"],
                                difficulty=settings["difficulty"], mode=settings["mode"], active=active,
                                seeds=ss.ws["_seeds"], design=settings.get("design"))
                        except ValueError as exc:
                            st.warning(str(exc))
                        else:
                            _apply_partial_ws(changed, cleared_questions=set(linked))
                            ss.ws["_seeds"] = seeds
                            ss.p_msg = ("success", f"{nums} 단서를 바꿨어요. ↩ 되돌리기도 할 수 있어요.")
                            st.rerun()
            elif is_math:
                btn_label = (f"🧮 문제 있는 {len(picked)}개만 바로 바꾸기 (AI 키 없이)"
                             if picked and set(picked) == set(report.problem_questions)
                             else f"🧮 고른 {len(picked)}개 문항 바로 바꾸기 (AI 키 없이)")
                if st.button(btn_label, key=f"qa_math_replace_{ss.rev}", type="primary" if default_pick else "secondary",
                             disabled=not picked_indices, width="stretch"):
                    sheets, settings, active = ss.math_set
                    subj = settings.get("subject", "수학")
                    try:
                        if _is_calculation(settings):
                            new_ws = arithmetic.replace_blocks(
                                ws, picked_indices,
                                grade=settings["grade"], topic=settings["topic"],
                                difficulty=settings.get("difficulty", "보통"), mode=settings.get("mode", arithmetic.MODES[0]),
                                condition=settings.get("condition"), problem_format=settings.get("problem_format", arithmetic.FORMATS[0]),
                                active_label=active,
                            )
                        else:
                            new_ws = subject_engine.replace_blocks(
                                ws, picked_indices,
                                subject=subj, grade=settings["grade"], topic=settings["topic"],
                                difficulty=settings.get("difficulty", "보통"), active_label=active,
                            )
                    except ValueError as exc:
                        st.error(str(exc))
                    else:
                        _apply_partial_ws(new_ws, cleared_questions=set(picked))
                        nums = ", ".join(f"{q}번" for q in picked)
                        ss.p_msg = ("success", f"{nums} 문항을 새 문제로 바꿨어요. 마음에 안 들면 ↩ 되돌리기를 누르세요.")
                        st.rerun()
            else:
                if not api_key:
                    st.caption("왼쪽에 Gemini API 키를 넣으면 문제 있는 문항만 골라서 다시 만들 수 있어요.")
                btn_label = (f"✨ 문제 있는 {len(picked)}개만 다시 만들기"
                             if picked and set(picked) == set(report.problem_questions)
                             else f"✨ 고른 {len(picked)}개 문항만 다시 만들기")
                if st.button(btn_label, key=f"qa_ai_replace_{ss.rev}", type="primary" if default_pick else "secondary",
                             disabled=not (picked_indices and api_key), width="stretch"):
                    reasons: dict[int, list[str]] = {}
                    for f in report.findings:
                        if f.block_index in picked_indices:
                            reasons.setdefault(f.block_index, []).append(f.message)
                    ctx = {**_context(), "grade": grade}
                    try:
                        with ai_status(f"고른 문항 {len(picked)}개만 새로 만들고 검산하는 중"):
                            new_ws, notes, _ = llm.replace_questions(
                                api_key=api_key, ws=ws, block_indices=picked_indices,
                                reasons=reasons, context=ctx, model=model,
                            )
                    except llm.AnalyzeError as exc:
                        st.error(str(exc))
                    else:
                        _apply_partial_ws(new_ws, cleared_questions=set(picked))
                        nums = ", ".join(f"{q}번" for q in picked)
                        extra = f" (자동 검산 {len(notes)}건 반영)" if notes else ""
                        ss.p_msg = ("success", f"{nums} 문항만 새로 교체했어요{extra}. 마음에 안 들면 ↩ 되돌리기를 누르세요.")
                        st.rerun()


def board_view(ws: Worksheet) -> None:
    """전자칠판 수업 모드: 완성 화면 안에서 바로 크게 띄워 수업하거나 오프라인 파일로 받는다."""
    th = current_theme()
    board_html = classroom.render_board(ws, theme=th, level=level)
    guide_html = classroom.render_teacher_guide(ws, theme=th, level=level, footer=footer)
    filename = re.sub(r'[\\/:*?"<>|\s]+', "_", ws.title).strip("_") or "worksheet"
    c1, c2, c3 = st.columns([1.2, 1.4, 1.4])
    if c1.button("← 학습지 편집으로", key="board_back", width="stretch"):
        ss.result_view = "edit"
        st.rerun()
    c2.download_button("📥 큰 화면용 파일 받기 (오프라인용)", board_html, file_name=f"{filename}_전자칠판.html",
                       mime="text/html", type="primary", width="stretch",
                       help="집에서 인터넷 없이 더블클릭해 바로 열 수 있어요.")
    c3.download_button("📋 부모용 정답·설명 받기", guide_html, file_name=f"{filename}_부모용설명.html",
                       mime="text/html", width="stretch")
    st.caption("단축키: ←/→ 문제 이동 · Space 정답·풀이 보기 · H 힌트 보기 · F 전체 화면 · 그림을 누르면 크게 확대돼요.")
    st.iframe(board_html, height=760)


def photo_view(ws):
    if st.button("← 학습지 편집으로"):
        ss.pop("photo_report", None)
        ss.result_view = "edit"
        st.rerun()
    st.subheader("📸 종이 학습지 사진 채점")
    st.text(ws.title)
    st.warning("이 학습지의 문제 번호와 쓴 답이 보이도록 한 쪽만 찍어 주세요. 이름·학교·얼굴 등 개인을 알아볼 수 있는 정보는 먼저 가려 주세요.")
    st.caption("사진은 올리면 한장 서버로 전송돼요. 채점 버튼을 눌러야 사진과 문항·정답이 Google Gemini로 전송돼요. "
               "무료 서비스에서는 사람이 검토하거나 제품 개선에 사용할 수 있어요. [구글 약관](https://ai.google.dev/gemini-api/terms#unpaid-services)")
    if not api_key.strip():
        st.info("사진 채점에는 Gemini API 키가 필요해요. 키 없이 복습하려면 편집 화면의 ‘아이와 함께 풀기’에서 틀린 번호를 직접 골라 주세요.")
        return
    upload = st.file_uploader("학습지 사진 한 장 (15MB 이하)", type=["jpg", "jpeg", "webp", "png"],
                              key=f"paper_{ss.rev}", on_change=lambda: ss.pop("photo_report", None))
    if not upload:
        return
    try:
        photo = photo_check.clean_photo(upload.getvalue())
    except ValueError as exc:
        st.error(str(exc))
        return
    signature = hashlib.sha256(photo + ws.model_dump_json().encode()).hexdigest()
    st.image(photo, width=360)
    consent = st.checkbox("개인정보를 지웠고, 위 사진과 문제·정답을 Google Gemini에 보내 채점하는 데 동의해요.",
                          key="send_photo_" + signature)
    if st.button("사진 판독하고 채점하기", disabled=not consent, type="primary"):
        ss.pop("photo_report", None)
        try:
            with ai_status("손글씨를 읽고 원래 정답과 비교하는 중"):
                report = photo_check.read_photo(ws, photo, api_key=api_key, model=model)
        except llm.AnalyzeError as exc:
            st.error(str(exc))
            return
        ss.photo_report = signature, report, _new_id()
    if not consent or not ss.get("photo_report") or ss.photo_report[0] != signature:
        return
    _, report, run = ss.photo_report
    wrong = [r["번호"] for r in report if r["판정"] == photo_check.WRONG]
    good = sum(r["판정"] == photo_check.RIGHT for r in report)
    st.markdown(f"**⭕ 정답 {good}개　❌ 오답 {len(wrong)}개　🔎 확인 필요 {len(report)-good-len(wrong)}개**")
    st.caption("사진 밖 문항·흐린 글씨·서술형은 직접 확인해요. 손글씨 판독과 원인 추정이 틀릴 수 있어요.")
    st.dataframe(report, hide_index=True, width="stretch")
    if all(row["판정"] == photo_check.CHECK for row in report):
        st.info("자동으로 채점할 수 있는 답을 찾지 못했어요. 같은 학습지인지, 문제 번호와 글씨가 선명한지 확인해 주세요.")
    selected = st.multiselect("복습할 번호 · 잘못 읽은 번호는 빼거나 추가하세요",
                              [r["번호"] for r in report], default=wrong, key="retry_" + run)
    st.caption("선택한 원문제와 앞 자료를 새 학습지로 열어요. 사진과 쓴 답은 담지 않아요. 원본은 먼저 파일로 받아 두세요.")
    if ws.lesson == "융합 미션" or any(re.search(r"앞 (문제|미션)|[0-9]+번( 문제)?에서", b.body) for b in ws.blocks):
        st.info("앞 문제의 답이 필요한 경우 그 번호도 함께 골라 주세요. 복습지에서는 번호가 새로 매겨져요.")
    if st.button("🎯 오답 클리닉 만들기", disabled=not selected):
        set_worksheet(photo_check.retry_sheet(ws, selected))
        ss.manual_answers = ss.answers_on = True
        ss.last_req = None
        st.rerun()


def page_result() -> None:
    _repair_blocks()
    ws = current_worksheet()
    if ss.get("result_view") == "photo":
        photo_view(ws)
        return
    if ss.get("result_view") == "illustration":
        handoff_panel(ws)
        return
    if ss.get("result_view") == "board":
        board_view(ws)
        return
    html = render(ws, level=level, footer=footer, theme=current_theme(), show_answers=show_answers, form=current_form(),
                  per_page=_per_page(), decoration=current_decoration())
    if ss.get("last_req"):
        step_bar(SINGLE_STEPS if ss.last_req["kind"] == "single" else FUSION_STEPS, 4)
    if "p_msg" in ss:
        kind, msg = ss.pop("p_msg")
        (st.success if kind == "success" else st.warning if kind == "warning" else st.error)("🎉 " + msg if kind == "success" else msg)
        if kind == "success" and ss.get("last_req"):
            reviewed, fixes = ss.get("review_notes", (False, []))
            done = "AI 검토와 계산 검산을 거쳤지만" if reviewed else "계산 문제는 프로그램이 검산했지만"
            st.info(f"{done}, 아이에게 주기 전에 문제와 정답을 한 번 훑어봐 주세요.")

    quality_panel(ws)
    if ss.get('generation_notes'):
        st.info('학습지를 만들었어요. 이야기 연결이나 문제 구성에 대한 참고 사항이 있어요. 필요하면 내용을 고쳐 사용해 주세요.')
        with st.expander('이야기·구성 참고 사항'):
            for note in ss.generation_notes:
                st.write(note)
    reviewed, fixes = ss.get("review_notes", (False, []))
    if fixes:
        with st.expander(f"🔍 검토하며 바로잡은 것 {len(fixes)}개 — 눌러서 보기"):
            st.markdown("\n".join(f"- {md(f)}" for f in fixes))
    filename = re.sub(r'[\\/:*?"<>|\s]+', "_", ws.title).strip("_") or "worksheet"
    if ss.get("math_set"):
        math_panel()
    th = current_theme()
    a1, a2, a3 = st.columns([1.2, 1.1, 0.9])
    a1.download_button("💾 인쇄·저장용 파일 받기", html, file_name=f"{filename}.html", mime="text/html", type="primary", width="stretch",
                       help="저장한 파일을 크롬·엣지로 열어 인쇄하세요. 한장에서 다시 열어 고칠 수도 있어요.")
    with a2.popover("🏠 아이와 함께 풀기", width="stretch"):
        st.caption("태블릿·PC에서 바로 풀거나, 큰 화면으로 함께 보고, 틀린 문제만 골라 복습해 보세요.")
        interactive_html = interactive.render_interactive(ws, theme=th, level=level)
        st.download_button("📱 태블릿·PC 직접 풀기 파일 받기", interactive_html, file_name=f"{filename}_직접풀기.html",
                           mime="text/html", type="primary", width="stretch",
                           help="인쇄 없이 태블릿·PC에서 직접 풀고 연습장에 끄적이면서 자동 채점해요. 인터넷 없이 열려요.")
        if any(b.type in QUESTION_TYPES for b in ws.blocks):
            st.download_button("⚔️ 가족 대결·협동 보스전 받기", family.family_game(ws),
                               file_name=f"{filename}_가족게임.html", mime="text/html", width="stretch", on_click="ignore")
            if st.button("📸 종이 학습지 사진 채점", key="open_photo", width="stretch"):
                ss.result_view = "photo"
                st.rerun()
        if st.button("🖥️ 한 문제씩 크게 보기", key="open_board_view", width="stretch"):
            ss.result_view = "board"
            st.rerun()
        board_html = classroom.render_board(ws, theme=th, level=level)
        st.download_button("📥 큰 화면용 파일 받기", board_html, file_name=f"{filename}_전자칠판.html",
                           mime="text/html", width="stretch",
                           help="인터넷 없이 파일을 열어 한 문제씩 크게 봐요.")
        guide_html = classroom.render_teacher_guide(ws, theme=th, level=level, footer=footer)
        st.download_button("📋 부모용 정답·설명 받기", guide_html, file_name=f"{filename}_부모용설명.html",
                           mime="text/html", width="stretch",
                           help="답과 풀이, 아이가 막힐 때 건넬 말을 담았어요.")
        ticket_html = classroom.render_exit_ticket(ws, theme=th, level=level, footer=footer, show_answers=show_answers)
        st.download_button("🎯 짧은 복습지 받기 (최대 3문제)", ticket_html, file_name=f"{filename}_복습.html",
                           mime="text/html", width="stretch",
                           help="현재 학습지에서 최대 세 문제와 필요한 자료를 추려요.")
        if ss.get("math_set") and len(ss.math_set[0]) > 1:
            sheets, _, active = ss.math_set
            merged = {**sheets, active: ws}
            bundle_html = classroom.render_bundle(merged, theme=th, level=level, footer=footer, show_answers=show_answers)
            st.download_button(f"🖨️ 세트 전체({len(merged)}장) 한 번에 인쇄", bundle_html,
                               file_name=f"{filename}_전체묶음.html", mime="text/html", width="stretch",
                               help="쉬움·보통·어려움 또는 A·B형을 한 파일로 합쳐 한 번에 인쇄해요.")
        q_blocks = clinic._question_blocks(ws)
        if q_blocks:
            st.divider()
            st.markdown("**🎯 틀린 문제 오답 클리닉 1장**")
            picked_wrong = st.multiselect(
                "아이가 틀린 문제 번호를 골라 주세요",
                [n for n, _ in q_blocks],
                format_func=lambda n: f"{n}번",
                key=f"clinic_pick_{ss.rev}",
            )
            if ss.get("math_set"):
                st.caption("AI 키 없이 핵심 요령 + 쌍둥이 복습 + 한 단계 응용 1장을 바로 만들어요.")
            elif api_key:
                st.caption("고른 문제의 핵심 요령과 쌍둥이 변형 문제를 AI로 만들어요.")
            else:
                st.caption("API 키가 없으면 계산식 변형 또는 원문항 재도전 복습지로 만들어요.")
            if st.button("🎯 오답 클리닉 1장 만들기", key="make_clinic_btn",
                         disabled=not picked_wrong, width="stretch"):
                if ss.get("math_set"):
                    clinic_ws = clinic.build_offline_clinic(ws, picked_wrong, settings=ss.math_set[1])
                elif api_key.strip():
                    q_map = dict(q_blocks)
                    g_guess = (ss.get("last_req") or {}).get("grade") or ss.get("grade", 3)
                    try:
                        with ai_status("틀린 문제 오답 클리닉을 만드는 중"):
                            res = llm.generate_clinic(
                                api_key=api_key, ws=ws,
                                wrong_blocks=[(n, q_map[n]) for n in picked_wrong],
                                grade=int(g_guess), model=model,
                            )
                        clinic_ws = res.worksheet
                    except llm.AnalyzeError as e:
                        st.error(str(e))
                        clinic_ws = None
                else:
                    clinic_ws = clinic.build_offline_clinic(ws, picked_wrong)
                if clinic_ws is not None:
                    set_worksheet(clinic_ws)
                    ss.answers_on = True
                    ss.last_req = None
                    nums_txt = ", ".join(f"{n}번" for n in picked_wrong)
                    ss.p_msg = ("success", f"틀린 문제({nums_txt}) 오답 클리닉 1장을 만들었어요.")
                    st.rerun()
    with a3.popover("🔄 다시 만들기", width="stretch"):
        req = ss.get("last_req")
        if ss.get("math_set"):
            subj = ss.math_set[1].get("subject", "수학")
            st.caption("모든 장의 문제가 바뀌어요. 고친 내용은 먼저 파일로 받아 두세요.")
            remake_lbl = (
                "같은 조건으로 숫자 바꾸기" if subj == "수학"
                else "같은 미션의 단서 모두 바꾸기" if subj == "융합 미션"
                else "같은 조건으로 새 문제 바꾸기"
            )
            if st.button(remake_lbl, width="stretch"):
                _make_math(ss.math_set[1])
            setting_lbl = (
                "수학 설정 바꾸기" if subj == "수학"
                else "융합 미션 설정 바꾸기" if subj == "융합 미션"
                else "바로 만들기 설정 바꾸기"
            )
            st.button(setting_lbl, on_click=go, args=("math",), width="stretch")
        elif req:
            st.caption("새 문제를 만들면 지금 학습지를 대신해요. 고친 내용을 남기려면 먼저 파일을 저장하세요.")
            if not api_key:
                st.info("왼쪽 API 키 칸에 키를 넣으면 다시 만들 수 있어요.")
            if st.button("같은 설정으로 새 문제 만들기", width="stretch", disabled=not api_key):
                _run(req)
            if req.get("kind") == "single" or req.get("task_type") == "separate":
                st.markdown("**다른 문제 구성 방식으로 만들기**")
                for k in kinds.ACTIVE_KINDS:
                    if k == req.get("wkind", "standard"):
                        continue
                    icon, name, desc = kinds.KINDS[k]
                    if st.button(f"{icon} {name} 방식으로 다시 만들기", key=f"remake_{k}",
                                 width="stretch", help=desc, disabled=not api_key):
                        _run({**req, "wkind": k})
            else:
                st.caption("다른 융합 과제 형태는 만들기 설정에서 고를 수 있어요.")
            st.button("만들기 설정 바꾸기", on_click=_return_generation_settings, args=(req,), width="stretch")
        else:
            st.caption("파일에서 연 학습지는 처음 만들 때의 설정이 없어요. 새 학습지를 시작해 주세요.")
        st.button("➕ 새 학습지 만들기", width="stretch", on_click=go, args=("home",))
    st.caption("받은 파일을 열어 ‘인쇄하기’를 누르세요. PDF는 인쇄 창에서 ‘PDF로 저장’을 고르면 돼요.")

    # 미리보기를 위로 올리고, 열기·삽화 꾸미기는 그 아래에 둔다(먼저 만든 칸이 위에 그려진다).
    main_area = st.container()
    extra_area = st.container()
    with extra_area:
        st.divider()
        with st.expander("📂 저장한 학습지 열기"):
            st.caption("저장한 HTML은 처음 화면의 ‘저장해 둔 학습지 다시 열기’에 올려도 나중에 수정할 수 있어요.")
            st.file_uploader("한장에서 저장한 편집용 HTML", type=["html", "htm", "json"],
                             key="result_open", on_change=_open_saved, args=("result_open",))
            if "open_msg" in ss:
                msg_kind, msg = ss.pop("open_msg")
                (st.success if msg_kind == "success" else st.error)(msg)
        with st.container(border=True):
            st.subheader("🎨 문제 완성 다음에는, 삽화로 꾸며 보세요")
            st.write("요청문 준비 → ChatGPT에서 그림 만들기 → 한장에 그림 올리기 → 완성본 저장")
            st.caption("문제 내용을 다 고친 뒤 시작하세요. ChatGPT는 삽화를 만들고, 한장이 원본 문제를 그대로 배치해요.")
            art = current_decoration()
            ready = bool(art and art.image) and not current_form()
            st.button("🎨 꾸민 학습지 확인·저장" if ready else "🎨 삽화 꾸미기 시작", key="art_start", type="primary",
                      on_click=_art_go, args=(4 if ready else ss.get("art_step", 1),))
            st.button("이미 그림이 있어요 → 바로 올리기", key="art_start_upload", on_click=_art_go, args=(3,))
    with main_area:
        canvas_col, edit_col = st.columns([1.35, 1.0], gap="large")
    with canvas_col:
        preview_editor(ws)  # 왼쪽에 학습지 미리보기를 크게 띄우고, 클릭·옮기기·빼기를 바로 반영한다
    if (bid := ss.pop("ai_pending", None)) and (b := next((x for x in ss.ws["blocks"] if x["_id"] == bid), None)):
        with edit_col:
            _ask_ai(b, bid, llm.REVISE_ACTIONS["another"][1])  # 추천안이 오른쪽 집중 편집 카드에 뜬다
    edit_panel = edit_col.container()
    with edit_panel:
        tabs = st.tabs(RESULT_TABS, key="res_tab", on_change="rerun")
        with tabs[0]:
            block_list()
        with tabs[1]:
            with st.expander("📄 내 학습지 양식에 넣기" + (" — 사용 중" if ss.get("form") else ""), expanded=bool(ss.get("form"))):
                form_panel()
            scenery_panel()
            st.markdown("##### 🎨 인쇄 디자인 — 문제 내용은 바뀌지 않아요")
            st.caption("눌러서 고르면 왼쪽 학습지에 바로 적용돼요."
                       + (" 양식을 쓰는 동안에는 문제 번호·소제목·글꼴 모양에만 쓰여요." if ss.get("form") else ""))
            theme_gallery(cols_n=2, height=300)
        with tabs[2]:
            header_panel()
        with tabs[3]:
            st.toggle("정답·해설 쪽 포함", value=ss.answers_on, key="w_answers", on_change=_sync, args=("answers_on", "w_answers"))
            st.toggle(f"📄 한 쪽에 문제 {PER_PAGE}개까지 (남는 곳은 문제마다 풀 공간으로)", value=ss.get("per_page_on", True),
                      key="w_per_page", on_change=_sync, args=("per_page_on", "w_per_page"),
                      help="문제가 많으면 다음 쪽으로 넘기고, 쪽에 남는 높이를 문제마다 나눠 아래에 풀 공간을 둬요. "
                           "연습 문제지·놀이 학습지는 촘촘한 그대로예요.")
            if ss.get("manual_answers"):
                st.caption("정답·해설은 직접 고쳐 주세요. AI 자동 맞춤이 꺼져 있어요.")
            else:
                st.toggle("✍️ 문제를 직접 고치면 정답·해설도 AI가 바로 다시 맞추기", value=ss.get("auto_answer", True),
                          key="w_auto_answer", on_change=_sync, args=("auto_answer", "w_auto_answer"),
                          help="문제 글이나 선택지를 고칠 때마다 AI가 정답·해설만 새로 써요(문제 글은 그대로). 계산 문제는 프로그램이 한 번 더 "
                               "검산해요. 끄면 정답·해설은 직접 고쳐야 해요.")
            st.segmented_control("글자 크기·답 칸 (학년)", list(LEVEL_CHOICES), default=ss.doc_level, key="w_level_r",
                                 format_func=LEVEL_CHOICES.get, on_change=_sync, args=("doc_level", "w_level_r"))
            with st.expander("모양 세부 조정·저장"):
                style_editor()
    if pending := ss.pop("answer_pending", None):  # 오른쪽 편집기가 고친 글을 저장한 뒤에 정답·해설을 다시 맞춘다
        with edit_col:
            _refresh_answers(pending)
        st.rerun()


# =====================================================================
# 화면 고르기
# =====================================================================
page = ss.page
if "generation_error" in ss:
    st.error(ss.pop("generation_error"))
    _diagnostic_download('diagnostic_failure')
elif page not in ('review_pending', 'generation_running', 'generation_failed') and ss.get('generation_diagnostics'):
    with st.expander('최근 생성 작업의 진단 기록'):
        _diagnostic_download('diagnostic_latest')
if page not in ('review_pending', 'generation_running') and ss.get("pending_generation"):
    st.info("검토를 기다리는 초안을 보관하고 있어요. 새 학습지를 만들면 보관한 초안은 교체돼요.")
    st.button("보관한 초안 검토 이어가기", key="pending_return", on_click=go, args=("review_pending",))
shown_page = (page, ss.get("result_view", "edit"), ss.get("art_step", 1)) if page == "result" else page
if ss.get("_shown_page") != shown_page:
    # 화면이 바뀌면 맨 위부터 보이게 한다 (앞 화면에서 내려간 위치가 남지 않도록)
    ss._shown_page = shown_page
    st.html(
        "<script>// " + hashlib.md5(str(shown_page).encode()).hexdigest() + "\n"
        "(function () { function top() { for (const el of [document.querySelector('[data-testid=\"stMain\"]'), "
        "document.scrollingElement]) { if (el) el.scrollTo({top: 0}); } } "
        "top(); setTimeout(top, 150); setTimeout(top, 400); })();</script>",
        unsafe_allow_javascript=True,
    )
if page == "home":
    page_home()
elif page in ("s1", "s2", "s3"):
    page_single(int(page[1]))
elif page in ("f1", "f2", "f3"):
    page_fusion(int(page[1]))
elif page == "math":
    page_math()
elif page == "tools":
    page_tools()
elif page == "review_pending":
    page_review_pending()
elif page == 'generation_running':
    page_generation_running()
elif page == 'generation_failed':
    page_generation_failed()
else:
    copy_area = st.container()
    page_result()
    with copy_area:
        tab_copy(save=True)
        vault_box("save")
