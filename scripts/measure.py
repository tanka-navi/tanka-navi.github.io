"""自分の投稿の反応（再生・いいね・保存・フォロワー）を毎日記録し、分析の表を作る。公式APIだけを使う（D42, D44）。

結果は data/metrics.json と docs/analysis.md。取れない数字は書かない（推測で埋めない）。失敗しても投稿には影響しない。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, ROOT  # noqa: E402
import analyze  # noqa: E402
import ig_publish  # noqa: E402
import threads_publish  # noqa: E402
import x_publish  # noqa: E402

OUT = ROOT / "data/metrics.json"
TIMELINE = ROOT / "data/timeline.json"  # {SNS: {投稿: {"at": 投稿時刻, "log": [[記録時刻, 見られた回数], ...]}}}
IG_METRICS = ("views", "reach", "saved", "shares", "ig_reels_avg_watch_time", "reels_skip_rate")


def _posted(name: str, days: int) -> dict:
    p = ROOT / f"data/{name}_posted.json"
    since = (dt.datetime.now(JST).date() - dt.timedelta(days=days)).isoformat()
    return {k: v for k, v in (json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}).items() if k[:10] >= since}


def _denied(e: Exception) -> bool:
    return "permission" in str(e).lower()


def _insight(path: str, params: dict) -> dict:
    """数字を読むときだけ、読み取り用のキー（IG_INSIGHTS_TOKEN）があればそちらを使う。投稿用のキーには触らない（D80）。"""
    token, keep = os.environ.get("IG_INSIGHTS_TOKEN", "").strip(), os.environ["IG_ACCESS_TOKEN"]
    os.environ["IG_ACCESS_TOKEN"] = token or keep
    try:
        return ig_publish._call("GET", path, params)
    finally:
        os.environ["IG_ACCESS_TOKEN"] = keep


def instagram() -> dict:
    if not os.environ.get("IG_ACCESS_TOKEN"):
        return {}
    call = ig_publish._call
    out: dict = {"followers": call("GET", os.environ["IG_USER_ID"].strip(), {"fields": "followers_count"}).get("followers_count"), "posts": {}}
    allowed = True
    for key, p in _posted("ig", 30).items():
        try:
            m = call("GET", p["media_id"], {"fields": "like_count,comments_count"})
        except RuntimeError as e:  # 消した投稿など
            print(f"measure: instagram {key} は読めません（{str(e)[:90]}）")
            continue
        reel = "-reel" in key
        row = {"category": p.get("category"), "format": p.get("format") or ("ranking" if reel else "image"),
               "likes": m.get("like_count"), "comments": m.get("comments_count"), "season": p.get("season"), "ask": p.get("ask")}
        for name in IG_METRICS if allowed else ():
            if "reels" in name and not reel:
                continue
            try:
                d = _insight(f"{p['media_id']}/insights", {"metric": name})["data"][0]
                v = d["values"][0]["value"] if d.get("values") else d["total_value"]["value"]
                row["watch_sec" if name.startswith("ig_reels") else name] = round(v / 1000, 1) if name.startswith("ig_reels") else v
            except (RuntimeError, KeyError, IndexError) as e:
                print(f"::warning::instagram {name} を取得できません: {str(e)[:160]}")
                if _denied(e):
                    allowed = False
                    break
        out["posts"][key] = row
    return out


def threads() -> dict:
    if not os.environ.get("THREADS_ACCESS_TOKEN"):
        return {}
    call, out = threads_publish._call, {"posts": {}}
    try:
        out["followers"] = call("GET", "me/threads_insights", {"metric": "followers_count"})["data"][0]["total_value"]["value"]
    except (RuntimeError, KeyError, IndexError) as e:
        print(f"::warning::threads フォロワー数を取得できません: {str(e)[:220]}")
    now = dt.datetime.now(JST)
    span = {"since": int((now - dt.timedelta(days=7)).timestamp()), "until": int(now.timestamp())}
    for metric, name in (("views", "profile_views_7d"), ("clicks", "link_clicks_7d")):  # アカウント全体の直近7日（D82）
        try:
            rows = call("GET", "me/threads_insights", {"metric": metric, **span})["data"]
            out[name] = sum(v["value"] for r in rows for v in r.get("values") or r.get("link_total_values") or [r.get("total_value") or {"value": 0}])
        except (RuntimeError, KeyError, TypeError) as e:
            print(f"::warning::threads {metric} を取得できません: {str(e)[:220]}")
    for key, p in _posted("threads", 30).items():
        try:
            rows = call("GET", f"{p['media_id']}/insights", {"metric": "views,likes,replies,reposts,quotes,shares"})["data"]
        except RuntimeError as e:
            print(f"::warning::threads {key} を取得できません: {str(e)[:220]}")
            if _denied(e):
                break
            continue
        out["posts"][key] = {"category": p.get("category"), "format": kind(p.get("format")),
                             **{r["name"]: r["values"][0]["value"] for r in rows if r.get("values")}}
    return out if len(out) > 1 or out["posts"] else {}


def buffer_posts(name: str) -> dict:
    """Buffer が持っている投稿ごとの反応。1回の問い合わせにまとめる（無料枠は30日で約3,000回）。"""
    todo = {k: p for k, p in _posted(name, 8).items() if p.get("buffer_post_id")}

    def ask(part: dict) -> dict:
        ids = {f"p{i}": k for i, k in enumerate(part)}
        d = x_publish._gql("{ " + " ".join(
            f'{a}: post(input: {{ id: {json.dumps(part[k]["buffer_post_id"])} }}) {{ metrics {{ type value }} }}' for a, k in ids.items()) + " }")
        return {k: d.get(a) or {} for a, k in ids.items()}

    if not todo:
        return {}
    try:
        got = ask(todo)
    except RuntimeError:  # 消した投稿があると全体が失敗するので、分けて聞き直す
        got = {}
        for k, p in todo.items():
            try:
                got |= ask({k: p})
            except RuntimeError as e:
                print(f"measure: {name} {k} は読めません（{str(e)[:90]}）")
    posts = {}
    for k, g in got.items():
        if g.get("metrics"):
            f = todo[k].get("format")
            posts[k] = {"category": todo[k].get("category"), "format": kind(f) if name == "x" else f, "season": todo[k].get("season"), "ask": todo[k].get("ask"),
                        **{m["type"]: m["value"] for m in g["metrics"]}}
    return {"posts": posts} if posts else {}


KINDS = (("動画：", "動画"), ("言えないのに", "即答"), ("だったか言えます", "即答"), ("多く払ってるかも", "値段の差"), ("より多く払ってる人", "高いほうの半分"), ("値札だけで選んで", "値札の逆転"), ("得した気に", "値札の逆転"), ("節約だと思って", "どっち派"),
         ("だれが決めました", "思い"), ("最安の2倍で", "調べた結果"), ("カゴに入れた？", "早見表"), ("もうやめません", "早見表"), ("なんとなくで", "早見表"),  # ここまで D99 の言い方
         ("調べたら", "調べた結果"), ("どっち", "クイズ"), ("安い順", "安い順"), ("いくらなら安い", "早見表"), ("買ってますか", "問いかけ"), ("バラバラ", "説明"),
         ("目安", "目安メモ"), ("より安く買えて", "判定"), ("安いと思って", "体験"), ("円と", "2つの値段"))


def kind(first: str | None) -> str:
    """X・Threads の型。1行目の言い回しから分ける（商品が変わっても同じ型と数えるため）。"""
    return next((k for w, k in KINDS if w in (first or "")), "その他")


def track(timeline: dict, row: dict, posted: dict, now: str) -> dict:
    """見られた回数の伸び方。前回から変わらないときも「変わらない」と分かるよう、最後の記録の時刻だけ進める。"""
    for name, got in row.items():
        for key, p in got.get("posts", {}).items():
            at, v = posted.get(name, {}).get(key, {}).get("at"), analyze._get(p, analyze.VIEW)
            if not at or v is None:  # 投稿時刻を残し始める前の投稿は数えない
                continue
            log = timeline.setdefault(name, {}).setdefault(key, {"at": at, "log": []})["log"]
            if len(log) > 1 and log[-1][1] == log[-2][1] == v:
                log[-1][0] = now
            else:
                log.append([now, v])
    return timeline


def merge(old: dict, row: dict) -> dict:
    """SNSごとに重ねる。別に記録したフォロワー数（--fans）を、4時間ごとの記録で消さないため。"""
    return {**old, **{n: {**old.get(n, {}), **got} for n, got in row.items()}}


def fans(args: list[str]) -> dict:
    """「x=5 tiktok=45」を記録の形にする。Buffer では取れないため、毎日の分析で公開プロフィールの数字を入れる（D95）。"""
    got = {n: {"followers": int(v)} for n, v in (a.split("=") for a in args)}
    if not got or set(got) - {"x", "tiktok"}:
        raise SystemExit("使い方: python scripts/measure.py --fans x=5 tiktok=45")
    return got


def main() -> int:
    day = dt.datetime.now(JST).date().isoformat()
    log = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if "--fans" in sys.argv:
        log[day] = merge(log.get(day, {}), fans(sys.argv[sys.argv.index("--fans") + 1:]))
        OUT.write_text(json.dumps(log, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        timeline = json.loads(TIMELINE.read_text(encoding="utf-8")) if TIMELINE.exists() else {}
        (ROOT / "docs/analysis.md").write_text(analyze.report(log) + analyze.settle_report(timeline), encoding="utf-8")
        return 0
    jobs = {"instagram": instagram, "threads": threads}
    if os.environ.get("BUFFER_API_KEY"):
        jobs |= {"tiktok": lambda: buffer_posts("tiktok"), "x": lambda: buffer_posts("x")}
    row = {}
    for name, job in jobs.items():
        try:  # 1つのSNSが失敗しても、ほかは記録する
            if got := job():
                row[name] = got
        except (RuntimeError, OSError) as e:
            print(f"::warning::{name} の記録に失敗しました: {str(e)[:200]}")
    if not row:
        return 1
    log[day] = merge(log.get(day, {}), row)
    OUT.write_text(json.dumps(log, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    timeline = json.loads(TIMELINE.read_text(encoding="utf-8")) if TIMELINE.exists() else {}
    posted = {n: _posted("ig" if n == "instagram" else n, 30) for n in row}  # Instagram の投稿記録だけ ig_posted.json
    timeline = track(timeline, row, posted, dt.datetime.now(JST).isoformat(timespec="minutes"))
    TIMELINE.write_text(json.dumps(timeline, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    text = analyze.report(log) + analyze.settle_report(timeline)
    (ROOT / "docs/analysis.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
