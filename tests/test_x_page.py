import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import x_page as x  # noqa: E402


def test_x_texts_fit_and_differ_from_other_channels():
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    items = [{"unit_price": p, "total": 12000, "price": 13980} for p in (12345, 12345, 23456, 34567)]
    data = {"items": items, "all_unit_prices": list(range(12000, 52000, 200)), "updated": "2026-12-22T05:00:00+09:00"}
    for i in range(60):
        day = dt.date(2026, 12, 22) + dt.timedelta(days=i)
        cat = x.pick(cats, day)
        assert cat["slug"] not in {x.pick_category(cats, day)["slug"], x.pick_threads(cats, day)["slug"], "protein"}
        texts = x.make_texts(cat, data, day)
        assert len(texts) >= 3 and all(t.split("\n")[0].endswith("｜PR") and "12,345円" in t for t in texts)
    page = x.make_page(texts, "https://example.com/rice/", day)
    assert "noindex" in page and page.count("https://x.com/intent/post?") == len(texts)
    assert x.make_texts(cats[0], {**data, "items": []}, day) == []
