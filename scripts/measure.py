"""自分の投稿の反応（再生・いいね・保存・フォロワー）を毎日記録する。公式APIだけを使う（D42）。

結果は data/metrics.json。取れない数字は書かない（推測で埋めない）。失敗しても投稿には影響しない。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, ROOT  # noqa: E402
import ig_publish  # noqa: E402
import x_publish  # noqa: E402

OUT = ROOT / "data/metrics.json"
IG_METRICS = ("views", "reach", "saved", "shares", "ig_reels_avg_watch_time")


def _posted(name: str) -> dict:
    p = ROOT / f"data/{name}_posted.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def instagram() -> dict:
    if not os.environ.get("IG_ACCESS_TOKEN"):
        return {}
    user = os.environ["IG_USER_ID"].strip()
    out: dict = {"followers": ig_publish._call("GET", user, {"fields": "followers_count"}).get("followers_count"), "posts": {}}
    for key, p in _posted("ig").items():
        try:
            m = ig_publish._call("GET", p["media_id"], {"fields": "like_count,comments_count"})
        except RuntimeError as e:  # 消した投稿など
            print(f"measure: instagram {key} は読めません（{str(e)[:90]}）")
            continue
        row = {"category": p.get("category"), "format": p.get("format") or ("ranking" if "-reel" in key else "image"),
               "likes": m.get("like_count"), "comments": m.get("comments_count")}
        for name in IG_METRICS:
            if name == "ig_reels_avg_watch_time" and "-reel" not in key:
                continue
            try:
                d = ig_publish._call("GET", f"{p['media_id']}/insights", {"metric": name})["data"][0]
                v = d["values"][0]["value"] if d.get("values") else d["total_value"]["value"]
                row["watch_sec" if name.startswith("ig_reels") else name] = round(v / 1000, 1) if name.startswith("ig_reels") else v
            except (RuntimeError, KeyError, IndexError) as e:
                print(f"::warning::instagram {key} {name} を取得できません: {str(e)[:160]}")
                if "permission" in str(e).lower():
                    break
        out["posts"][key] = row
    return out


def buffer_schema() -> None:
    """Buffer が投稿の反応を返せるかを調べる（項目名だけを表示する）。"""
    d = x_publish._gql('{ __type(name: "Post") { fields { name type { name kind ofType { name kind } } } } }')
    m = next(f["type"] for f in d["__type"]["fields"] if f["name"] == "metrics")
    names = {t["name"] for t in (m, m.get("ofType") or {}) if t.get("name")} | {"PostMetric", "PostMetrics"}
    print("measure: metrics の型", json.dumps(m))
    for n in sorted(names):
        t = x_publish._gql(f'{{ __type(name: "{n}") {{ name kind fields {{ name type {{ name kind ofType {{ name }} }} }} }} }}')["__type"]
        if t:
            print("measure:", json.dumps(t))


def main() -> int:
    day = dt.datetime.now(JST).date().isoformat()
    log = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if "--schema" in sys.argv:
        buffer_schema()
    ig = instagram()
    if ig:
        log[day] = {**log.get(day, {}), "instagram": ig}
        OUT.write_text(json.dumps(log, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(ig, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
