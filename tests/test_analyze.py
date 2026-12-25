import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze  # noqa: E402
import measure  # noqa: E402


def log(n, a=100, b=10):
    posts = {f"2026-12-{10 + i}": {"format": "quiz", "views": a, "likes": 1} for i in range(n)}
    posts |= {f"2026-12-{10 + i}-n": {"format": "chart", "views": b, "likes": 0} for i in range(n)}
    return {"2026-12-25": {"instagram": {"followers": 5, "posts": posts}}}


def test_waits_until_enough_posts():
    assert "まだ比べられません" in analyze.report(log(2)) and "「クイズ」" in analyze.report(log(3))
    assert "はっきりしません" in analyze.report(log(3, 100, 90))


def test_new_posts_and_missing_numbers_are_not_judged():
    l = {"2026-12-25": {"x": {"posts": {"2026-12-25": {"format": "クイズ", "impressions": 0}}}, "instagram": {"followers": 1, "posts": {"2026-12-20": {"likes": 1}}}}}
    text = analyze.report(l)
    assert "| クイズ" not in text and "未取得" in text


def test_kinds_ignore_product_name():
    assert measure.kind("お米、1kgあたりで安いのはどっち？｜PR") == measure.kind("お茶、1Lあたりで安いのはどっち？｜PR") == "クイズ"
    assert measure.kind("【PR】1,990円と3,877円。") == "2つの値段" and measure.kind(None) == "その他"
