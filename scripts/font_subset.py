"""見出し用の書体（Dela Gothic One）を、サイトの見出しで使う文字だけに絞る。

カテゴリ名などに新しい漢字が増えたときだけ手元で動かす（毎日の更新では使わない）。
使い方: python scripts/build.py && pip install fonttools brotli && python scripts/font_subset.py 元のフォント.ttf
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "static/fonts/dela-gothic-one-subset.woff2"
CHARS = ROOT / "static/fonts/dela-gothic-one-chars.txt"
# よく使うかなは、見出しの言葉を少し直しても困らないように最初から入れておく
KANA = "".join(map(chr, [*range(0x3041, 0x3094), *range(0x30A1, 0x30F7)])) + "ー、。「」？！・（）%0123456789"


def config_chars() -> set[str]:
    """設定から見出しに出る文字（カテゴリ、絞り込み、売り場、時期の名前）。"""
    c = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))
    seasons = json.loads((ROOT / "config/seasons.json").read_text(encoding="utf-8"))["seasons"]
    words = [g["name"] for g in c["site"]["groups"]] + [s["label"] for s in seasons]
    for x in c["categories"] + c.get("drafts", []):
        words.append(x["name"])
    return set("".join(words)) - {" "}


if __name__ == "__main__":
    text = "".join(re.sub("<[^>]+>", "", m) for p in (ROOT / "site").rglob("*.html")
                   for m in re.findall(r"<h[123][^>]*>.*?</h[123]>", p.read_text(encoding="utf-8"), re.S))
    chars = "".join(sorted(c for c in set(html.unescape(text)) | config_chars() | set(KANA) if not c.isspace()))
    subprocess.run([sys.executable, "-m", "fontTools.subset", sys.argv[1], f"--text={chars} ", "--flavor=woff2",
                    "--layout-features=kern,palt,vert", f"--output-file={FONT}"], check=True)
    CHARS.write_text(chars + "\n", encoding="utf-8")
    print(len(chars), "文字", FONT.stat().st_size, "バイト")
