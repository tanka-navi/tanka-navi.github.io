# 立体の動画（D77・見本の段階）

- `pile` 「1,000円ぶんの山」: 1,000円ぶんを500mLボトルに直し、物理計算で箱に落とす。端数は切り捨て。
- `cam` 「深夜の防犯カメラ」: 閉店後の売り場で値札が裏返る。画面に「CGで作った作り話です」と必ず入れる。
- `court` 「値札の裁判」（D88）: 台本と音は `../court.py`。落ちる数字と「無罪」の形は `glyphs.json`（Barlow Condensed と Dela Gothic One、どちらも OFL）。今はお米の袋だけ。

商品はすべて自作の形で、実在の商品名・ロゴ・写真は使わない。`pile` と `cam` は飲み物（1Lあたり）だけに対応。

```bash
cd scripts/reel/world && npm install --no-save three@0.188.0 @dimforge/rapier3d-compat@0.21.0 esbuild@0.28.2
for p in pile cam court; do npx esbuild $p.js --bundle --minify --outfile=dist/$p.js; done
cd ../../.. && VV_DIR=... python scripts/reel/world.py pile sparkling out && node scripts/reel/render.mjs out
```

- three と esbuild は MIT、rapier は Apache-2.0。どれも無料で商用利用できる。
- 毎日の自動投稿にはつないでいない。運営者の承認後につなぐ。
