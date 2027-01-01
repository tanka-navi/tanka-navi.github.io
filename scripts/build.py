"""data/ の JSON から静的サイトを site/ に生成する（標準ライブラリのみ）。"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import re
import shutil
import statistics
from collections import Counter
from pathlib import Path

import server_page
from claims import GROUPS as CLAIM_GROUPS
from unitparse import pack_label

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site"
JST = dt.timezone(dt.timedelta(hours=9))
# 単価はどれも「内部の数 1000 あたり」。長さは100m、組は100組、枚は10枚がちょうど1000になる（unitparse.PIECES）
UNIT_LABEL = {"weight": ("kg", "1kgあたり"), "volume": ("L", "1Lあたり"), "length": ("100m", "100mあたり"),
              "pair": ("100組", "100組あたり"), "sheet": ("10枚", "10枚あたり"), "ml100": ("100ml", "100mlあたり")}
# 「その値段、安い？」の入力欄。(1つ分の呼び方, 個数の呼び方, [(単位, 内部の数への倍率)], 個数につける言葉)
CHECK_UNITS = {"weight": ("1個の量", "個数", [("kg", 1000), ("g", 1)], ""), "volume": ("1個の量", "個数", [("L", 1000), ("ml", 1)], ""),
               "ml100": ("1個の量", "個数", [("L", 10000), ("ml", 10)], ""),
               "length": ("1ロールの長さ", "ロール数", [("m", 10)], "ロール"), "pair": ("1箱・1個の組数", "箱・個数", [("組", 10)], "個"),
               "sheet": ("1袋・1箱の枚数", "袋・箱数", [("枚", 100)], "個")}
MIN_ITEMS_FOR_PAGE = 3
MIN_ITEMS_FOR_SEARCH = 5  # これより少ないページは、見られるが検索には出さない
# 販売先ごとの表記。クレジットは各社の規定のHTMLを改変せずに使う
MARKETS = {
    "yahoo": {
        "name": "Yahoo!ショッピング",
        "button": "Yahoo!ショッピングで見る",
        "affiliate": "バリューコマースを通じたYahoo!ショッピングのアフィリエイト",
        "cookie_note": "リンクをクリックすると、バリューコマース株式会社およびLINEヤフー株式会社によってCookieなどが使用され、購入の計測が行われることがあります。詳しくは各社のプライバシーポリシーをご確認ください。",
        "api": "Yahoo!デベロッパーネットワークの公式API（商品検索）",
        "credit": (
            "<!-- Begin Yahoo! JAPAN Web Services Attribution Snippet -->\n"
            '<span style="margin:15px 15px 15px 15px"><a href="https://developer.yahoo.co.jp/sitemap/">Webサービス by Yahoo! JAPAN</a></span>\n'
            "<!-- End Yahoo! JAPAN Web Services Attribution Snippet -->"
        ),
    },
    "rakuten": {
        "name": "楽天市場",
        "button": "楽天で見る",
        "affiliate": "楽天アフィリエイト",
        "cookie_note": "リンクをクリックすると、楽天グループ株式会社によってCookieなどが使用され、購入の計測が行われることがあります。詳しくは楽天グループ株式会社のプライバシーポリシーをご確認ください。",
        "api": "楽天ウェブサービスの公式API",
        "credit": '<a href="https://webservice.rakuten.co.jp/" target="_blank" rel="noopener">Supported by Rakuten Developers</a>',
    },
}
NAV: list = []
TOC: list = []  # 横の目次。[(売り場の名前, [(リンク名, パス, カテゴリ)])]。main() で作る
M = MARKETS["yahoo"]  # main() で設定に合わせて差し替える

e = html.escape


def one(unit: str) -> str:
    """「1kg」「100m」など、単価の元になる量。"""
    return UNIT_LABEL[unit][1].removesuffix("あたり")


def amount(unit: str) -> str:
    return "容量" if unit in ("weight", "volume", "ml100") else "量"


def size_of(it: dict, unit: str) -> str:
    """商品の量。ロールや箱は「75m×48ロール」のほうが分かりやすいので、そちらを使う。"""
    return it.get("label") or fmt_total(it["total"], unit)


def pack_of(it: dict, unit: str) -> str:
    """少量買いページでの量。本数や袋数が分かるものは「2L×6本」のように書く。"""
    return it.get("label") or pack_label(it["name"], unit, it["total"]) or fmt_total(it["total"], unit)


def fmt_total(total: float, unit: str) -> str:
    if unit in ("length", "pair", "sheet"):
        return f"{total / {'length': 10, 'pair': 10, 'sheet': 100}[unit]:,.0f}{ {'length': 'm', 'pair': '組', 'sheet': '枚'}[unit]}"
    if unit == "ml100":
        total, unit = total / 10, "volume"
    if unit == "weight":
        return f"{total / 1000:g}kg" if total >= 1000 else f"{total:g}g"
    return f"{total / 1000:g}L" if total >= 1000 else f"{total:g}ml"


def stars(avg: float, count: int) -> str:
    if not count or not avg:
        return '<span class="muted">レビューなし</span>'
    return f'評価{avg:.2f}（{count:,}件）'


def sparkline(series: dict[str, float]) -> str:
    """最安単価の推移を小さな折れ線で描く。"""
    pts = sorted(series.items())[-60:]
    if len(pts) < 2:
        return '<p class="muted">価格推移は、データが2日分以上たまると表示されます。</p>'
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    if round(lo) == round(hi):
        return ""  # 値段が動いていなければ、まっすぐな線は見せない（文だけで伝わる）
    w, h, pad = 600, 100, 8
    xy = [
        (pad + i * (w - 2 * pad) / (len(pts) - 1), h - pad - (v - lo) * (h - 2 * pad) / (hi - lo))
        for i, (_, v) in enumerate(pts)
    ]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(xy))
    lx, ly = xy[-1]
    first, last = (dt.date.fromisoformat(pts[i][0]) for i in (0, -1))
    return (
        f'<div class="spark"><p>最高 <b>{hi:,.0f}</b>円</p>'
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="最安単価の推移 {e(pts[0][0])}〜{e(pts[-1][0])}">'
        f'<path d="{path}" fill="none" stroke="currentColor" stroke-width="2" vector-effect="non-scaling-stroke"/>'
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="currentColor"/></svg>'
        f'<p>最安 <b>{lo:,.0f}</b>円<span>{first.month}/{first.day}〜{last.month}/{last.day}</span></p></div>'
    )


def trend_sentence(series: dict[str, float], u: str) -> str:
    pts = sorted(series.items())
    if len(pts) < 2:
        return ""
    today = pts[-1][1]
    day, ref = pts[-8:][0]
    days = (dt.date.fromisoformat(pts[-1][0]) - dt.date.fromisoformat(day)).days
    ago = "1週間前" if days == 7 else f"{days}日前"  # 記録が短いうちは、実際の日数で書く
    diff = today - ref
    if abs(diff) < 0.5:
        return f"最安単価は{ago}とほぼ同じです。"
    word = "値下がり" if diff < 0 else "値上がり"
    return f"最安単価は{ago}と比べて{abs(diff):,.0f}円/{u}（{abs(diff) / ref * 100:.1f}%）{word}しています。"


BUY_MIN_DAYS = 30   # 記録がこれだけたまるまでは、買い時の目安を出さない
BUY_WINDOW = 90     # 比べる期間（日）


def buy_timing(series: dict[str, float], u: str) -> str:
    """今日の最安単価を、過去90日（記録が短ければその日数）の記録と比べる。事実だけを書き、「買い時です」とは言い切らない。"""
    pts = sorted(series.items())
    if len(pts) < BUY_MIN_DAYS:
        return f"買い時の目安は、記録が{BUY_MIN_DAYS}日分たまると出ます（いま{len(pts)}日分）。"
    last = dt.date.fromisoformat(pts[-1][0])
    window = [(d, v) for d, v in pts if (last - dt.date.fromisoformat(d)).days < BUY_WINDOW]
    span = (last - dt.date.fromisoformat(window[0][0])).days + 1
    period = f"過去{min(span, BUY_WINDOW)}日"
    today = window[-1][1]
    head = f"今日の最安単価（{today:,.0f}円/{u}）は、"
    lo = min(v for _, v in window[:-1])
    if today <= lo:
        return f"{head}{period}でいちばん安い値段です。"
    vals = sorted(v for _, v in window)
    mid = len(vals) // 2
    median = vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2
    pct = (today - median) / median * 100
    tail = f"（この間の最安は{lo:,.0f}円/{u}）。"
    if abs(pct) < 1:
        return f"{head}{period}の中央値とほぼ同じです{tail}"
    return f"{head}{period}の中央値より{abs(pct):.0f}%{'安い' if pct < 0 else '高い'}値段です{tail}"


def ld_script(data: dict) -> str:
    """検索エンジン向けの説明書き（構造化データ）。種類は WebSite（サイト名）と BreadcrumbList（ページの場所）だけ。
    ItemList は、Google の対象が料理・映画などに限られ、リンク先も自サイト内という決まりなので使わない（D60）。"""
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + "</script>"


def toc(rel: str, path: str) -> str:
    """横の目次。広い画面では左に出したままにし、狭い画面では「目次」ボタンで開く（popover。JavaScript は使わない）。"""
    def link(name: str, to: str, slug: str) -> str:
        # 絞り込みのページでは、もとのカテゴリに印を付ける
        cur = ' aria-current="page"' if path == to else ' aria-current="true"' if path.startswith(to) else ""
        cls = f' class="cat-{slug}"' if slug else ""
        return f'<li><a href="{rel}{to.strip("/")}/"{cls}{cur}>{e(name)}</a></li>'

    # 売り場ごとに開く。name が同じ details は、1つ開くとほかが閉じる。いま見ている売り場は最初から開けておく
    parts = "".join(
        f'<details name="toc"{" open" if any(path.startswith(to) for _, to, _ in links) else ""}><summary><b>{e(name)}</b>'
        f'<small>{e("・".join(n for n, *_ in links))}</small></summary><ul>{"".join(link(*x) for x in links)}</ul></details>' for name, links in TOC if links)
    return (f'<nav id="toc" class="toc" aria-label="目次" popover><div class="toc-head"><b>目次</b>'
            f'<button type="button" popovertarget="toc" popovertargetaction="hide">閉じる</button></div>'
            f'<p><a href="{rel or "./"}"{" aria-current=page" if path == "/" else ""}>トップ</a></p>{parts}</nav>')


GA_NOTE = ("<p>当サイトは、アクセスの状況を知るためにGoogle LLCの「Googleアナリティクス」を使っています。Googleアナリティクスは"
           "Cookieを使ってアクセスの情報を集めますが、個人を特定する情報は含まれません。集め方や使い方は"
           '<a href="https://policies.google.com/technologies/partner-sites?hl=ja" rel="noopener">Googleのポリシーと規約</a>をご覧ください。'
           "集められたくない場合は、ブラウザの設定でCookieを無効にするか、"
           '<a href="https://tools.google.com/dlpage/gaoptout?hl=ja" rel="noopener">Googleアナリティクス オプトアウト アドオン</a>をお使いください。</p>\n')


def analytics_tag(site: dict) -> str:
    """Google アナリティクス（GA4）の計測タグ。設定に測定ID（G-で始まる）があるときだけ入れる。"""
    gid = site.get("ga4_id", "")
    if not re.fullmatch(r"G-[A-Z0-9]{4,20}", gid):
        return ""
    return (f'<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>\n'
            f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{gid}');</script>\n")


def layout(site: dict, title: str, body: str, path: str, description: str, jsonld: list | None = None,
           theme: str = "", canonical_path: str | None = None, noindex: bool = False) -> str:
    base = site["base_url"].rstrip("/")
    depth = path.strip("/").count("/") + 1 if path.strip("/") else 0
    rel = "../" * depth
    canonical = f'<link rel="canonical" href="{e(base + (canonical_path or path))}">' if base else ""
    if noindex:
        canonical = '<meta name="robots" content="noindex">'
    og = (
        f'<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}">'
        f'<meta property="og:description" content="{e(description)}"><meta property="og:site_name" content="{e(site["name"])}">'
        + (f'<meta property="og:url" content="{e(base + path)}">' if base else "")
        + (f'<meta property="og:image" content="{e(base)}/og.png"><meta property="og:image:width" content="1200">'
           '<meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">' if base else "")
        + '<meta name="theme-color" content="#0f5a43">'
    )
    gsv = site.get("google_site_verification", "")
    verify = f'<meta name="google-site-verification" content="{e(gsv)}">' if gsv else ""
    ga = analytics_tag(site)
    # トップは見出しが同じ内容なので、帯では繰り返さない
    tagline = "" if path == "/" else '  <span class="tagline">送料無料の商品を、同じ量あたりの値段で毎日比較</span>\n'
    ld = "".join(ld_script(x) for x in (jsonld or []))
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
{canonical}
{verify}
{ga}{og}
<link rel="preload" href="{rel}fonts/barlow-condensed-800-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{rel}fonts/dela-gothic-one-subset.woff2" as="font" type="font/woff2" crossorigin>
<link rel="icon" href="{rel}icon.png" type="image/png"><link rel="apple-touch-icon" href="{rel}icon.png">
<link rel="preconnect" href="https://item-shopping.c.yimg.jp">
<link rel="stylesheet" href="{rel}style.css">
{ld}
</head>
<body class="{f"cat-{theme}" if theme else "top" if path == "/" else "plain"}">
<a class="skip" href="#main">本文へ移動</a>
<header class="bar"><div class="wrap">
  <a class="logo" href="{rel or './'}">{e(site['name'])}</a>
  <span class="pr-mark">広告を含みます</span>
  <button type="button" class="toc-open" popovertarget="toc"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="M1 3h14M1 8h14M1 13h14" stroke="currentColor" stroke-width="2"/></svg>目次</button>
{tagline}</div></header>
<div class="page">
{toc(rel, path)}
<div class="page-body">
<main class="wrap" id="main">
{body}
</main>
<footer class="site-footer wrap">
  <p class="foot-logo" aria-hidden="true">{e(site['name'])}</p>
  <p class="pr-note">このサイトはアフィリエイト広告を利用しています。</p>
  <p>価格・在庫・ポイント倍率は更新時点のものです。購入前に必ず販売ページでご確認ください。</p>
  <nav class="foot-cats" aria-label="カテゴリ">{"".join(f'<a href="{rel}{slug}/">{e(name)}</a>' for name, slug in NAV)}</nav>
  <p><a href="{rel}hayami/">値段の早見表</a> ／ <a href="{rel}sitemap/">サイトマップ</a> ／ <a href="{rel}about/">運営者情報・免責事項</a> ／ <a href="{rel}privacy/">プライバシーポリシー</a></p>
</footer>
<div class="credit">{M['credit']}</div>
</div>
</div>
</body>
</html>
"""


def item_rows(items: list[dict], unit: str, median: float | None = None, pay_first: bool = False) -> str:
    """ランキングの行。pay_first は少量買いページ用で、単価の代わりに1回の支払い額を大きく出す。"""
    u, per = UNIT_LABEL[unit]
    # 棒の右端は中央値（一覧の中にもっと高い商品があれば、その値段）
    highest = max([it["unit_price"] for it in items] + [median or 0, 1])
    rows = []
    for i, it in enumerate(items, 1):
        url = e(it["url"])
        img = (
            f'<img src="{e(it["image"])}" alt="" loading="{"eager" if i <= 2 else "lazy"}" width="76" height="76">'
            if it["image"]
            else ""
        )
        meta = [e(it["shop"][:24]), stars(it["review_avg"], it["review_count"])]
        if it["point_rate"] > 1:
            meta.append(f'ポイント{it["point_rate"]}倍')
        wake = '<b class="wake">訳あり品</b>' if wakeari(it) else ""
        meter = f'<span class="meter" style="--w:{it["unit_price"] / highest:.3f}" aria-hidden="true"></span>'
        region = free_label(it["name"]).removeprefix("送料無料").strip("（）")
        region = f'<small class="rgn">送料無料は<wbr>{region}</small>' if region else ""
        if pay_first:
            deal = (f'<p class="slot"><span class="slot-label">1回の支払い</span><span class="slot-num">{it["price"]:,}<small>円</small></span><span class="free">送料無料</span></p>\n'
                    f'    <p class="total"><span>{pack_of(it, unit)}<b>{per} {it["unit_price"]:,.0f}円</b>{region}</span>{meter}{badge(it["unit_price"], median)}</p>')
        else:
            deal = (f'<p class="slot"><span class="slot-label">{per}</span><span class="slot-num">{it["unit_price"]:,.0f}<small>円</small></span>{meter}</p>\n'
                    f'    <p class="total"><span>{size_of(it, unit)}　<b>{it["price"]:,}円<small>送料無料</small></b>{region}</span>{badge(it["unit_price"], median)}</p>')
        rows.append(
            f"""<li class="item" data-pay="{it["price"]}">
  <span class="rank">{i}</span>
  <a class="thumb" href="{url}" target="_blank" rel="nofollow sponsored noopener" tabindex="-1" aria-hidden="true">{img}</a>
  <div class="body">
    <a class="name" href="{url}" target="_blank" rel="nofollow sponsored noopener">{e(row_name(it['name'])[:90])}</a>
    <p class="meta">{wake}{''.join(f'<span>{m}</span>' for m in meta)}</p>
  </div>
  <div class="deal">
    {deal}
  </div>
  <a class="btn" href="{url}" target="_blank" rel="nofollow sponsored noopener">{M['button']}</a>
</li>"""
        )
    return "\n".join(rows)


HYPE = re.compile(r"【[^】]*(?:送料無料|クーポン|限定|セール|ポイント|OFF|オフ|ランキング|円から|%|％|倍)[^】]*】|(?:全国)?送料無料(?![！!]*\s*[（(])[！!]*|[★☆♪◆◇■□]+")


# 「送料無料（一部地域除く）」など。商品名の終わりにあって途中で切れるため、名前から外して値段の横に出す（D98）
REGION = re.compile(r"[『【（(\[※\s]*(?:送料無料[\s・（(\[※]*)?((?:一部地域|沖縄県?|北海道|離島|遠方)(?:[・、と](?:沖縄県?|北海道|離島|一部地域))*)を?除[くき](?:送料無料)?[\s』】）)\]]*")


def free_label(name: str) -> str:
    m = REGION.search(name)
    return f"送料無料（{m[1]}を除く）" if m else "送料無料"


def row_name(name: str) -> str:
    """一覧の行の商品名。対象外地域は free_label が値段の横に出すので、ここでは省く。"""
    short = REGION.sub(" ", name)
    return calm_name(short if len(short.strip()) >= 6 else name)


def calm_name(name: str) -> str:
    """商品名から売り込みの文句だけを省いて表示する。訳あり・賞味期限・送料の対象外地域など、買う人に必要な情報は残す。"""
    out = HYPE.sub(lambda m: m.group() if CLEARANCE.search(m.group()) or "除" in m.group() else " ", name)
    out = " ".join(out.split()).strip("!！ ")
    return out if len(out) >= 6 else name


WAKEARI = re.compile("訳あり|訳アリ|訳有|わけあり|見切り|アウトレット|処分|切れ端|不揃い|規格外")
CLEARANCE = re.compile(WAKEARI.pattern + "|賞味期限")


def wakeari(item: dict) -> str:
    """SNSで「最安」と書くときに添える注記。訳あり品を普通の商品のように見せない（D40）。"""
    return "（訳あり品）" if WAKEARI.search(item.get("name", "")) else ""


ALWAYS = ["有機|オーガニック", "種セット|飲み比べ|食べ比べ|アソート"]  # どのカテゴリでも、普通の商品とは比べない


def shelf_rows(data: dict) -> list[dict]:
    """ランキングと条件別ページに載せた商品。少量買いページの分は、実例や早見表の量が小さい袋に偏るので入れない。"""
    return [it for rows in [data.get("items") or [], *(v for k, v in data.get("sub", {}).items() if k != "shoryo")] for it in rows]


def kind_of(name: str, kinds: list[str]) -> tuple[str, ...]:
    return tuple(k for k in kinds if re.search(k, name))


def pick_pair(data: dict, kinds: list[str] | None = None) -> tuple[dict, dict] | None:
    """値札は安いのに単価は高い商品（a）と、単価がいちばん安い商品（b）の組。トップの実例に使う。

    極端な例を選ばないよう、a は単価が中央値にいちばん近いものにする。訳あり品などは条件が違うので使わない。
    kinds（種類の言葉）があるカテゴリでは、トマトと野菜のように違う種類どうしを比べない（D40）。
    """
    prices = data.get("all_unit_prices", [])
    pool = [it for it in shelf_rows(data) if not CLEARANCE.search(it.get("name", ""))]
    if len(prices) < 5 or not pool:
        return None
    median = statistics.median(prices)
    groups: dict[tuple, list[dict]] = {}
    for it in pool:
        k = kind_of(it.get("name", ""), kinds or [])
        if k or not kinds:  # 種類が分からない商品は比べない
            groups.setdefault((k, kind_of(it.get("name", ""), ALWAYS)), []).append(it)
    for rows in sorted(groups.values(), key=lambda g: min(x["unit_price"] for x in g)):
        if pair := _pair_in(rows, median):
            return pair
    return None


def _pair_in(pool: list[dict], median: float) -> tuple[dict, dict] | None:
    b = min(pool, key=lambda x: x["unit_price"])
    cheaper_tag = [x for x in pool if x["price"] < b["price"] and x["total"] < b["total"] and x["total"] != 1000  # 1kg・1Lちょうどは値札＝単価になり例にならない
                   and x["unit_price"] >= b["unit_price"] * 1.25]
    if not cheaper_tag:
        return None
    return min(cheaper_tag, key=lambda x: (abs(x["unit_price"] - median), x["price"])), b


def with_pr(text: str) -> str:
    """1行目の終わりに「｜PR」を付ける。折りたたまれても見える位置に置く（D33）。"""
    first, _, rest = text.partition("\n")
    return f"{first}｜PR\n{rest}"


def price_chart(cat: dict, data: dict) -> dict | None:
    """早見表。よく売られている量3つについて、安いほうから4分の1の境目と、中央値を出す。"""
    prices = sorted(data.get("all_unit_prices") or [])
    listed = {i["url"]: i["total"] for i in shelf_rows(data) if i.get("url")}
    sizes = sorted(t for t, n in Counter(listed.values()).most_common(3) if n >= 3)
    fixed = cat.get("chart_sizes")  # ロールや箱は、よくある組み合わせを設定で決めておく
    if len(prices) < 20 or (len(sizes) < 3 and not fixed):
        return None
    low, mid = prices[len(prices) // 4 - 1], statistics.median(prices)
    if fixed:
        sign, _, kinds, word = CHECK_UNITS[cat["unit"]]
        sign, k = kinds[0]
        return {"low": low, "mid": mid, "rows": [
            {"g": a * n * k, "one": a, "count": n, "total": f"{a}{sign}×{n}{word}", "low": int(low * a * n * k / 1000 // 10 * 10), "mid": round(mid * a * n * k / 1000 / 10) * 10}
            for a, n in fixed]}
    return {"low": low, "mid": mid, "rows": [
        {"g": t, "total": fmt_total(t, cat["unit"]), "low": int(low * t / 1000 // 10 * 10), "mid": round(mid * t / 1000 / 10) * 10}
        for t in sizes]}


SEASONS = json.loads((ROOT / "config/seasons.json").read_text(encoding="utf-8"))["seasons"]


def season_of(day: dt.date) -> dict | None:
    """その日の時期。12-26〜01-03 のように年をまたぐものもある。"""
    d = day.strftime("%m-%d")
    for s in SEASONS:
        a, b = s["from"], s["to"]
        if (a <= d <= b) if a <= b else (d >= a or d <= b):
            return s
    return None


def check_data(cat: dict, data: dict) -> dict | None:
    """「その値段、安い？」の判定に使う数字。種類が混ざるカテゴリは、くらべると誤解を招くので出さない。"""
    chart = None if cat.get("mixed") else price_chart(cat, data)
    if not chart:
        return None
    row = chart["rows"][1]
    g = row["g"]
    # 飲み物は「2L×9本」のように1本の量と本数に分けて、最初の値を入れておく
    first = next((b for b in (2000, 900, 500) if cat.get("group") == "drink" and cat["unit"] == "volume" and g % b == 0), g)
    each, count, kinds, word = CHECK_UNITS[cat["unit"]]
    first = [row["one"], row["count"]] if "one" in row else [first, round(g / first)]
    return {"n": cat["name"], "per": UNIT_LABEL[cat["unit"]][1], "l": [each, count], "k": kinds, "w": word, "d": first, "p": sorted(data["all_unit_prices"]),
            "a": int(bool(wakeari(min(data["items"], key=lambda x: x["unit_price"]))))}  # いちばん安い商品が訳あり品か


def check_box(sets: dict[str, dict], up: str, self_page: bool = False) -> str:
    """量と値段を入れると、比べた商品の中での位置が出る欄。JavaScript が動かないときは出さない。"""
    if not sets:
        return ""
    options = "".join(f'<option value="{k}">{e(v["n"])}</option>' for k, v in sets.items())
    cat_field = "" if self_page else f'<label class="chk-cat">商品<select name="cat">{options}</select></label>'
    blob = json.dumps(sets, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return (f'<form class="chk" data-up="{up}"{" data-self=1" if self_page else ""} autocomplete="off" hidden>'
            f'<h2>{"手元の値段を入れてみる" if self_page else "その値段、安い？"}</h2><div class="chk-in">{cat_field}'
            '<div class="chk-size"><label><span class="l1">1個の量</span><input name="amount" inputmode="decimal" enterkeyhint="done"></label>'
            '<select name="unit" aria-label="量の単位"></select></div>'
            '<label><span class="l2">個数</span><input name="count" inputmode="numeric" enterkeyhint="done"></label>'
            '<label class="chk-price">値段（送料込み）<span><input name="price" inputmode="numeric" enterkeyhint="done">円</span></label></div>'
            '<div class="chk-out" aria-live="polite"></div></form>'
            f'<script type="application/json" id="chk-data">{blob}</script><script src="{up}check.js" defer></script>')


def bottles(cat: dict, chart: dict) -> list[str]:
    """飲み物の「18L」を、見慣れた「2L×9本分」でも示す。同じ大きさで全部の量を割り切れるときだけ。"""
    gs = [r["g"] for r in chart["rows"]]
    size = next((b for b in (2000, 500) if cat.get("group") == "drink" and cat["unit"] == "volume" and all(g % b == 0 for g in gs)), None)
    return [f'<small>{fmt_total(size, "volume")}×{g / size:.0f}本分</small>' if size else "" for g in gs]


def chart_table(cat: dict, chart: dict) -> str:
    rows = "".join(f'<tr><th scope="row">{r["total"]}{note}</th><td><b>{r["low"]:,}</b>円</td><td>{r["mid"]:,}円</td></tr>' for r, note in zip(chart["rows"], bottles(cat, chart)))
    return (f'<table class="hayami cat-{cat["slug"]}"><caption class="vh">{e(cat["name"])}の値段の目安</caption><thead><tr><th scope="col">量</th><th scope="col">これ以下は安い</th>'
            f'<th scope="col">中央値</th></tr></thead><tbody>{rows}</tbody></table>')


def quiz(data: dict, day: dt.date, kinds: list[str] | None = None) -> dict | None:
    """「どっちが安い？」の問題。答えがいつも同じ側にならないよう、日ごとに A と B を入れ替える。"""
    pair = pick_pair(data, kinds)
    if not pair:
        return None
    small, big = pair
    ab = {"A": small, "B": big} if day.toordinal() % 2 else {"A": big, "B": small}
    answer = next(k for k, v in ab.items() if v is big)
    return {**ab, "answer": answer, "tag": "A" if answer == "B" else "B"}


def price_cards(cat: dict, pair: tuple[dict, dict]) -> str:
    """トップの主役。同じ2つの商品を「値札」と「単価」で見くらべる棚の値札。切り替えは CSS だけで動く。"""
    a, b = pair
    _, per = UNIT_LABEL[cat["unit"]]

    def card(it: dict, cls: str) -> str:
        img = f'<img src="{e(it["image"])}" alt="" width="112" height="112">' if it.get("image") else ""
        return (f'<li class="pc {cls}" style="--c:{max(len(f'{it["price"]:,}'), len(f'{it["unit_price"]:,.0f}'))}"><span class="pc-img">{img}</span><b class="pc-size">{size_of(it, cat["unit"])}</b>'
                f'<p class="pc-tag"><span>値札</span><b>{it["price"]:,}<small>円</small></b></p>'
                f'<p class="pc-unit"><span>{per}</span><b>{it["unit_price"]:,.0f}<small>円</small></b></p>'
                f'<i class="pc-win" aria-hidden="true">安い</i></li>')

    return (f'<div class="duel"><fieldset class="flip"><legend class="vh">見る数字</legend>'
            '<label><input type="radio" name="see" value="tag"><span>値札で見る</span></label>'
            '<label><input type="radio" name="see" value="unit" checked><span>単価で見る</span></label></fieldset>'
            f'<ul class="pcs">{card(a, "pc-a")}{card(b, "pc-b")}</ul>'
            f'<p class="duel-go"><a href="{cat["slug"]}/">{e(cat["name"])}の安い順を見る</a></p></div>')


def price_code(prices: list[float], low: float, median: float | None, u: str, rows: list[dict] | None = None, low_label: str = "最安") -> str:
    """全商品の単価をバーコードのように並べる。線は1商品ごとの単価で、左ほど安い（目盛りは対数）。rows があれば、その商品だけ濃くする。"""
    if len(prices) < 5 or min(prices) <= 0 or min(prices) == max(prices):
        return ""
    lo, hi = math.log(min(prices)), math.log(max(prices))

    def x(v: float) -> int:
        return round(4 + (math.log(min(max(v, min(prices)), max(prices))) - lo) / (hi - lo) * 992)

    def lines(vals: list[float], top: int = 0) -> str:
        return "".join(f"M{p} {top}V40" for p in sorted({x(v) for v in vals}))

    own = [r["unit_price"] for r in rows or []]
    mid = f'<span class="code-mid" style="--x:{min(max(x(median) / 10, 30), 70):.0f}%">中央値 <b>{median:,.0f}</b>円</span>' if median else ""
    return (f'<figure class="code"><svg viewBox="0 0 1000 40" preserveAspectRatio="none" aria-hidden="true">'
            f'<path class="code-all{" dim" if own else ""}" d="{lines(prices)}"/>' + (f'<path class="code-own" d="{lines(own)}"/>' if own else "")
            + (f'<path class="code-gap" d="M{x(median)} 0V40"/><path class="code-med" d="M{x(median)} 0V40"/>' if median else "") + f'<path class="code-low" d="M{x(low)} 0V40"/></svg>'
            f'<figcaption><span>{low_label} <b>{low:,.0f}</b>円/{u}</span>{mid}<span>最高 <b>{max(prices):,.0f}</b>円</span></figcaption></figure>')


def shelf_columns(n: int) -> int:
    """パソコンでの列数。最後の段がなるべく空かないようにする。"""
    if n <= 5:
        return n
    return min((4, 5), key=lambda c: (-n % c, c))


def badge(price: float, median: float | None) -> str:
    """カテゴリ全体の単価の中央値と比べた割合（データから計算した事実だけを表示）。"""
    if not median or price >= median:
        return ""
    return f'<span class="off">中央値より{(1 - price / median) * 100:.0f}%安い</span>'


def summary_sentence(label: str, items: list[dict], prices: list[float], unit: str, mixed: bool = False) -> str:
    """データから毎日変わる要約文を作る（ページごとに固有の本文になる）。"""
    if not items:
        return ""
    u, per = UNIT_LABEL[unit]
    top = min(items, key=lambda x: x["unit_price"])
    s = (
        f"本日の{e(label)}の最安は<strong>{per}{top['unit_price']:,.0f}円</strong>"
        f"（{e(top['shop'])}・{size_of(top, unit)} {top['price']:,}円）です。"
    )
    if len(prices) >= 5 and not mixed:
        med = statistics.median(prices)
        s += (
            f"比較した{len(prices)}商品の単価の中央値は{med:,.0f}円/{u}で、"
            f"最安の商品は中央値より{(1 - top['unit_price'] / med) * 100:.0f}%安くなっています。"
        )
    return f"<p class=\"summary\">{s}</p>"


def sub_summary(name: str, label: str, items: list[dict], cat_low: float, cat_median: float | None, unit: str) -> str:
    """条件別ページの要約文。載せているのは安い30件までで、その中央値は実際より安く出るため、カテゴリ全体とくらべる。"""
    top = min(items, key=lambda x: x["unit_price"])
    head = summary_sentence(label, items, [], unit)
    if not cat_median:
        return head
    v, per = top["unit_price"], UNIT_LABEL[unit][1]
    if v <= cat_low:
        s = f"{e(name)}全体の中でも、いちばん安い値段です。"
    else:
        diff = round((v / cat_median - 1) * 100)
        mid = "とほぼ同じ" if diff == 0 else f"より{abs(diff)}%{'高い' if diff > 0 else '安い'}"
        s = f"{e(name)}全体の最安（{per}{cat_low:,.0f}円）より{(v / cat_low - 1) * 100:.0f}%高く、全体の中央値（{cat_median:,.0f}円）{mid}値段です。"
    return head.replace("</p>", s + "</p>")


def search_status(items: list[dict], parent: list[dict]) -> str:
    """検索での扱い。thin＝商品が少なすぎる、same＝元のランキングと同じ商品ばかり、ok＝検索に出す。"""
    if len(items) < MIN_ITEMS_FOR_SEARCH:
        return "thin"
    return "same" if {x["code"] for x in items} == {x["code"] for x in parent} else "ok"


SMALL_PATH = "/shoryo/"
SMALL_TITLE = "少量で安い食品・飲み物"


def small_rows(cat: dict, data: dict) -> list[dict]:
    """少量買いページに載せる商品。3件に満たない日は、ページも入口も作らない。"""
    rows = data.get("sub", {}).get("shoryo", []) if cat.get("small") else []
    return rows if len(rows) >= MIN_ITEMS_FOR_PAGE else []


def small_search(cat: dict, data: dict) -> tuple[str, str]:
    """少量買いページの検索での扱いと、本家にするページ（D59）。同じ商品が並ぶ条件別ページがあれば、そちらを本家にする。"""
    rows, path = small_rows(cat, data), f"/{cat['slug']}/"
    status = search_status(rows, data["items"])
    if status != "ok":
        return status, path
    for s in cat.get("subpages", []):
        if not s.get("noindex") and search_status(rows, data["sub"].get(s["slug"], [])) == "same":
            return "same", f"{path}{s['slug']}/"
    return "ok", f"{path}shoryo/"


def small_entry(cat: dict, data: dict) -> str:
    """カテゴリページから少量買いページへの一文。少量の1位が全体の1位と同じ日は、案内する意味がないので出さない。"""
    rows = small_rows(cat, data)
    if not rows or rows[0]["code"] == data["items"][0]["code"]:
        return ""
    top, per = rows[0], UNIT_LABEL[cat["unit"]][1]
    return (f'<p class="small-entry"><a href="shoryo/">1回の支払いを抑えるなら、{e(cat["small"]["label"])}の最安は<b>{top["price"]:,}円</b>'
            f'（{per}{top["unit_price"]:,.0f}円）</a></p>')


def bulk_compare(cat: dict, data: dict) -> str:
    """まとめ買いの最安との差。数字だけを書く。種類が混ざるカテゴリは、違う種類どうしの比較になるので出さない（D40）。"""
    rows = small_rows(cat, data)
    if not rows or cat.get("mixed"):
        return ""
    a, b, per = rows[0], data["items"][0], UNIT_LABEL[cat["unit"]][1]
    more, less = round(a["unit_price"]) - round(b["unit_price"]), b["price"] - a["price"]
    if more <= 0 or less <= 0:
        return ""
    return (f'<p class="bulk">まとめ買いの最安（{"訳あり品、" if wakeari(b) else ""}{size_of(b, cat["unit"])} {b["price"]:,}円、{per}{b["unit_price"]:,.0f}円）と比べると、'
            f'{per}<b>{more:,}円高く</b>、1回の支払いは<b>{less:,}円少なく</b>なります。</p>')


def budget_cards(cat: dict, data: dict) -> str:
    """支払い額の上限ごとの1位。同じ商品が続く上限は、1枚のカードにまとめる。"""
    unit, per = cat["unit"], UNIT_LABEL[cat["unit"]][1]
    groups: list[tuple[list[str], dict]] = []
    for b, it in sorted(data.get("budget", {}).items(), key=lambda x: int(x[0])):
        if groups and groups[-1][1]["code"] == it["code"]:
            groups[-1][0].append(b)
        else:
            groups.append(([b], it))
    if not groups:
        return ""
    cards = []
    for limits, it in groups:
        url = e(it["url"])
        img = f'<img src="{e(it["image"])}" alt="" width="76" height="76">' if it["image"] else ""
        wake = '<b class="wake">訳あり品</b>' if wakeari(it) else ""
        cards.append(f"""<li class="bud">
  <h3>{"・".join(f"{int(b):,}円" for b in limits)}以内</h3>
  <span class="thumb">{img}</span>
  <p class="bud-pay"><b>{it['price']:,}<small>円</small></b><span class="free">送料無料</span></p>
  <p class="bud-size">{pack_of(it, unit)}<span>{per} {it['unit_price']:,.0f}円</span></p>
  <p class="bud-name">{wake}{e(calm_name(it['name'])[:60])}</p>
  <a class="btn" href="{url}" target="_blank" rel="nofollow sponsored noopener">{M['button']}</a>
</li>""")
    return (f'<section class="budget"><h2 class="list-head">1回の支払い額で選ぶ<span>その金額以内で{per}が最安</span></h2>'
            f'<ul style="--cards:{len(cards)}">{"".join(cards)}</ul></section>')


CLAIM_NOTE = "<p>商品名に入っている効き目の言葉は、当サイトで確かめられないため省いています。効能や使い方は、リンク先の商品ページと商品の表示で確かめてください。</p>"
SORT = ('<div class="sort" hidden role="group" aria-label="並べ替え"><button type="button" aria-pressed="true">単価の安い順</button>'
        '<button type="button" data-by="pay" aria-pressed="false">支払いの少ない順</button></div><script src="{up}sort.js" defer></script>')


def video_picks(cats: list[dict], lows: dict, day: dt.date) -> str:
    """トップの「値札の取り調べ」。動画を見て来た人が、その商品の安い順へすぐ進めるようにする（D98）。新しい順に6商品。"""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("skit_plan", ROOT / "scripts/reel/skit.py")
        skit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(skit)
        log = skit.posted()
        seen = {k: v["category"] for k, v in log.items() if k[0] <= day}
        for night, c in zip((False, True), skit.plan(cats, day, skit.load, log)):
            seen.setdefault((day, night), c["slug"])
    except Exception as err:  # 動画の都合でサイトの更新を止めない
        print(f"::warning::動画の商品をトップに出せませんでした: {err}")
        return ""
    rows, used = [], set()
    for (d, night), slug in sorted(seen.items(), reverse=True):
        if slug in used or slug not in lows or len(rows) == 6:
            continue
        used.add(slug)
        c, t = lows[slug]
        rows.append(f'<li><a href="{slug}/"><span class="vp-day">{d.month}/{d.day} {"夜" if night else "昼"}</span><span class="vp-name">{e(c["name"])}{wakeari(t)}</span>'
                    f'<span class="vp-num"><small>{UNIT_LABEL[c["unit"]][1]}</small><b>{t["unit_price"]:,.0f}</b><small>円</small></span></a></li>')
    return (f'<section class="vp" id="douga"><div class="vp-head"><img src="keiji.svg" alt="" width="92" height="140"><div><h2>値札の取り調べ</h2><p>動画の商品を、今日の安い順で見られます。</p></div></div>'
            f'<ul>{"".join(rows)}</ul></section>') if rows else ""


def small_index(groups: list[dict], found: list[tuple[dict, dict]]) -> str:
    """/shoryo/ の本文。売り場ごとに、カテゴリの少量の1位を1行ずつ並べる。"""
    parts = []
    for g in groups:
        lines = "".join(
            f'<li class="cat-{c["slug"]}"><a href="../{c["slug"]}/shoryo/"><span class="si-name">{e(c["name"])}<small>{e(c["small"]["label"])}</small></span>'
            f'<span class="si-pay"><b>{t["price"]:,}</b>円<small>送料無料</small></span>'
            f'<span class="si-size">{pack_of(t, c["unit"])}・{UNIT_LABEL[c["unit"]][1]} {t["unit_price"]:,.0f}円{wakeari(t)}</span></a></li>'
            for c, d in found if c.get("group") == g["slug"] for t in [small_rows(c, d)[0]])
        if lines:
            parts.append(f'<section class="small-index"><h2>{e(g["name"])}</h2><ul>{lines}</ul></section>')
    return (f'<section class="hy-top"><div><nav class="crumb"><a href="../">トップ</a><span>少量で安い</span></nav><h1>{SMALL_TITLE}</h1>'
            f'<p>{M["name"]}の送料無料の商品から、量の少ないものだけを選びました。カテゴリごとに、同じ量あたりの値段がいちばん安い商品の支払い額を載せています。</p></div></section>' + "".join(parts))


def ld_breadcrumb(crumbs: list[tuple[str, str]], base: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, **({"item": base + p} if base else {})}
            for i, (n, p) in enumerate(crumbs, 1)
        ],
    }


def load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def fmt_updated(iso: str | None) -> str | None:
    if not iso:
        return None
    return dt.datetime.fromisoformat(iso).astimezone(JST).strftime("%Y年%m月%d日 %H:%M")


def main() -> None:
    config = load(ROOT / "config/categories.json", {})
    site = dict(config["site"])
    global M
    M = MARKETS[site.get("marketplace", "yahoo")]
    site["base_url"] = os.environ.get("SITE_URL", site.get("base_url", "")).rstrip("/")
    base = site["base_url"]
    history = load(ROOT / "data/history.json", {})

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copy(ROOT / "static/style.css", OUT / "style.css")
    for name in ("check.js", "sort.js", "keiji.svg"):
        shutil.copy(ROOT / "static" / name, OUT / name)
    shutil.copytree(ROOT / "static/fonts", OUT / "fonts")
    shutil.copytree(ROOT / "static/clips", OUT / "clips", ignore=shutil.ignore_patterns("*.json"))  # Threads に渡す動画（D78）
    for name in ("og.png", "icon.png"):
        shutil.copy(ROOT / "static" / name, OUT / name)
    (OUT / ".nojekyll").write_text("")

    def write(path: str, html_text: str, updated: str | None = None, in_sitemap: bool = True) -> None:
        d = OUT / path.strip("/")
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(html_text, encoding="utf-8")
        pages.append(path)
        if in_sitemap:
            # 更新日は、値段を集めた日だけを書く（毎回きょうの日付にすると、検索エンジンに信用されなくなる）
            day = dt.datetime.fromisoformat(updated).astimezone(JST).strftime("%Y-%m-%d") if updated else None
            sitemap_urls.append((path, day))

    servers = load(ROOT / "config/water-servers.json", {})
    show_servers = bool(servers) and (not servers.get("draft") or bool(os.environ.get("DRAFTS")))
    server_link = f'<p class="sv-link"><a href="..{server_page.PATH}">{e(server_page.TITLE)}</a></p>' if show_servers else ""
    global TOC
    TOC = [(g["name"], [(c["name"], f"/{c['slug']}/", c["slug"]) for c in config["categories"] if c.get("group") == g["slug"]])
           for g in site.get("groups", [])]
    TOC = [(name, links) for name, links in TOC if links]
    small_found = [(c, d) for c in config["categories"] if (d := load(ROOT / f"data/items/{c['slug']}.json", {})) and small_rows(c, d)]
    TOC.append(("くらべる・調べる", [("値段の早見表", "/hayami/", "")]
                + ([("少量で安い", SMALL_PATH, "")] if small_found else [])
                + ([("水とサーバーの比較", server_page.PATH, "")] if show_servers else [])
                + [("サイトマップ", "/sitemap/", "")]))
    cards: dict[str, list[str]] = {}
    pages: list[str] = []
    sitemap_urls: list[tuple[str, str | None]] = []
    global NAV
    NAV = [(c["name"], c["slug"]) for c in config["categories"]]
    sitemap_groups = []
    pool_total = 0
    pairs = []
    checks, charts, lows = {}, [], {}
    all_data: list[dict] = []
    for cat in config["categories"]:
        data = load(ROOT / f"data/items/{cat['slug']}.json", {"updated": None, "items": [], "sub": {}})
        items = data["items"]
        u, per = UNIT_LABEL[cat["unit"]]
        all_data.append(data)
        cat_path = f"/{cat['slug']}/"
        theme = cat["slug"]
        all_prices = data.get("all_unit_prices", [])
        median = statistics.median(all_prices) if len(all_prices) >= 5 else None
        # 種類の違う商品が混ざるカテゴリ（大豆とホエイなど）は、全体の中央値との差が誤解を招くので割合を出さない
        badge_median = None if cat.get("mixed") else median

        # 条件別ページ（十分な商品数があるものだけ）
        live_subs = [
            s for s in site.get("rankings", []) + cat.get("subpages", [])
            if len(data.get("sub", {}).get(s["slug"], [])) >= MIN_ITEMS_FOR_PAGE
        ]

        small = small_rows(cat, data)

        checked = check_data(cat, data)
        if checked:
            chart = price_chart(cat, data)
            checks[cat["slug"]] = checked
            charts.append((cat, chart, len(all_prices), data["updated"]))
            check_fold = (f'<details class="fold chk-fold"><summary>その値段、安い？ 早見表で確かめる</summary>'
                          f'<div class="chk-pair">{chart_table(cat, chart)}{check_box({cat["slug"]: checked}, "../", True)}</div></details>')
        else:
            check_fold = ""
        if items and not cat.get("mixed"):
            lows[cat["slug"]] = (cat, items[0])

        def related(up: str) -> str:
            links = "".join(
                f'<li class="cat-{c["slug"]}"><a href="{up}{c["slug"]}/">{e(c["name"])}</a></li>'
                for c in config["categories"] if c is not cat and c.get("group") == cat.get("group")
            )
            # 全カテゴリはフッターにあるので、ここは同じ売り場だけにする
            head = "ほかの" + next((g["name"] for g in site.get("groups", []) if g["slug"] == cat.get("group")), "カテゴリ")
            return f'<nav class="others" aria-label="{e(head)}"><h2>{e(head)}</h2><ul>{links}</ul></nav>' if links else ""

        def tabs(current: str | None) -> str:
            if not live_subs and not small:
                return ""
            up = "../" if current else ""
            out = [f'<a href="{up}"{" aria-current=page" if current is None else ""}>すべて</a>' if current
                   else '<a href="./" aria-current="page">すべて</a>']
            short = [{"slug": "shoryo", "name": f"少量（{cat['small']['label']}）"}] if small else []
            for s in short + live_subs:
                cur = ' aria-current="page"' if s["slug"] == current else ""
                out.append(f'<a href="{up}{s["slug"]}/"{cur}>{e(s["name"])}</a>')
            return f'<nav class="tabs" aria-label="条件で絞り込む">{"".join(out)}</nav>'

        def band(crumb: str, h1: str, rows: list[dict], count: int, low_label: str = "最安", lead: str = "") -> str:
            low = min((x["unit_price"] for x in rows), default=0)
            code = price_code(all_prices, low, None if lead else median, u, rows if low_label != "最安" else None, low_label) if rows else ""
            facts = [(f"線は{len(all_prices):,}商品の単価。白い線がこの{count:,}商品" if low_label != "最安" else f"線は{count:,}商品それぞれの単価。左ほど安い")] if code else []
            if data["updated"]:
                t = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
                facts.append(f"{t.month}/{t.day} {t:%H:%M}更新")
            # 名前だけを大きく見せる。--n は1行に収めるための文字数（半角は0.8字）
            if lead:
                head, rest = h1.removesuffix("の安い順"), "の安い順"
            else:
                head, rest = (h1.partition("の")[0], "の" + h1.partition("の")[2]) if f"の{per}" in h1 else (h1.removesuffix("ランキング"), "ランキング")
            n = sum(.8 if c.isascii() else 1 for c in head)
            return (f'<section class="band"><nav class="crumb">{crumb}</nav>'
                    f'<h1 style="--n:{max(n, 3):.1f}"><span class="h1-name">{e(head)}</span><span class="h1-rest">{e(rest)}</span></h1>'
                    f'{f"""<p class="lead">{lead}</p>""" if lead else ""}{code}<p class="facts-line">{"　".join(facts)}</p></section>')

        def notes(label: str, summary: str, hist: dict, extra: str = "", among: str = "") -> str:
            trend = "".join(x for x in (trend_sentence(hist, u), buy_timing(hist, u) if hist else "") if x)
            mixed_note = (f"{e(cat['name'])}は種類によって値段が大きく違うため、同じ種類どうしで比べてください。" if cat.get("mixed")
                          else f"「中央値より○%安い」は、{among or e(cat['name']) + "全体"}で比較した商品の単価の中央値との比較です。")
            return f"""<section class="trend"><h2>最安単価の推移</h2>{f'<p>{trend}</p>' if trend else ''}{sparkline(hist)}</section>
<details class="fold"><summary>{e(cat['name'])}の選び方</summary><p>{e(cat['guide'])}</p>{CLAIM_NOTE if cat.get("group") in CLAIM_GROUPS else ""}</details>
<details class="fold"><summary>このランキングについて</summary>{summary}{extra}
<p>{M['name']}で販売中の送料無料の商品だけを対象に、商品名から量を読み取って{per}の価格を計算しています。量が読み取れない商品や「選べる」商品は除外しています。商品名・値段・量がすべて同じ商品は、レビュー件数の多い1店だけを載せています。{mixed_note}</p></details>"""

        for s in live_subs:
            sitems = data["sub"][s["slug"]]
            # 「コーヒー豆・粉 コーヒー粉」のように言葉が重なるものは、条件の名前だけにする
            label = s.get("label") or (s["name"] if s.get("own_name") else f"{cat['name']} {s['name']}")
            path = f"{cat_path}{s['slug']}/"
            hist = history.get(f"{cat['slug']}/{s['slug']}", {})
            low = min(x["unit_price"] for x in sitems)
            heading = s.get("heading", "単価の安い順")
            if s.get("sort"):
                title = f"{label}ランキング（{per}の価格つき）【毎日更新】｜{site['name']}"
                h1 = f"{label}ランキング"
            else:
                title = f"{label}の{per}最安ランキング【毎日更新】｜{site['name']}"
                h1 = f"{label}の{per}価格ランキング"
            desc = (
                f"{M['name']}の{label}を{per}の価格つきで比較（{heading}）。この中の最安は{per}{low:,.0f}円。"
                f"送料無料の商品だけを毎日自動更新しています。"
            )
            note = f'<p>{e(s["note"])}</p>' if s.get("note") else ""
            crumb = f'<a href="../../">トップ</a><a href="../">{e(cat["name"])}</a><span>{e(s["name"])}</span>'
            body = f"""
{band(crumb, h1, sitems, len(sitems), "この中の最安")}
{tabs(s['slug'])}
<h2 class="list-head">{e(heading)}<span>棒が短いほど安い</span></h2>
<ol class="items">{item_rows(sitems, cat['unit'], badge_median)}</ol>
{notes(label, sub_summary(cat['name'], label, sitems, min(all_prices), badge_median, cat['unit']), hist, note)}
{related("../../")}
"""
            jsonld = [
                ld_breadcrumb([("トップ", "/"), (cat["name"], cat_path), (s["name"], path)], base),
            ]
            status = "thin" if s.get("noindex") else search_status(sitems, items)
            write(path, layout(site, title, body, path, desc, jsonld, theme,
                               canonical_path=cat_path if status == "same" else None, noindex=status == "thin"),
                  data["updated"], in_sitemap=status == "ok")

        if small:
            limit, top = cat["small"]["label"], small[0]
            label, path = f"{cat['name']}{limit}", f"{cat_path}shoryo/"
            hist = history.get(f"{cat['slug']}/shoryo", {})
            info = data.get("small", {})
            small_median = info.get("median") if info.get("count", 0) >= 5 and not cat.get("mixed") else None
            crumb = f'<a href="../../">トップ</a><a href="../">{e(cat["name"])}</a><span>少量（{e(limit)}）</span>'
            lead = f"{e(limit)}でいちばん安いのは<b>{per}{top['unit_price']:,.0f}円</b>、1回の支払いは<b>{top['price']:,}円</b>です{wakeari(top)}。"
            body = f"""
{band(crumb, f"{cat['name']}（{limit}）の安い順", small, len(small), "この中の最安", lead)}
{tabs("shoryo")}
{budget_cards(cat, data)}
{bulk_compare(cat, data)}
<h2 class="list-head">{e(limit)}を単価の安い順<span>棒が短いほど単価が安い</span></h2>
<ol class="items pay-first">{item_rows(small, cat['unit'], small_median, pay_first=True)}</ol>
{notes(label, summary_sentence(label, small, [], cat['unit']), hist, f"<p>{e(limit)}の商品だけを載せています。「1回の支払い額で選ぶ」だけは、量を区切らずに選んでいます。</p>", f"{e(label)}の中")}
<nav class="others" aria-label="関連ページ"><h2>関連ページ</h2><ul><li><a href="../">{e(cat['name'])}すべて</a></li><li><a href="../..{SMALL_PATH}">{SMALL_TITLE}</a></li></ul></nav>
"""
            status, home = small_search(cat, data)
            write(path, layout(site, f"{label}の安い順ランキング｜1回の支払い額と{per}で比較【毎日更新】｜{site['name']}", body, path,
                               f"{M['name']}の送料無料の{cat['name']}から{limit}だけを選び、1回の支払い額と{per}の値段で比べています。本日の最安は{top['price']:,}円（{per}{top['unit_price']:,.0f}円）。毎日更新。",
                               [ld_breadcrumb([("トップ", "/"), (cat["name"], cat_path), (f"少量（{limit}）", path)], base)], theme,
                               canonical_path=home if status == "same" else None, noindex=status == "thin"),
                  data["updated"], in_sitemap=status == "ok")

        # 実際の検索語（例「洗濯洗剤 安い」）に合わせ、「安い」をタイトルに入れる（D53）
        title = f"{cat['name']}の安い順ランキング｜{per}の値段で比較【毎日更新】｜{site['name']}"
        hist = history.get(cat["slug"], {})
        if items:
            listing = f'<ol class="items">{item_rows(items, cat["unit"], badge_median)}</ol>'
        else:
            listing = '<p class="empty">データを準備中です。次回の自動更新をお待ちください。</p>'
        crumb = f'<a href="../">トップ</a><span>{e(cat["name"])}</span>'
        body = f"""
{band(crumb, f"{cat['name']}の{per}価格ランキング", items, len(all_prices))}
{tabs(None)}
{small_entry(cat, data)}
{check_fold}
{SORT.format(up="../") if len(items) >= 5 else ""}
<h2 class="list-head">単価の安い順<span>棒が短いほど安い</span></h2>
{listing}
{server_link if cat["slug"] == "water" else ""}
{notes(cat['name'], summary_sentence(cat['name'], items, all_prices, cat['unit'], bool(cat.get('mixed'))), hist)}
{related("../")}
"""
        lead = f"いちばん安いのは{per}{items[0]['unit_price']:,.0f}円。" if items else ""
        desc = f"{M['name']}で安い{cat['name']}を、{per}の値段で比較。{lead}送料無料の商品だけを安い順に並べ、毎日更新しています。"
        jsonld = [ld_breadcrumb([("トップ", "/"), (cat["name"], cat_path)], base)]
        write(cat_path, layout(site, title, body, cat_path, desc, jsonld, theme), data["updated"])

        pool_total += data.get("pool_size", 0)
        sitemap_groups.append(
            f'<section class="cat-{cat["slug"]}"><h2><a href="../{cat["slug"]}/">{e(cat["name"])}</a></h2><ul class="sitemap">'
            + "".join(f'<li><a href="../{cat["slug"]}/{x["slug"]}/">{e(x["name"])}</a></li>' for x in live_subs)
            + (f'<li><a href="../{cat["slug"]}/shoryo/">少量（{e(cat["small"]["label"])}）</a></li>' if small else "")
            + (f'<li><a href="..{server_page.PATH}">ウォーターサーバーと比べる</a></li>' if show_servers and cat["slug"] == "water" else "")
            + "</ul></section>"
        )
        if not cat.get("mixed") and (pair := pick_pair(data, cat.get("kinds"))):
            pairs.append((cat, pair))
        top = items[0] if items else None
        if top:
            img = f'<img src="{e(top["image"])}" alt="" loading="{"lazy" if cards else "eager"}" width="120" height="120">' if top["image"] else ""
            cards.setdefault(cat.get("group", ""), []).append(
                f'<li class="cell cat-{cat["slug"]}"><a href="{cat["slug"]}/">'
                f'<span class="cell-name">{e(cat["name"])}</span>'
                f'<span class="cell-img">{img}</span>'
                f'<span class="slot"><span class="slot-label">最安 {per}</span>'
                f'<span class="slot-num">{top["unit_price"]:,.0f}<small>円</small></span></span>'
                f'<span class="cell-note">{"<b class=wake>訳あり品</b>" if wakeari(top) else ""}{e(calm_name(top["name"])[:40])}</span>'
                f'{badge(top["unit_price"], badge_median)}'
                f'</a></li>'
            )
        else:
            cards.setdefault(cat.get("group", ""), []).append(f'<li class="cell cat-{cat["slug"]}"><a href="{cat["slug"]}/"><span class="cell-name">{e(cat["name"])}</span>'
                         f'<span class="cell-note">データを準備中です</span></a></li>')

    stat = f'<p class="lede-facts">{len(config["categories"])}カテゴリ・{pool_total:,}商品を毎朝更新</p>' if pool_total else ""
    groups = [g for g in site.get("groups", []) if cards.get(g["slug"])]
    jump = "".join(f'<a href="#{g["slug"]}">{e(g["name"])}</a>' for g in groups)
    shelves = "".join(
        f'<section class="shelf" id="{g["slug"]}" '
        f'style="--cols:{shelf_columns(len(cards[g["slug"]]))}"><h2>{e(g["name"])}</h2><ul class="catalog">{"".join(cards[g["slug"]])}</ul></section>'
        for g in groups
    )
    # 実例は日替わり（同じ日なら何度作っても同じ）
    hero = price_cards(*pairs[dt.datetime.now(JST).toordinal() % len(pairs)]) if pairs else ""
    season = season_of(dt.datetime.now(JST).date())
    picks = [lows[s] for s in (season or {}).get("slugs", []) if s in lows]
    season_html = (f'<section class="season"><h2>{e(season["label"])}</h2><ul>' + "".join(
        f'<li class="cat-{c["slug"]}"><a href="{c["slug"]}/"><span>{e(c["name"])}{wakeari(t)}</span>'
        f'<b>{t["unit_price"]:,.0f}<small>円/{UNIT_LABEL[c["unit"]][0]}</small></b></a></li>' for c, t in picks) + "</ul></section>") if picks else ""
    picks_html = video_picks(config["categories"], lows, dt.datetime.now(JST).date())
    index_body = f"""
<section class="lede">
  <div class="lede-t"><h1>値札より、<br>単価。</h1>
  <p>送料無料の商品を、同じ量あたりの値段で比べて、安い順に並べます。</p>
  {stat}{'<a class="to-vp" href="#douga">動画で見た商品はこちら</a>' if picks_html else ""}</div>
  {hero}
</section>
{picks_html}
{season_html}
<section class="ask">{check_box(checks, "./")}</section>
<nav class="jump" aria-label="売り場へ移動">{jump}</nav>
<div class="shelves">{shelves}</div>
<ul class="guide"><li><a href="hayami/">値段の早見表（{len(charts)}種類）</a></li>{f'<li><a href="shoryo/">{SMALL_TITLE}</a></li>' if small_found else ""}<li><a href="sitemap/">すべてのランキング一覧</a></li></ul>
"""
    web = {"@context": "https://schema.org", "@type": "WebSite", "name": site["name"],
           **({"url": base + "/", "alternateName": base.split("://")[-1]} if base else {})}
    newest = max((x["updated"] for x in all_data if x["updated"]), default=None)
    write("/", layout(site, f"{site['name']}｜食品・日用品・化粧品を1kg・1Lあたりの値段で比較【毎日更新】", index_body, "/",
                      f"{M['name']}の送料無料の商品を、同じ量あたりの値段で比べて安い順に並べています。お米・水・洗剤・トイレットペーパーなど{len(config['categories'])}種類を毎日更新。", [web]), newest)

    if charts:
        # 日付は、ページを作った日ではなく値段を集めた日
        t = dt.datetime.fromisoformat(max(u for *_, u in charts)).astimezone(JST)
        parts = [(g, [x for x in charts if x[0].get("group") == g["slug"]]) for g in groups]
        parts = [(g, xs) for g, xs in parts if xs]
        left_out = "・".join(c["name"] for c in config["categories"] if c.get("mixed"))
        body = (f'<section class="hy-top"><div><nav class="crumb"><a href="../">トップ</a><span>値段の早見表</span></nav><h1><span class="nb">いくらなら安い？</span> <span class="nb">値段の早見表</span></h1><p>{M["name"]}の送料無料の商品を安い順に並べ、安いほうの4分の1に入る値段を「安い」の目安にしています。中央値は、ちょうどまん中の値段です。</p>'
                f'<p class="muted">{t.month}月{t.day}日に集めた値段で計算しました。</p></div>'
                + check_box(checks, "../") + '</section><nav class="jump" aria-label="売り場へ移動">'
                + "".join(f'<a href="#{g["slug"]}">{e(g["name"])}</a>' for g, _ in parts) + "</nav>"
                + "".join(f'<section class="shelf" id="{g["slug"]}"><h2>{e(g["name"])}</h2><div class="hayami-list">'
                          + "".join(f'<section class="cat-{c["slug"]}"><h3>{e(c["name"])}</h3>{chart_table(c, ch)}'
                                    f'<p><a href="../{c["slug"]}/">{e(c["name"])}の安い順を見る</a>（{n}商品で計算）</p></section>' for c, ch, n, _ in xs)
                          + "</div></section>" for g, xs in parts)
                + (f'<p class="muted hy-note">{e(left_out)}は、種類によって値段が大きく違うため、早見表に載せていません。</p>' if left_out else ""))
        names = "・".join(c["name"] for c, *_ in charts[:5])
        write("/hayami/", layout(site, f"いくらなら安い？ 値段の早見表【毎日更新】｜{site['name']}", body, "/hayami/",
                                 f"{names}など{len(charts)}種類の「これ以下なら安い」の目安を、量ごとの早見表にしました。手元の値段が安いかどうかも計算できます。",
                                 [ld_breadcrumb([("トップ", "/"), ("値段の早見表", "/hayami/")], base)]), max(u for *_, u in charts))

    if small_found:
        write(SMALL_PATH, layout(site, f"{SMALL_TITLE}まとめ｜1回の支払いが少ない最安【毎日更新】｜{site['name']}", small_index(groups, small_found), SMALL_PATH,
                                 f"{'・'.join(c['name'] for c, _ in small_found[:5])}など{len(small_found)}種類の、量が少なくて安い商品をまとめました。{M['name']}の送料無料の商品を、1回の支払い額と同じ量あたりの値段で比べています。毎日更新。",
                                 [ld_breadcrumb([("トップ", "/"), ("少量で安い", SMALL_PATH)], base)]), max(d["updated"] for _, d in small_found))

    # ウォーターサーバーとの比較。draft の間は公開せず、DRAFTS=1 のときだけ作る（見本の確認用）
    water = load(ROOT / "data/items/water.json", {})
    if show_servers and water.get("all_unit_prices"):
        body, desc = server_page.page(servers, water)
        write(server_page.PATH, layout(site, f"{server_page.TITLE}｜{site['name']}", body, server_page.PATH, desc,
              [ld_breadcrumb([("トップ", "/"), ("ミネラルウォーター", "/water/"), ("ウォーターサーバーと比べる", server_page.PATH)], base)],
              "water", noindex=bool(servers.get("draft"))), water["updated"], in_sitemap=not servers.get("draft"))
        if server_page.is_stale(servers, dt.datetime.now(JST).date()):
            print(f"注意: ウォーターサーバーの料金は {servers['checked']} の確認です。公式ページで確かめ直してください")

    a8 = "と、A8.netのアフィリエイト" if show_servers and server_page.has_ads(servers) else ""
    static_pages = {
        "about": (
            "運営者情報・免責事項",
            f"""<h1>運営者情報・免責事項</h1>
<h2>このサイトについて</h2>
<p>{e(site['name'])}は、{M['name']}の商品を単価（1kgあたり・1Lあたり・100mあたりなど）で比較するサイトです。商品情報は{M['api']}から取得し、毎日自動で更新しています。</p>
<h2>広告について</h2>
<p>当サイトは{M['affiliate']}{a8}に参加しています。商品リンクから購入された場合{"や、広告から申し込まれた場合" if a8 else ""}、運営者が報酬を受け取ることがあります。ランキングの順位は単価の計算結果だけで決まり、報酬の額によって変わることはありません。</p>
<h2>免責事項</h2>
<p>単価は商品名から量を自動で読み取って計算しているため、誤りが含まれる可能性があります。価格・在庫・送料・ポイント倍率は更新時点の情報です。購入前に必ず販売ページで内容をご確認ください。当サイトの情報を利用したことで生じた損害について、運営者は責任を負いかねます。</p>""",
        ),
        "privacy": (
            "プライバシーポリシー",
            f"""<h1>プライバシーポリシー</h1>
<p>当サイトは{M['affiliate']}{a8}を利用しています。{M['cookie_note']}{"A8.netの広告でも、株式会社ファンコミュニケーションズによってCookieなどが使用され、申し込みの計測が行われることがあります。" if a8 else ""}</p>
{GA_NOTE if analytics_tag(site) else ""}<p>当サイト自体は、お問い合わせなどで個人情報を収集していません。「その値段、安い？」に入れた値段は、お使いの画面の中だけで計算し、どこにも送りません。</p>""",
        ),
    }
    static_pages["sitemap"] = (
        "サイトマップ（ランキング一覧）",
        "<h1>サイトマップ（ランキング一覧）</h1>" + "".join(sitemap_groups)
        + '<h2>このサイトについて</h2><ul class="sitemap"><li><a href="../about/">運営者情報・免責事項</a></li>'
        '<li><a href="../privacy/">プライバシーポリシー</a></li></ul>',
    )
    for slug, (title, body) in static_pages.items():
        path = f"/{slug}/"
        write(path, layout(site, f"{title}｜{site['name']}", body, path, title))

    if base:
        urls = "".join(f"<url><loc>{e(base + p)}</loc>{f'<lastmod>{day}</lastmod>' if day else ''}</url>" for p, day in sitemap_urls)
        (OUT / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
            encoding="utf-8",
        )
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    print(f"built {len(pages)} pages -> {OUT}")


if __name__ == "__main__":
    main()
