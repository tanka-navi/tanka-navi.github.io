---
name: 単価ナビ
description: 送料無料の商品を同じ量あたり（1kg・1L・100mなど）の値段で比べる、棚の値札をモチーフにした比較サイト
colors:
  ink: "#17201c"
  muted: "#545e59"
  line: "#d5dbd6"
  paper: "#ffffff"
  ground: "#f2f5ef"
  shell-green: "#0b4433"
  action-green: "#0f5a43"
  best-yellow: "#ffd91c"
  floor-drink: "#a9dbf7"
  floor-food: "#ffb08a"
  floor-daily: "#cdbdf6"
  floor-pet: "#a5dfae"
  action-press: "#0a4433"
  good-green: "#0b6b3f"
  good-soft: "#e1f2e8"
  focus-amber: "#e8a317"
  cat-rice: "#8a580c"
  cat-water: "#1c60a3"
  cat-sparkling: "#0a7471"
  cat-pasta: "#b0380d"
  cat-coffee: "#5c3920"
  cat-protein: "#6a3aa8"
  cat-tea: "#4d6b12"
  cat-vegetable-juice: "#b3261e"
  cat-chicken: "#a8405a"
  cat-oatmeal: "#7a5a34"
  cat-nuts: "#8c4a1f"
  cat-honey: "#946200"
  cat-olive-oil: "#63680f"
  cat-detergent: "#2a55b8"
  cat-dog-food: "#96502a"
  cat-cat-food: "#8a3d86"
  cat-cat-litter: "#46607a"
  cat-toilet-double: "#2f6690"
  cat-toilet-single: "#555b8f"
  cat-tissue: "#a63f74"
  cat-dish-soap: "#23753f"
  cat-softener: "#8a4a9c"
  cat-hand-soap: "#0b6f8a"
  cat-body-soap: "#9a4a35"
  cat-garbage-bag: "#4b5661"
typography:
  body:
    fontFamily: "Hiragino Sans, Noto Sans JP, Yu Gothic, Meiryo, sans-serif"
    fontSize: 16px
    lineHeight: 1.65
  display:
    fontFamily: "Dela Gothic One"
    fontWeight: 400
  number:
    fontFamily: "Barlow Condensed"
    fontWeight: 800
  small:
    fontSize: 12px
rounded:
  none: 0px
spacing:
  gutter: 16px
  gutter-wide: 32px
components:
  button-primary:
    backgroundColor: "{colors.action-green}"
    textColor: "{colors.paper}"
    height: 46px
  slot-first:
    backgroundColor: "{colors.best-yellow}"
    textColor: "{colors.ink}"
---

# Design System: 単価ナビ

## Overview
棚の値札が手本（D69）。値札は大きく、単価は小さく書かれている。このサイトはそれを入れ替えて、単価をいちばん大きく見せる。
大胆にするのは、トップの値札カード、カテゴリの帯のバーコード、1位の行の3つだけ。2位から下の行は白い紙と罫線だけで静かに並べ、一目で比べて購入ボタンを押せることを優先する。

## Colors
- **shell-green**：左の目次と上の帯（L字の枠）、「その値段、安い？」の面、フッター。
- **action-green**：購入ボタン。ボタンはこの1色に固定し、カテゴリ色は使わない。
- **best-yellow**：トップの主役の面、一覧の1位の行、バーコードの最安の線、値段の入力欄の枠、フッターの名前。ほかの飾りには使わない。
- **floor-***：売り場4つの床の色（トップと早見表）。
- **カテゴリ色**：カテゴリの帯、時期の札、カードの下の線、棒、目次の四角。`body.cat-*` で `--cat` / `--cat-soft` を切り替える。
- **good-green**：「中央値より○%安い」だけ。
- **赤 #d9291c**：値札カードの「安い」の札だけ。

## Typography
- 本文は日本語ゴシックのシステムフォント（外部CDNなし）。数字は Barlow Condensed（latin のみ自前配信）。
- 大見出しと「単価ナビ」の文字は Dela Gothic One。使う文字だけに絞って自前配信する（約34KB、OFL）。カテゴリ名などに新しい漢字が増えるとテストが止めるので、`scripts/font_subset.py` を動かす。
### Hierarchy
- カテゴリの h1：名前だけを大きく（文字数から1行に収まる大きさを計算）、「の1kgあたり価格ランキング」は小さく添える。単価の数字は行の中で最大。小さい文字は 12・13・14・15px の4段だけ（.75／.8125／.875／.9375rem）。
- 見出しと商品名は `word-break: auto-phrase` で文節改行。

## Layout
- 1200px以上は左に目次、右は画面の端まで使う。左右の余白は 16px（760px以上は 32px）。商品行はモバイルで「順位｜画像｜名前」→「記入欄＋合計」→「ボタン」の3段、900px 以上で5列。1位の行だけ画像と数字を大きくする。
- スマホの最初の画面に1位の行とボタンが見えること。

## Elevation & Depth
- 影は使わない。区切りは 1px の罫線と背景色の差だけ。

## Shapes
- 角丸なし（紙の値札）。

## Components
- **band**：カテゴリ色の帯。パンくず・h1・code・更新時刻。
- **code**：全商品の単価をバーコードのように並べた図。線は1商品ごとの単価で左ほど安い（目盛りは対数）。黄色が最安、両側を空けた太い線が中央値。絞り込みのページでは、その一覧の商品だけを白く濃くする。飾りではなく実データなので、手で描き足さない。
- **duel**（トップ）：同じ種類の2商品を「値札」と「単価」で見くらべるカード。実例は日替わり。訳あり品は使わず、値札が安い側は中央値に近い商品を選ぶ。開いたとき1度だけ値札から単価へ入れ替わり、あとはボタンで切り替える（CSSだけ）。
- **jump / shelf**（トップ）：売り場（飲み物・食品・日用品・ペット用品）ごとの見出しと棚。jump は上に固定する移動用の帯。
- **トップのカード**：白い値札。カテゴリ色は下の 6px の線だけに使い、名前と単価は墨色で置く（25色の帯が並ぶと、主役の数字より色が目立つため）。名前・画像・単価・商品名・割合の5段は subgrid でとなりと高さをそろえる。早見表の見出しも同じ形。
- **guide**（トップの下）：早見表とランキング一覧への案内。罫線で区切った行。
- **chk**（トップ・早見表・カテゴリ）：「その値段、安い？」の記入欄。値段の欄だけ太い枠。答えは言葉（安い／やや安い／やや高い／高い）と、比べた商品の中での位置の棒で出す。カテゴリページでは畳んで置き、1位の商品を最初の画面に残す。答えのあとは「いちばん安い商品は同じ量で約○円」と、一覧へのボタン（線だけ）につなぐ。
- **hayami**：量ごとの「これ以下は安い／中央値」の表。列の幅は固定し、どの表でも数字の位置をそろえる。飲み物は量の横に「2L×9本分」を添える。早見表のページは売り場ごとに分け、上に jump を置く。
- **season**（トップ）：`config/seasons.json` の時期の商品と最安。
- **versus**：ウォーターサーバーの比較ページの棒グラフ。
- **meter**：記入欄の中の棒。右端は中央値（一覧にもっと高い商品があればその値段）。短いほど安い。
- **tabs**：サブランキングへのタブ。現在地は aria-current と下線。右端はぼかして、横に続きがあることを見せる。
- **item**：順位・画像・名前・メタ・記入欄（slot）・合計とバッジ・ボタン。記入欄の右に「量・払う金額（横に「送料無料」）・割合」を縦に並べ、量の書き方が長いカテゴリでも行の高さをそろえる。
- **spark**（推移）：文字は図の外に置く（図と一緒に縮んで読めなくなるため）。値段が動いていなければ図は出さず、文だけにする。
- **pay-first**（少量買いページの item）：大きい数字を1回の支払い額に替え、横に「送料無料」。単価と棒は右の欄に移す。ボタンは同じ。
- **bud**（少量買いページ）：支払い額の上限ごとの1位のカード。金額の小さいほうを左に置く。スマホは横に送る。
- **toc**：全ページ共通の横の目次（売り場ごとの全カテゴリ）。幅1200px以上は左に固定、それより狭い画面はサイト帯の「目次」ボタンで左から開く（popover、JavaScriptなし）。いまのカテゴリに、カテゴリ色の淡い地と四角を付ける。
- **others**：同じ売り場のカテゴリだけ。全カテゴリはフッターにある。
- **fold**：選び方とランキング説明は details で畳む（文字を減らす）。
- **catalog**：トップのカテゴリカード。スマホ2列（奇数で余る最後の1枚は横長）、パソコンは3〜5列。

## Motion
性格は「きちんと・控えめ」。`.claude/skills/motion-design` の Corporate を基準にする。
- 時間は 160ms（反応）／240ms（ページ移動）／600ms（見せ場）の3つ、曲線は `--ease-out` に統一。
- 1画面で動く主役は1か所：トップは値札カードの入れ替わり、一覧は1位の棒。中身を隠してから出す演出（スクロールで浮き出るなど）はしない。
- ページ移動は CSS の `@view-transition`。未対応のブラウザではふつうに切り替わる。
- `prefers-reduced-motion` のときは動かさない。JavaScript の動きのライブラリ（GSAP など）は入れない。

## Do's and Don'ts
- Do：広告の表記（上部の帯の「広告を含みます」と、フッターの1文の両方。枠や色で目立たせず、読める大きさと濃さは保つ）、rel="nofollow sponsored noopener"、Yahoo!クレジットは必ずそのまま残す。
- Do：押下時 scale(.97)、prefers-reduced-motion を尊重。
- Don't：根拠のない数字や「おすすめNo.1」などの表現を足さない。
- Don't：外部CDN・重いWebフォント・ダークモード切替を足さない。

## SNS・アイコン（D70）

- 動画（`scripts/reel/template.html`）、投稿画像（`scripts/ig_build.py`）、アイコンとリンク用の画像（`scripts/brand.mjs`）も、サイトと同じ色と書体を使う。
- 冒頭と案内の画面は黄色の面、途中の画面は明るい地、名札と帯は深緑。赤は「安い」の数字と札だけ（いいねのハートと順位の印は除く）。
- 大きい見出しは Dela Gothic One、数字は Barlow Condensed。字幕・注記・店名は Noto Sans。
- 投稿画像の2枚目はサイトと同じバーコード（1本が1商品）。アイコンの線は飾りで、値段を表さない。
- SNS用の書体は `scripts/reel/dela-gothic-one-sns.woff2`。文言を変えたら `scripts/font_subset.py` で作り直す（足りないとテストが止める）。
- 動画の型を直したら `node scripts/reel/render.mjs --check --shots <reel.json …>` で全部の型をまとめて確かめる。
