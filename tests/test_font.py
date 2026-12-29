import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import price_code  # noqa: E402
from font_subset import CHARS, SNS, SNS_CHARS, config_chars, sns_chars  # noqa: E402


def test_heading_font_has_every_character():
    missing = config_chars() - set(CHARS.read_text(encoding="utf-8"))
    assert not missing, f"見出しの書体にない文字: {''.join(sorted(missing))}。scripts/font_subset.py を動かしてください"


def test_sns_font_has_every_character():
    missing = (config_chars() | sns_chars()) - set(SNS_CHARS.read_text(encoding="utf-8"))
    assert SNS.exists() and not missing, f"SNS用の書体にない文字: {''.join(sorted(missing))}。scripts/font_subset.py を動かしてください"


def test_price_code_draws_and_skips():
    prices = [100, 120, 150, 200, 400]
    out = price_code(prices, 100, 150, "kg")
    assert "M4 0V40" in out and "M996 0V40" in out and "最安 <b>100</b>" in out and "code-own" not in out
    assert "code-own" in price_code(prices, 120, 150, "kg", [{"unit_price": 120}], "この中の最安")
    assert price_code([100] * 9, 100, 100, "kg") == "" and price_code([], 0, None, "kg") == ""
