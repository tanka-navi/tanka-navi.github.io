"""Instagram のカルーセル投稿（画像5枚＋キャプション）を、その日のデータから作る。

出力: site/ig/<日付>/slide-N.html（scripts/ig_render.mjs が JPEG に変換し、HTMLは消す）
      site/ig/latest.json（投稿用のメタ情報。scripts/ig_publish.py が公開URLから読む）
ルール: team/rules/reference-scripts.md（型2：カルーセル）、ng-expressions.md
  - 数値はすべて data/ の実データ。データがない日は作らない（D08）
  - 1行目と各画像に PR 表記（ステマ規制）
  - 商品画像は使わない（SNSへの転載の可否が [要確認] のため）。数字と文字だけで作る
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, OUT, ROOT, UNIT_LABEL, price_code, size_of, wakeari  # noqa: E402

e = html.escape
W, H = 1080, 1350  # 4:5（Instagram のフィードで最も大きく表示される縦長）

# 色と書体はサイトと同じ（DESIGN.md）。黄色は最安の印、深緑は枠、面の色はカテゴリの色
CSS = """
@font-face{font-family:Dela;src:url("../../../scripts/reel/dela-gothic-one-sns.woff2")}
@font-face{font-family:Num;src:url("../../../static/fonts/barlow-condensed-800-latin.woff2")}
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1350px;font-family:"Noto Sans CJK JP","Noto Sans JP","Hiragino Sans",sans-serif;font-weight:700;
  background:#f2f5ef;color:#17201c;position:relative;overflow:hidden}
main{position:absolute;inset:104px 0 128px;padding:0 72px;display:flex;flex-direction:column;justify-content:center}
.top,.foot{position:absolute;left:0;right:0;padding:0 72px;display:flex;align-items:center;justify-content:space-between;background:#0b4433;color:#fff}
.top{top:0;height:104px;font-size:34px}.foot{bottom:0;height:128px;font-size:25px;line-height:1.5;font-weight:400;text-align:right}
.brand,h1,h2,.d{font-family:Dela,"Noto Sans CJK JP",sans-serif;font-weight:400;letter-spacing:-.03em}
.brand{font-size:44px;letter-spacing:.01em;color:#ffd91c}
.brand b{display:inline-block;background:#ffd91c;color:#0b4433;font-weight:400;padding:0 8px 3px;margin:0 7px;transform:rotate(-4deg)}
.y{background:#ffd91c}.g{background:#0b4433;color:#fff}.c{background:var(--cat);color:#fff}
h1{font-size:128px;line-height:1.16}h2{font-size:76px;line-height:1.3;letter-spacing:0;margin-bottom:36px}
.n{font-family:Num;font-weight:800;line-height:.86;font-variant-numeric:tabular-nums}
.name{white-space:nowrap;line-height:1.1;margin-bottom:28px}
.lead{font-size:44px;line-height:1.6;margin-top:36px}
.big{font-size:430px;letter-spacing:-.02em;white-space:nowrap;margin:20px 0 30px}.big small{font:700 76px "Noto Sans CJK JP"}
.pill{align-self:flex-start;background:#ffd91c;color:#17201c;font-size:50px;padding:10px 28px 14px}
.code svg{display:block;width:100%;height:150px}.code{margin:0 0 44px}.code path{fill:none;stroke:#fff;stroke-width:3;vector-effect:non-scaling-stroke}
.code .code-gap{stroke:var(--cat);stroke-width:26}.code .code-med{stroke-width:9}.code .code-low{stroke:#ffd91c;stroke-width:14}
.code figcaption{position:relative;display:flex;justify-content:space-between;margin-top:12px;font-size:30px;white-space:nowrap}.code b{font:800 50px Num}
.code-mid{position:absolute;left:50%;transform:translateX(-50%)}
table{width:calc(100% + 144px);margin:0 -72px;border-collapse:collapse;background:#fff;font-size:42px}
td{padding:22px 14px;height:168px;border-bottom:2px solid #d5dbd6}td:first-child{padding-left:72px;width:150px;font-size:88px}td:last-child{padding-right:72px;text-align:right;white-space:nowrap}
td:last-child .n{font-size:118px}tr:first-child td{background:#ffd91c;height:232px;border:0}tr:first-child td:last-child .n{font-size:176px}
td .m{display:block;font-size:28px;color:#545e59;font-weight:400}tr:first-child .m{color:#17201c}
.point{font-size:50px;line-height:1.75}.box{letter-spacing:0;background:#ffd91c;color:#17201c;padding:44px 48px 52px;margin-top:52px;font-size:60px;line-height:1.4}
"""


def page(inner: str, date_label: str, cls: str, slug: str) -> str:
    return (
        f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><style>{CSS}:root{{--cat:{cat_color(slug)}}}</style></head><body class="{cls}">'
        f'<div class="top"><span class="brand">最安<b>挑戦</b>ナビ</span><span class="pr">PR</span></div><main>{inner}</main>'
        f'<div class="foot"><span></span><span>{e(date_label)}時点・Yahoo!ショッピング<br>送料無料の商品で計算</span></div></body></html>'
    )


def cat_color(slug: str) -> str:
    """サイトのカテゴリ色をそのまま使う。"""
    m = re.search(rf"\.cat-{re.escape(slug)}\s*{{ --cat: (#[0-9a-f]{{6}})", (ROOT / "static/style.css").read_text(encoding="utf-8"))
    return m[1] if m else "#0b4433"


def fit(text: str, width: int, most: int) -> int:
    """見出しを1行に収める文字の大きさ。半角は0.8字と数える（Dela Gothic One は幅が広い）。"""
    return min(most, int(width / max(1, sum(.8 if c.isascii() else 1 for c in text))))


def active(categories: list[dict], day: dt.date) -> list[dict]:
    """その日にSNSで使えるカテゴリ。種類が混ざり差が大きく出すぎるものと、since より前の日は使わない。"""
    return [c for c in categories if not c.get("mixed") and c.get("since", "") <= day.isoformat()]


def pick_category(categories: list[dict], day: dt.date) -> dict:
    """日付で順番に回す（同じカテゴリが続かない）。"""
    usable = active(categories, day)
    return usable[day.toordinal() % len(usable)]


def make_post(cat: dict, data: dict, day: dt.date) -> dict | None:
    items = data.get("items") or []
    prices = data.get("all_unit_prices") or []
    if len(items) < 5 or len(prices) < 5:  # 比較にならない日は投稿しない（P01, D08）
        return None
    u, per = UNIT_LABEL[cat["unit"]]
    updated = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
    date_label = f"{updated.month}月{updated.day}日"
    top = items[0]
    med = statistics.median(prices)
    off = (1 - top["unit_price"] / med) * 100
    name = cat["name"]

    slides = [
        ("y", f'<h1><span class="d name" style="display:block;font-size:{fit(name, 936, 250)}px">{e(name)}</span>いくらなら<br>安い？</h1>'
              f'<p class="lead">送料無料の{len(prices)}商品を<br>{per}の値段に計算しなおしました</p>'),

        ("c", f'<p class="lead" style="margin:0">{e(name)}の最安 {per}</p>'
              f'<div class="n big" style="font-size:{430 if top["unit_price"] < 999.5 else 330}px">{top["unit_price"]:,.0f}<small>円</small></div>'
              f'{price_code(prices, min(prices), med, u)}'
              f'<div class="pill">中央値より{off:.0f}%安い</div>'
              f'<p class="lead">{e(size_of(top, cat["unit"]))}で{top["price"]:,}円{wakeari(top)}<br>{e(top["shop"][:20])}</p>'),

        ("", f'<h2>{per}が安い順</h2><table>'
         + "".join(
             f'<tr><td class="n">{i}</td><td>{e(size_of(it, cat["unit"]))} {it["price"]:,}円'
             f'<span class="m">{e((wakeari(it).strip("（）") + "・" if wakeari(it) else "") + it["shop"][:18])}</span></td>'
             f'<td><span class="n">{it["unit_price"]:,.0f}</span>円</td></tr>'
             for i, it in enumerate(items[:5], 1))
         + "</table>"),

        ("", f'<h2>{e(name)}の<br>選び方</h2><p class="point">{e(cat["guide"][:150])}</p>'),

        ("g", '<h1 style="font-size:104px">買う前に<br>見返せるように、<br>保存。</h1>'
              '<p class="d box">ほかの商品は、<br>プロフィールの<br>「最安挑戦ナビ」で。</p>'
              '<p class="lead" style="font-size:32px;font-weight:400">価格は変わるため、購入前に販売ページで確認してください。</p>'),
    ]
    caption = (
        f"{name}、{per}でいちばん安いのはいくら？｜PR\n\n"
        f"Yahoo!ショッピングの送料無料の{name}{len(prices)}商品を{per}の価格に計算しなおすと、"
        f"{date_label}時点の最安は{top['unit_price']:,.0f}円/{u}でした"
        f"（{size_of(top, cat['unit'])}・{top['price']:,}円）。中央値の{med:,.0f}円/{u}より{off:.0f}%安い計算です。\n\n"
        "毎日更新の最新ランキングは、プロフィールのリンク（最安挑戦ナビ）から見られます。\n"
        "価格は変わるので、購入前に販売ページで確認してください。\n"
        "\n"
        f"#{name.split()[0].replace('・', '')} #{name.split()[0].replace('・', '')}比較 #節約"
    )
    return {"date": day.isoformat(), "category": cat["slug"], "slides": [page(s, date_label, cls, cat["slug"]) for cls, s in slides],
            "caption": caption}


def main() -> int:
    config = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))
    base = os.environ.get("SITE_URL", "").rstrip("/")
    day = dt.datetime.now(JST).date()
    cats = config["categories"]
    post = None
    for k in range(len(cats)):  # その日のカテゴリにデータがなければ次のカテゴリ
        cat = pick_category(cats, day + dt.timedelta(days=k))
        path = ROOT / f"data/items/{cat['slug']}.json"
        if path.exists():
            post = make_post(cat, json.loads(path.read_text(encoding="utf-8")), day)
        if post:
            break
    if not post:
        print("::warning::Instagram用のデータが足りないため、投稿画像を作りませんでした")
        return 0
    d = OUT / "ig" / post["date"]
    d.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(post["slides"], 1):
        (d / f"slide-{i}.html").write_text(s, encoding="utf-8")
    meta = {
        "date": post["date"], "category": post["category"], "caption": post["caption"],
        "images": [f"{base}/ig/{post['date']}/slide-{i}.jpg" for i in range(1, len(post["slides"]) + 1)],
    }
    (OUT / "ig" / "latest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"instagram: {post['category']} {len(post['slides'])}枚")
    return 0


if __name__ == "__main__":
    sys.exit(main())
