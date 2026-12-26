import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, check_box, check_data  # noqa: E402

CATS = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]


def test_check_data_matches_real_items():
    n = 0
    for cat in CATS:
        d = check_data(cat, json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8")))
        if cat.get("mixed"):
            assert d is None
        elif d:
            n += 1
            assert d["p"] == sorted(d["p"]) and len(d["p"]) >= 20 and d["d"] > 0 and d["c"] >= 1
    assert n >= 10


def test_check_box_escapes_and_hides_without_data():
    assert check_box({}, "./") == ""
    html = check_box({"x": {"n": "</script><b>", "u": "kg", "d": 1000, "c": 1, "p": [1]}}, "./")
    assert "</script><b>" not in html and "\\u003c/script>" in html
