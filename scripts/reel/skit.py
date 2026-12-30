"""寸劇の動画「値札の取り調べ」の台本・音声を作る（D72）。人も商品も自作のイラスト（skit.html）で、声の大きさに口の動きを合わせる。

使い方: python scripts/reel/skit.py <カテゴリslug|--daily> <作業フォルダ>  → 続けて node scripts/reel/render.mjs <作業フォルダ> → --publish <作業フォルダ> で site/ig/ に置く（毎日、昼の2本目。D73）
数字は実データの「どっちが安い？」の組（値札は安いが単価は高い商品と、その逆）。実在の店名・商品名・商品写真は出さない。
商品写真を使わない理由: Yahoo!ショッピングのアフィリエイトガイドライン第5が、切り取り・合成・加工と、リンクなしの掲載を認めていないため。
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import struct
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:] = [str(HERE.parent)] + [p for p in sys.path if Path(p or ".").resolve() != HERE]  # scripts/build.py と同じ名前なので、場所を指定して読む
_spec = importlib.util.spec_from_file_location("reel_build", HERE / "build.py")
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)
RATE, READING, SPOKEN, make_script, quiz, size_of = rb.RATE, rb.READING, rb.SPOKEN, rb.make_script, rb.quiz, rb.size_of
with_pr = rb.with_pr
_pop, _samples, _spoken_size, fix_accent = rb._pop, rb._samples, rb._spoken_size, rb.fix_accent

# 声はどれも 15.vvm の中。青山龍星は「個人」の利用なら、クレジットを書けば商用でも使える（音声モデル利用規約）
VOICES = {"det": (82, "青山龍星", 1.42), "det!": (81, "青山龍星", 1.3), "small": (76, "ずんだもん", 1.5), "big": (80, "もち子さん", 1.6), "nar": (46, "小夜/SAYO", 1.5)}
CREDIT = "VOICEVOX:青山龍星・VOICEVOX:ずんだもん・VOICEVOX:もち子さん・VOICEVOX:小夜/SAYO"
GAP = {"hook": .15, "deny": .15, "press": .35, "confess": .6, "next": .2, "reply": .6, "twist": 1.3, "site": .3, "cta": 1.0}
ENV_FPS = 30


START = dt.date(2026, 12, 30)  # 第1回
# 毎回同じに聞こえないよう、言い方を日ごとに変える（組み合わせで24通り）。{pay} {name} {say} {p} は実データが入る
HOOK = ("{pay}円の{name}。お前、本当に安いのか？", "{pay}円の{name}。なぜ呼ばれたか、わかるな？", "{pay}円の{name}。安いふりを、してないか？")
DENY = ("安いですよ！値札を見て！", "え、値札、安いでしょ？", "ぼ、ぼくは、安いです！", "そんな！値札どおりですよ！")
PRESS = ("値札はいい。{say}、いくらだ。", "ごまかすな。{say}、いくらだ。")
CONFESS = ("うう…、{p}円、です。", "{p}円、です。ごめんなさい！")
TWIST = ("安いのは、お前かー！", "お前のほうが、安いのかー！")
# 取り調べを受ける商品の絵。中身の色も商品に合わせる
SHAPE = {"cat-litter": "bag", "toilet-double": "roll", "toilet-single": "roll", "tissue": "tissue", "detergent": "bag"}
TINT = {"tea": "#c9c25a", "vegetable-juice": "#e8694a", "olive-oil": "#d8c33c", "dish-soap": "#9fd88a", "hand-soap": "#f3b8c4", "body-soap": "#f3cfa6", "softener": "#cdb6e6",
        "coffee": "#a9744f", "rice": "#f3ecd8", "pasta": "#f0c75a", "chicken": "#f4b9ae", "oatmeal": "#e3c79a", "nuts": "#d9a066", "honey": "#f2b632", "protein": "#b9a4dc",
        "detergent": "#9ec3ee", "garbage-bag": "#c3cad0", "dog-food": "#e0a878", "cat-food": "#dba6d6", "cat-litter": "#b9cbdc"}


def pick(cats: list[dict], day: dt.date, load) -> tuple[dict, dict] | None:
    """寸劇に出す商品。夜の動画の前後2日と、直近10回の寸劇と同じ商品は出さない。"""
    used: list[str] = []
    chosen = None
    for n in range((day - START).days + 1):
        d = START + dt.timedelta(days=n)
        night = {c["slug"] for k in range(-2, 3) if (c := rb.pick_reel_category(cats, d + dt.timedelta(days=k)))}
        pool = [c for c in rb.active(cats, d) if c["slug"] not in used[-10:] and c["slug"] not in night]
        order = sorted(pool, key=lambda c: (used.count(c["slug"]), (d.toordinal() * 7 + sum(map(ord, c["slug"])) * 13) % 101, c["slug"]))
        if d < day:  # 過去の回は、その日のデータがないので順番だけたどる
            used.append(order[0]["slug"])
            continue
        chosen = next(((c, r) for c in order if (x := load(c)) and (r := make_skit(c, x, d))), None)
    return chosen


def make_skit(cat: dict, data: dict, day: dt.date) -> dict | None:
    base, q = make_script(cat, data), quiz(data, day, cat.get("kinds"))
    if not base or not q:
        return None
    side = {k: {"pay": q[x]["price"], "total": size_of(q[x], cat["unit"]), "price": round(q[x]["unit_price"])}
            for k, x in (("small", q["tag"]), ("big", q["answer"]))}
    if side["small"]["pay"] >= side["big"]["pay"] or side["small"]["price"] <= side["big"]["price"]:
        return None
    s, b, say, per = side["small"], side["big"], SPOKEN[cat["unit"]], base["per"]
    name, show, n = READING.get(cat["name"], cat["name"]), cat["name"].replace("豆・粉", ""), max(0, (day - START).days)
    use = lambda options: options[n % len(options)]  # noqa: E731
    lines = []

    def add(scene: str, who: str, text: str, screen: str | None = None) -> None:
        """読み上げと字幕を、同じ文から作る（言っていることと画面がずれないように）。"""
        spoken = text.format(pay=(b if scene == "next" else s)["pay"], name=name, say=say, p=s["price"])
        sub = screen if screen is not None else text.format(pay=f"{(b if scene == 'next' else s)['pay']:,}", name=show, say=per, p=f"{s['price']:,}")
        lines.append({"scene": scene, "who": who.rstrip("!"), "voice": who, "say": spoken, "sub": sub})

    br = lambda t: re.sub(r"([。！])(?=.)", r"\1\n", t, count=1)  # noqa: E731  字幕は最初の文で改行
    add("hook", "det", use(HOOK)); add("deny", "small", use(DENY)); add("press", "det", use(PRESS)); add("confess", "small", CONFESS[n // 2 % 2])
    add("next", "det", "次。{pay}円？お前は高いな。")
    add("reply", "big", f"いえ、{_spoken_size(b['total'])}で、{say}、{b['price']}円です。", f"いえ、{b['total']}で\n{per} {b['price']:,}円です。")
    add("twist", "det!", TWIST[n // 3 % 2])
    for ln in lines:  # 字幕は2行まで（3行だと下の日付と声の表記に重なる）
        if ln["scene"] == "next":
            ln["sub"] = ln["sub"].replace("円？", "円？\n")
        elif "\n" not in ln["sub"]:
            ln["sub"] = br(ln["sub"])
    add("site", "nar", "いまの最安値は、プロフィールの単価ナビで！", "")
    add("cta", "nar", "これからも最安値を追求していきます。いいねと、フォローしてね！", "")
    return {**base, "format": "skit", "template": "skit.html", "name": show, "side": side, "credit": CREDIT, "day": day.isoformat(), "no": n + 1,
            "shape": SHAPE.get(cat["slug"], "bottle" if cat["unit"] == "volume" else "bag"), "tint": TINT.get(cat["slug"], "#9ed6e8"), "lines": lines}


def caption(r: dict, sns: str) -> str:
    s, b = r["side"]["small"], r["side"]["big"]
    tag = r["name"].split()[0].replace("・", "")
    return with_pr(
        f"{s['pay']:,}円の{r['name']}、本当に安い？\n\n値札の取り調べ 第{r['no']}回\n\n"
        f"{s['total']} {s['pay']:,}円 → {r['per']}{s['price']:,}円\n{b['total']} {b['pay']:,}円 → {r['per']}{b['price']:,}円\n\n"
        f"値札が高いほうが、{r['per']}では安い組み合わせでした（{r['date']}時点・Yahoo!ショッピングの送料無料商品）。量が多いので、置き場所と使い切れるかも確かめてください。\n\n"
        "次に取り調べてほしい商品を、コメントで教えてください。\n\n"
        f"{rb.ASK}{rb.WHERE[sns]}\n価格は変わるので、購入前に販売ページで確認してください。\n\n"
        f"人と商品はイラストです。\n音声：{r['credit']}\n\n#{tag} #節約 #買い物")


def publish(work: Path) -> int:
    r = json.loads((work / "reel.json").read_text(encoding="utf-8"))
    base = os.environ["SITE_URL"].rstrip("/")
    if not base.startswith("https://"):
        raise SystemExit("skit: SITE_URL が正しくありません")
    d = rb.OUT / "ig" / r["day"]
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "reel.mp4", d / "skit.mp4")
    meta = {"date": r["day"], "category": r["category"], "format": "skit", "season": "", "ask": "", "caption": caption(r, "instagram"), "caption_tiktok": caption(r, "tiktok"),
            "video": f"{base}/ig/{r['day']}/skit.mp4"}
    (rb.OUT / "ig/skit.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"skit: {r['day']} {r['category']} を公開用に置きました")
    return 0


def voice(reel: dict, out: Path) -> None:
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile

    vv = Path(os.environ["VV_DIR"])
    syn = Synthesizer(Onnxruntime.load_once(filename=str(next(vv.glob("ort/**/libvoicevox_onnxruntime.so*")))), OpenJtalk(str(next(vv.glob("dic/open_jtalk_dic*")))))
    with VoiceModelFile.open(str(vv / "vvm" / rb.VVM)) as m:
        syn.load_voice_model(m)
    track = [0] * int(RATE * .15)
    for ln in reel["lines"]:
        style, _, speed = VOICES[ln["voice"]]
        q = syn.create_audio_query_from_kana(fix_accent(syn.create_audio_query(ln["say"], style).kana), style)
        q.speed_scale, q.output_sampling_rate, q.output_stereo = speed, RATE, False
        q.pre_phoneme_length = q.post_phoneme_length = .05
        ln["start"] = round(len(track) / RATE, 3)
        print(ln["scene"], q.kana)
        wav = _samples(syn.synthesis(q, style))
        peak = max(map(abs, wav)) or 1  # 声ごとの大きさの差をそろえる
        track += [int(v * 22000 / peak) for v in wav]
        ln["voice_end"] = round(len(track) / RATE, 3)
        track += [0] * int(RATE * GAP[ln["scene"]])
    step = RATE // ENV_FPS
    env = [max(map(abs, track[i:i + step]), default=0) for i in range(0, len(track), step)]
    reel["env"] = [round(min(1, v / 16000), 2) for v in env]
    at = {ln["scene"]: ln for ln in reel["lines"]}
    hits = [(at["press"]["start"], [98, 147], .26), (at["confess"]["voice_end"] - .1, [196, 233], .16), (at["reply"]["voice_end"] - .1, [784, 1047, 1319], .10), (at["twist"]["start"], [98, 147], .26)]
    for sec, freqs, gain in hits:
        for i, v in enumerate(_pop(freqs, gain)):
            p = int(sec * RATE) + i
            if p < len(track):
                track[p] = max(-32768, min(32767, track[p] + v))
    reel["duration"] = round(len(track) / RATE, 3)
    with wave.open(str(out / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(track)}h", *track))


def main() -> int:
    slug, out = sys.argv[1], Path(sys.argv[2])
    if slug == "--publish":
        return publish(out)
    cats = json.loads((rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    day = dt.datetime.now(rb.JST).date()

    def load(cat: dict) -> dict | None:
        f = rb.ROOT / f"data/items/{cat['slug']}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    if slug == "--daily":
        reel = (pick(cats, day, load) or (None, None))[1]
    else:
        cat = next(c for c in cats if c["slug"] == slug)
        reel = make_skit(cat, load(cat), day)
    if not reel:
        print("::warning::寸劇に合う組み合わせがないため作りませんでした")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    voice(reel, out)
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"skit: {reel['category']} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
