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
    assert measure.kind("コーヒー1kg、1,990円と3,877円。") == measure.kind("【PR】1,990円と3,877円。") == "2つの値段" and measure.kind(None) == "その他"


def test_x_first_lines_keep_their_kind():
    """1行目を変えても、前の投稿と同じ型として比べられる（D52）。"""
    assert measure.kind("鶏むね肉の値段の目安は、1kg1,495円。") == measure.kind("鶏むね肉の値段の目安。｜PR") == "目安メモ"
    assert measure.kind("洗濯洗剤4kg、いくらなら安い？") == "早見表"


def test_compares_the_two_ways_of_asking():
    """ランキングの冒頭2種類を、3本ずつそろってから比べる（D57）。"""
    def text(n):
        posts = {f"2026-12-{i + 1:02d}": {"format": "ranking", "ask": "ab"[i % 2], "views": 300 if i % 2 else 100} for i in range(n)}
        return analyze.report({"2026-12-25": {"tiktok": {"posts": posts}}})
    assert "言い方の検証" in text(4) and "見られている型は「いくらで買ってる？」" not in text(4)
    assert "見られている型は「いくらで買ってる？」" in text(6)
