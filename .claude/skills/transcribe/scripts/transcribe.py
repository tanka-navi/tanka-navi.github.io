#!/usr/bin/env python3
"""音声・動画ファイルを、手元の Whisper（faster-whisper）で文字にする。音声は外に送らない。"""
import argparse, os, subprocess, sys
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # 許可されていない配信サーバーを使わない
import numpy as np
from faster_whisper import WhisperModel

def load(path):
    # ffmpeg で 16kHz・モノラルにして読む（faster-whisper 内の読み込みは版の食い違いで失敗することがあるため）
    out = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.int16).astype(np.float32) / 32768

def ts(t):
    m, s = divmod(int(t), 60); h, m = divmod(m, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

p = argparse.ArgumentParser()
p.add_argument("files", nargs="+")
p.add_argument("--model", default=os.environ.get("TRANSCRIBE_MODEL", "small"), help="small（速い）/ medium / large-v3（正確だが重い）")
p.add_argument("--lang", default="ja", help="話している言語。auto で自動判定")
p.add_argument("--plain", action="store_true", help="時刻を付けない")
a = p.parse_args()
m = WhisperModel(a.model, device="cpu", compute_type="int8")
for f in a.files:
    segs, info = m.transcribe(load(f), language=None if a.lang == "auto" else a.lang, beam_size=5, vad_filter=True)
    print(f"# {os.path.basename(f)}（言語: {info.language}、長さ: {ts(info.duration)}、モデル: {a.model}）")
    for s in segs:
        print(s.text.strip() if a.plain else f"[{ts(s.start)}] {s.text.strip()}")
    print()
