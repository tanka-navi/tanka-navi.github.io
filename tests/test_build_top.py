import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from build import pick_pair, shelf_columns  # noqa: E402


def it(name, price, total, unit_price):
    return {"name": name, "price": price, "total": total, "unit_price": unit_price}


def test_pick_pair_uses_ordinary_items():
    data = {
        "all_unit_prices": [300, 500, 600, 700, 1500],
        "items": [it("訳あり米 20kg", 4000, 20000, 200), it("米 20kg", 6000, 20000, 300)],
        "sub": {"small": [it("米 5kg", 3000, 5000, 600), it("米 1kg", 1500, 1000, 1500)]},
    }
    a, b = pick_pair(data)
    assert (a["name"], b["name"]) == ("米 5kg", "米 20kg")


def test_pick_pair_none_when_no_contrast():
    assert pick_pair({"all_unit_prices": [1] * 5, "items": [it("a", 100, 1000, 100)], "sub": {}}) is None
    assert pick_pair({"items": []}) is None


def test_shelf_columns():
    assert [shelf_columns(n) for n in (1, 3, 5, 7, 8, 9, 10)] == [1, 3, 5, 4, 4, 5, 5]
