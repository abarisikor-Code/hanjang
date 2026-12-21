"""첫 쪽 주제 그림(data/scenery/pictures.json) 만들기 — Microsoft Fluent Emoji(MIT)의 평면(flat) 그림.

scenery.ITEMS에 그림을 더한 뒤 한 번 돌린다:  python tools/build_scenery.py
입체(color) 그림은 음영 필터가 PDF 인쇄에서 검은 얼룩이 되어 쓰지 않는다.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from worksheet_maker.scenery import ITEMS, PICTURES  # noqa: E402

REPO = "microsoft/fluentui-emoji"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"
ALLOWED = {"g", "path", "circle", "ellipse", "rect", "defs", "clipPath", "mask", "linearGradient", "radialGradient", "stop", "polygon", "line", "use"}


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read().decode("utf-8")


def clean(svg: str, name: str) -> str:
    inner = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S)[1]
    tags = set(re.findall(r"<([A-Za-z]+)", inner))
    if tags - ALLOWED or re.search(r"(?i)\bon\w+=|https?:|data:|javascript:|<!", inner):
        raise SystemExit(f"{name}: 넣을 수 없는 내용이 있어요 {tags - ALLOWED}")
    inner = re.sub(r'\bid="', 'id="@@', inner)
    inner = re.sub(r"url\(#", "url(#@@", inner)
    inner = re.sub(r'href="#', 'href="#@@', inner)
    return re.sub(r">\s+<", "><", inner).strip()


def main() -> None:
    tree = json.loads(fetch(f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1"))["tree"]
    paths = {}
    for x in tree:
        if x["path"].endswith("_flat.svg"):
            paths.setdefault(x["path"].split("/")[1], x["path"])
    if missing := [f"{n}({i.file})" for n, i in ITEMS.items() if i.file not in paths]:
        raise SystemExit("없는 그림: " + ", ".join(missing))

    def one(pair):
        name, item = pair
        return name, clean(fetch(RAW + urllib.parse.quote(paths[item.file])), name)

    with ThreadPoolExecutor(8) as pool:
        pictures = dict(pool.map(one, ITEMS.items()))
    PICTURES.parent.mkdir(parents=True, exist_ok=True)
    PICTURES.write_text(json.dumps(pictures, ensure_ascii=False, indent=0), encoding="utf-8")
    (PICTURES.parent / "LICENSE-fluent-emoji.txt").write_text(
        f"Fluent Emoji — https://github.com/{REPO}\n\n" + fetch(RAW + "LICENSE"), encoding="utf-8")
    print(len(pictures), "개,", PICTURES.stat().st_size // 1024, "KB. 큰 것:",
          sorted(((len(v) // 1024, k) for k, v in pictures.items()), reverse=True)[:6])


if __name__ == "__main__":
    main()
