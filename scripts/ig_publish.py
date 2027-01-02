"""公開済みの site/ig/latest.json を読み、Instagram にカルーセル投稿する（公式API）。

環境変数: IG_USER_ID, IG_ACCESS_TOKEN（GitHub Secrets。値は表示しない）, SITE_URL
未設定なら何もしない。同じ日付は二度投稿しない（data/ig_posted.json に記録）。

[要確認] API の仕様（ホスト・バージョン・パラメータ）は、開発中に Meta の公式ドキュメントを
直接読めなかったため、初回の実行結果で確認する。手順は「Instagram API with Instagram Login」の
コンテンツ公開（子コンテナ作成 → カルーセルコンテナ作成 → 処理完了を待つ → media_publish）。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POSTED = ROOT / "data/ig_posted.json"
VER = os.environ.get("IG_API_VERSION", "v23.0")


def _api() -> str:
    """トークンの形式でホストを選ぶ。IG… は Instagramログイン、EAA… は Facebookログイン（Graph API）。"""
    t = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    host = "graph.facebook.com" if t.startswith("EAA") else "graph.instagram.com"
    return f"https://{host}/{VER}"


def _call(method: str, path: str, params: dict) -> dict:
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    data = urllib.parse.urlencode({**params, "access_token": token}).encode()
    url = f"{_api()}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace").replace(token, "***")[:500]
        raise RuntimeError(f"Instagram API {e.code} ({path.split('/')[-1]}): {detail}") from None


def _upload(uri: str, body: bytes) -> None:
    if urllib.parse.urlparse(uri).hostname != "rupload.facebook.com":  # トークンを送る先を限定する
        raise RuntimeError("想定外のアップロード先です")
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    req = urllib.request.Request(uri, data=body, method="POST", headers={
        "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(body)),
        "Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            print("instagram: アップロード結果", r.read().decode("utf-8", "replace").replace(token, "***")[:300])
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"動画のアップロード {e.code}: {e.read().decode('utf-8', 'replace').replace(token, '***')[:500]}") from None


def _fetch(url: str) -> bytes:
    """公開サイトから取得する。一時的な 5xx や通信エラーは少し待って取り直す。"""
    for wait in (5, 15, 30, 60, None):
        try:
            with urllib.request.urlopen(f"{url}?t={int(time.time())}", timeout=60) as r:
                return r.read()
        except urllib.error.URLError as e:
            code = getattr(e, "code", 599)
            if code < 500 or wait is None:
                raise RuntimeError(f"公開サイトから取得できません（{code}）: {url}") from None
            print(f"instagram: 公開サイトが一時的に応答しないため、{wait}秒待ちます（{code}）")
            time.sleep(wait)


def _wait_finished(container_id: str, tries: int = 30) -> None:
    for _ in range(tries):
        info = _call("GET", container_id, {"fields": "status_code,status"})
        status = info.get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"コンテナの処理に失敗しました: {status} / {info.get('status')}")
        time.sleep(10)
    raise RuntimeError("コンテナの処理が時間内に終わりませんでした")


def check() -> int:
    """投稿せず、トークンが有効か・IG_USER_ID がトークンのアカウントと一致するかだけ確かめる。ID の値は表示しない。"""
    t = os.environ["IG_ACCESS_TOKEN"].strip()
    kind = ("Instagramログイン用（IG…）" if t.startswith("IG") else
            "Facebookログイン用（EAA…）" if t.startswith("EAA") else "どちらでもない形式")
    print(f"instagram check: トークンの形式 = {kind} / 長さ {len(t)} 文字 / 前後の空白・改行 {'あり' if t != os.environ['IG_ACCESS_TOKEN'] else 'なし'}")
    if t.startswith("EAA"):
        perms = _call("GET", "me/permissions", {}).get("data", [])
        granted = sorted(p["permission"] for p in perms if p.get("status") == "granted")
        print(f"instagram check: 許可されている権限 = {', '.join(granted)}")
        need = {"instagram_basic", "instagram_content_publish"}
        if not need <= set(granted):
            print(f"::warning::投稿に必要な権限が足りない可能性があります: {', '.join(sorted(need - set(granted)))}")
        try:
            info = _call("GET", "debug_token", {"input_token": t}).get("data", {})
            exp = info.get("expires_at")
            when = "無期限" if exp == 0 else time.strftime("%Y-%m-%d %H:%M JST", time.gmtime(exp + 9 * 3600)) if exp else "不明"
            print(f"instagram check: トークンの有効期限 = {when}")
        except RuntimeError as e:
            print(f"instagram check: 有効期限は取得できませんでした（{str(e)[:120]}）")
        acct = _call("GET", os.environ["IG_USER_ID"].strip(), {"fields": "username"})
        print(f"instagram check: IG_USER_ID のアカウント = @{acct.get('username')}（これが投稿先です）")
        return 0
    me = _call("GET", "me", {"fields": "user_id,username,account_type"})
    ids = {str(me.get("user_id", "")), str(me.get("id", ""))} - {""}
    ok = os.environ["IG_USER_ID"].strip() in ids
    print(f"instagram check: トークン有効 / アカウント @{me.get('username')} / 種類 {me.get('account_type')} / IG_USER_ID 一致: {'はい' if ok else 'いいえ'}")
    if not ok:
        print("::error::IG_USER_ID がトークンのアカウントと一致しません")
        return 1
    return 0


def _redo() -> tuple[dict, bytes] | None:
    """出し直し。REDO に日付があれば、目で確認ずみの data/redo/<日付>.mp4 をそのまま使う（D41）。"""
    day = os.environ.get("REDO", "").strip()
    if not day:
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise RuntimeError("REDO は 2026-12-24 の形で指定してください")
    d = ROOT / "data/redo"
    return json.loads((d / f"{day}.json").read_text(encoding="utf-8")), (d / f"{day}.mp4").read_bytes()


def post_reel() -> int:
    """site/ig/reel.json の動画をリールとして投稿する。今日の動画がなければ失敗にして気づけるようにする。"""
    base = os.environ.get("SITE_URL", "").rstrip("/")
    slot = os.environ.get("SLOT", "").strip()  # skit=昼の2本目（寸劇、D73）。空なら夜の動画
    redo = _redo()
    meta = redo[0] if redo else json.loads(_fetch(f"{base}/ig/{slot or 'reel'}.json"))
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 9 * 3600))
    key = f"{meta['date']}{'-' + slot if slot else ''}-reel" + ("-redo" if redo else "")
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if key in posted:
        print(f"instagram: {key} は投稿済みのためスキップ")
        return 0
    if not redo and meta["date"] != today:
        raise RuntimeError(f"今日（{today}）の動画がありません。最後に作られたのは {meta['date']} です")
    user = os.environ["IG_USER_ID"].strip()
    # 動画はURLで渡さず直接送る（URL渡しは 2207076 で失敗した。公開サイト側の一時保存の影響も受けない）
    video = redo[1] if redo else _fetch(meta["video"])
    print(f"instagram: 動画 {len(video):,} バイト")
    for wait in (30, 90, 180, 300, 600, 900, 1200, None):  # 受け取りに失敗したら、入れ物から作り直す。公開（media_publish）の前なので二重投稿にはならない
        try:
            made = _call("POST", f"{user}/media", {"media_type": "REELS", "upload_type": "resumable",
                                                   "caption": meta["caption"], "share_to_feed": "true"})
            box = made["id"]
            try:
                _upload(made.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VER}/{box}", video)
            except RuntimeError as e:  # 400 と返っても、受け取れていることがある（Metaの開発者フォーラムの報告）。入れ物の状態で決める
                print(f"::warning::アップロードの返事はエラーでした。受け取れているか入れ物の状態を確かめます（{str(e)[:200]}）", flush=True)
                _wait_finished(box, 9)
                print("instagram: エラーの返事でしたが、動画は受け取られていました")
            else:
                _wait_finished(box)
            break
        except RuntimeError as e:
            if wait is None:
                raise
            print(f"::warning::動画の受け取りに失敗したため、{wait}秒後に作り直します（{str(e)[:200]}）", flush=True)
            time.sleep(wait)
    media_id = _call("POST", f"{user}/media_publish", {"creation_id": box})["id"]
    posted[key] = {"category": meta["category"], "format": meta.get("format", "ranking"), "season": meta.get("season", ""), "ask": meta.get("ask", ""), **({"next": meta["next"]} if meta.get("next") else {}), "media_id": media_id, "at": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="minutes")}
    POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"instagram: {key} {meta['category']} のリールを投稿しました")
    try:
        print("instagram: " + _call("GET", media_id, {"fields": "permalink"}).get("permalink", ""))
    except RuntimeError as e:
        print(f"::warning::投稿はできましたが、URLを取得できませんでした（{str(e)[:120]}）")
    return 0


def main() -> int:
    if not (os.environ.get("IG_USER_ID") and os.environ.get("IG_ACCESS_TOKEN")):
        print("::warning::IG_USER_ID / IG_ACCESS_TOKEN が未設定のため、Instagramへの投稿をスキップしました")
        return 0
    if "--check" in sys.argv:
        return check()
    if "--reel" in sys.argv:
        return post_reel()
    base = os.environ.get("SITE_URL", "").rstrip("/")
    meta = json.loads(_fetch(f"{base}/ig/latest.json"))
    posted = json.loads(POSTED.read_text(encoding="utf-8")) if POSTED.exists() else {}
    if meta["date"] in posted:
        print(f"instagram: {meta['date']} は投稿済みのためスキップ")
        return 0

    user = os.environ["IG_USER_ID"]
    children = []
    for url in meta["images"]:
        children.append(_call("POST", f"{user}/media", {"image_url": url, "is_carousel_item": "true"})["id"])
        time.sleep(2)
    for c in children:
        _wait_finished(c)
    carousel = _call("POST", f"{user}/media",
                     {"media_type": "CAROUSEL", "children": ",".join(children), "caption": meta["caption"]})["id"]
    _wait_finished(carousel)
    media_id = _call("POST", f"{user}/media_publish", {"creation_id": carousel})["id"]

    posted[meta["date"]] = {"category": meta["category"], "media_id": media_id}
    POSTED.write_text(json.dumps(posted, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"instagram: {meta['date']} {meta['category']} を投稿しました（{len(children)}枚）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
