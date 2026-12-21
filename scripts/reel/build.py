"""リール動画（縦 1080x1920・AI音声つき）の台本・音声・時間割を、その日のデータから作る。

使い方: python scripts/reel/build.py <カテゴリslug> <出力フォルダ>
  続けて node scripts/reel/render.mjs <出力フォルダ> で動画（reel.mp4）になる。
環境変数 VV_DIR: VOICEVOX CORE の置き場所（ort/, dic/, vvm/0.vvm）。voicevox_core が必要。
ルール: 数値はすべて data/ の実データ（D08）。PR表記を常に表示。商品画像は使わない。
音声のクレジット「VOICEVOX:ずんだもん」を、動画とキャプションの両方に必ず書く（音声モデル利用規約）。
"""
from __future__ import annotations

import datetime as dt
import io
import json
import math
import os
import statistics
import struct
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import JST, ROOT, UNIT_LABEL, fmt_total  # noqa: E402

STYLE_ID = 3
CREDIT = "VOICEVOX:ずんだもん"
RATE = 48000
READING = {"お米": "おこめ", "コーヒー豆・粉": "コーヒー"}  # 音声ソフトが読み間違える名前（お米→オベエ）
SPOKEN = {"weight": "いちキロ", "volume": "いちリットル"}


def make_script(cat: dict, data: dict) -> dict | None:
    """台本と画面に出す数値。比較にならない日は None（作らない）。"""
    items, prices = data.get("items") or [], data.get("all_unit_prices") or []
    best: dict[int, dict] = {}  # 同じ値段の店が並ぶ日があるため、値段ごとに1件にして「安い値段の上位3つ」を出す
    for i in items:
        best.setdefault(round(i["unit_price"]), i)
    items = [best[p] for p in sorted(best)[:3]]
    if len(items) < 3 or len(prices) < 5:
        return None
    unit, per = UNIT_LABEL[cat["unit"]]
    say = SPOKEN[cat["unit"]]
    updated = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
    top = [
        {"price": round(i["unit_price"]), "total": fmt_total(i["total"], cat["unit"]),
         "pay": i["price"], "shop": i["shop"]}
        for i in items[:3]
    ]
    med = round(statistics.median(prices))
    off = round((1 - items[0]["unit_price"] / statistics.median(prices)) * 100)
    n, name = len(prices), cat["name"]
    lines = [  # (場面, 読み上げ, 字幕)
        ("hook", f"{READING.get(name, name)}、{say}、いくらで買ってる？", f"{name}、1{unit}いくらで買ってる？"),
        ("count", f"送料無料の{n}商品を、{say}あたりで比べました。", f"送料無料の{n}商品を\n{per}の値段で比べました"),
        ("r3", f"3位、{top[2]['price']}円。", f"3位は {top[2]['price']:,}円"),
        ("r2", f"2位、{top[1]['price']}円。", f"2位は {top[1]['price']:,}円"),
        ("r1", f"いちばん安かったのは、{top[0]['price']}円！", f"いちばん安かったのは {top[0]['price']:,}円"),
        ("bar", f"真ん中の値段より、{off}パーセント安い計算なのだ。", f"真ん中の値段 {med:,}円より\n{off}%安い計算です"),
        ("cta", "続きは、プロフィールのリンクから見てほしいのだ。", "続きはプロフィールの\nリンクから"),
    ]
    return {"category": cat["slug"], "name": name, "unit": unit, "per": per, "count": n, "median": med, "off": off,
            "top": top, "date": f"{updated.month}月{updated.day}日", "credit": CREDIT,
            "lines": [{"scene": s, "say": a, "sub": b} for s, a, b in lines]}


def _samples(wav: bytes) -> list[int]:
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, RATE), w.getparams()
        raw = w.readframes(w.getnframes())
    return list(struct.unpack(f"<{len(raw) // 2}h", raw))


def _pop(freqs: list[float], gain: float) -> list[int]:
    """自作の短い効果音（減衰する正弦波）。外部の音源は使わない。"""
    out = []
    for i in range(int(RATE * 0.45)):
        t = i / RATE
        v = sum(math.sin(2 * math.pi * f * (t - k * 0.07)) * math.exp(-11 * (t - k * 0.07))
                for k, f in enumerate(freqs) if t >= k * 0.07)
        out.append(int(gain * 32767 * min(1, t / 0.004) * v))
    return out


def main() -> int:
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile

    slug, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    cat = next(c for c in cats if c["slug"] == slug)
    reel = make_script(cat, json.loads((ROOT / f"data/items/{slug}.json").read_text(encoding="utf-8")))
    if not reel:
        print("::warning::リール用のデータが足りないため作りませんでした")
        return 0
    vv = Path(os.environ["VV_DIR"])
    ort = Onnxruntime.load_once(filename=str(next(vv.glob("ort/**/libvoicevox_onnxruntime.so*"))))
    syn = Synthesizer(ort, OpenJtalk(str(next(vv.glob("dic/open_jtalk_dic*")))))
    with VoiceModelFile.open(str(vv / "vvm/0.vvm")) as m:
        syn.load_voice_model(m)

    gap = {"hook": .35, "count": .3, "r3": .35, "r2": .45, "r1": .7, "bar": .5, "cta": 1.4}
    track: list[int] = [0] * int(RATE * .15)
    marks = []
    for ln in reel["lines"]:
        q = syn.create_audio_query(ln["say"], STYLE_ID)
        q.speed_scale, q.intonation_scale = 1.38, 1.15
        q.output_sampling_rate, q.output_stereo = RATE, False
        q.pre_phoneme_length = q.post_phoneme_length = 0.05
        ln["start"] = round(len(track) / RATE, 3)
        print(ln["scene"], q.kana)
        track += _samples(syn.synthesis(q, STYLE_ID))
        ln["voice_end"] = round(len(track) / RATE, 3)
        track += [0] * int(RATE * gap[ln["scene"]])
        marks.append((ln["scene"], ln["start"]))
    for scene, start in marks:
        fx = {"r3": _pop([523], .10), "r2": _pop([659], .10), "r1": _pop([784, 1047, 1319], .10)}.get(scene)
        for i, v in enumerate(fx or []):
            p = int(start * RATE) + i
            if p < len(track):
                track[p] = max(-32768, min(32767, track[p] + v))
    reel["duration"] = round(len(track) / RATE, 3)
    with wave.open(str(out / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(track)}h", *track))
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"reel: {slug} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
