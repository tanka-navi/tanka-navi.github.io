"""その日のデータから短い文章を作り、Threads に投稿する（公式API・1日1回）。

環境変数: THREADS_ACCESS_TOKEN（GitHub Secrets。値は表示しない）, SITE_URL
未設定なら何もしない。同じ日付は二度投稿しない（data/threads_posted.json に記録）。
  --preview  投稿せず文章だけ表示
  --check    投稿せず、トークンのアカウント名だけ確認
手順: コンテナ作成（POST me/threads）→ 公開（POST me/threads_publish）。
[要確認] Meta の公式ドキュメントを直接読めていないため、仕様は初回の実行結果で確認する。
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
from build import JST, ROOT, UNIT_LABEL, fmt_total  # noqa: E402
from ig_build import pick_category  # noqa: E402

POSTED = ROOT / "data/threads_posted.json"
API = "https://graph.threads.net/v1.0"
SKIP = {"protein"}  # 大豆とホエイが混ざり、差が大きく出すぎるため
LIMIT = 500


def pick(cats: list[dict], day: dt.date) -> dict:
    """同じ日の Instagram と違うカテゴリを順番に選ぶ。"""
    usable = [c for c in cats if c["slug"] not in SKIP and c["slug"] != pick_category(cats, day)["slug"]]
    return usable[day.toordinal() % len(usable)]


def make_text(cat: dict, data: dict, day: dt.date) -> str | None:
    items, prices = data.get("items") or [], data.get("all_unit_prices") or []
    if len(items) < 3 or len(prices) < 5:
        return None
    u, per = UNIT_LABEL[cat["unit"]]
    name = cat["name"].replace("豆・粉", "")
    up = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
    when = f"{up.month}/{up.day}時点・Yahoo!ショッピング"
    med, top = statistics.median(prices), items[0]
    low, mid, n = f"{top['unit_price']:,.0f}円", f"{med:,.0f}円", len(prices)
    size = f"{fmt_total(top['total'], cat['unit'])}で{top['price']:,}円"
    bodies = [
        f"{name}、1{u}いくらで買ってますか？\n\n送料無料の{n}商品を{per}で比べたら\n・いちばん安い：{low}\n・真ん中：{mid}\nでした。\n\nみなさんの家はどのくらい？",
        f"{name}は量がバラバラで、値札だけ見てもどれが安いか分かりにくい。\n\nなので{per}に直して{n}商品を並べてみました。\n\nいちばん安かったのは{low}（{size}）。\n真ん中の値段は{mid}でした。",
        f"{name}を買うときの目安メモ。\n\n{per}で{mid}が、送料無料の{n}商品の真ん中。\nこれより安ければ、安いほうの半分に入ります。\n\nちなみに最安は{low}でした。",
    ]
    text = f"【PR】{bodies[day.toordinal() % len(bodies)]}\n\n（{when}。価格は変わります）"
    return text if len(text) <= LIMIT else None


def _call(method: str, path: str, params: dict, root: bool = False) -> dict:
    token = os.environ["THREADS_ACCESS_TOKEN"].strip()
    data = urllib.parse.urlencode({**params, "access_token": token})
    url = f"{API.rsplit('/', 1)[0] if root else API}/{path}"
    req = urllib.request.Request(f"{url}?{data}") if method == "GET" else \
        urllib.request.Request(url, data=data.encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace").replace(token, "***")[:500]
        raise RuntimeError(f"Threads API {e.code} ({path}): {detail}") from None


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
        try:  # 期限の延長を試す（発行から24時間たたないと延長できない）。トークンの値は表示しない
            r = _call("GET", "refresh_access_token", {"grant_type": "th_refresh_token"}, root=True)
            same = r.get("access_token") == os.environ["THREADS_ACCESS_TOKEN"].strip()
            print(f"threads: 延長できました。残り約{r.get('expires_in', 0) // 86400}日 / 登録済みのトークンと{'同じ' if same else '別のトークンが発行された'}")
        except RuntimeError as err:
            print(f"threads: 期限の延長はまだできません（{str(err)[:300]}）")
        return 0
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if day.isoformat() in posted:
        print(f"threads: {day} は投稿済みのためスキップ")
        return 0
    if not text:
        print("::warning::Threads用のデータが足りないため投稿しませんでした")
        return 0
    link = f"{os.environ.get('SITE_URL', '').rstrip('/')}/{cat['slug']}/"
    box = _call("POST", "me/threads", {"media_type": "TEXT", "text": text, "link_attachment": link})["id"]
    for _ in range(12):
        time.sleep(5)
        st = _call("GET", box, {"fields": "status,error_message"})
        if st.get("status") == "FINISHED":
            break
        if st.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threadsの処理に失敗しました: {st.get('error_message')}")
    media = _call("POST", "me/threads_publish", {"creation_id": box})["id"]
    posted[day.isoformat()] = {"category": cat["slug"], "media_id": media}
    POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"threads: {day} {cat['slug']} を投稿しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
