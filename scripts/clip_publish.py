"""目で確認ずみの動画（static/clips/）を、X と Threads に投稿する（D78）。

使い方: python scripts/clip_publish.py x|threads <動画の名前> [--preview]
文章は static/clips/clips.json。同じ動画は同じSNSに二度投稿しない。
X は Buffer に動画を送って投稿、Threads は公式API（動画は公開サイトの /clips/ から受け取ってもらう）。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import threads_publish as th  # noqa: E402
import tiktok_publish as tt  # noqa: E402
import x_publish as xp  # noqa: E402

JST, ROOT = xp.JST, xp.ROOT
CLIPS = ROOT / "static/clips"


def weight(text: str) -> int:
    """X の文字数。半角は1、日本語は2。280まで。"""
    return sum(1 if ord(c) < 0x1100 else 2 for c in text)


def to_x(name: str, clip: dict) -> tuple[dict, str]:
    ch = xp.x_channel()
    asset = tt.upload((CLIPS / f"{name}.mp4").read_bytes(), ch["org"], f"{name}.mp4")
    res = xp._gql("""mutation($input: CreatePostInput!) { createPost(input: $input) {
        ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""", {"input": {
        "text": clip["x"], "channelId": ch["id"], "schedulingType": "automatic", "mode": "shareNow", "assets": [{"video": {"id": asset}}]}})
    post = res["createPost"].get("post")
    if not post:
        raise RuntimeError(f"Buffer が投稿を受け付けませんでした: {res['createPost'].get('message')}")
    return {"buffer_post_id": post["id"]}, post["id"]


def to_threads(name: str, clip: dict) -> tuple[dict, str]:
    base = os.environ["SITE_URL"].rstrip("/")
    video = f"{base}/clips/{name}.mp4"
    with urllib.request.urlopen(urllib.request.Request(video, method="HEAD"), timeout=30) as r:
        if int(r.headers.get("Content-Length", 0)) != (CLIPS / f"{name}.mp4").stat().st_size:
            raise RuntimeError("公開サイトの動画が、確認ずみの動画と違います")
    # 声がAI音声なので、AIのラベルを付ける
    box = th._call("POST", "me/threads", {"media_type": "VIDEO", "video_url": video, "text": f"{clip['threads']}\n\n{base}/{clip['category']}/", "is_made_with_ai": "true"})["id"]
    for _ in range(40):
        time.sleep(10)
        st = th._call("GET", box, {"fields": "status,error_message"})
        if st.get("status") == "FINISHED":
            media = th._call("POST", "me/threads_publish", {"creation_id": box})["id"]
            return {"media_id": media}, media
        if st.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threadsの動画の処理に失敗しました: {st.get('error_message')}")
    raise RuntimeError("Threadsの動画の処理が時間内に終わりませんでした（投稿はしていません）")


def confirm(sns: str, post: str) -> None:
    if sns == "threads":
        print("threads: 投稿できました", th._call("GET", post, {"fields": "permalink"}).get("permalink"))
        return
    state: dict = {}
    for _ in range(30):
        time.sleep(10)
        state = xp._gql("query($id: PostId!) { post(input: { id: $id }) { status externalLink } }", {"id": post})["post"]
        if state["status"] == "sent":
            print("x: 投稿できました", state.get("externalLink") or "")
            return
        if state["status"] == "error":
            raise RuntimeError("X への送信に失敗しました。Buffer の画面で理由を確認してください")
    print(f"::warning::X への送信完了を確認できませんでした（状態: {state.get('status')}）")


def main() -> int:
    sns, name = sys.argv[1], sys.argv[2]
    clip = json.loads((CLIPS / "clips.json").read_text(encoding="utf-8"))[name]
    if "--preview" in sys.argv:
        print(clip[sns])
        return 0
    path = {"x": xp.POSTED, "threads": th.POSTED}[sns]
    posted = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if any(k.endswith(f"-clip-{name}") for k in posted):
        print(f"{sns}: {name} は投稿済みのためスキップ")
        return 0
    ids, post = {"x": to_x, "threads": to_threads}[sns](name, clip)
    now = dt.datetime.now(JST)
    # 受け付けられた時点で記録する（この後の確認に失敗しても、二重に投稿しないため）
    posted[f"{now.date().isoformat()}-clip-{name}"] = {"category": clip["category"], "format": clip["format"], "at": now.isoformat(timespec="minutes"), **ids}
    path.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    confirm(sns, post)
    return 0


if __name__ == "__main__":
    sys.exit(main())
