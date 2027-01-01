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


def test_three_posts_a_day_are_all_different(monkeypatch):
    """X は同じ・ほぼ同じ投稿の繰り返しを禁じている。実データで、1日の3本の商品と文章の型が重ならないことを確かめる。"""
    import measure
    import x_publish as p
    monkeypatch.setenv("SITE_URL", "https://example.com")
    seen = set()
    for i in range(30):
        day = dt.date(2026, 12, 25) + dt.timedelta(days=i)
        posts = [p.today_text(day, s) for s in range(3)]
        assert len({slug for slug, _ in posts}) == 3 and all(t for _, t in posts)
        assert ["https://example.com/" in t for _, t in posts] == [True, True, False]
        kinds = [measure.kind(t.split("\n")[0]) for _, t in posts]
        assert len(set(kinds)) == 3 and "その他" not in kinds and "早見表" not in (kinds[0], kinds[2])
        assert all(x.weight(t) <= x.LIMIT + 40 for _, t in posts)
        for (_, t), slot in zip(posts, x.SLOTS):  # リンク付きの朝・昼には必ずPR。夜はリンクもPRもなし（D51）
            assert ("｜PR" in t.split("\n")[0]) == ("https://" in t) == (slot != "evening")
        seen |= {slug for slug, _ in posts}
    assert len(seen) >= 12


def test_noon_is_always_the_price_chart():
    """商品名が長くても文字数を超えず、昼は必ず早見表になる（実データ）。"""
    for c in json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]:
        data = json.loads((ROOT / f"data/items/{c['slug']}.json").read_text(encoding="utf-8"))
        if not c.get("mixed") and x.price_chart(c, data):
            for i in range(3):
                assert "安いほうの4分の1" in x.make_texts(c, data, dt.date(2026, 12, 28) + dt.timedelta(days=i), 1)[0], c["slug"]


def test_survey_text_matches_the_data():
    """「○商品を調べたら」の割合と数が、実データの計算と合う。夜だけに出し、割合が小さいときは出さない。"""
    import measure
    seen = 0
    for c in json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]:
        data = json.loads((ROOT / f"data/items/{c['slug']}.json").read_text(encoding="utf-8"))
        prices, day = data["all_unit_prices"], dt.date(2026, 12, 31)
        assert not any("調べたら" in t for s in (0, 1) for t in x.make_texts(c, data, day, s))
        over = sum(p >= min(prices) * 2 for p in prices)
        for t in [t for t in x.make_texts(c, data, day, 2) if "調べたら" in t]:
            seen += 1
            assert over / len(prices) >= 0.25 and f"{len(prices)}商品を調べたら、約{over / len(prices) * 10:.0f}割が" in t
            assert f"2倍以上 {over}商品" in t and "http" not in t and "PR" not in t and x.weight(t) <= x.LIMIT
            assert measure.kind(t.split("\n")[0]) == "調べた結果"
    assert seen >= 5
