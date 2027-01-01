"""その日のデータから短い文章を作り、Threads に投稿する（公式API・1日1回）。

環境変数: THREADS_ACCESS_TOKEN（GitHub Secrets。値は表示しない）, SITE_URL
未設定なら何もしない。同じ日付は二度投稿しない（data/threads_posted.json に記録）。
  --preview  投稿せず文章だけ表示
  --check    投稿せず、トークンのアカウント名だけ確認
手順: コンテナ作成（POST me/threads）→ 公開（POST me/threads_publish）。
2026-12-22 に投稿の成功を確認。トークンは約60日で切れる。延長すると別のトークンが発行され、Secrets を自動で
書き換えられないため、期限前に運営者に作り直してもらう（期限は docs/pdca-log.md と週次PDCAの手順を参照）。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, ROOT, UNIT_LABEL, amount, one, quiz, size_of, wakeari, with_pr  # noqa: E402
from ig_build import active, pick_category  # noqa: E402

POSTED = ROOT / "data/threads_posted.json"
API = "https://graph.threads.net/v1.0"
LIMIT = 500 - 60  # 残りは、URLを本文に入れるときのため
TOPIC = "節約"  # 投稿のトピック。公式が「興味のある人に見つけてもらう方法」としてすすめている（D95）
BAD_LINK = "4279047"  # Invalid Link Attachment


def pick(cats: list[dict], day: dt.date) -> dict:
    """同じ日の Instagram と違うカテゴリを順番に選ぶ。"""
    usable = [c for c in active(cats, day) if c["slug"] != pick_category(cats, day)["slug"]]
    return usable[day.toordinal() % len(usable)]


def make_text(cat: dict, data: dict, day: dt.date) -> str | None:
    items, prices = data.get("items") or [], data.get("all_unit_prices") or []
    if len(items) < 3 or len(prices) < 5:
        return None
    per, w, amt = UNIT_LABEL[cat["unit"]][1], one(cat["unit"]), amount(cat["unit"])
    name = cat["name"].replace("豆・粉", "")
    up = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
    when = f"{up.month}/{up.day}時点・Yahoo!ショッピング"
    med, top = statistics.median(prices), items[0]
    low, mid, n = f"{top['unit_price']:,.0f}円{wakeari(top)}", f"{med:,.0f}円", len(prices)
    gap, over = f"{med - top['unit_price']:,.0f}円", sum(p >= min(prices) * 2 for p in prices)
    # Threads は返信と会話で広がる（Meta の公式記事）。数字の一覧ではなく、ひとつの話と、答えやすい質問ひとつにする（D99）
    bodies = [
        f"「{name}、{w}いくら？」に即答できたら、かなりの買い物上手だと思う。\n\n送料無料の{n}商品を並べると、中央値は{mid}。いちばん安いのは{low}でした。\n\n計算は「値段÷{amt}」だけ。おうちのは、いくらでしたか？",
        f"値札の「安い」を、うのみにしたくない人へ。\n\n値段だけじゃなく、量も見る。それだけで見え方が変わります。\n\n今回は{name}。{w}にそろえると、中央値は{mid}、いちばん安い商品は{low}。同じ{w}で{gap}ちがいました。\n\n次にくらべてほしいもの、ありますか？",
        f"{name}{w}、{mid}。これ、高い？ 安い？\n\n答えは「ふつう」。送料無料の{n}商品の、ちょうど中央値です。いちばん安いのは{low}でした。\n\n「うちはもっと安い」という人、どこで買っているか教えてほしいです。",
    ]
    more = [None] * 3  # 使えない日がある型
    if 0.25 <= over / n < 0.95:  # 割合が小さい日は使わない（D64 と同じ基準）
        more[0] = (f"{name}の約{over / n * 10:.0f}割が、最安の2倍以上の値段でした。\n\n{n}商品のうち{over}商品です。{w}にそろえて、送料無料どうしでくらべた結果です。最安は{low}、中央値は{mid}。\n\n{name}を選ぶとき、値段のほかに何を見ていますか？")
    if q := quiz(data, day, cat.get("kinds")):  # 意外性・共感・問いかけの型（team/rules/sns-principles.md）
        ok, ng = q[q["answer"]], q[q["tag"]]
        priced = lambda x: f"{size_of(x, cat['unit'])} {x['price']:,}円"  # noqa: E731
        each = lambda x: f"{w} {x['unit_price']:,.0f}円"  # noqa: E731
        more[1:] = [
            f"{ng['price']:,}円の{name}より、{ok['price']:,}円のほうが安い。\n\n書きまちがいではありません。{per}の話です。\n\n{priced(ng)}\n→ {each(ng)}\n\n{priced(ok)}\n→ {each(ok)}\n\n値札は上が安い。でも{per}は下が安い。量がちがうと、値札だけではくらべられないんですよね。\n\n買うとき、量まで見ていますか？",
            f"正直に教えてください。{name}、ちょっとずつ買う派？ どーんと買う派？\n\nいまの値段だと、\n少ないほう　{priced(ng)}（{each(ng)}）\n多いほう　{priced(ok)}（{each(ok)}）\n\n{per}なら、多いほうが安い。でも、置き場所や使い切れるかもありますよね。\n\nどっち派か、理由も聞きたいです。",
        ]
    k = day.toordinal() % 6  # いつもの型と交互に出す。使えない日は、前後の日と重ならない別の型にする
    body = (more[k // 2] or bodies[(k // 2 + 2) % 3]) if k % 2 else bodies[k // 2]
    text = with_pr(f"{body}\n\n（{when}。価格は変わります）")
    return text if len(text) <= LIMIT else None


def _call(method: str, path: str, params: dict) -> dict:
    token = os.environ["THREADS_ACCESS_TOKEN"].strip()
    data = urllib.parse.urlencode({**params, "access_token": token})
    url = f"{API}/{path}"
    req = urllib.request.Request(f"{url}?{data}") if method == "GET" else \
        urllib.request.Request(url, data=data.encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace").replace(token, "***")[:500]
        raise RuntimeError(f"Threads API {e.code} ({path}): {detail}") from None


def _publish(params: dict) -> str:
    params = {"media_type": "TEXT", **params}
    try:
        box = _call("POST", "me/threads", {**params, "topic_tag": TOPIC})["id"]
    except RuntimeError as err:  # ここは投稿の前なので、送り直しても二重投稿にならない
        if "topic" not in str(err).lower():
            raise
        print("::warning::Threads がトピックを受け付けなかったため、付けずに投稿します")
        box = _call("POST", "me/threads", params)["id"]
    for _ in range(12):
        time.sleep(5)
        st = _call("GET", box, {"fields": "status,error_message"})
        if st.get("status") == "FINISHED":
            break
        if st.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threadsの処理に失敗しました: {st.get('error_message')}")
    return _call("POST", "me/threads_publish", {"creation_id": box})["id"]


def publish(text: str, link: str) -> str:
    """リンクカード付きで投稿する。カードを断られたとき（2026-12-23 に発生）だけ、URLを本文に入れて投稿し直す。"""
    try:
        return _publish({"text": text, "link_attachment": link})
    except RuntimeError as err:
        if BAD_LINK not in str(err):  # 投稿できたか分からない失敗では、二重投稿を避けるため送り直さない
            raise
        print("::warning::Threads がリンクカードを受け付けなかったため、URLを本文に入れて投稿します")
        return _publish({"text": f"{text}\n{link}"})


def main() -> int:
    day = dt.datetime.now(JST).date()
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    cat = pick(cats, day)
    text = make_text(cat, json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8")), day)
    if "--preview" in sys.argv:
        print(text)
        return 0
    if not os.environ.get("THREADS_ACCESS_TOKEN"):
        print("::warning::THREADS_ACCESS_TOKEN が未設定のため、Threadsへの投稿をスキップしました")
        return 0
    if "--check" in sys.argv:
        print(f"threads: トークンは有効です。投稿先 @{_call('GET', 'me', {'fields': 'username'}).get('username')}")
        return 0
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if day.isoformat() in posted:
        print(f"threads: {day} は投稿済みのためスキップ")
        return 0
    if not text:
        print("::warning::Threads用のデータが足りないため投稿しませんでした")
        return 0
    link = f"{os.environ.get('SITE_URL', '').rstrip('/')}/{cat['slug']}/"
    media = publish(text, link)
    posted[day.isoformat()] = {"category": cat["slug"], "media_id": media, "format": text.split("\n")[0][:40], "at": dt.datetime.now(JST).isoformat(timespec="minutes")}
    POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"threads: {day} {cat['slug']} を投稿しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
