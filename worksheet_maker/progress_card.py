"""학습지를 만드는 동안 화면 가운데에 띄우는 큰 진행 카드 (앱 화면용, 학습지 조판과 무관)."""

from __future__ import annotations

from html import escape

STEPS = ("초안 만들기", "내용 검토", "필요한 수정")

CSS = """
.hj-wait { position:fixed; inset:0; z-index:999999; display:flex; align-items:center; justify-content:center;
  padding:1rem; background:rgba(243,245,249,.94); }
.hj-wait-card { width:min(760px, 100%); max-height:100%; overflow:auto; box-sizing:border-box; background:#fff; color:#262730;
  border:1px solid #e1e5ec; border-radius:24px; padding:2.6rem 2.6rem 2.2rem; text-align:center; box-shadow:0 18px 50px rgba(30,40,70,.16); }
.hj-wait-icon { font-size:3.4rem; line-height:1.1; }
.hj-wait-title { font-size:2.1rem; font-weight:800; line-height:1.35; margin:.7rem 0 1.5rem; word-break:keep-all; }
.hj-wait-steps { display:flex; gap:.7rem; }
.hj-wait-steps > span { flex:1; padding:.8rem .4rem; border-radius:14px; background:#eef0f4; color:#5b6172;
  font-size:1.2rem; font-weight:600; word-break:keep-all; }
.hj-wait-steps > span.on { background:#ff4b4b; color:#fff; font-weight:800; }
.hj-wait-steps > span.done { background:#ffe3e3; color:#b02a2a; }
.hj-wait-bar { height:10px; border-radius:99px; background:#eef0f4; overflow:hidden; margin:1.6rem 0 1.3rem; }
.hj-wait-bar > span { display:block; width:35%; height:100%; border-radius:99px; background:#ff4b4b; animation:hj-wait-move 1.8s ease-in-out infinite; }
@keyframes hj-wait-move { from { transform:translateX(-100%); } to { transform:translateX(290%); } }
.hj-wait-now { font-size:1.3rem; font-weight:600; line-height:1.55; min-height:3.1em; word-break:keep-all; overflow-wrap:anywhere; }
.hj-wait-note { font-size:1.05rem; line-height:1.6; color:#5b6172; margin-top:.7rem; word-break:keep-all; }
@media (max-width:640px) {
  .hj-wait-card { padding:1.6rem 1.1rem; }
  .hj-wait-title { font-size:1.6rem; }
  .hj-wait-steps { gap:.4rem; }
  .hj-wait-steps > span { font-size:1rem; }
  .hj-wait-now { font-size:1.12rem; }
}
@media (prefers-reduced-motion:reduce) { .hj-wait-bar > span { animation:none; width:100%; opacity:.45; } }
"""


def step_of(message: str, current: int) -> int:
    """진행 문구가 말하는 단계 (0 초안 · 1 검토 · 2 수정). 모르는 문구면 지금 단계를 유지한다."""
    if "고치는" in message or "검토 후 수정" in message:
        return 2
    if "검토하는" in message or "내용 검토" in message:
        return 1
    if "1단계" in message or "설계하는" in message:
        return 0
    return current


def html(title: str, message: str, step: int, note: str) -> str:
    steps = "".join(
        f'<span class="{"done" if i < step else ""}">{name}</span>' if i != step
        else f'<span class="on" aria-current="step">{name}</span>'
        for i, name in enumerate(STEPS))
    return ('<div class="hj-wait"><div class="hj-wait-card" role="status" aria-live="polite">'
            '<div class="hj-wait-icon" aria-hidden="true">📝</div>'
            f'<div class="hj-wait-title">{escape(title)}</div><div class="hj-wait-steps">{steps}</div>'
            '<div class="hj-wait-bar" aria-hidden="true"><span></span></div>'
            f'<div class="hj-wait-now">{escape(message)}</div><div class="hj-wait-note">{escape(note)}</div></div></div>')
