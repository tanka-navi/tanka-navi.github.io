#!/usr/bin/env bash
# 毎日、その日のリール動画を作って site/ig/ に置く。GitHub Actions の update.yml から呼ぶ。
set -euo pipefail
export VV_DIR="${VV_DIR:-$HOME/voicevox}"
# 目で確認ずみの特別回（data/special/<今日>）があれば、それを夜の動画にする
if [ "${1:-build}" = build ] && python3 scripts/reel/court.py --ready; then exit 0; fi
work="$(mktemp -d)"
get() { # URL 保存先 sha256（中身が違えば止める）
  [ -f "$2" ] || { mkdir -p "$(dirname "$2")"; curl -sSLf --retry 3 --max-time 180 -o "$2.part" "$1"; mv "$2.part" "$2"; }
  echo "$3  $2" | sha256sum -c --quiet || { rm -f "$2"; echo "reel: $2 の中身が想定と違います"; exit 1; }
}
gh=https://github.com
whl=voicevox_core-0.16.0-cp310-abi3-manylinux_2_34_x86_64.whl
get $gh/VOICEVOX/voicevox_core/releases/download/0.16.0/$whl "$VV_DIR/dl/$whl" dc26a9542d477d82e9970a37e5840166dbd68fc275c68c8a1dcb640aa78a7ce6
get $gh/VOICEVOX/voicevox_vvm/releases/download/0.16.0/15.vvm "$VV_DIR/vvm/15.vvm" 1caa2a42417f6b9bbb1a3c8ec1370724d7e153862b4d12f8c317c4e37cea786f
get $gh/VOICEVOX/voicevox_vvm/releases/download/0.16.0/0.vvm "$VV_DIR/vvm/0.vvm" 917e592cae92a02fb7668bd9e168df4e39c8ab2f5302c2be71906c70ec4e2df2
get $gh/VOICEVOX/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.17.3/voicevox_onnxruntime-linux-x64-1.17.3.tgz "$VV_DIR/dl/ort.tgz" 72b5287fdd48dc833a9929f6e9e3826e793b54ce1202181be93f63823a222f58
get $gh/r9y9/open_jtalk/releases/download/v1.11.1/open_jtalk_dic_utf_8-1.11.tar.gz "$VV_DIR/dl/dic.tgz" fe6ba0e43542cef98339abdffd903e062008ea170b04e7e2a35da805902f382a
[ -d "$VV_DIR/ort" ] || { mkdir -p "$VV_DIR/ort"; tar xzf "$VV_DIR/dl/ort.tgz" -C "$VV_DIR/ort"; }
[ -d "$VV_DIR/dic" ] || { mkdir -p "$VV_DIR/dic"; tar xzf "$VV_DIR/dl/dic.tgz" -C "$VV_DIR/dic"; }
# 動画に変換する道具。apt-get は固まって10分の時間切れになったことがあるので（12/31）、PyPI の固定版を使う
if ! command -v ffmpeg >/dev/null; then
  ff="$VV_DIR/dl/imageio_ffmpeg-0.6.0-py3-none-manylinux2014_x86_64.whl"
  get https://files.pythonhosted.org/packages/a0/2d/43c8522a2038e9d0e7dbdf3a61195ecc31ca576fb1527a528c877e87d973/imageio_ffmpeg-0.6.0-py3-none-manylinux2014_x86_64.whl "$ff" c7e46fcec401dd990405049d2e2f475e2b397779df2519b544b8aab515195282
  mkdir -p "$work/bin"
  unzip -p "$ff" imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2 > "$work/bin/ffmpeg"
  chmod +x "$work/bin/ffmpeg"
  export PATH="$work/bin:$PATH"
fi
python3 -m venv "$work/env"
"$work/env/bin/pip" install -q --disable-pip-version-check "$VV_DIR/dl/$whl"
make="scripts/reel/${1:-build}.py"  # 引数なし=夜の動画、skit=昼の寸劇
"$work/env/bin/python" "$make" --daily "$work/out"
[ -f "$work/out/reel.json" ] || exit 0
node scripts/reel/render.mjs "$work/out"
"$work/env/bin/python" "$make" --publish "$work/out"
