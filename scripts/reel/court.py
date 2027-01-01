"""週に1回の特別回「値札の裁判」（D89）。値札が高い商品が被告になり、単価で無罪になる逆転劇。数字の選び方と声は skit.py、絵は world/court.js（立体）。

使い方: python scripts/reel/court.py <カテゴリslug> <作業フォルダ> [声のフォルダ]  → node scripts/reel/render.mjs <作業フォルダ>
        python scripts/reel/court.py --pack <作業フォルダ> <日付>  目で確認した動画を data/special/ に置く（その日の夜の動画になる）
        python scripts/reel/court.py --ready  今日の分が data/special/ にあり、値段も変わっていなければ公開用に置く（daily.sh から呼ぶ）
声のフォルダには act.py が作った <場面>_<番号>.wav を置く。ないときは VOICEVOX で話す。
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import shutil
import struct
import sys
import wave
from pathlib import Path

_spec = importlib.util.spec_from_file_location("reel_skit", Path(__file__).with_name("skit.py"))
sk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sk)
SPECIAL = sk.rb.ROOT / "data/special"
FACE = .06  # 「被告！」のあと、被告の顔に切り替わるまで


def make_court(cat: dict, data: dict, day: dt.date) -> dict | None:
    r = sk.make_skit(cat, data, day)
    if not r:
        return None
    s, b = r["side"]["small"], r["side"]["big"]
    say = sk.SPOKEN[cat["unit"]]

    def line(scene: str, who: str, sub: str, gap: float, *segs: tuple[str, str], **k) -> dict:
        return {"scene": scene, "who": who, "voice": segs[0][0], "say": "".join(x for _, x in segs), "sub": sub, "gap": gap, **({"segs": [list(x) for x in segs]} if len(segs) > 1 else {}), **k}

    lines = [line("hook", "judge", f"{b['pay']:,}円！", .12, ("judge!", "被告！"), ("judge!", f"{b['pay']}円！"), beat=.12),
             line("charge", "judge", "", .4, ("judge!", "罪名は、たかすぎ罪だ！")),
             line("accuse", "small", "そっちの値段は有罪ですよね？", .12, ("small", f"僕は{s['pay']}円だから、そっちの値段は有罪ですよね？")),
             line("object", "big", f"{r['per']}で、比べて！", .2, ("big!", "異議あり！！"), ("big", f"{say}あたりで比べて！"), beat=.15),
             line("confess", "small", "ぼ、ぼく、、", .25, ("small-", f"ぼ、ぼく…、{s['price']}円…"), lead=.75),
             line("reply", "big", f"私は、{b['price']:,}円。", .8, ("big", f"私は、{b['price']}円。"), lead=.75),
             line("verdict", "judge", "", 1.5, ("judge", "判決。"), ("judge!", "無罪！"), beat=.75, sub0="判決。"),
             line("gag", "judge", "私が、買って帰る！", .7, ("judge!", "なお被告は、私が買って帰る！"))]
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


CREDIT = "AI音声（VoxCPM2）・VOICEVOX:小夜/SAYO"


def acted(folder: Path):
    """act.py が作った声を、前後の無音を切って返す。ファイルのないせりふ（案内）は VOICEVOX で話す。"""
    vv = sk.voicevox()

    def say(scene: str, k: int, who: str, text: str) -> list[int]:
        f = folder / f"{scene}_{k}.wav"
        if not f.exists():
            assert who == "nar", f"{f} がありません"
            return vv(scene, k, who, text)
        with wave.open(str(f)) as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, sk.RATE), w.getparams()
            x = struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes()))
        return trim(x)
    return say


def trim(x, pad: float = .04, rest: float = .3) -> list[int]:
    """声の前後の無音を落とし、せりふの中の長い間を rest 秒までに縮めて、切り口を短くなじませる。"""
    n, top = sk.RATE // 100, max(map(abs, x)) or 1
    loud = [i for i in range(0, len(x), n) if max(map(abs, x[i:i + n])) > top * .03]
    a, b = max(0, loud[0] - int(sk.RATE * pad)), min(len(x), loud[-1] + n + int(sk.RATE * pad * 2))
    y, f = [], int(sk.RATE * .008)
    keep = int(sk.RATE * rest / 2)
    for p, q in zip(loud, loud[1:]):  # 間の前半と後半だけ残す（つなぎ目は無音どうし）
        if q - p > keep * 2 + n:
            y += x[a:p + n + keep]
            a = q - keep
    y += x[a:b]
    for i in range(min(f, len(y) // 2)):
        y[i], y[-1 - i] = int(y[i] * i / f), int(y[-1 - i] * i / f)
    return y


def caption(r: dict, sns: str) -> str:
    s, b, tag = r["side"]["small"], r["side"]["big"], r["name"].split()[0].replace("・", "")
    return sk.with_pr(
        f"{b['pay']:,}円の{r['name']}、高すぎて有罪？\n\n値札の取り調べ 特別編「値札の裁判」\n\n"
        f"{s['total']} {s['pay']:,}円 → {r['per']}{s['price']:,}円\n{b['total']} {b['pay']:,}円 → {r['per']}{b['price']:,}円\n\n"
        f"値札が高いほうが、{r['per']}では安い組み合わせでした（{r['date']}時点・Yahoo!ショッピングの送料無料商品）。量が多いので、置き場所と使い切れるかも確かめてください。\n\n"
        "次に裁判にかけてほしい商品を、コメントで教えてください。\n\n"
        f"{sk.rb.ASK}{sk.rb.WHERE[sns]}\n価格は変わるので、購入前に販売ページで確認してください。\n\n"
        f"人と商品はCGです。\n音声：{r['credit']}\n\n#{tag} #節約 #買い物")


def pack(work: Path, day: str) -> int:
    r = json.loads((work / "reel.json").read_text(encoding="utf-8"))
    dt.date.fromisoformat(day)
    SPECIAL.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "reel.mp4", SPECIAL / f"{day}.mp4")
    meta = {"date": day, "category": r["category"], "format": "court", "season": "", "ask": "", "next": "", "side": r["side"],
            "caption": caption(r, "instagram"), "caption_tiktok": caption(r, "tiktok")}
    (SPECIAL / f"{day}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


def ready(day: dt.date) -> int:
    """今日の特別回を公開用に置けたら 0。ない日や、値段が動画と変わった日は 1（daily.sh がいつもの寸劇を作る）。"""
    f = SPECIAL / f"{day}.json"
    if not f.exists():
        return 1
    meta = json.loads(f.read_text(encoding="utf-8"))
    cat = next(c for c in json.loads((sk.rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"] if c["slug"] == meta["category"])
    now = make_court(cat, sk.load(cat), day)
    if not now or now["side"] != meta.pop("side"):
        print("::warning::特別回は、動画の値段が今日の値段と違うため出しません")
        return 1
    base, d = os.environ["SITE_URL"].rstrip("/"), sk.rb.OUT / "ig" / str(day)
    if not base.startswith("https://"):
        raise SystemExit("court: SITE_URL が正しくありません")
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(f.with_suffix(".mp4"), d / "reel.mp4")
    (sk.rb.OUT / "ig/reel.json").write_text(json.dumps({**meta, "video": f"{base}/ig/{day}/reel.mp4"}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"court: {day} の特別回を公開用に置きました")
    return 0


def main() -> int:
    if sys.argv[1] == "--pack":
        return pack(Path(sys.argv[2]), sys.argv[3])
    if sys.argv[1] == "--ready":
        return ready(dt.datetime.now(sk.rb.JST).date())
    slug, out = sys.argv[1], Path(sys.argv[2])
    cats = {c["slug"]: c for c in json.loads((sk.rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]}
    reel = make_court(cats[slug], sk.load(cats[slug]), dt.datetime.now(sk.rb.JST).date())
    if not reel:
        print("::warning::裁判に合う組み合わせがありません")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    act = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    if act:
        reel["credit"] = CREDIT
    sk.voice(reel, out, sounds, acted(act) if act else None)
    reel["mark"] = marks({x["scene"]: x for x in reel["lines"]})
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"court: {reel['category']} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
