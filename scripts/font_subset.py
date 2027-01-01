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
SNS = ROOT / "scripts/reel/dela-gothic-one-sns.woff2"  # 動画と投稿画像を描くときだけ使う。サイトには載せない
SNS_CHARS = SNS.with_suffix(".txt")
CHARS = ROOT / "static/fonts/dela-gothic-one-chars.txt"
# よく使うかなは、見出しの言葉を少し直しても困らないように最初から入れておく
KANA = "".join(map(chr, [*range(0x3041, 0x3094), *range(0x30A1, 0x30F7)])) + "ー、。「」？！・（）%0123456789"


def config_chars() -> set[str]:
    """設定から見出しに出る文字（カテゴリ、絞り込み、売り場、時期の名前）。"""
    c = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))
    seasons = json.loads((ROOT / "config/seasons.json").read_text(encoding="utf-8"))["seasons"]
    words = [g["name"] for g in c["site"]["groups"]] + [s["label"] for s in seasons]
    for x in c["categories"] + c.get("drafts", []):
        words += [x["name"], x.get("small", {}).get("label", "")]
    words.append("少量で安い食品・飲み物")  # build.SMALL_TITLE
    return set("".join(words)) - {" "}


def sns_chars() -> set[str]:
    """動画・投稿画像・アイコンのひな形に書いてある文字と、量の書き方（75m×48ロールなど）に使う文字。"""
    files = ("scripts/reel/template.html", "scripts/reel/build.py", "scripts/reel/world/court.html", "scripts/ig_build.py", "scripts/brand.mjs")
    return {c for f in files for c in (ROOT / f).read_text(encoding="utf-8") if ord(c) > 32} | set("×kgmLl")


if __name__ == "__main__":
    text = "".join(re.sub("<[^>]+>", "", m) for p in (ROOT / "site").rglob("*.html")
                   for m in re.findall(r"<h[123][^>]*>.*?</h[123]>", p.read_text(encoding="utf-8"), re.S))
    chars = "".join(sorted(c for c in set(html.unescape(text)) | config_chars() | set(KANA) if not c.isspace()))
    sns = "".join(sorted(set(chars) | sns_chars()))
    SNS_CHARS.write_text(sns, encoding="utf-8")
    for text, path in ((chars, FONT), (sns, SNS)):
        subprocess.run([sys.executable, "-m", "fontTools.subset", sys.argv[1], f"--text={text} ", "--flavor=woff2",
                        "--layout-features=kern,palt,vert", f"--output-file={path}"], check=True)
    CHARS.write_text(chars + "\n", encoding="utf-8")
    print(len(chars), "文字", FONT.stat().st_size, "バイト")
