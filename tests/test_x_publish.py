import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import x_publish as x  # noqa: E402

X = {"id": "c1", "name": "tanka_navi", "service": "twitter"}


def fake(channels, calls, message=None):
    def gql(q, v=None):
        calls.append((q, v))
        if "organizations" in q:
            return {"account": {"organizations": [{"id": "o1"}]}}
        if "channels(" in q:
            return {"channels": channels}
        if "createPost" in q:
            return {"createPost": {"message": message} if message else {"post": {"id": "p1"}}}
        return {"post": {"status": "sent", "externalLink": "https://x.com/a/status/1"}}
    return gql


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("BUFFER_API_KEY", "dummy")
    monkeypatch.setenv("SITE_URL", "https://example.com")
    monkeypatch.setattr(x, "POSTED", tmp_path / "x.json")
    monkeypatch.setattr(x.time, "sleep", lambda s: None)
    monkeypatch.setattr(x, "today_text", lambda day, slot=0: ("rice", "【PR】本文\nhttps://example.com/rice/"))
    monkeypatch.setattr(sys, "argv", ["x_publish.py"])
    return monkeypatch


def test_posts_once_per_day(env):
    calls = []
    env.setattr(x, "_gql", fake([X, {"id": "c2", "name": "t", "service": "threads"}], calls))
    assert x.main() == 0 and x.main() == 0
    made = [v["input"] for q, v in calls if "createPost" in q]
    assert len(made) == 1 and made[0]["channelId"] == "c1" and made[0]["text"].startswith("【PR】")
    assert len(json.loads(x.POSTED.read_text())) == 1


def test_three_slots_a_day_without_double_posting(env):
    calls = []
    env.setattr(x, "_gql", fake([X], calls))
    for name in ("morning", "noon", "evening", "noon", "evening"):
        env.setattr(sys, "argv", ["x_publish.py", "--slot", name])
        assert x.main() == 0
    assert sum("createPost" in q for q, _ in calls) == 3 and len(json.loads(x.POSTED.read_text())) == 3


@pytest.mark.parametrize("channels", [[], [X, {**X, "id": "c3"}]])
def test_stops_unless_exactly_one_x_account(env, channels):
    calls = []
    env.setattr(x, "_gql", fake(channels, calls))
    with pytest.raises(RuntimeError):
        x.main()
    assert not any("createPost" in q for q, _ in calls)


def test_rejected_post_is_not_recorded(env):
    env.setattr(x, "_gql", fake([X], [], message="limit"))
    with pytest.raises(RuntimeError):
        x.main()
    assert not x.POSTED.exists()


def test_masked_key_is_explained(monkeypatch):
    monkeypatch.setenv("BUFFER_API_KEY", "•" * 39)
    with pytest.raises(RuntimeError, match="キーの形ではありません"):
        x._gql("query { account { id } }")
