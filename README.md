# 最安挑戦ナビ

Yahoo!ショッピングの食品・日用品を「1kgあたり」「1Lあたり」の価格に換算して比較するサイトです。
GitHub Actions が毎日、販売先の公式APIで商品を取得し、GitHub Pages に自動で公開します。費用はかかりません。

## しくみ

```
毎日 5:17（日本時間）GitHub Actions が起動
  ├─ scripts/fetch.py        販売先の商品検索API → 商品名から容量を読み取り、単価ランキングを作成
  ├─ data/ をコミット         最安単価の推移（history.json）を蓄積
  ├─ scripts/build.py        静的HTMLを生成
  ├─ scripts/check_site.mjs  Playwright で表示崩れ・PR表記・リンクを確認（問題があれば公開を中止）
  └─ GitHub Pages に公開
```

- 販売先のページをスクレイピングしたり自動操作したりはせず、**公式APIだけ**を使っています。
- 送料別の商品、「選べる」商品、容量が読み取れない商品は、誤った単価を出さないようにランキングから除外しています。
- カテゴリやキーワードは `config/categories.json` で変更できます。

## 初回セットアップ（運営者が行う作業）

現在の販売先は **Yahoo!ショッピング**（楽天は保留中）。

1. [Yahoo!デベロッパーネットワーク](https://developer.yahoo.co.jp/) で、Yahoo! JAPAN ID でログインし、アプリケーションを登録して **Client ID** を取得する。
2. [バリューコマース](https://www.valuecommerce.ne.jp/) にアフィリエイトサイトとして登録し、Yahoo!ショッピングのプログラムと提携する。テキスト広告の広告コードにある `sid` と `pid` を `config/categories.json` の `site.valuecommerce` に書く（公開リンクに含まれる番号なので秘密ではない）。
3. GitHub の **Settings → Secrets and variables → Actions** に `YAHOO_APP_ID`（Client ID）を登録する。
   - 任意: `YAHOO_VC_AFFILIATE_ID` を登録すると、設定ファイルの値より優先される（形式は `//ck.jp.ap.valuecommerce.com/servlet/referral?sid=…&pid=…&vc_url=`）。
4. **Actions** タブで「毎日更新して公開」を **Run workflow** で実行する。

公開URL: https://tanka-navi.github.io/

## 開発

```bash
python -m pytest -q          # テスト
python scripts/build.py      # サイト生成（site/）
npm install && node scripts/check_site.mjs --screenshots shots   # 表示チェック
```

## Instagram の自動投稿

毎朝のサイト更新で、その日のデータからカルーセル投稿（画像5枚とキャプション）を作り、`/ig/latest.json` として公開します。
Instagram は動画（リール、毎日20:37）だけを自動投稿します。画像は「Instagramに投稿」ワークフローを手動で動かしたときだけ投稿します（D38）。

運営者の準備（1回だけ）:
1. Instagram のアカウントをプロアカウント（クリエイターまたはビジネス）にする。プロフィールのリンクに `https://tanka-navi.github.io/` を入れる。
2. [Meta for Developers](https://developers.facebook.com/) でアプリを作り、Instagram API（Instagramログイン）の設定画面で自分のアカウントを追加して、アクセストークンを発行する。
3. GitHub の Secrets に `IG_USER_ID`（InstagramのユーザーID）と `IG_ACCESS_TOKEN`（アクセストークン）を登録する。

アクセストークンには有効期限（長期トークンで約60日）があります。[要確認] 期限が切れたら投稿が失敗するので、発行し直して Secrets を更新してください。

## Threads の自動投稿
毎日 12:13 に、その日のデータから作った文章を投稿します（`scripts/threads_publish.py`、`.github/workflows/threads-post.yml`）。
Secrets に `THREADS_ACCESS_TOKEN`（権限: threads_basic, threads_content_publish）が必要です。なければ何もしません。
投稿せずに確認: Actions の「Threadsに投稿」を mode=check で実行。文章だけ見る: `python scripts/threads_publish.py --preview`

## X の自動投稿
毎日 8:11 に、Buffer（無料プラン）の公式API経由で投稿します（`scripts/x_publish.py`、`.github/workflows/x-post.yml`）。
Secrets に `BUFFER_API_KEY` が必要です。なければ何もしません。Buffer につなぐ X アカウントは1つだけにします（複数あると誤投稿を防ぐため止まります）。
投稿せずに確認: Actions の「Xに投稿」を mode=check で実行。
予備の手動投稿ページ: `/x-post/`（`scripts/x_page.py` が毎朝作る。自動投稿と同じ文章なので、両方は使わない）。
