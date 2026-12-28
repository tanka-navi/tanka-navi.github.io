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


def series(values, start="2026-10-01"):
    import datetime as dt
    d0 = dt.date.fromisoformat(start)
    return {(d0 + dt.timedelta(days=i)).isoformat(): v for i, v in enumerate(values)}


def test_buy_timing_waits_for_30_days():
    from build import buy_timing
    assert buy_timing(series([100] * 29), "kg") == "買い時の目安は、記録が30日分たまると出ます（いま29日分）。"


def test_buy_timing_lowest_in_period():
    from build import buy_timing
    s = buy_timing(series([120] * 29 + [100]), "kg")
    assert s == "今日の最安単価（100円/kg）は、過去30日でいちばん安い値段です。"
    # 同じ値段が前にあっても「いちばん安い」と言える（それより安い日はない）
    assert "いちばん安い" in buy_timing(series([100] + [120] * 28 + [100]), "kg")


def test_buy_timing_compares_with_median_and_shows_low():
    from build import buy_timing
    s = buy_timing(series([90] + [100] * 28 + [110]), "kg")
    assert s == "今日の最安単価（110円/kg）は、過去30日の中央値より10%高い値段です（この間の最安は90円/kg）。"
    s = buy_timing(series([90] + [100] * 28 + [95]), "L")
    assert s == "今日の最安単価（95円/L）は、過去30日の中央値より5%安い値段です（この間の最安は90円/L）。"
    assert "中央値とほぼ同じ" in buy_timing(series([90] + [100] * 29), "kg")


def test_buy_timing_looks_back_90_days_only():
    from build import buy_timing
    # 100日前の安値（50円）は数えない
    s = buy_timing(series([50] + [100] * 9 + [120] * 89 + [110]), "kg")
    assert "過去90日でいちばん安い" in s
