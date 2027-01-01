"""X に手動で投稿するための、運営者用ページ（site/x-post/）を作る。

X の公式APIは有料のため使わない（D27）。毎朝その日のデータで文章を3案作り、
ボタンを押すと文章入りの X の投稿画面が開く。検索には出さず（noindex）、サイト内からもリンクしない。
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import statistics
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, OUT, ROOT, UNIT_LABEL, one, price_chart, quiz, size_of, wakeari, with_pr  # noqa: E402
from ig_build import active, pick_category  # noqa: E402
from threads_publish import pick as pick_threads  # noqa: E402

e = html.escape
LIMIT = 280  # X の数え方：日本語は1文字2、英数字は1、URLは一律23
URL_WEIGHT = 23


def weight(text: str) -> int:
    return sum(1 if ord(c) < 0x1100 else 2 for c in text)


SLOTS = ("morning", "noon", "evening")  # 朝：値段の目安／昼：早見表／夜：問いかけ（リンクなし）


def pick(cats: list[dict], day: dt.date, slot: int = 0) -> dict:
    """同じ日の Instagram・Threads と違うカテゴリを順番に選ぶ。朝・昼・夜も重ならない。"""
    used = {pick_category(cats, day)["slug"], pick_threads(cats, day)["slug"]}
    usable = [c for c in active(cats, day) if c["slug"] not in used]
    return usable[(day.toordinal() + slot * 4) % len(usable)]


def chart_text(cat: dict, data: dict, src: str, day: dt.date) -> str | None:
    c = price_chart(cat, data)
    if not c:
        return None
    name, n = cat["name"].replace("豆・粉", ""), len(data["all_unit_prices"])
    rows = "\n".join(f"{r['total']} → {r['low']:,}円" for r in c["rows"])
    heads = [f"その{name}、カゴに入れるの、ちょっと待って。", f"{c['rows'][0]['total']} {c['rows'][0]['low']:,}円。{name}は、ここが分かれ目。", f"{name}を買う前に、3秒だけください。"]
    k = day.toordinal() % 3
    body = f"{rows}\n\nこの値段以下なら、送料無料の{n}商品の中で安いほうの4分の1。"
    # 名前が長い商品は、保存のひとことを外すか、短い書き出しにする
    tries = [f"{h}\n\n{body}{tail}\n{src}" for h in heads[k:] + heads[:k] for tail in ("\nスクショして、お店で見くらべてください。", "")]
    return next((t for t in tries if weight(with_pr(t)) + 1 + URL_WEIGHT <= LIMIT), None)


def make_texts(cat: dict, data: dict, day: dt.date, slot: int = 0) -> list[str]:
    """その時間帯の型を先頭に、使える文章を並べて返す。Xは似た投稿の繰り返しを禁じているため、時間帯ごとに型を分ける。"""
    items, prices = data.get("items") or [], data.get("all_unit_prices") or []
    best: dict[int, dict] = {}
    for i in items:
        best.setdefault(round(i["unit_price"]), i)
    top = sorted(best)[:3]
    if len(top) < 3 or len(prices) < 5:
        return []
    per, w = UNIT_LABEL[cat["unit"]][1], one(cat["unit"])
    name = cat["name"].replace("豆・粉", "")
    up = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
    src = f"（{up.month}/{up.day}時点・Yahoo!ショッピング）"
    mid, n = f"{statistics.median(prices):,.0f}円", len(prices)
    low = f"{top[0]:,}円{wakeari(best[top[0]])}"
    gap = f"{statistics.median(prices) - top[0]:,.0f}円"
    # 朝の型。数字の報告で終わらせず、読む人が自分の買い物と比べられる言い方にする（D99）
    texts = [
        f"{name}{w}、{mid}。これ、高い？ 安い？\n\n答えは「ふつう」。\n送料無料の{n}商品の、ちょうど中央値です。\n\nいちばん安いのは、{low}でした。\n{src}",
        f"知らないと、{gap}ちがう。\n\n同じ{name}{w}の話です。\n\n中央値 {mid}\n最安 {low}\n\n送料無料の{n}商品をくらべた結果です。\n{src}",
        f"「{name}、{w}いくら？」に即答できたら、かなりの買い物上手。\n\n{mid}より安ければ、送料無料の{n}商品の中で安いほうの半分。\n最安は{low}でした。\n\nいつものは、いくら？\n{src}",
    ]
    if q := quiz(data, day, cat.get("kinds")):
        ng, ok = q[q["tag"]], q[q["answer"]]
        texts.append(f"{ng['price']:,}円の{name}より、{ok['price']:,}円のほうが安い。\n\n書きまちがいではありません。{per}の話です。\n\n{size_of(ng, cat['unit'])} → {w} {ng['unit_price']:,.0f}円\n{size_of(ok, cat['unit'])} → {w} {ok['unit_price']:,.0f}円\n\n答えは、値札じゃなくて量にありました。\n{src}")
    talk = []
    if top[0] < statistics.median(prices) * 0.95:  # 差が小さい日は使わない
        talk.append(f"{name}{w}、{low}と{mid}。\n\n前が最安、後ろが送料無料の{n}商品の中央値。\n\nいつもの{name}はどちらに近いですか？\n{src}")
    over = sum(p >= min(prices) * 2 for p in prices)
    if slot == 2 and 0.25 <= over / n < 0.95:  # 調べた数と割合。割合が小さい日は使わない（D64）
        talk.append(f"{name}{n}商品を調べたら、約{over / n * 10:.0f}割が{per}で最安の2倍以上でした。\n\n"
                    f"送料無料の商品どうしで比べた結果です。\n最安 {low}\n2倍以上 {over}商品\n\n"
                    f"いつもの{name}、{w}いくらか知っていますか？\n{src}")
    if q := quiz(data, day, cat.get("kinds")):
        a, b = q["A"], q["B"]
        talk.append(
            f"{name}、{per}で安いのはどっち？\n\nA {size_of(a, cat['unit'])} {a['price']:,}円\nB {size_of(b, cat['unit'])} {b['price']:,}円\n\n"
            f"値札は{q['tag']}、答えは{q['answer']}。\nAは{a['unit_price']:,.0f}円、Bは{b['unit_price']:,.0f}円です。\n少しずつ派？まとめ買い派？\n{src}")
    def turn(pool: list[str]) -> list[str]:  # 毎日ちがう案を先頭に出す
        k = day.toordinal() % len(pool) if pool else 0
        return pool[k:] + pool[:k]

    chart = [t for t in [chart_text(cat, data, src, day)] if t] if slot == 1 else []
    order = turn(talk) + turn(texts) if slot == 2 else chart + turn(texts[slot:] + texts[:slot]) + turn(talk)
    # 夜はリンクも特定の商品のすすめもないため「｜PR」を付けない。リンク付きの朝・昼には必ず付ける（D51）
    order = order if slot == 2 else [with_pr(t) for t in order]
    return [t for t in order if weight(t) + 1 + URL_WEIGHT <= LIMIT]


def make_page(texts: list[str], url: str, day: dt.date) -> str:
    cards = "".join(
        f'<section><h2>{"今日のおすすめ" if i == 0 else f"別の案 {i}"}</h2><p class="t">{e(t)}</p>'
        f'<p class="u">{e(url)}</p><a class="btn" href="{e("https://x.com/intent/post?" + urllib.parse.urlencode({"text": t, "url": url}, quote_via=urllib.parse.quote))}">Xで投稿する</a></section>'
        for i, t in enumerate(texts)
    ) or "<section><p>今日はデータが足りないため、文章がありません。</p></section>"
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>X投稿ボタン | 単価ナビ</title>
<link rel="icon" href="data:,"><style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef2ee;color:#17201c;font:16px/1.65 "Hiragino Sans","Noto Sans JP",sans-serif}}
header{{background:#0f5a43;color:#fff;padding:14px 16px;font-weight:700}}main{{max-width:560px;margin:0 auto;padding:16px}}
section{{background:#fff;border:1px solid #d5dbd6;padding:16px;margin:0 0 16px}}h1{{font-size:1.25rem;margin:0 0 4px}}h2{{font-size:1rem;margin:0 0 8px}}
.t{{white-space:pre-line;margin:0 0 8px}}.u{{color:#1c60a3;font-size:.85rem;word-break:break-all;margin:0 0 14px}}.lead{{margin:0 0 16px;color:#545e59}}
.btn{{display:flex;align-items:center;justify-content:center;min-height:52px;background:#17201c;color:#fff;font-weight:700;text-decoration:none}}
</style></head><body><header>単価ナビ（運営者用）</header><main>
<h1>{day.month}月{day.day}日のX投稿</h1><p class="lead">1つ選んでボタンを押し、開いた画面で「ポストする」を押してください。自動投稿とは別に出したいときだけ使います。</p>
{cards}</main></body></html>
"""


def main() -> int:
    day = dt.datetime.now(JST).date()
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    cat = pick(cats, day)
    texts = make_texts(cat, json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8")), day)
    base = os.environ.get("SITE_URL", "").rstrip("/")
    d = OUT / "x-post"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(make_page(texts, f"{base}/{cat['slug']}/", day), encoding="utf-8")
    print(f"x-post: {cat['slug']} {len(texts)}案")
    return 0


if __name__ == "__main__":
    sys.exit(main())
