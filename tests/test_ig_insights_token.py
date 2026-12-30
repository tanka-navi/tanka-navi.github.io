import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ig_publish  # noqa: E402
import ig_token_check  # noqa: E402
import measure  # noqa: E402


def test_insights_token_is_used_only_for_reading(monkeypatch):
    import os
    seen = []
    monkeypatch.setenv("IG_ACCESS_TOKEN", "post")
    monkeypatch.setattr(ig_publish, "_call", lambda *a: seen.append(os.environ["IG_ACCESS_TOKEN"]) or {"data": []})
    measure._insight("1/insights", {})
    monkeypatch.setenv("IG_INSIGHTS_TOKEN", "read")
    measure._insight("1/insights", {})
    assert seen == ["post", "read"] and os.environ["IG_ACCESS_TOKEN"] == "post"


def test_token_check_never_prints_the_token(monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "EAApost")
    monkeypatch.setenv("IG_INSIGHTS_TOKEN", "EAAsecret")
    monkeypatch.setenv("IG_USER_ID", "999")
    monkeypatch.setattr(ig_publish, "_call", lambda m, p, q: {"data": {"type": "USER", "is_valid": True, "scopes": ["instagram_basic"], "expires_at": 0}} if p == "debug_token" else {"followers_count": 1})
    out = ig_token_check.check("IG_INSIGHTS_TOKEN")
    assert "secret" not in out and "999" not in out and "足りない許可=instagram_manage_insights" in out and "期限=なし" in out


def test_analysis_lists_reels_by_skip_rate():
    import analyze
    p = {"2026-12-29-reel": {"format": "ranking", "views": 60, "watch_sec": 1.9, "reels_skip_rate": 88.3, "shares": 0},
         "2026-12-30-skit-reel": {"format": "skit", "views": 964, "watch_sec": 17.2, "reels_skip_rate": 41.3, "shares": 0}, "2026-12-30": {"format": "image", "views": 1}}
    t = analyze.watched(p)
    assert len(t) == 6 and "寸劇 | 41% | 17.2秒 | 964" in t[3] and "88%" in t[4]
    assert analyze.watched({}) == []
