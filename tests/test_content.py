"""SNSに出す内容の検査。実データで、数字の計算・比べ方・訳あり品の注記を確かめる。"""
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import ALWAYS, CLEARANCE, kind_of, quiz, wakeari  # noqa: E402
import threads_publish  # noqa: E402
import x_page  # noqa: E402

spec = importlib.util.spec_from_file_location("reel_c", ROOT / "scripts/reel/build.py")
reel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reel)
CATS = [c for c in json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"] if not c.get("mixed")]
DAY = dt.date(2026, 12, 25)


@pytest.mark.parametrize("cat", CATS, ids=lambda c: c["slug"])
def test_numbers_and_comparisons_are_right(cat):
    data = json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8"))
    for it in [i for rows in [data["items"], *data["sub"].values()] for i in rows]:
        assert abs(it["price"] / it["total"] * 1000 - it["unit_price"]) < 1
    for i in range(2):
        q = quiz(data, DAY + dt.timedelta(days=i), cat.get("kinds"))
        if not q:
            continue
        ok, ng = q[q["answer"]], q[q["tag"]]
        assert ok["unit_price"] < ng["unit_price"] and ok["price"] > ng["price"]
        for words in (cat.get("kinds") or [], ALWAYS):
            assert kind_of(ok["name"], words) == kind_of(ng["name"], words)
        assert not CLEARANCE.search(ok["name"] + ng["name"])


@pytest.mark.parametrize("cat", CATS, ids=lambda c: c["slug"])
def test_clearance_items_are_labeled(cat):
    data = json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8"))
    data["items"] = [{**data["items"][0], "name": "訳あり 商品"}, *data["items"][1:]]
    low = f"{data['items'][0]['unit_price']:,.0f}円"
    r = reel.make_script(cat, data)
    assert "訳あり品" in r["top"][0]["shop"] and "訳あり品" in reel.make_caption({**r, "day": "x"})
    texts = [threads_publish.make_text(cat, data, DAY + dt.timedelta(days=i)) for i in range(7)] + x_page.make_texts(cat, data, DAY)
    for t in filter(None, texts):
        assert low not in t or f"{low}（訳あり品）" in t or "どっち" in t or f"{low}（" in t and "訳あり品" in t or "割ると高い" in t, t


def test_different_kinds_are_not_compared():
    it = lambda n, p, t: {"name": n, "price": p, "total": t, "unit_price": p / t * 1000, "url": n, "shop": "店"}  # noqa: E731
    data = {"all_unit_prices": [100, 200, 300, 400, 500], "items": [it("トマトジュース", 2000, 12000), it("野菜ジュース", 1900, 5000)], "sub": {}}
    assert quiz(data, DAY) and quiz(data, DAY, ["トマト", "野菜"]) is None
    assert wakeari({"name": "国産むね肉 不揃い"}) and not wakeari({"name": "国産むね肉"})


@pytest.mark.parametrize("cat", CATS, ids=lambda c: c["slug"])
def test_every_reel_ends_with_like_and_follow(cat):
    data = json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8"))
    for r in (reel.make_script(cat, data), reel.make_quiz(cat, data, DAY), reel.make_chart(cat, data)):
        if r:
            assert r["lines"][-1]["scene"] == "cta" and "フォローしてね" in r["lines"][-1]["say"]
            for sns in ("instagram", "tiktok"):
                assert "いいねとフォロー" in reel.make_caption({**r, "day": "x"}, sns)
