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


def test_bottles_only_when_every_amount_divides():
    from build import bottles
    cat = {"group": "drink", "unit": "volume"}

    def notes(*liters, c=cat):
        return bottles(c, {"rows": [{"g": v * 1000} for v in liters]})

    assert notes(12, 18, 24) == ["<small>2L×6本分</small>", "<small>2L×9本分</small>", "<small>2L×12本分</small>"]
    assert notes(12, 15, 24)[1] == "<small>500ml×30本分</small>"
    assert notes(9.6, 10.8, 19.2) == ["", "", ""]
    assert notes(4, 8, 12, c={"group": "daily", "unit": "volume"}) == ["", "", ""]
