"""曲を聴く: テンポ・調・音量は手元で計算し、楽器・歌詞・雰囲気は Gemini に聞く。"""
import argparse
import base64
import hashlib
import json
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS = ("gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.7-flash")
SR = 22050
CACHE = Path.home() / ".cache" / "listen"
# 重みは配らず、使うときに取る。中身が変わっていたら使わない。
WEIGHTS = {
    "beat": ("aaatmy/beat-this-onnx/resolve/main/beat-this-final0.onnx",
             "e5e37b7d1802895e42559c5a1ced7619b1601d257a5c8e167c9d45de37c1b078"),
    "key": ("aaatmy/skey-onnx/resolve/main/skey.onnx",
            "50bac66d5b02868afad07a0b159f08495cc3f5d8492654587e828ed4686412b1"),
}
NOTES = "A A# B C C# D D# E F F# G G#".split()
LABELS = [n + " major" for n in NOTES] + [n + " minor" for n in NOTES[2:] + NOTES[:2]]


def clip(src, out, start, seconds, *codec):
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(start)]
    if seconds:
        cmd += ["-t", str(seconds)]
    subprocess.run([*cmd, "-i", str(Path(src).resolve()), "-vn", *codec, str(out)], check=True)


def model(name):
    import onnxruntime as ort
    path, sha = WEIGHTS[name]
    f = CACHE / f"{name}.onnx"
    if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != sha:
        with urllib.request.urlopen("https://huggingface.co/" + path, timeout=90) as res:
            data = res.read()
        if hashlib.sha256(data).hexdigest() != sha:
            raise SystemExit(f"{name} のモデルの中身が、確かめた版と違うので使いません。")
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    return ort.InferenceSession(str(f), providers=["CPUExecutionProvider"])


def beats(y):
    """Beat This!（final0）の前処理・区切り・後処理を numpy で再現し、拍の時刻を返す。"""
    import librosa
    import numpy as np
    mel = librosa.filters.mel(sr=SR, n_fft=1024, n_mels=128, fmin=30, fmax=11000, norm=None)
    spec = np.abs(librosa.stft(y, n_fft=1024, hop_length=441, pad_mode="reflect")) / 32
    x = np.log1p(1000 * (mel @ spec)).T.astype("f4")
    n, size, edge, net = len(x), 1500, 6, model("beat")
    starts = np.arange(-edge, n - edge, size - 2 * edge)
    if n > size - 2 * edge:
        starts[-1] = n - (size - edge)
    out = np.full(n, -1000.0, "f4")
    for s in starts[::-1]:
        part = x[max(s, 0):min(s + size, n)]
        part = np.pad(part, ((max(0, -s), max(0, min(edge, s + size - n))), (0, 0)))
        got = net.run(["beat"], {"spectrogram": part[None]})[0][0]
        out[s + edge:s + len(part) - edge] = got[edge:len(part) - edge]
    near = np.lib.stride_tricks.sliding_window_view(np.pad(out, 3, constant_values=-1000), 7).max(axis=1)
    peak = np.flatnonzero((out == near) & (out > 0))
    if not len(peak):
        return peak
    return np.array([g.mean() for g in np.split(peak, np.flatnonzero(np.diff(peak) > 1) + 1)]) / 50


def tempo(b):
    """(BPM, 拍の間隔のばらつき)。拍が少なければ (None, None)。"""
    import numpy as np
    if len(b) < 5:
        return None, None
    k, gap = min(8, len(b) - 1), np.diff(b)
    return 60 * k / float(np.median(b[k:] - b[:-k])), float(gap.std() / gap.mean())


def key(y):
    """30秒ごとの判定を平均する（正解つきの曲で測ったのが30秒なので合わせる）。"""
    import numpy as np
    net = model("key")
    y = (y / max(1e-9, float(np.abs(y).max()))).astype("f4")
    parts = [p for p in np.array_split(y, max(1, round(len(y) / SR / 30))) if np.abs(p).max() > 0.01]
    if not parts or len(y) < 3 * SR:
        return None, 0.0
    score = np.mean([net.run(None, {"audio": p[None]})[0][0] for p in parts], axis=0)
    return LABELS[int(score.argmax())], float(score.max())


def measure(wav):
    import librosa
    import numpy as np
    y, _ = librosa.load(wav, sr=SR)
    bpm, jitter = tempo(beats(y))
    name, score = key(y)
    # カッコの割合は、正解つき172曲での当たり方（SKILL.md）
    t = "わからない（拍がはっきりしない）" if bpm is None else (
        f"約{bpm:.0f} BPM（" + ("確かさ高: 同じ条件で92%正解" if jitter < 0.05 else
                              "あいまい: 拍がゆれている。言い切らない") + "）")
    k = "わからない" if name is None or score < 0.4 else (
        f"{name}（" + ("確かさ高: 同じ条件で85%正解" if score >= 0.7 else "たぶん: 同じ条件で約7割正解") + "）")
    loud = [float(p.mean()) for p in np.array_split(librosa.feature.rms(y=y)[0], 8)]
    top = max(loud) or 1
    facts = f"長さ {len(y) / SR:.1f}秒 / テンポ {t} / 調 {k}"
    print("## 計算\n" + facts)
    print("音量の流れ（8等分、最大=100）:", " ".join(f"{100 * v / top:.0f}" for v in loud))


def ask(mp3, question):
    prompt = (question + "\n\n日本語で答える。実際に聞こえたものだけを、時刻つきで書く。"
              "楽器・声・雰囲気・盛り上がる場所を「はっきり聞こえる」と「たぶん」に分ける。"
              "ありそうという理由で楽器を足さない。聞こえないものは「わからない」と書く。テンポと調は答えなくてよい。"
              "歌詞は全文を書かず要点だけにし、聞き取れない言葉は [?] とする。")
    audio = {"type": "audio", "mime_type": "audio/mp3", "data": base64.b64encode(mp3.read_bytes()).decode()}
    for model in MODELS:
        body = json.dumps({"model": model, "input": [audio, {"type": "text", "text": prompt}]}).encode()
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "x-goog-api-key": "placeholder"})
        try:
            with urllib.request.urlopen(req, timeout=55) as res:
                data = json.load(res)
        except urllib.error.HTTPError as e:
            print(f"[{model}] HTTP {e.code}: {e.read()[:200].decode(errors='replace')}")
            if e.code == 429:
                print("無料枠の上限（1分または1日の回数）です。")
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
        clip(a.file, wav, a.start, a.seconds, "-ac", "1", "-ar", "22050")
        measure(wav)
        if a.no_send:
            return 0
        clip(a.file, mp3, a.start, a.seconds, "-b:a", "192k")
        if mp3.stat().st_size > 14_000_000:
            print("長すぎて送れません。--start と --seconds で区切ってください。")
            return 1
        return 0 if ask(mp3, a.question) else 1


if __name__ == "__main__":
    raise SystemExit(main())
