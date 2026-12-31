"""週に1回の特別回「値札の裁判」（D88）。値札が高い商品が被告になり、単価で無罪になる逆転劇。数字の選び方と部品は skit.py と同じ。

使い方: python scripts/reel/court.py <カテゴリslug> <作業フォルダ> [次の商品のslug]  → node scripts/reel/render.mjs <作業フォルダ>
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("reel_skit", Path(__file__).with_name("skit.py"))
sk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sk)
GAP = {"hook": .2, "accuse": .15, "object": .15, "order": .3, "confess": .45, "reply": .7, "verdict": 1.9, "gag": .9, "tease": .55, "site": .2, "cta": .6}


def make_court(cat: dict, data: dict, day: dt.date, nxt: dict | None = None) -> dict | None:
    r = sk.make_skit(cat, data, day, nxt)
    if not r:
        return None
    s, b = r["side"]["small"], r["side"]["big"]
    name, say = sk.READING.get(cat["name"], cat["name"]), sk.SPOKEN[cat["unit"]]
    rows = [("hook", "judge", f"{b['pay']}円の{name}。高すぎる罪で、裁判にかける。", "高すぎる罪で、裁判にかける。"),
            ("accuse", "small", f"ぼくは、{s['pay']}円！この人、高いです！", "この人、高いです！"),
            ("object", "big", "異議あり！値札だけで、決めないで。", "異議あり！"),
            ("order", "judge", f"静粛に。{say}、いくらだ。", f"{r['per']}、いくらだ。"),
            ("confess", "small", f"えっ…、{s['price']}円、です。", "えっ…"),
            ("reply", "big", f"{sk._spoken_size(b['total'])}で、{say}、{b['price']}円よ！", f"{b['total']}で、この値段よ！"),
            ("verdict", "judge", "判決。無罪！", "無罪！"),
            ("gag", "judge", "なお、被告は、私が、買って帰る。", "被告は、私が、買って帰る。")]
    lines = [{"scene": k, "who": w, "voice": w, "say": t, "sub": sub, "gap": GAP[k]} for k, w, t, sub in rows]
    lines[6] |= {"segs": [["judge", "判決。"], ["judge!", "無罪！"]], "sub0": "判決。"}
    lines += [{**x, "gap": GAP[x["scene"]]} for x in r["lines"] if x["scene"] in ("tease", "site", "cta")]
    return {**r, "format": "court", "template": "court.html", "lines": lines}


def sounds(at: dict) -> list:
    n, tone, pop = sk._noise, sk._tone, sk._pop
    knock = [(0, n(.09, .6, 45, .55)), (0, tone([420, 610], .16, .42, 30, .8)), (0, tone([120], .22, .4, 18, .8))]
    out = [(h + d, w) for h in hits(at) for d, w in knock]
    v = at["verdict"]["cut"]
    out += [(at["object"]["start"] - .02, n(.25, .4, 16, .5)), (at["object"]["start"] - .02, tone([196, 294], .4, .26, 8)),
            (at["confess"]["voice_end"] - .75, tone([233, 277], .5, .16, 5, .35)), (at["reply"]["voice_end"] - 1.0, pop([784, 1047, 1319], .12)),
            (v - .02, n(.3, .4, 14, .5)), *((v + i * .13, tone(f, .9 if i == 3 else .3, .2, 3.2 if i == 3 else 9)) for i, f in enumerate(([392, 523], [392, 523], [392, 523], [523, 659, 784]))),
            (v + .1, n(1.6, .10, 1.6, .5, .3)),  # 傍聴席のざわめき
            (at["gag"]["start"] + .25, n(.14, .5, 34, .3)), (at["gag"]["start"] + .25, tone([180], .14, .35, 26, 1.5)),
            (at["site"]["start"] - .05, pop([659, 988], .10)), (at["cta"]["voice_end"] - 1.0, pop([1047, 1319], .08))]
    if "tease" in at:
        t0 = at["tease"]["start"]
        out += [(t0 - .05, tone([73, 110], 1.1, .4, 3)), (t0 - .05, n(.5, .2, 6, .1, .15))]
    line, t, i = [130.8, 155.6, 196.0, 155.6, 146.8, 174.6, 207.7, 174.6], at["accuse"]["start"], 0  # 重々しい低い伴奏。判決の前に止める
    while t < at["reply"]["voice_end"]:
        if not at["order"]["start"] - .3 < t < at["confess"]["start"]:
            out.append((t, tone([line[i % 8]], .4, .085, 6)))
        t, i = t + .42, i + 1
    return out


def hits(at: dict) -> list[float]:
    """木づちをたたく時刻。絵（court.html）も同じ値で動かす。"""
    return [round(x, 3) for x in (at["hook"]["start"] + .02, at["order"]["start"] - .22, at["order"]["start"] - .02, at["verdict"]["cut"] - .14)]


def main() -> int:
    slug, out = sys.argv[1], Path(sys.argv[2])
    cats = {c["slug"]: c for c in json.loads((sk.rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]}
    reel = make_court(cats[slug], sk.load(cats[slug]), dt.datetime.now(sk.rb.JST).date(), cats.get(sys.argv[3]) if len(sys.argv) > 3 else None)
    if not reel:
        print("::warning::裁判に合う組み合わせがありません")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    sk.voice(reel, out, sounds)
    reel["hits"] = hits({x["scene"]: x for x in reel["lines"]})
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"court: {reel['category']} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
