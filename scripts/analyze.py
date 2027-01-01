"""記録した反応を、SNSごと・型ごとに比べる表にする。数が足りないうちは良し悪しを決めない（D44）。"""
from __future__ import annotations

import datetime as dt
import statistics

NAMES = {"x": "X", "instagram": "Instagram", "threads": "Threads", "tiktok": "TikTok"}
FORMATS = {"ranking": "ランキング", "quiz": "クイズ", "chart": "早見表", "skit": "寸劇", "court": "裁判", "image": "画像"}
ASKS = {"a": "買ってない？", "b": "いくらで買ってる？"}  # ランキングの冒頭の言い方（D57）
VIEW, LIKE, SAVE = ("views", "impressions"), ("likes", "reactions"), ("saved",)
MIN = 3  # 型ごとにこの本数がそろうまで比べない
AGE = 2  # 投稿からこの日数がたった投稿だけを比べる（出したばかりは数字が少ないため）


def _get(row: dict, names: tuple[str, ...]) -> float | None:
    return next((row[n] for n in names if row.get(n) is not None), None)


def latest(log: dict, name: str) -> dict:
    """投稿ごとに、いちばん新しい記録を使う。"""
    out: dict = {}
    for day in sorted(log):
        out |= log[day].get(name, {}).get("posts", {})
    return out


def groups(posts: dict, today: str, by=lambda r: FORMATS.get(r.get("format"), r.get("format") or "その他")) -> dict[str, list[dict]]:
    limit = (dt.date.fromisoformat(today) - dt.timedelta(days=AGE)).isoformat()
    out: dict[str, list[dict]] = {}
    for key, row in posts.items():
        if key[:10] <= limit and _get(row, VIEW) is not None:
            out.setdefault(by(row), []).append(row)
    return out


def verdict(g: dict[str, list[dict]]) -> str:
    ready = {k: statistics.median(_get(r, VIEW) for r in rows) for k, rows in g.items() if len(rows) >= MIN}
    if len(ready) < 2:
        return f"まだ比べられません（{MIN}本以上そろった型が2つ必要。いま{len(ready)}つ）。"
    order = sorted(ready, key=ready.get, reverse=True)
    top, last = order[0], order[-1]
    if ready[top] < 1.5 * max(ready[last], 1):
        return "型による差は、まだはっきりしません。"
    return f"見られている型は「{top}」（中央値 {ready[top]:,.0f}回）、少ない型は「{last}」（{ready[last]:,.0f}回）。本数が少ないので目安です。"


def watched(posts: dict) -> list[str]:
    """動画ごとの「最初の3秒で離れた割合」と平均の再生時間（Instagramだけ取れる。D80）。離れた割合が少ない順。"""
    rows = [(k, r) for k, r in posts.items() if r.get("reels_skip_rate") is not None and r.get("watch_sec") is not None]
    if not rows:
        return []
    out = ["", "| 動画 | 型 | 3秒で離れた割合 | 平均の再生時間 | 見られた回数 | シェア |", "|---|---|---|---|---|---|"]
    for k, r in sorted(rows, key=lambda x: x[1]["reels_skip_rate"]):
        out.append(f"| {k[:10]} | {FORMATS.get(r.get('format'), 'その他')} | {r['reels_skip_rate']:.0f}% | {r['watch_sec']:.1f}秒 | {_get(r, VIEW) or 0:,.0f} | {r.get('shares') or 0:,.0f} |")
    return out + [""]


def tiktok_watched(posts: dict, ig: dict) -> list[str]:
    """TikTokの平均の再生時間を、同じ動画のInstagramと並べる（D82）。0秒はまだ届いていない数字なので出さない。"""
    rows = [(k, r) for k, r in posts.items() if r.get("averageTimeWatched")]
    if not rows:
        return []
    out = ["", "| 動画 | 型 | TikTokの平均再生 | Instagramの平均再生 | TikTokの再生 |", "|---|---|---|---|---|"]
    for k, r in sorted(rows, key=lambda x: -x[1]["averageTimeWatched"]):
        same = next((v["watch_sec"] for n, v in ig.items() if n[:10] == k[:10] and v.get("format") == r.get("format") and v.get("watch_sec")), None)
        out.append(f"| {k[:10]} | {FORMATS.get(r.get('format'), 'その他')} | {r['averageTimeWatched']:.1f}秒 | {'—' if same is None else f'{same:.1f}秒'} | {_get(r, VIEW) or 0:,.0f} |")
    return out + [""]


def clicked(posts: dict) -> list[str]:
    """X の投稿が押された回数（リンク以外も含む）を型ごとに。見た人が動いたかどうかを見る（D82）。"""
    t: dict[str, list[float]] = {}
    for r in posts.values():
        if r.get("clicks") is not None:
            a = t.setdefault(r.get("format") or "その他", [0, 0])
            a[0] += r["clicks"]
            a[1] += _get(r, VIEW) or 0
    if not t:
        return []
    out = ["", "| 型 | 押された回数 | 見られた回数 | 押された割合 |", "|---|---|---|---|"]
    out += [f"| {k} | {c:,.0f} | {v:,.0f} | {f'{c / v * 100:.1f}%' if v else '—'} |" for k, (c, v) in sorted(t.items(), key=lambda x: -x[1][0])]
    return out + [""]


def report(log: dict) -> str:
    today = max(log)
    num = lambda v: "未取得" if v is None else f"{v:,.0f}"  # noqa: E731
    out = [f"# 投稿の反応（{today} 時点・自動作成）", "", f"投稿から{AGE}日以上たったものを型ごとに比べる。数字は公式APIで取れたものだけ（X・TikTok のフォロワーは公開プロフィールの数字）。"]
    for name, label in NAMES.items():
        posts = latest(log, name)
        fans = [(d, log[d][name]["followers"]) for d in sorted(log) if log[d].get(name, {}).get("followers") is not None]
        out += ["", f"## {label}"]
        if fans:
            out.append(f"フォロワー {fans[-1][1]:,}人（{fans[0][0]} は {fans[0][1]:,}人）")
        if not posts:
            out.append("まだ記録がありません。")
            continue
        total = [_get(r, VIEW) for r in posts.values()]
        out.append(f"記録した投稿 {len(posts)}件、いいね合計 {sum(_get(r, LIKE) or 0 for r in posts.values()):,.0f}")
        if all(v is None for v in total):
            out.append("見られた回数は未取得（許可が必要）。")
            continue
        g = groups(posts, today)
        if g:
            out += ["", "| 型 | 本数 | 見られた回数（中央値） | いいね | 保存 |", "|---|---|---|---|---|"]
            for k, rows in sorted(g.items(), key=lambda x: -statistics.median(_get(r, VIEW) for r in x[1])):
                saves = [s for r in rows if (s := _get(r, SAVE)) is not None]
                out.append(f"| {k} | {len(rows)} | {num(statistics.median(_get(r, VIEW) for r in rows))} | "
                           f"{num(sum(_get(r, LIKE) or 0 for r in rows))} | {num(sum(saves) if saves else None)} |")
            out.append("")
        out.append("判断: " + verdict(g))
        out += watched(posts)
        if name == "tiktok":
            out += tiktok_watched(posts, latest(log, "instagram"))
        if name == "x":
            out += clicked(posts)
        if name == "threads" and (n := log[max(d for d in log if name in log[d])][name]).get("profile_views_7d") is not None:
            out.append(f"直近7日: アカウント全体の閲覧（公式の説明ではプロフィール。投稿の閲覧を含むかは未確認） {n['profile_views_7d']:,}回、リンクのクリック {num(n.get('link_clicks_7d'))}回")
        if any(r.get("season") for r in posts.values()):
            t = groups(posts, today, lambda r: "時期に合う商品" if r.get("season") else "ほかの商品")
            out.append("テーマ: " + "、".join(f"{k} {len(v)}本・中央値 {num(statistics.median(_get(r, VIEW) for r in v))}回" for k, v in t.items()) + "。" + verdict(t))
        ask = {k: r for k, r in posts.items() if r.get("ask") in ASKS}
        if ask:
            t = groups(ask, today, lambda r: ASKS[r["ask"]])
            out.append("言い方の検証: " + "、".join(f"「{k}」{len(v)}本・中央値 {num(statistics.median(_get(r, VIEW) for r in v))}回・いいね {num(sum(_get(r, LIKE) or 0 for r in v))}"
                                             for k, v in t.items()) + "。" + verdict(t))
    return "\n".join(out) + "\n"


def settle(p: dict, share: float = .9, watch: float = 72) -> float | None:
    """投稿から何時間で、見られた回数が「72時間後の数」の9割に届いたか。72時間たっていない投稿は None。"""
    at = dt.datetime.fromisoformat(p["at"])
    pts = [((dt.datetime.fromisoformat(t) - at).total_seconds() / 3600, v) for t, v in p["log"]]
    if not pts or pts[-1][0] < watch:
        return None
    goal = next(v for h, v in pts if h >= watch)
    return next(h for h, v in pts if v >= goal * share) if goal else None


def settle_report(timeline: dict) -> str:
    out = ["", "## 見られた回数が落ち着くまで", "投稿から72時間後の回数の9割に届くまでの時間。記録は約4時間ごとなので、その分の幅がある。X・TikTok の数字は Buffer 経由で、実際より遅れて届くことがある。"]
    for name, label in NAMES.items():
        h = [x for p in timeline.get(name, {}).values() if (x := settle(p)) is not None]
        out.append(f"- {label}: " + (f"中央値 {statistics.median(h):.0f}時間（{len(h)}本）" if len(h) >= MIN else f"まだ計算できません（72時間たった投稿が{MIN}本必要。いま{len(h)}本）"))
    return "\n".join(out) + "\n"
