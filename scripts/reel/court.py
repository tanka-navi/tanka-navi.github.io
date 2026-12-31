"""週に1回の特別回「値札の裁判」（D88）。値札が高い商品が被告になり、単価で無罪になる逆転劇。数字の選び方と声は skit.py、絵は world/court.js（立体）。

使い方: python scripts/reel/court.py <カテゴリslug> <作業フォルダ>  → node scripts/reel/render.mjs <作業フォルダ>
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
FACE = .06  # 「被告！」のあと、被告の顔に切り替わるまで


def make_court(cat: dict, data: dict, day: dt.date) -> dict | None:
    r = sk.make_skit(cat, data, day)
    if not r:
        return None
    s, b = r["side"]["small"], r["side"]["big"]
    name, say = sk.READING.get(cat["name"], cat["name"]), sk.SPOKEN[cat["unit"]]

    def line(scene: str, who: str, sub: str, gap: float, *segs: tuple[str, str], **k) -> dict:
        return {"scene": scene, "who": who, "voice": segs[0][0], "say": "".join(x for _, x in segs), "sub": sub, "gap": gap, **({"segs": [list(x) for x in segs]} if len(segs) > 1 else {}), **k}

    lines = [line("hook", "judge", f"{b['pay']:,}円の、{r['name']}！", .12, ("judge!", "被告！"), ("judge!", f"{b['pay']}円の、{name}！"), beat=.2),
             line("charge", "judge", "", .4, ("judge!", "罪名。高すぎ罪！")),
             line("accuse", "small", "有罪ですよね！？", .15, ("small", f"ぼくは、{s['pay']}円！有罪ですよね！？")),
             line("object", "big", f"{r['per']}で、比べて！", .2, ("big", "異議あり！"), ("big", f"{say}あたりで、比べて！"), beat=.18),
             line("confess", "small", "えっ…", .25, ("small", f"えっ…、{s['price']}円…"), lead=.75),
             line("reply", "big", f"私は、{b['price']:,}円。", .8, ("big", f"私は、{b['price']}円。"), lead=.75),
             line("verdict", "judge", "", 1.5, ("judge", "判決。"), ("judge!", "無罪！"), beat=.75, sub0="判決。"),
             line("gag", "judge", "私が、買って帰る。", .7, ("judge", "なお、被告は、私が、買って帰る。"))]
    lines += [{**x, "gap": {"site": .2, "cta": .6}[x["scene"]]} for x in r["lines"] if x["scene"] in ("site", "cta")]
    return {**r, "format": "court", "template": "world/court.html", "lines": lines}


def marks(at: dict) -> dict:
    """木づち・数字・文字が落ちる時刻。絵（world/court.js）と音で同じ値を使う。"""
    v = at["verdict"]["cut"]
    return {"face": round(at["hook"]["cut"] - FACE, 3), "hits": [round(x, 3) for x in (.1, at["charge"]["voice_end"] + .06, v - .12)],
            "s1": round(at["confess"]["start"] + .32, 3), "s2": round(at["reply"]["start"] + .32, 3), "sv": round(v + .12, 3)}


def sounds(at: dict) -> list:
    n, tone, pop, m, out = sk._noise, sk._tone, sk._pop, marks(at), []
    for h in m["hits"]:
        out += [(h, n(.09, .7, 45, .55)), (h, tone([420, 610], .16, .46, 30, .8)), (h, tone([110], .3, .5, 14, .8)), (h, n(.5, .12, 7, .12))]
    for h, g in ((m["s1"], .75), (m["s2"], 1), (m["sv"], .9)):  # 重い物が落ちる音
        out += [(h - .28, n(.28, .16 * g, .5, .5, .26)), (h, n(.35, .85 * g, 13, .22)), (h, tone([52, 78], .7, .85 * g, 6, .9)), (h, n(.05, .6 * g, 60, .8))]
    f = m["face"]
    out += [(f, n(.05, .55, 70, .4)), (f, tone([62, 93], .9, .3, 3.5)),  # スポットライトの音
            (at["object"]["start"] - .02, n(.25, .4, 16, .5)), (at["object"]["start"] - .02, tone([196, 294, 392], .45, .22, 7)),
            (m["s2"] + .06, pop([784, 1047, 1319, 1568], .13))]
    v = at["verdict"]["start"]
    t = at["reply"]["voice_end"] + .25
    while t < m["hits"][2] - .12:  # 判決を待つ小太鼓
        out.append((t, n(.045, .12 + .1 * c01((t - v) / 1.5), 60, .5)))
        t += .055
    out += [((m["sv"] + .15) + i * .12, tone(f, .9 if i == 3 else .3, .19, 3 if i == 3 else 9)) for i, f in enumerate(([392, 523], [392, 523], [392, 523], [523, 659, 784]))]
    out += [(m["sv"] + .2, n(1.5, .10, 1.7, .5, .3)), (at["gag"]["start"] + .2, pop([523, 659], .1)),
            (at["site"]["start"] - .05, pop([659, 988], .10)), (at["cta"]["voice_end"] - 1.0, pop([1047, 1319], .08))]
    bass, t, i = [65.4, 65.4, 77.8, 65.4, 73.4, 65.4, 77.8, 61.7], at["charge"]["start"], 0  # 低くきざむ伴奏。数字が落ちる直前に止める
    while t < at["confess"]["start"] - .05:
        out += [(t, tone([bass[i % 8], bass[i % 8] * 2], .22, .16, 11)), (t, n(.03, .05, 80, .7))]
        t, i = t + .27, i + 1
    return out


def c01(x: float) -> float:
    return max(0.0, min(1.0, x))


def main() -> int:
    slug, out = sys.argv[1], Path(sys.argv[2])
    cats = {c["slug"]: c for c in json.loads((sk.rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]}
    reel = make_court(cats[slug], sk.load(cats[slug]), dt.datetime.now(sk.rb.JST).date())
    if not reel:
        print("::warning::裁判に合う組み合わせがありません")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    sk.voice(reel, out, sounds)
    reel["mark"] = marks({x["scene"]: x for x in reel["lines"]})
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"court: {reel['category']} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
