#!/usr/bin/env bash
# 投稿日（火・木・土）だけ、その日のリール動画を作って site/ig/ に置く。GitHub Actions の update.yml から呼ぶ。
set -euo pipefail
case "$(TZ=Asia/Tokyo date +%u)" in 2|4|6) ;; *) echo "reel: 今日は投稿日ではありません"; exit 0;; esac
export VV_DIR="${VV_DIR:-$HOME/voicevox}"
work="$(mktemp -d)"
get() { # URL 保存先 sha256（中身が違えば止める）
  [ -f "$2" ] || { mkdir -p "$(dirname "$2")"; curl -sSLf --retry 3 -o "$2.part" "$1"; mv "$2.part" "$2"; }
  echo "$3  $2" | sha256sum -c --quiet || { rm -f "$2"; echo "reel: $2 の中身が想定と違います"; exit 1; }
}
gh=https://github.com
whl=voicevox_core-0.16.0-cp310-abi3-manylinux_2_34_x86_64.whl
get $gh/VOICEVOX/voicevox_core/releases/download/0.16.0/$whl "$VV_DIR/dl/$whl" dc26a9542d477d82e9970a37e5840166dbd68fc275c68c8a1dcb640aa78a7ce6
get $gh/VOICEVOX/voicevox_vvm/releases/download/0.16.0/0.vvm "$VV_DIR/vvm/0.vvm" 917e592cae92a02fb7668bd9e168df4e39c8ab2f5302c2be71906c70ec4e2df2
get $gh/VOICEVOX/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.17.3/voicevox_onnxruntime-linux-x64-1.17.3.tgz "$VV_DIR/dl/ort.tgz" 72b5287fdd48dc833a9929f6e9e3826e793b54ce1202181be93f63823a222f58
get $gh/r9y9/open_jtalk/releases/download/v1.11.1/open_jtalk_dic_utf_8-1.11.tar.gz "$VV_DIR/dl/dic.tgz" fe6ba0e43542cef98339abdffd903e062008ea170b04e7e2a35da805902f382a
[ -d "$VV_DIR/ort" ] || { mkdir -p "$VV_DIR/ort"; tar xzf "$VV_DIR/dl/ort.tgz" -C "$VV_DIR/ort"; }
[ -d "$VV_DIR/dic" ] || { mkdir -p "$VV_DIR/dic"; tar xzf "$VV_DIR/dl/dic.tgz" -C "$VV_DIR/dic"; }
command -v ffmpeg >/dev/null || sudo apt-get install -y -q ffmpeg >/dev/null
python3 -m venv "$work/env"
"$work/env/bin/pip" install -q --disable-pip-version-check "$VV_DIR/dl/$whl"
"$work/env/bin/python" scripts/reel/build.py --daily "$work/out"
[ -f "$work/out/reel.json" ] || exit 0
node scripts/reel/render.mjs "$work/out"
"$work/env/bin/python" scripts/reel/build.py --publish "$work/out"
