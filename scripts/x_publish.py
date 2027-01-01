"""その日のデータの文章を、Buffer（予約投稿サービス）の公式API経由で X に投稿する（1日3回：朝・昼・夜、0円）。

X の公式APIは有料、ブラウザの自動操作は X の規約違反のため、どちらも使わない（D28）。
環境変数: BUFFER_API_KEY（GitHub Secrets。値は表示しない）, SITE_URL
未設定なら何もしない。同じ日の同じ時間帯は二度投稿しない（data/x_posted.json に記録）。
  --slot morning|noon|evening  時間帯（省略時は朝）。夜はその日の夜の寸劇の動画（D96）。動画を用意できない日は、リンクなしの問いかけ
  --preview  投稿せず文章だけ表示
  --check    投稿せず、つながっている X アカウント名だけ確認
仕様: https://developers.buffer.com/guides/your-first-post.html（2026-12-22 確認）
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import JST, ROOT  # noqa: E402
from x_page import LIMIT, SLOTS, make_texts, pick, weight  # noqa: E402

POSTED = ROOT / "data/x_posted.json"
API = "https://api.buffer.com"


def _gql(query: str, variables: dict | None = None) -> dict:
    key = os.environ["BUFFER_API_KEY"].strip()
    if not key.isascii() or " " in key:  # 伏せ字（•••）や説明文をコピーした場合
        raise RuntimeError("BUFFER_API_KEY がキーの形ではありません（伏せ字や日本語が入っています）。作り直して登録してください")
    req = urllib.request.Request(
        API, data=json.dumps({"query": query, "variables": variables or {}}).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": "tanka-navi"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace").replace(key, "***")[:500]
        raise RuntimeError(f"Buffer API {err.code}: {detail}") from None
    if res.get("errors"):
        raise RuntimeError(f"Buffer API: {json.dumps(res['errors'], ensure_ascii=False).replace(key, '***')[:500]}")
    return res["data"]


def x_channel() -> dict:
    """つながっている X アカウントを返す。誤投稿を防ぐため、1つに決まらなければ止める。"""
    found = []
    for org in _gql("query { account { organizations { id } } }")["account"]["organizations"]:
        q = "query($id: OrganizationId!) { channels(input: { organizationId: $id }) { id name service } }"
        found += [{**c, "org": org["id"]} for c in _gql(q, {"id": org["id"]})["channels"] if c["service"] == "twitter"]
    if len(found) != 1:
        names = "、".join(c["name"] for c in found) or "なし"
        raise RuntimeError(f"Buffer につなぐ X アカウントは1つだけにしてください（今: {names}）")
    return found[0]


def today_text(day: dt.date, slot: int = 0) -> tuple[str, str | None]:
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    cat = pick(cats, day, slot)
    texts = make_texts(cat, json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8")), day, slot)
    url = f"{os.environ.get('SITE_URL', '').rstrip('/')}/{cat['slug']}/"
    if not texts:
        return cat["slug"], None
    return cat["slug"], texts[0] if slot == 2 else f"{texts[0]}\n{url}"


def skit_text(meta: dict) -> str:
    """Instagram の説明文から、X の長さに合う文を作る。答え（単価）は書かず、動画で見てもらう。PRと声のクレジットは必ず残す。"""
    cap = meta["caption"]
    title = cap.split("\n")[0]
    sides = re.findall(r"^(\S+ [\d,]+円) → (1\S*?あたり|\d+\S*?あたり)", cap, re.M)
    art, credit = re.search(r"^人と商品は(イラスト|CG)です", cap, re.M), re.search(r"^音声：.+$", cap, re.M)
    when = re.search(r"（(\d+月\d+日)時点", cap)
    if len(sides) != 2 or not (art and credit and when) or "PR" not in title:
        raise RuntimeError("寸劇の説明文が、いつもの形ではありません")
    (a, per), (b, _) = sides
    titles = [title]
    if m := re.match(r"([\d,]+円)の(.+)、本当に安い？", title):  # いつもの寸劇。裁判の回は元の1行目のまま
        pay, name = m.groups()
        new = [f"【取り調べ中】{pay}の{name}が「安い」と言い張っています｜PR", f"この{name}、{pay}。刑事は疑っています｜PR", f"{name}が取り調べ室へ。「{pay}は安い」は本当か｜PR"]
        k = sum(map(int, re.findall(r"\d+", when[1]))) % 3
        titles = new[k:] + new[:k] + titles  # 長すぎる日は次の言い方にする
    for title in titles:
        text = (f"{title}\n\nA {a}\nB {b}\n{per}で安いのはどっち？\n\n"
                f"（{when[1]}・Yahoo!ショッピング。絵は{art[1]}）\n{credit[0]}")
        if weight(text) <= LIMIT:
            return text
    raise RuntimeError("寸劇の文章が X の文字数を超えます")


def tonight(day: dt.date, org: str) -> tuple[str, str, str] | None:
    """今夜の寸劇の（商品、文章、Buffer に送った動画の番号）。用意できなければ None（いつもの文章を投稿する）。ここではまだ投稿しない。"""
    import ig_publish
    import tiktok_publish  # こちらも x_publish を読み込むため、使うときに読む
    try:
        meta = json.loads(ig_publish._fetch(f"{os.environ['SITE_URL'].rstrip('/')}/ig/reel.json"))
        if meta["date"] != day.isoformat() or meta.get("format") not in ("skit", "court"):
            raise RuntimeError(f"今夜の寸劇がありません（最後は {meta['date']} {meta.get('format')}）")
        text = skit_text(meta)
        return meta["category"], text, tiktok_publish.upload(ig_publish._fetch(meta["video"]), org)
    except (RuntimeError, OSError, KeyError, ValueError) as err:
        print(f"::warning::寸劇の動画を用意できないため、文章を投稿します: {str(err)[:200]}")
        return None


def main() -> int:
    day = dt.datetime.now(JST).date()
    name = sys.argv[sys.argv.index("--slot") + 1] if "--slot" in sys.argv else SLOTS[0]
    slot = SLOTS.index(name)
    key = day.isoformat() + (f"-{name}" if slot else "")  # 朝はこれまでの記録と同じ形
    slug, text = today_text(day, slot)
    if "--preview" in sys.argv:
        print(text)
        return 0
    if not os.environ.get("BUFFER_API_KEY"):
        print("::warning::BUFFER_API_KEY が未設定のため、Xへの投稿をスキップしました")
        return 0
    channel = x_channel()
    if "--check" in sys.argv:
        print(f"x: Buffer につながりました。投稿先のXアカウント: {channel['name']}")
        return 0
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if key in posted:
        print(f"x: {key} は投稿済みのためスキップ")
        return 0
    if not text or not os.environ.get("SITE_URL", "").startswith("https://"):
        print("::warning::X用のデータかサイトのURLが足りないため投稿しませんでした")
        return 0
    film = tonight(day, channel["org"]) if name == "evening" else None
    if film:
        slug, text = film[:2]
    res = _gql("""mutation($input: CreatePostInput!) { createPost(input: $input) {
        ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""",
               {"input": {"text": text, "channelId": channel["id"], "schedulingType": "automatic", "mode": "shareNow",
                          **({"assets": [{"video": {"id": film[2]}}]} if film else {})}})
    post = res["createPost"].get("post")
    if not post:
        raise RuntimeError(f"Buffer が投稿を受け付けませんでした: {res['createPost'].get('message')}")
    # 受け付けられた時点で記録する（この後の確認に失敗しても、二重に投稿しないため）
    posted[key] = {"category": slug, "buffer_post_id": post["id"], "format": "動画：寸劇" if film else text.split("\n")[0][:40], "at": dt.datetime.now(JST).isoformat(timespec="minutes")}
    POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"x: {key} {slug} を {channel['name']} あてに受け付けました")
    state: dict = {}
    for _ in range(60 if film else 12):  # 動画は処理に時間がかかる
        time.sleep(5)
        state = _gql("query($id: PostId!) { post(input: { id: $id }) { status externalLink } }", {"id": post["id"]})["post"]
        if state["status"] == "sent":
            print(f"x: 投稿できました {state.get('externalLink') or ''}")
            return 0
        if state["status"] == "error":
            raise RuntimeError("X への送信に失敗しました。Buffer の画面で理由を確認してください")
    print(f"::warning::X への送信完了を確認できませんでした（状態: {state.get('status')}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
