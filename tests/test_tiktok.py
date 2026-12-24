import datetime as dt
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tiktok_publish as t  # noqa: E402

TT = {"id": "c9", "name": "tanka", "service": "tiktok"}


@pytest.fixture
def env(monkeypatch, tmp_path):
    calls = []
    today = dt.datetime.now(t.JST).date().isoformat()
    meta = {"date": today, "category": "rice", "format": "quiz", "video": "https://e.com/v.mp4", "caption_tiktok": "お米｜PR\n本文"}

    def setup(channels, message=None, date=today):
        def gql(q, v=None):
            calls.append((q, v))
            if "organizations" in q:
                return {"account": {"organizations": [{"id": "o1"}]}}
            if "channels(" in q:
                return {"channels": channels}
            if "createPost" in q:
                return {"createPost": {"message": message} if message else {"post": {"id": "p1"}}}
            return {"post": {"status": "sent", "externalLink": "https://tiktok.com/x"}}
        monkeypatch.setattr(t, "_gql", gql)
        monkeypatch.setattr(t, "_fetch", lambda u: json.dumps({**meta, "date": date}).encode() if u.endswith("json") else b"mp4")
        return calls
    monkeypatch.setenv("BUFFER_API_KEY", "dummy")
    monkeypatch.setenv("SITE_URL", "https://e.com")
    monkeypatch.setattr(t, "POSTED", tmp_path / "t.json")
    monkeypatch.setattr(t.time, "sleep", lambda s: None)
    monkeypatch.setattr(t, "upload", lambda video, org: "a1")
    monkeypatch.setattr(sys, "argv", ["tiktok_publish.py"])
    return setup


def made(calls):
    return [v["input"] for q, v in calls if "createPost" in q]


def test_posts_once_with_disclosure(env):
    calls = env([{"id": "c1", "name": "x", "service": "twitter"}, TT])
    assert t.main() == 0 and t.main() == 0
    (post,) = made(calls)
    assert post["channelId"] == "c9" and post["assets"] == [{"video": {"id": "a1"}}]
    assert post["metadata"]["tiktok"] == {"isBrandedContent": True, "isAiGenerated": True}


def test_skips_quietly_until_connected(env):
    calls = env([{"id": "c1", "name": "x", "service": "twitter"}])
    assert t.main() == 0 and not made(calls)


def test_stops_on_old_video_or_two_accounts_or_rejection(env):
    calls = env([TT], date="2020-01-01")
    with pytest.raises(RuntimeError, match="動画がありません"):
        t.main()
    env([TT, {**TT, "id": "c8"}])
    with pytest.raises(RuntimeError, match="1つだけ"):
        t.main()
    assert not made(calls)
    env([TT], message="limit")
    with pytest.raises(RuntimeError, match="limit"):
        t.main()
    assert not t.POSTED.exists()


def test_missing_permission_is_explained(monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "dummy")

    def fail(req, timeout):
        assert req.get_header("Upload-length") == "3"
        raise urllib.error.HTTPError(req.full_url, 403, "", {}, io.BytesIO(b'{"error":"insufficient_scope"}'))
    monkeypatch.setattr(t.urllib.request, "urlopen", fail)
    with pytest.raises(RuntimeError, match="assets:write"):
        t.upload(b"mp4", "o1")


def test_redo_posts_checked_file_once_and_keeps_todays_slot(env, monkeypatch, tmp_path):
    calls = env([TT])
    monkeypatch.setattr(t, "ROOT", tmp_path)
    (tmp_path / "data/redo").mkdir(parents=True)
    (tmp_path / "data/redo/2026-12-24.json").write_text(json.dumps({"date": "2026-12-24", "category": "sparkling", "caption_tiktok": "直した｜PR"}), encoding="utf-8")
    (tmp_path / "data/redo/2026-12-24.mp4").write_bytes(b"fixed")
    sent = []
    monkeypatch.setattr(t, "upload", lambda video, org: sent.append(video) or "a1")
    monkeypatch.setenv("REDO", "2026-12-24")
    assert t.main() == 0 and t.main() == 0
    monkeypatch.setenv("REDO", "")
    assert t.main() == 0
    assert sent == [b"fixed", b"mp4"] and [p["text"] for p in made(calls)] == ["直した｜PR", "お米｜PR\n本文"]
