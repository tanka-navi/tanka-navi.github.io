import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from build import sparkline, trend_sentence  # noqa: E402


def days(values):
    return {f"2026-12-{10 + i}": v for i, v in enumerate(values)}


def test_trend_sentence_says_real_days():
    assert "1日前とほぼ同じ" in trend_sentence(days([100, 100]), "kg")
    assert "5日前と比べて10円" in trend_sentence(days([100, 100, 100, 100, 100, 90]), "kg")
    assert "1週間前とほぼ同じ" in trend_sentence(days([500] + [100] * 8), "kg")
    gap = {"2026-12-01": 100, "2026-12-11": 100}
    assert "10日前とほぼ同じ" in trend_sentence(gap, "kg")
    assert trend_sentence(days([100]), "kg") == ""


def test_sparkline_only_when_price_moved():
    assert sparkline(days([100, 100, 100])) == ""
    assert "最高 <b>120</b>円" in sparkline(days([120, 100]))
