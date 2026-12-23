import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import threads_publish as t  # noqa: E402


def test_texts_are_pr_labeled_short_and_rotate():
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    data = {"items": [{"unit_price": p, "total": 10000, "price": p * 10} for p in (200, 300, 350)],
            "all_unit_prices": [200, 300, 350, 400, 500, 600, 700], "updated": "2026-12-22T05:00:00+09:00"}
    seen, texts = set(), set()
    for i in range(30):
        day = dt.date(2026, 12, 22) + dt.timedelta(days=i)
        cat = t.pick(cats, day)
        assert not cat.get("mixed") and cat["slug"] != t.pick_category(cats, day)["slug"]
        text = t.make_text(cat, data, day)
        assert text.split("\n")[0].endswith("｜PR") and len(text) <= t.LIMIT and "200円" in text and "400円" in text
        seen.add(cat["slug"]); texts.add(text)
    assert len(seen) >= 4 and len(texts) >= 8
    assert t.make_text(cats[0], {**data, "items": []}, dt.date(2026, 12, 22)) is None


def test_clean_name():
    from providers import clean_name
    assert clean_name("ローズ &amp; マグノリア 400g×36袋&lt;br&gt;【送料無料】") == "ローズ & マグノリア 400g×36袋 【送料無料】"
