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


def test_tiktok_watch_time_sits_beside_the_same_instagram_video():
    import analyze
    tt = {"2026-12-30-skit": {"format": "skit", "averageTimeWatched": 3.94, "views": 80}, "2026-12-30": {"format": "quiz", "averageTimeWatched": 0, "views": 5}}
    ig = {"2026-12-30-reel": {"format": "quiz", "watch_sec": 5.1}, "2026-12-30-skit-reel": {"format": "skit", "watch_sec": 17.2}}
    t = analyze.tiktok_watched(tt, ig)
    assert len(t) == 5 and "寸劇 | 3.9秒 | 17.2秒 | 80" in t[3]


def test_x_clicks_are_summed_per_format():
    import analyze
    t = analyze.clicked({"a": {"format": "早見表", "clicks": 1, "impressions": 13}, "b": {"format": "早見表", "clicks": 1, "impressions": 7}, "c": {"format": "クイズ", "clicks": 0, "impressions": 0}})
    assert "| 早見表 | 2 | 20 | 10.0% |" in t and "| クイズ | 0 | 0 | — |" in t


def test_detective_opening_keeps_the_numbers():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("reel_build", Path(__file__).parent.parent / "scripts/reel/build.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    r = {"format": "chart", "name": "炭酸水", "credit": "VOICEVOX:小夜/SAYO", "rows": [{"total": "12L", "mid": 1790}], "lines": [{"scene": "hook", "say": "x", "sub": ""}, {"scene": "sheet", "say": "じつはこれ、中央値。続き", "sub": ""}, {"scene": "cta", "say": "z", "sub": ""}]}
    d = m.with_detective(r)
    assert [x["say"] for x in d["lines"]] == ["お前、本当に安いのか？", "安いですよ！", "いいえ。12リットル1790円は、中央値。続き", "z"]
    assert all(v in d["credit"] for v in ("青山龍星", "ずんだもん", "小夜"))
    assert m.with_detective({**r, "format": "quiz"})["format"] == "quiz"
