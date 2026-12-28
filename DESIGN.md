---
name: 単価ナビ
description: 送料無料の商品を同じ量あたり（1kg・1L・100mなど）の値段で比べる、注文カタログ風の比較サイト
colors:
  ink: "#17201c"
  muted: "#545e59"
  line: "#d5dbd6"
  paper: "#ffffff"
  ground: "#eef2ee"
  shell-green: "#0f5a43"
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
  number:
    fontFamily: "Barlow Condensed"
    fontWeight: 800
  small:
    fontSize: 12px
rounded:
  none: 0px
spacing:
  gutter: 16px
  content: 960px
components:
  button-primary:
    backgroundColor: "{colors.shell-green}"
    textColor: "{colors.paper}"
    height: 46px
  slot-first:
    backgroundColor: "{colors.cat-rice}"
    textColor: "{colors.paper}"
---

# Design System: 単価ナビ

## Overview
生協の注文カタログが手本。白い紙面に、深緑のサイト帯とカテゴリごとの色帯を置く。単価は注文書の「記入欄」（枠で囲んだ箱）に入れ、1位だけ箱を塗りつぶす。Operate モード：一目で比べて購入ボタンを押せることを最優先にし、装飾はしない。

## Colors
### Primary
- **shell-green** はサイトヘッダーと購入ボタンの色。ボタンはこの1色に固定する。
### Tertiary（カテゴリ色）
- 各カテゴリの帯（band）、1位の記入欄、順位数字、カードと早見表の上の線、ほかのカテゴリの四角マーカーに使う。いくつものカテゴリが並ぶ画面では、数字に色を付けない。`body.cat-*` で `--cat` / `--cat-soft` を切り替える。
### Neutral
- ground（背景）、paper（行カード）、line（罫線）、muted（補足文字）。
### Named Rules
- **購入ボタンは常に緑**：カテゴリ色はボタンに使わない。
- **安さの印は good-green だけ**：「中央値より○%安い」のバッジ専用。

## Typography
- 本文は日本語ゴシックのシステムフォント（外部CDNなし）。数字だけ Barlow Condensed（latin のみ自前配信）。
### Hierarchy
- h1：帯の中で 1.45–1.75rem。単価の数字は記入欄内で最大。小さい文字は 12・13・14・15px の4段だけ（.75／.8125／.875／.9375rem）。
- 見出しと商品名は `word-break: auto-phrase` で文節改行。

## Layout
- 最大幅 960px、左右 16px。商品行はモバイルで「順位｜画像｜名前」→「記入欄＋合計」→「ボタン」の3段、900px 以上で5列（48/96/1fr/268/216px）。
- スマホの最初の画面に1位の行とボタンが見えること。

## Elevation & Depth
- 影は使わない。区切りは 1px の罫線と背景色の差だけ。

## Shapes
- 角丸なし（カタログの罫線表）。

## Components
- **band**：カテゴリ色の帯。パンくず・h1・facts（最安／中央値／比較／更新）。
- **jump / shelf**（トップ）：売り場（飲み物・食品・日用品・ペット用品）ごとの見出しと棚。jump は上に固定する移動用の帯。
- **トップのカード**：カテゴリ色は上の 4px の線だけに使い、名前と単価は墨色で置く（25色の帯が並ぶと、主役の数字より色が目立つため）。名前・画像・単価・商品名・割合の5段は subgrid でとなりと高さをそろえる。早見表の見出しも同じ形。
- **guide**（トップの下）：早見表とランキング一覧への案内。罫線で区切った行。
- **chk**（トップ・早見表・カテゴリ）：「その値段、安い？」の記入欄。値段の欄だけ太い枠。答えは言葉（安い／やや安い／やや高い／高い）と、比べた商品の中での位置の棒で出す。カテゴリページでは畳んで置き、1位の商品を最初の画面に残す。答えのあとは「いちばん安い商品は同じ量で約○円」と、一覧へのボタン（線だけ）につなぐ。
- **hayami**：量ごとの「これ以下は安い／中央値」の表。列の幅は固定し、どの表でも数字の位置をそろえる。飲み物は量の横に「2L×9本分」を添える。早見表のページは売り場ごとに分け、上に jump を置く。
- **season**（トップ）：`config/seasons.json` の時期の商品と最安。
- **versus**（トップの下のほう）：「値札が安い商品」と「単価が安い商品」の実例を日替わりで1組。訳あり品は使わず、値札が安い側は中央値に近い商品を選ぶ。
- **meter**：記入欄の中の棒。右端は中央値（一覧にもっと高い商品があればその値段）。短いほど安い。
- **tabs**：サブランキングへのタブ。現在地は aria-current と下線。右端はぼかして、横に続きがあることを見せる。
- **item**：順位・画像・名前・メタ・記入欄（slot）・合計とバッジ・ボタン。記入欄の右に「量・払う金額（横に「送料無料」）・割合」を縦に並べ、量の書き方が長いカテゴリでも行の高さをそろえる。
- **spark**（推移）：文字は図の外に置く（図と一緒に縮んで読めなくなるため）。値段が動いていなければ図は出さず、文だけにする。
- **toc**：全ページ共通の横の目次（売り場ごとの全カテゴリ）。幅1200px以上は左に固定、それより狭い画面はサイト帯の「目次」ボタンで左から開く（popover、JavaScriptなし）。いまのカテゴリに、カテゴリ色の淡い地と四角を付ける。
- **others**：同じ売り場のカテゴリだけ。全カテゴリはフッターにある。
- **fold**：選び方とランキング説明は details で畳む（文字を減らす）。
- **catalog**：トップのカテゴリカード。スマホ2列（奇数で余る最後の1枚は横長）、パソコンは4〜5列。3枚以下の売り場は横に並べる。

## Motion
性格は「きちんと・控えめ」。`.claude/skills/motion-design` の Corporate を基準にする。
- 時間は 160ms（反応）／240ms（ページ移動）／600ms（見せ場）の3つ、曲線は `--ease-out` に統一。
- 1画面で動く主役は1か所：トップは versus の棒、一覧は1位の棒。中身を隠してから出す演出（スクロールで浮き出るなど）はしない。
- ページ移動は CSS の `@view-transition`。未対応のブラウザではふつうに切り替わる。
- `prefers-reduced-motion` のときは動かさない。JavaScript の動きのライブラリ（GSAP など）は入れない。

## Do's and Don'ts
- Do：広告の表記（上部の帯の「広告を含みます」と、フッターの1文の両方。枠や色で目立たせず、読める大きさと濃さは保つ）、rel="nofollow sponsored noopener"、Yahoo!クレジットは必ずそのまま残す。
- Do：押下時 scale(.97)、prefers-reduced-motion を尊重。
- Don't：根拠のない数字や「おすすめNo.1」などの表現を足さない。
- Don't：外部CDN・重いWebフォント・ダークモード切替を足さない。
