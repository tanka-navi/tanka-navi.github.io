"""Instagram のキーの種類・許可・期限だけを確かめる。キーの値・ID・名前は表示しない。

使い方: GitHub Actions の「Instagramのキーを確認」を手動で実行する（登録し直したあとの確認用）。
"""
from __future__ import annotations

import datetime as dt
import os

import ig_publish

NEED = {"IG_ACCESS_TOKEN": ("instagram_basic", "instagram_content_publish"), "IG_INSIGHTS_TOKEN": ("instagram_basic", "instagram_manage_insights")}


def _day(v) -> str:
    return dt.datetime.fromtimestamp(v, dt.timezone.utc).date().isoformat() if v else "なし"


def check(name: str) -> str:
    token = os.environ.get(name, "").strip()
    if not token:
        return f"{name}: 未登録"
    if not token.startswith("EAA"):
        return f"{name}: Facebookログイン用（EAA…）ではありません。この検査は対象外です"
    keep = os.environ.get("IG_ACCESS_TOKEN")
    os.environ["IG_ACCESS_TOKEN"] = token
    try:
        d = ig_publish._call("GET", "debug_token", {"input_token": token})["data"]
        user = ig_publish._call("GET", os.environ["IG_USER_ID"].strip(), {"fields": "followers_count"})
    except RuntimeError as e:
        return f"{name}: 使えません（{str(e)[:300]}）"
    finally:
        if keep is None:
            del os.environ["IG_ACCESS_TOKEN"]
        else:
            os.environ["IG_ACCESS_TOKEN"] = keep
    scopes = sorted(d.get("scopes", []))
    lack = [s for s in NEED[name] if s not in scopes]
    return (f"{name}: 種類={d.get('type')} 有効={d.get('is_valid')} 期限={_day(d.get('expires_at'))} データの期限={_day(d.get('data_access_expires_at'))}\n"
            f"  許可={', '.join(scopes)}\n  足りない許可={', '.join(lack) or 'なし'} アカウントを読める={'はい' if 'followers_count' in user else 'いいえ'}")


if __name__ == "__main__":
    for n in NEED:
        print(check(n))
