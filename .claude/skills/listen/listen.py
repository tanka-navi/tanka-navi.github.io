"""曲を聴く: テンポ・調・音量は手元で計算し、楽器・歌詞・雰囲気は Gemini に聞く。"""
import argparse
import base64
import json
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS = ("gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.7-flash")
MAJOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MINOR = [6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
NOTES = "C C# D D# E F F# G G# A A# B".split()


def clip(src, out, start, seconds, *codec):
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(start)]
    if seconds:
        cmd += ["-t", str(seconds)]
    subprocess.run([*cmd, "-i", str(Path(src).resolve()), "-vn", "-ac", "1", *codec, str(out)], check=True)


def measure(wav):
    import librosa
    import numpy as np
    y, sr = librosa.load(wav, sr=22050)
    bpm = float(np.atleast_1d(librosa.beat.beat_track(y=y, sr=sr)[0])[0])
    chroma = librosa.feature.chroma_cqt(y=librosa.effects.harmonic(y), sr=sr).mean(axis=1)
    fit, key = max((float(np.corrcoef(np.roll(p, i), chroma)[0, 1]), f"{NOTES[i]} {m}")
                   for p, m in ((MAJOR, "major"), (MINOR, "minor")) for i in range(12))
    loud = [float(p.mean()) for p in np.array_split(librosa.feature.rms(y=y)[0], 8)]
    top = max(loud) or 1
    print(f"## 計算\n長さ {len(y) / sr:.1f}秒 / テンポ 約{bpm:.0f} BPM / 調 {key}（一致度 {fit:.2f}）")
    print("音量の流れ（8等分、最大=100）:", " ".join(f"{100 * v / top:.0f}" for v in loud))


def ask(mp3, question):
    prompt = (question + "\n\n日本語で答える。聞こえる楽器、歌声や話し声、雰囲気、盛り上がる場所を時刻つきで。"
              "聞こえないもの、わからないものは推測せず「わからない」と書く。歌詞は全文を書かず要点だけにする。")
    audio = {"type": "audio", "mime_type": "audio/mp3", "data": base64.b64encode(mp3.read_bytes()).decode()}
    for model in MODELS:
        body = json.dumps({"model": model, "input": [audio, {"type": "text", "text": prompt}]}).encode()
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "x-goog-api-key": "placeholder"})
        try:
            with urllib.request.urlopen(req, timeout=55) as res:
                data = json.load(res)
        except urllib.error.HTTPError as e:
            print(f"[{model}] HTTP {e.code}: {e.read()[:200].decode(errors='replace')}")
            if e.code in (400, 401, 403):
                return False
            continue
        except OSError as e:  # 時間切れも含む
            print(f"[{model}] {type(e).__name__}: {e}")
            continue
        text = "\n".join(c["text"] for s in data.get("steps", []) for c in s.get("content") or [] if c.get("text"))
        if text:
            print(f"\n## Gemini の感想（{model}）\n{text}")
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--question", default="この曲はどんな曲？")
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--no-send", action="store_true", help="Google に送らず計算だけ")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        wav, mp3 = Path(d, "a.wav"), Path(d, "a.mp3")
        clip(a.file, wav, a.start, a.seconds, "-ar", "22050")
        measure(wav)
        if a.no_send:
            return 0
        clip(a.file, mp3, a.start, a.seconds, "-b:a", "96k")
        if mp3.stat().st_size > 14_000_000:
            print("長すぎて送れません。--start と --seconds で区切ってください。")
            return 1
        return 0 if ask(mp3, a.question) else 1


if __name__ == "__main__":
    raise SystemExit(main())
