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
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, OUT, ROOT, UNIT_LABEL, size_of  # noqa: E402

e = html.escape
W, H = 1080, 1350  # 4:5（Instagram のフィードで最も大きく表示される縦長）

CSS = """
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1350px;font-family:"Noto Sans CJK JP","Noto Sans JP","Hiragino Sans",sans-serif;
  background:#fafaf7;color:#1f2328;display:flex;flex-direction:column;padding:90px 84px 70px;position:relative}
.pr{position:absolute;top:36px;right:48px;font-size:30px;color:#656d76}
.brand{position:absolute;bottom:44px;left:84px;font-size:34px;font-weight:800;color:#bf0000}
.src{position:absolute;bottom:50px;right:84px;font-size:24px;color:#656d76;text-align:right}
.kicker{font-size:40px;color:#bf0000;font-weight:700;margin-bottom:24px}
h1{font-size:96px;line-height:1.25;font-weight:900;letter-spacing:-1px}
h2{font-size:64px;line-height:1.3;font-weight:900;margin-bottom:40px}
.big{font-size:200px;font-weight:900;color:#bf0000;line-height:1;letter-spacing:-4px}
.big small{font-size:64px;color:#1f2328;letter-spacing:0}
.lead{font-size:44px;line-height:1.6;margin-top:36px}
.pill{display:inline-block;background:#e8f6ee;color:#0a7a3d;font-weight:800;font-size:48px;border-radius:16px;padding:8px 28px;margin-top:36px}
table{width:100%;border-collapse:collapse;font-size:44px}
td{padding:34px 8px;border-bottom:2px solid #e3e3dd;vertical-align:middle}
td.r{font-size:52px;font-weight:900;color:#bf0000;width:80px}
td.u{text-align:right;font-weight:900;font-size:48px;white-space:nowrap}
td .m{display:block;font-size:30px;color:#656d76;font-weight:400}
.point{font-size:52px;line-height:1.8}
.cta{font-size:56px;line-height:1.6;font-weight:800}
.box{background:#fff;border:2px solid #d9d9d2;border-radius:28px;padding:48px;margin-top:40px}
.center{margin:auto 0}
"""


def page(inner: str, date_label: str) -> str:
    return (
        f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
        f'<div class="pr">PR</div>{inner}<div class="brand">単価ナビ</div>'
        f'<div class="src">{e(date_label)}時点・Yahoo!ショッピング<br>送料無料の商品で計算</div></body></html>'
    )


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
        f'<div class="center"><div class="kicker">{e(name)}の「{per}」比較</div>'
        f'<h1 style="font-size:{96 if len(name) <= 6 else 80}px">{e(name)}、<br>{per}<br>いちばん安いのは<br>いくら？</h1>'
        f'<p class="lead">送料無料の{len(prices)}商品を<br>{per}の価格に計算しなおしました</p></div>',

        f'<div class="center"><div class="kicker">{date_label}時点の最安</div>'
        f'<div class="big">{top["unit_price"]:,.0f}<small>円/{u}</small></div>'
        f'<p class="lead">{e(size_of(top, cat["unit"]))}で{top["price"]:,}円<br>（{e(top["shop"][:20])}）</p>'
        f'<div class="pill">中央値（{med:,.0f}円/{u}）より{off:.0f}%安い</div></div>',

        f'<h2>{per}が安い順 TOP5</h2><table>'
        + "".join(
            f'<tr><td class="r">{i}</td><td>{e(size_of(it, cat["unit"]))} {it["price"]:,}円'
            f'<span class="m">{e(it["shop"][:22])}</span></td>'
            f'<td class="u">{it["unit_price"]:,.0f}円/{u}</td></tr>'
            for i, it in enumerate(items[:5], 1)
        )
        + "</table>",

        f'<h2>{e(name)}の選び方</h2><p class="point">{e(cat["guide"][:150])}</p>',

        f'<div class="center"><p class="cta">買い物の前に<br>見返せるように<br>保存しておくと便利です</p>'
        f'<div class="box"><p class="cta" style="font-size:46px">ほかの商品の値段は<br>プロフィールの<br>「単価ナビ」に</p></div>'
        f'<p class="lead" style="font-size:32px">価格は変わるため、購入前に販売ページで確認してください。</p></div>',
    ]
    caption = (
        f"{name}、{per}でいちばん安いのはいくら？｜PR\n\n"
        f"Yahoo!ショッピングの送料無料の{name}{len(prices)}商品を{per}の価格に計算しなおすと、"
        f"{date_label}時点の最安は{top['unit_price']:,.0f}円/{u}でした"
        f"（{size_of(top, cat['unit'])}・{top['price']:,}円）。中央値の{med:,.0f}円/{u}より{off:.0f}%安い計算です。\n\n"
        "毎日更新の最新ランキングは、プロフィールのリンク（単価ナビ）から見られます。\n"
        "価格は変わるので、購入前に販売ページで確認してください。\n"
        "\n"
        f"#{name.split()[0].replace('・', '')} #{name.split()[0].replace('・', '')}比較 #節約"
    )
    return {"date": day.isoformat(), "category": cat["slug"], "slides": [page(s, date_label) for s in slides],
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
