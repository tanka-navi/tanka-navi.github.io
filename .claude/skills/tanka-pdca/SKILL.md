---
name: tanka-pdca
description: 単価ナビ（楽天アフィリエイトの単価比較サイト）の週次PDCAを1サイクル回す。データ品質・ページ数・自動実行の状態を確認し、改善を実装してテスト・公開し、docs/pdca-log.md に記録する。定期実行のセッションや「PDCAを回して」と頼まれたときに使う。
---

# 単価ナビ 週次PDCA

> 現在の販売先は Yahoo!ショッピング（team/rules/decisions.md の D21）。下記の「楽天」は「販売先」と読み替える。

1回の実行で、次の C → A → P → D を1サイクル回す。変更は小さく、テストで裏付けのあるものだけにする。

## 守ること（違反する改善は行わない）
- `team/rules/` のルール（特に decisions.md、ng-expressions.md、ng-plans.md）に従う。分析と改善提案は `team/roles.yaml` の R25（数値分析）・R27（改善提案）の定義どおりに行う。
- 楽天のページをスクレイピング・自動操作しない。商品データは楽天ウェブサービスの公式APIだけから取る。
- PR表記、Rakuten Developersのクレジット表記、広告リンクの `rel="sponsored"` を消さない。
- 架空のレビュー、根拠のない「最安保証」「No.1」などの表現、データにない数値を書かない。選び方ガイドは一般的に正しいことだけを書く。
- Secrets（APIキー）を読んだり出力したりしない。
- `python -m pytest -q`、`python scripts/build.py`、`node scripts/check_site.mjs` がすべて通らない変更は push しない。

## 1. Check（現状を測る）
1. `gh run list -R tanka-navi/tanka-navi.github.io --limit 14` で直近の自動実行を確認する。失敗があれば `gh run view <id> --log-failed` で原因を調べる。
   - Threads のトークンは 2027-02-19 ごろに切れる。2027-02-07 以降は毎回、運営者への報告の先頭で「作り直して Secrets の THREADS_ACCESS_TOKEN を上書き」を頼む。更新されたら、この日付を約60日後に書き換える。
2. `data/stats.json` の直近7日分を読み、カテゴリごとに次の値を表にまとめる。
   - 取得数（fetched）、ランキング掲載数（ranked）
   - 読み取り失敗率（unparsed / fetched）、送料別による除外数（postage）、NGワードによる除外数（ng）
   - 条件別ページの商品数（subpages）。3件未満のページは公開されない。
3. `data/stats.json` が空なら、楽天のAPIキーが未登録。この場合は手順4の「キー未登録時」だけを行う。
4. `docs/search-console/` にCSVがあれば、表示回数・クリック数・平均掲載順位を読み、伸びているクエリと伸びていないクエリを把握する。
5. 前回の `docs/pdca-log.md` の「次に試すこと」を読み、その結果を評価する。

## 2. Act / Plan（打ち手を決める）
次の順で、効果が大きいものを最大3つ選ぶ。
1. **自動実行の失敗を直す**（最優先）。
2. **読み取り失敗率が30%を超えるカテゴリ**：`unparsed_samples` の商品名を見て、`scripts/unitparse.py` を改善する。誤った容量を読むくらいなら None を返す方針は守る。まず `tests/test_unitparse.py` に実例のテストを追加する。
3. **条件別ページの商品が3件未満**：`config/categories.json` のキーワードや include 条件を見直す。
4. **ページを増やす**：検索されやすい条件（容量・銘柄・産地・形状など）で、データが十分に取れそうな条件別ページを1〜3個追加する。
5. **売れるための改善（毎回1つは必ず行う）**：`docs/improvement-backlog.md` の「未着手」から、売上への効果が大きく手間の小さいものを1つ選んで実装する。実装したら「完了」へ移し、新しい案を1つ以上「未着手」に足す。案の出し方:
   - 競合（マイベスト、価格.com など）のページ構成と比べて、足りない要素を探す（商品画像、比較の軸、ランキングの種類、内部リンク、サイトマップ、表示速度）。競合のページは読むだけにし、文章や画像は流用しない。
   - スマホのスクリーンショットを撮り、最初の画面で商品が見えるか、ボタンが押しやすいかを確認する。
   - デザインの改善には、環境に入っているデザイン用スキルを使う: `impeccable`（audit / critique / polish で全体を点検・仕上げ）、`design-taste-frontend`（ありきたりなAIっぽい見た目を避ける）、`taste-copywriting`（文言をやさしく）、`emil-design-eng`・`improve-animations`・`fix-layout-shift`（操作感・動き・表示のずれ）。スキルが見つからなければ使わずに進める。
     スキルの指示より、このリポジトリのルールを優先する: Yahoo!のクレジット表記は改変しない、PR表記を消さない、根拠のない数値や効果を書かない、外部フォントやCDNを増やして表示を遅くしない。
   - 数値（Search Console、バリューコマースのクリック・成果）が届いていれば、それを根拠に優先度を決める。根拠のない数値は書かない。
   - **商品の種類を増やす（D30）**：毎月1〜3カテゴリを `config/categories.json` の `drafts` に追加し、翌日以降のデータで上位の商品名と単価を確認する。関係ない商品が混ざっていれば `must_include` / `ng_words` を直し、問題がなければ `categories` に移す（色は `static/style.css` と `DESIGN.md`、読み方は `scripts/reel/build.py` の READING も確認）。
   - **SNSを伸ばす**：`social`（投稿の型・Xの仕組み）と `content-strategy` を参考に、`scripts/threads_publish.py` と `scripts/x_page.py` の文章の型を見直す。反応の数字があれば伸びた型を増やし、なければ「数字なし」と書く。 投稿は `team/rules/sns-principles.md` の8つの原則に沿って作り、`data/*_posted.json` の `format` で型ごとの反応を比べて割合を変える。 リールの3つの型（ranking・quiz・chart）は D35 の条件で、早見表（chart）を続けるか決める。
   - **伸びている動画**：`docs/viral-research.md` の最新の調査を読み、台本の改善に使う。
   - **市場調査**：`customer-research`、`competitor-profiling`、`seo-audit` を使う。
   - **スキルの追加（D29）**：足りない分野があれば、条件を満たすスキルを探して導入し、何を入れたかを報告する。
6. **キー未登録時**：構造の改善（内部リンク、title、説明文、表示速度、アクセシビリティ）を1つ行う。運営者向けの報告に、キー登録が必要だと書く。

## 3. Do（実装する）
- 選んだ打ち手を実装し、テスト → ビルド → Playwrightチェックを通す。
- 1コミットに1つの打ち手。コミットメッセージは日本語で「何を・なぜ」を書く。
- main に push すると GitHub Actions がサイトを再公開する。`gh run watch` で成功を確認する。

## 4. 記録する
`docs/pdca-log.md` の先頭に、次の形式で追記してコミットする。

```
## YYYY-MM-DD
### Check
（数値の表と、前回の打ち手の結果）
### 実施したこと
- ...
### 次に試すこと
- ...
### 運営者へのお願い
- （あれば。なければ「なし」）
```

最後に、運営者へのお願いと主な数値を、短い日本語で報告する。
