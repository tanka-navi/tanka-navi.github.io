"""「ペットボトルとウォーターサーバー、1Lあたりどっちが安い？」のページ。

ペットボトルの値段は毎日のデータから、サーバーの料金は config/water-servers.json（公式ページで確認した金額）から計算する。
順位は1Lあたりの値段だけで決め、広告の有無や報酬では変えない。
"""
from __future__ import annotations

import datetime as dt
import html
import statistics

e = html.escape
PATH = "/water-server/"
TITLE = "ウォーターサーバーとペットボトル、1Lあたりどっちが安い？"
STALE_DAYS = 45


def cost(s: dict, sets: int = 1) -> tuple[int, float, float]:
    """(月額, 量L, 1Lあたり)。sets は最低注文（2本）の何倍を頼むか。レンタル料は量に関係なく1か月分。"""
    yen = s["set_price"] * sets + s["rental"]
    litres = s["bottle_l"] * s["bottles"] * sets
    return yen, litres, yen / litres


def has_ads(conf: dict) -> bool:
    return any(s["ad"] for s in conf.get("servers", []))


def ranked(conf: dict) -> list[dict]:
    return sorted(conf["servers"], key=lambda s: cost(s)[2])


def is_stale(conf: dict, today: dt.date) -> bool:
    return (today - dt.date.fromisoformat(conf["checked"])).days > STALE_DAYS


def pet(water: dict) -> tuple[float, float, int]:
    prices = water["all_unit_prices"]
    return min(prices), statistics.median(prices), len(prices)


def verdict(low: float, mid: float, servers: list[dict]) -> str:
    best = cost(servers[0])[2]
    if mid < best:
        return "水の値段だけなら、ペットボトルのほうが安い"
    if low < best:
        return "安いペットボトルを選べば、ペットボトルのほうが安い"
    return "水の値段だけでも、サーバーのほうが安い"


def page(conf: dict, water: dict) -> tuple[str, str]:
    """(本文, 説明文)"""
    low, mid, n = pet(water)
    servers = ranked(conf)
    best = cost(servers[0])[2]
    heavy = min(conf["servers"], key=lambda s: cost(s, 2)[2])  # たくさん使うと順位が変わることがある
    top = max(max(cost(s)[2] for s in servers), mid)
    day = dt.date.fromisoformat(conf["checked"])

    def row(name: str, note: str, yen: float, cls: str = "") -> str:
        return (f'<div class="vs-row {cls}"><p class="vs-tag"><b>{e(name)}</b>{e(note)}</p>'
                f'<p class="vs-bar" style="--w:{yen / top:.3f}"><span class="vs-num">{yen:,.0f}<small>円</small></span></p></div>')

    bars = (row("ペットボトル", "いちばん安い商品", low, "vs-b") + row("ペットボトル", "中央値", mid, "vs-b")
            + "".join(row(s["name"], f'月{cost(s)[1]:g}L', cost(s)[2]) for s in servers))

    def card(s: dict) -> str:
        yen, litres, per = cost(s)
        yen2, litres2, per2 = cost(s, 2)
        rows = [("月額", f"{yen:,}円（水{litres:g}L" + (f"、サーバー代{s['rental']:,}円込み）" if s["rental"] else "、サーバー代0円）")),
                ("たくさん使うと", f"月{litres2:g}Lで{yen2:,}円、1Lあたり{per2:,.0f}円"),
                ("最低利用期間", s["term"]), ("途中でやめる費用", s["cancel"]), ("初期費用", s["initial"]),
                ("電気代（月）", s["power"]), ("休むとき", s["skip"]), ("送料", s["ship"])]
        table = "".join(f'<div><dt>{k}</dt><dd>{e(v)}</dd></div>' for k, v in rows)
        # 広告コードは A8.net の決まりで1文字も変えない。ないときは出典としての普通のリンク
        go = (f'<div class="sv-ad"><span>広告</span>{s["ad"]}</div>' if s["ad"]
              else f'<a class="btn source" href="{e(s["url"])}" target="_blank" rel="noopener">{e(s["name"])}の公式サイトを見る</a>')
        return (f'<li class="sv" id="{s["id"]}"><h3>{e(s["name"])}</h3><p class="meta">{e(s["plan"])}</p>'
                f'<p class="slot"><span class="slot-label">1Lあたり</span><span class="slot-num">{per:,.0f}<small>円</small></span></p>'
                f'<dl>{table}</dl>{go}</li>')

    sources = "、".join(f'<a class="source" href="{e(s["url"])}" target="_blank" rel="noopener">{e(s["name"])}</a>' for s in servers)
    body = f"""
<section class="band"><nav class="crumb"><a href="../">トップ</a><a href="../water/">ミネラルウォーター</a><span>ウォーターサーバーと比べる</span></nav><h1>{e(TITLE)}</h1>
<dl class="facts sv-facts"><div><dt>ペットボトルの中央値</dt><dd>{mid:,.0f}<small>円/L</small></dd></div><div><dt>サーバーの最安</dt><dd>{best:,.0f}<small>円/L</small></dd></div><div><dt>料金の確認日</dt><dd>{day.month}/{day.day}</dd></div></dl></section>
<section class="sv-top"><h2>{verdict(low, mid, servers)}</h2>
<p>月に24L飲む場合、中央値のペットボトルなら約{mid * 24:,.0f}円。サーバーは、いちばん安い{e(servers[0]["name"])}で月{cost(servers[0])[0]:,}円（{cost(servers[0])[1]:g}L）です。倍の量を使うなら、いちばん安いのは{e(heavy["name"])}で1Lあたり{cost(heavy, 2)[2]:,.0f}円になります。サーバーには、このほかに電気代がかかります。</p>
<div class="versus sv-bars"><p class="vs-head"><b>1Lあたりの値段</b><span>棒が短いほど安い</span></p>{bars}</div>
<p class="sv-note">サーバーは最低注文の2本を毎月頼んだ場合で、水の代金とサーバー代の合計です。電気代、初期費用、地域ごとの送料は入れていません。</p></section>
<section class="sv-fit"><h2>どちらが合う？</h2><div><section><h3>ペットボトル</h3><ul><li>とにかく安く飲みたい</li><li>契約や解約の費用を気にしたくない</li><li>飲む量が月によって変わる</li></ul><p><a href="../water/">水の安い順ランキングを見る</a></p></section>
<section><h3>ウォーターサーバー</h3><ul><li>冷たい水とお湯をすぐに使いたい</li><li>水を毎月決まった量使う</li><li>最低利用期間のあいだ、続けられる</li></ul></section></div></section>
<h2 class="list-head">サーバー{len(servers)}社の料金と条件<span>1Lあたりの安い順</span></h2>
<ol class="sv-list">{"".join(card(s) for s in servers)}</ol>
<details class="fold"><summary>この比較について</summary><p>ペットボトルは、Yahoo!ショッピングの送料無料の{n}商品の値段から毎日計算しています。サーバーの料金は、{day.year}年{day.month}月{day.day}日に各社の公式ページで確認した税込の金額です。期間限定のキャンペーンや、子育て家庭だけの割引は入れていません。</p>
<p>電気代は各社が公表している金額で、計算の条件がそろっていないため、順位には使っていません。載せているのは4社で、すべてのサーバーではありません。順位は1Lあたりの値段だけで決めています。料金は変わることがあるので、申し込む前に公式サイトで確かめてください。</p>
<p>料金の出典（各社の公式ページ）：{sources}</p></details>
"""
    desc = f"水1Lあたりの値段は、ペットボトルの中央値が{mid:,.0f}円、ウォーターサーバーは最安で{best:,.0f}円。4社の月額・最低利用期間・途中でやめる費用も公式の料金で比べました。"
    return body, desc
