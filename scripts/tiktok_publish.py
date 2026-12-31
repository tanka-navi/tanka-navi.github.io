"""Instagram と同じリール動画を、Buffer（予約投稿サービス）の公式API経由で TikTok に投稿する（毎日、0円）。

環境変数: BUFFER_API_KEY（GitHub Secrets。値は表示しない。動画を送るため assets:write の権限が必要）, SITE_URL
Buffer に TikTok がつながっていなければ、何もせず終わる。同じ日付は二度投稿しない（data/tiktok_posted.json に記録）。
  --check  投稿せず、ファイルを送る権限と、つながっている TikTok アカウント名だけ確認
仕様（2026-12-23 確認）: https://developers.buffer.com/guides/hosting-media.html と types/TikTokPostMetadataInput.html
"""
from __future__ import annotations

import base64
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
from ig_publish import _fetch  # noqa: E402
from x_publish import _gql  # noqa: E402

POSTED = ROOT / "data/tiktok_posted.json"
UPLOAD = "https://uploads.buffer.com/uploads"


def tiktok_channel() -> dict | None:
    """つながっている TikTok を返す（なければ None）。2つ以上なら誤投稿を防ぐため止める。"""
    found = []
    for org in _gql("query { account { organizations { id } } }")["account"]["organizations"]:
        q = "query($id: OrganizationId!) { channels(input: { organizationId: $id }) { id name service } }"
        found += [{**c, "org": org["id"]} for c in _gql(q, {"id": org["id"]})["channels"] if c["service"] == "tiktok"]
    if len(found) > 1:
        raise RuntimeError(f"Buffer につなぐ TikTok は1つだけにしてください（今: {'、'.join(c['name'] for c in found)}）")
    return found[0] if found else None


def upload(video: bytes, org: str, name: str = "reel.mp4") -> str:
    """動画を Buffer に送り、投稿に付けるための番号を返す。"""
    key = os.environ["BUFFER_API_KEY"].strip()
    b64 = lambda s: base64.b64encode(s.encode()).decode()  # noqa: E731
    req = urllib.request.Request(UPLOAD, data=video, method="POST", headers={
        "Authorization": f"Bearer {key}", "Tus-Resumable": "1.0.0", "User-Agent": "tanka-navi",
        "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(video)),
        "Upload-Metadata": f"filename {b64(name)},organizationId {b64(org)}"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            asset = json.load(r)
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace").replace(key, "***")[:400]
        if err.code == 403 and "insufficient_scope" in detail:
            raise RuntimeError("BUFFER_API_KEY に動画を送る権限（assets:write）がありません。権限を付けて作り直してください") from None
        raise RuntimeError(f"Buffer への動画の送信に失敗しました {err.code}: {detail}") from None
    if asset.get("status") != "ready":
        raise RuntimeError(f"Buffer が動画を準備できませんでした: {asset.get('status')}")
    return asset["id"]


def _redo() -> tuple[dict, bytes] | None:
    """出し直し。REDO に日付があれば、目で確認ずみの data/redo/<日付>.mp4 をそのまま使う（D41）。"""
    day = os.environ.get("REDO", "").strip()
    if not day:
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise RuntimeError("REDO は 2026-12-24 の形で指定してください")
    d = ROOT / "data/redo"
    return json.loads((d / f"{day}.json").read_text(encoding="utf-8")), (d / f"{day}.mp4").read_bytes()


def main() -> int:
    if not os.environ.get("BUFFER_API_KEY"):
        print("::warning::BUFFER_API_KEY が未設定のため、TikTokへの投稿をスキップしました")
        return 0
    if "--check" in sys.argv:  # 小さな画像を試しに送る（投稿には使わず、7日で Buffer から自動で消える）
        org = _gql("query { account { organizations { id } } }")["account"]["organizations"][0]["id"]
        upload((ROOT / "static/icon.png").read_bytes(), org, "icon.png")
        print("tiktok: ファイルを送る権限があります")
    channel = tiktok_channel()
    if not channel:
        print("::notice::Buffer に TikTok がつながっていないため、投稿をスキップしました")
        return 0
    if "--check" in sys.argv:
        print(f"tiktok: Buffer につながりました。投稿先: {channel['name']}")
        return 0
    slot = os.environ.get("SLOT", "").strip()  # skit=昼の2本目（寸劇、D73）。空なら夜の動画
    redo, today = _redo(), dt.datetime.now(JST).date().isoformat()
    key = f"{redo[0]['date']}-redo" if redo else today + (f"-{slot}" if slot else "")
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if key in posted:
        print(f"tiktok: {key} は投稿済みのためスキップ")
        return 0
    meta = redo[0] if redo else json.loads(_fetch(f"{os.environ.get('SITE_URL', '').rstrip('/')}/ig/{slot or 'reel'}.json"))
    if not redo and meta["date"] != today:
        raise RuntimeError(f"今日（{today}）の動画がありません。最後に作られたのは {meta['date']} です")
    asset = upload(redo[1] if redo else _fetch(meta["video"]), channel["org"])
    res = _gql("""mutation($input: CreatePostInput!) { createPost(input: $input) {
        ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""", {"input": {
        "text": meta["caption_tiktok"], "channelId": channel["id"], "schedulingType": "automatic", "mode": "shareNow",
        "assets": [{"video": {"id": asset}}],
        # TikTok の規則: 報酬を受けて他社の商品を紹介する投稿は開示が必須（しないと削除や制限の対象）。声はAI音声
        "metadata": {"tiktok": {"isBrandedContent": True, "isAiGenerated": True}}}})
    post = res["createPost"].get("post")
    if not post:
        raise RuntimeError(f"Buffer が投稿を受け付けませんでした: {res['createPost'].get('message')}")
    # 受け付けられた時点で記録する（この後の確認に失敗しても、二重に投稿しないため）
    posted[key] = {"category": meta["category"], "format": meta.get("format", "ranking"), "season": meta.get("season", ""), "ask": meta.get("ask", ""), **({"next": meta["next"]} if meta.get("next") else {}), "buffer_post_id": post["id"], "at": dt.datetime.now(JST).isoformat(timespec="minutes")}
    POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"tiktok: {key} {meta['category']} を {channel['name']} あてに受け付けました")
    state: dict = {}
    for _ in range(18):
        time.sleep(10)
        state = _gql("query($id: PostId!) { post(input: { id: $id }) { status externalLink } }", {"id": post["id"]})["post"]
        if state["status"] in ("sent", "error"):
            break
    if state.get("status") == "error":
        raise RuntimeError("Buffer から TikTok への投稿に失敗しました。Buffer の画面で理由を確認してください")
    print(f"tiktok: 状態 {state.get('status')} {state.get('externalLink') or ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
