"""寸劇の動画「値札の取り調べ」の台本・音声を作る（D72）。人も商品も自作のイラスト（skit.html）で、声の大きさに口の動きを合わせる。

使い方: python scripts/reel/skit.py <カテゴリslug> <作業フォルダ>  → 続けて node scripts/reel/render.mjs <作業フォルダ>
数字は実データの「どっちが安い？」の組（値札は安いが単価は高い商品と、その逆）。実在の店名・商品名・商品写真は出さない。
商品写真を使わない理由: Yahoo!ショッピングのアフィリエイトガイドライン第5が、切り取り・合成・加工と、リンクなしの掲載を認めていないため。
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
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
_pop, _samples, _spoken_size, fix_accent = rb._pop, rb._samples, rb._spoken_size, rb.fix_accent

# 声はどれも 15.vvm の中。青山龍星は「個人」の利用なら、クレジットを書けば商用でも使える（音声モデル利用規約）
VOICES = {"det": (82, "青山龍星", 1.42), "det!": (81, "青山龍星", 1.3), "small": (76, "ずんだもん", 1.5), "big": (80, "もち子さん", 1.6), "nar": (46, "小夜/SAYO", 1.5)}
CREDIT = "VOICEVOX:青山龍星・VOICEVOX:ずんだもん・VOICEVOX:もち子さん・VOICEVOX:小夜/SAYO"
GAP = {"hook": .15, "deny": .15, "press": .35, "confess": .6, "next": .2, "reply": .6, "twist": 1.3, "site": .3, "cta": 1.0}
ENV_FPS = 30


def make_skit(cat: dict, data: dict, day: dt.date) -> dict | None:
    base, q = make_script(cat, data), quiz(data, day, cat.get("kinds"))
    if not base or not q:
        return None
    side = {k: {"pay": q[x]["price"], "total": size_of(q[x], cat["unit"]), "price": round(q[x]["unit_price"])}
            for k, x in (("small", q["tag"]), ("big", q["answer"]))}
    if side["small"]["pay"] >= side["big"]["pay"] or side["small"]["price"] <= side["big"]["price"]:
        return None
    s, b, say, per = side["small"], side["big"], SPOKEN[cat["unit"]], base["per"]
    name = READING.get(cat["name"], cat["name"])
    show = cat["name"].replace("豆・粉", "")
    lines = [  # (場面, 声, 読み上げ, 字幕)
        ("hook", "det", f"{s['pay']}円の{name}。お前、本当に安いのか？", f"{s['pay']:,}円の{show}。\nお前、本当に安いのか？"),
        ("deny", "small", "安いですよ！値札を見て！", "安いですよ！\n値札を見て！"),
        ("press", "det", f"値札はいい。{say}、いくらだ。", f"値札はいい。\n{per}、いくらだ。"),
        ("confess", "small", f"うう…、{s['price']}円、です。", f"うう…、{s['price']:,}円、です…"),
        ("next", "det", f"次。{b['pay']}円？お前は高いな。", f"次。{b['pay']:,}円？\nお前は高いな。"),
        ("reply", "big", f"いえ、{_spoken_size(b['total'])}で、{say}、{b['price']}円です。", f"いえ、{b['total']}で\n{per} {b['price']:,}円です。"),
        ("twist", "det!", "安いのは、お前かー！", "安いのは、お前かー！"),
        ("site", "nar", "いまの最安値は、プロフィールの単価ナビで！", ""),
        ("cta", "nar", "これからも最安値を追求していきます。いいねと、フォローしてね！", ""),
    ]
    return {**base, "format": "skit", "template": "skit.html", "name": show, "side": side, "credit": CREDIT, "day": day.isoformat(),
            "lines": [{"scene": a, "who": v.rstrip("!"), "voice": v, "say": t, "sub": u} for a, v, t, u in lines]}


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
    cat = next(c for c in json.loads((rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"] if c["slug"] == slug)
    data = json.loads((rb.ROOT / f"data/items/{slug}.json").read_text(encoding="utf-8"))
    reel = make_skit(cat, data, dt.datetime.now(rb.JST).date())
    if not reel:
        print("::warning::寸劇に合う組み合わせがないため作りませんでした")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    voice(reel, out)
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"skit: {slug} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
