"""유형별 좋은 예시 학습지(data/exemplars/*.json)를 읽어 프롬프트 참고용으로 정리한다.

- standard·test·drill은 Worksheet JSON 구조, inquiry는 activity.response_schema() 구조를 따른다.
- 프롬프트에 넣을 때는 빈 기본값을 빼고 figure는 figure_json 문자열로 바꾸어, AI가 실제 출력 형식을
  짧고 정확하게 참고하도록 한다.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .kinds import ACTIVE_KINDS

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "exemplars"


@lru_cache(maxsize=8)
def load(kind: str) -> dict | None:
    if kind not in ACTIVE_KINDS:
        return None
    path = DATA_DIR / f"{kind}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _compact_block(b: dict) -> dict:
    out: dict = {"type": b["type"]}
    for key in ("title", "body", "items", "source", "rows", "lines", "answer", "solution"):
        val = b.get(key)
        if val not in (None, "", [], 0):
            out[key] = val
    if b.get("figure"):
        out["figure_json"] = json.dumps(b["figure"], ensure_ascii=False, separators=(",", ":"))
    if b.get("diagram"):
        out["diagram_json"] = json.dumps(b["diagram"], ensure_ascii=False, separators=(",", ":"))
    return out


def _compact_for_prompt(kind: str, data: dict) -> dict:
    if kind == "inquiry":
        return data
    out = {k: data[k] for k in ("subject", "unit", "title", "goals") if k in data}
    out["blocks"] = [_compact_block(b) for b in data.get("blocks", [])]
    return out


@lru_cache(maxsize=8)
def for_prompt(kind: str) -> str:
    """유형에 맞는 짧은 본보기 절을 돌려준다. 해당 파일이 없으면 빈 문자열."""
    data = load(kind)
    if not data:
        return ""
    body = json.dumps(_compact_for_prompt(kind, data), ensure_ascii=False, separators=(",", ":"))
    return (
        "\n## 좋은 구성 예시 (참고용)\n"
        "아래는 이 유형의 짜임새·문항 다양성·그림 활용 수준을 보여 주는 짧은 본보기다.\n"
        "예시의 학년·과목·제목·장소·인물 이름·자료 표·숫자·문항 수는 절대 따라 쓰지 말고, 반드시 위 수업 조건과 요청 문항 수에 맞춰 새로 쓴다.\n"
        f"{body}\n"
    )
