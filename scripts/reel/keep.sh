#!/usr/bin/env bash
# 動画作りに失敗したとき、公開中の「今日の動画」を引き継ぐ。サイトは毎回まるごと置き換わるので、何もしないと消える（12/31に起きた）。
set -uo pipefail
today="$(TZ=Asia/Tokyo date +%F)"
for name in reel skit; do
  [ -f "site/ig/$name.json" ] && continue
  tmp="$(mktemp -d)"
  if curl -sSf --max-time 60 -o "$tmp/m.json" "$SITE_URL/ig/$name.json" && grep -q "\"date\": \"$today\"" "$tmp/m.json" \
    && curl -sSf --max-time 120 -o "$tmp/v.mp4" "$SITE_URL/ig/$today/$name.mp4"; then
    mkdir -p "site/ig/$today"
    mv "$tmp/v.mp4" "site/ig/$today/$name.mp4"
    mv "$tmp/m.json" "site/ig/$name.json"
    echo "::warning::$name: 作り直しに失敗したので、公開中の今日の動画を残しました"
  else
    echo "::warning::$name: 今日の動画がありません。このままだと投稿できません"
  fi
done
exit 0
