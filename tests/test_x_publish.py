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
    monkeypatch.setattr(x, "tonight", lambda day, org: None)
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


def test_evening_posts_the_skit_video(env):
    calls = []
    env.setattr(x, "_gql", fake([X], calls))
    env.setattr(x, "tonight", lambda day, org: ("rice", "お米、本当に安い？｜PR", "asset1"))
    for name in ("noon", "evening", "evening"):
        env.setattr(sys, "argv", ["x_publish.py", "--slot", name])
        assert x.main() == 0
    noon, night = [v["input"] for q, v in calls if "createPost" in q]
    assert "assets" not in noon and night["assets"] == [{"video": {"id": "asset1"}}]
    assert [v["format"] for k, v in json.loads(x.POSTED.read_text()).items() if k.endswith("evening")] == ["動画：寸劇"]


def test_skit_text_fits_for_every_product():
    """全部の商品で、PR・2つの値段・声のクレジットが X の長さに入る。答えは先に言わない。"""
    import datetime as dt
    sys.path.insert(0, str(ROOT / "scripts/reel"))
    import court
    sk, n = court.sk, 0
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    for cat in cats:
        data = sk.load(cat)
        r = data and sk.make_skit(cat, data, dt.date(2027, 12, 28))
        if r:
            text, n = x.skit_text({"caption": sk.caption(r, "instagram")}), n + 1
            assert text.split("\n")[0].endswith("｜PR") and text.endswith(r["credit"]) and "→" not in text
            assert f"{r['side']['big']['pay']:,}円" in text and x.weight(text) <= x.LIMIT
    assert n >= 10
    special = json.loads((ROOT / "data/special/2027-01-03.json").read_text(encoding="utf-8"))
    assert "絵はCG" in x.skit_text(special)


def test_falls_back_to_text_when_video_is_not_ready(monkeypatch):
    import datetime as dt
    import ig_publish
    monkeypatch.setenv("SITE_URL", "https://example.com")
    monkeypatch.setattr(ig_publish, "_fetch", lambda url: json.dumps({"date": "2026-12-31", "format": "skit"}).encode())
    assert x.tonight(dt.date(2027, 1, 2), "o1") is None
