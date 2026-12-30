"""立体の動画（D77）の台本・声・音を作る。まだ見本の段階で、毎日の自動投稿にはつないでいない。

使い方: VV_DIR=... python scripts/reel/world.py pile|cam <カテゴリ> <フォルダ>
先に scripts/reel/world/ で物理計算と画面の組み立てをする（scripts/reel/world/README.md）。
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import skit as sk  # noqa: E402

rb, noise, tone, pop = sk.rb, sk._noise, sk._tone, sk._pop
CREDIT = "VOICEVOX:小夜/SAYO"
YEN, BOTTLE = 1000, 500  # 1,000円ぶんを、500mLのボトルに直して見せる
SITE = ("最安値は、プロフィールの単価ナビで！", "これからも最安値を追求していきます。いいねと、フォローしてね！")


def bottles(unit_price: float) -> int:
    """1Lあたりの値段から、1,000円ぶんが500mLボトル何本か（端数は切り捨て）。"""
    return int(YEN / unit_price * 1000 // BOTTLE)


def line(scene: str, say: str, sub: str = "", who: str = "nar", **k) -> dict:
    return {"scene": scene, "who": who, "voice": who, "say": say, "sub": sub, **k}


def ending() -> list[dict]:
    return [line("site", SITE[0]), line("cta", SITE[1])]


def pile(base: dict, q: dict, out: Path) -> tuple[dict, object]:
    hi, lo = q[q["tag"]]["unit_price"], q[q["answer"]]["unit_price"]
    na, nb = bottles(hi), bottles(lo)
    subprocess.run(["node", str(HERE / "world/sim.mjs"), str(na), str(nb), str(out / "sim.json")], check=True)
    sim = json.loads((out / "sim.json").read_text(encoding="utf-8"))
    say, per, drop = sk.SPOKEN["volume"], base["per"], .5
    end_b = sim["total"] - sim["ta"]
    lines = [line("hook", f"{YEN}円ぶんの{base['name']}。どれだけ違うと思う？", gap=.25),
             line("a", f"まずは、{say}、{round(hi)}円のほう。", f"{per} {round(hi)}円のほう", drop=drop, hold=drop + sim["ta"] - .9),
             line("a2", f"{na}本。", gap=.45),
             line("b", f"次は、{round(lo)}円のほう。", f"{per} {round(lo)}円のほう", drop=drop, hold=drop + end_b - 1.5),
             line("b2", f"{nb}本！", gap=.7),
             line("cmp", f"同じ{YEN}円ぶんで、{nb - na}本も違います。", gap=1.0), *ending()]

    def fx(at: dict) -> list:
        r, res = [], []
        start = lambda i: at["a"]["start"] + drop + sim["spawn"][i] if i < na else at["b"]["start"] + drop + sim["spawn"][i] - sim["ta"]  # noqa: E731
        for i in range(na + nb):  # 数が増えるたびに、少しずつ高くなる音
            k = i if i < na else i - na
            r.append((start(i) + .55, tone([392 * 2 ** (k / 14)], .10, .10, 30)))
        for t, f in sim["hits"]:  # 冒頭は、あふれる場面を先に少しだけ見せる
            if 0 <= (h := (t - sim["ta"] - 1.3) / .85) < at["a"]["start"] - .1:
                r.append((h, noise(.08, .4 * min(1, f / 1300), 55, .35)))
        for t, f in sim["hits"]:  # 物理計算で実際にぶつかった瞬間と強さに合わせる
            g = min(1, f / 1300)
            sec = at["a"]["start"] + drop + t if t < sim["ta"] else at["b"]["start"] + drop + t - sim["ta"]
            if t < sim["ta"] and sec > at["b"]["start"] + drop:
                continue
            res += [(sec, noise(.08, .5 * g, 55, .35)), (sec, tone([150 + 50 * (f % 3), 410 + 37 * (f % 5)], .12, .22 * g, 32, .6))]
        c = at["cmp"]["start"]
        r += [(c + .3, noise(.2, .4, 26, .3)), (c + .3, tone([98, 147], .35, .35, 12)), (c + .55, noise(.2, .5, 26, .3)), (c + .55, tone([131, 196], .35, .35, 12)),
              (c + .85, pop([784, 1047, 1319], .13)), (at["site"]["start"] - .05, pop([659, 988], .10)), (at["cta"]["voice_end"] - 1.0, pop([1047, 1319], .08))]
        t, i, bass = .1, 0, [130.8, 196, 164.8, 196]  # はねる低い伴奏。答えの前に止める
        while t < at["cmp"]["start"] - .3:
            r.append((t, tone([bass[i % 4]], .22, .10, 11)))
            t, i = t + .3, i + 1
        return r + res

    return {**base, "format": "pile", "template": "world/pile.html", "yen": YEN, "sim": sim, "lines": lines,
            "side": {"a": {"price": round(hi), "n": na}, "b": {"price": round(lo), "n": nb}}}, fx


def cam(base: dict, q: dict, out: Path) -> tuple[dict, object]:
    lo, hi = q[q["answer"]], q[q["tag"]]
    a, b, say, per = round(hi["unit_price"]), round(lo["unit_price"]), sk.SPOKEN["volume"], base["per"]
    lines = [line("hook", "深夜の売り場で、値札が、動きました。", who="night", gap=.5),
             line("a", f"{hi['price']}円の値札が、裏返ります。", f"{hi['price']:,}円の値札が、裏返る", who="night", gap=1.5),
             line("a2", f"{say}、{a}円。", f"{per}、{a}円", who="night", gap=.7),
             line("b", f"今度は、{lo['price']}円の値札。", f"今度は、{lo['price']:,}円の値札", who="night", gap=1.5),
             line("b2", f"{say}、{b}円。", f"{per}、{b}円", who="night", gap=.8),
             line("end", "本当に安いのは、こっちでした。", "本当に安いのは、こっち", who="night", gap=1.7), *ending()]
    reel = {**base, "format": "cam", "template": "world/cam.html", "tint": "#6f8f2e", "lines": lines,
            "side": [{"amount": sk.size_of(x, "volume"), "total": x["price"], "price": p, "units": round(x["total"] / 2000)} for x, p in ((hi, a), (lo, b))]}

    def fx(at: dict) -> list:
        m = reel["mark"] = {"torch": .3, "flick": at["hook"]["voice_end"] - 1.2, "a": at["a"]["voice_end"] + .55, "b": at["b"]["voice_end"] + .55,
                            "fall": at["end"]["start"] + .5, "hop": at["end"]["start"] + 1.9}
        stop, r = at["site"]["start"] - .28, []
        r += [(0, noise(stop, .10, 0, .05, .3)), (0, tone([120, 60], stop, .035, 0))]  # 夜の空調と、機械のうなり
        r += [(0, tone([1760], .09, .10, 8)), (.0, noise(.15, .12, 10, .9))]  # 録画が始まる音
        r += [(.35 + d * .07, noise(.03, .13, 90, .5)) for d in range(9)] + [(1.25, noise(.1, .45, 45, .5))]  # 冒頭で値札が動く
        for n in range(7):  # 警備員が遠くを歩く足音
            r.append((.4 + n * .46, noise(.06, .10 - .010 * n, 60, .25)))
        buzz = lambda t, s=.12: (t, [int(v * .8) for v in tone([120, 240, 360, 1320], s, .13, 6)])  # noqa: E731  蛍光灯がまたたく音
        for t0 in (m["flick"], m["a"] - .9, m["b"] - .9):
            r += [buzz(t0 + d) for d in (0, .13, .31, .42)]
        for t0 in (m["a"], m["b"]):
            r += [(t0 - .8 + d * .07, noise(.03, .13, 90, .5)) for d in range(11)]  # 値札がふるえる
            r += [(t0 - .1, tone([55, 82], 1.1, .40, 3.2)), (t0 + .05, noise(.4, .26, 6, .16, .15)), (t0 + .5, noise(.1, .55, 45, .5)), (t0 + .5, tone([210, 530], .1, .25, 40))]
        for n in range(reel["side"][0]["units"]):  # 高いほうのボトルが順に倒れる
            r += [(m["fall"] + n * .09 + .42, noise(.12, .5, 38, .3)), (m["fall"] + n * .09 + .42, tone([125 + 12 * n, 310], .16, .28, 24, .5))]
        for n in range(reel["side"][1]["units"]):  # 安いほうが順にはねる
            r.append((m["hop"] + n * .035 + .38, tone([330 + 22 * n], .09, .10, 34)))
        r += [(stop, noise(.28, .3, 3, .9)), (at["site"]["start"] - .02, pop([659, 988], .10)), (at["cta"]["voice_end"] - 1.0, pop([1047, 1319], .08))]
        return r

    return reel, fx


def main() -> int:
    kind, slug, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    cat = next(c for c in json.loads((rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"] if c["slug"] == slug)
    data = json.loads((rb.ROOT / f"data/items/{slug}.json").read_text(encoding="utf-8"))
    if cat["unit"] != "volume":
        raise SystemExit("いまは飲み物（1Lあたりの商品）だけに対応しています")
    base, q = sk.make_script(cat, data), sk.quiz(data, dt.datetime.now(rb.JST).date(), cat.get("kinds"))
    out.mkdir(parents=True, exist_ok=True)
    reel, fx = {"pile": pile, "cam": cam}[kind]({**base, "credit": CREDIT}, q, out)
    sk.voice(reel, out, fx)
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False), encoding="utf-8")
    print(kind, slug, reel["duration"], [(x["scene"], x["start"], x["voice_end"]) for x in reel["lines"]], reel["side"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
