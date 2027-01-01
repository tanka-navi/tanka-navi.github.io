import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build  # noqa: E402
from fetch import pick_budget, select_sub, small_data  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CAT = {"slug": "rice", "name": "お米", "unit": "weight", "group": "food", "guide": "選び方", "small": {"max_total": 5000, "label": "5kg以下"},
       "subpages": [{"slug": "regular", "name": "訳あり品をのぞく", "noindex": True}, {"slug": "5kg", "name": "5kg"}]}


def item(code, price, total, name="お米"):
    return {"code": code, "name": name, "price": price, "total": total, "unit_price": round(price / total * 1000, 1), "url": f"https://example.com/{code}",
            "image": "", "shop": "店", "review_avg": 4.0, "review_count": 10, "point_rate": 1}


BIG = [item("big", 5280, 20000), item("mid", 2980, 10000)]
SMALL = [item("s1", 1880, 5000), item("s2", 1999, 5000), item("s3", 980, 2000), item("s4", 1900, 3000), item("s5", 2000, 3000)]


def data(small=SMALL, items=None, **sub):
    ranked = sorted((items or BIG) + small, key=lambda x: x["unit_price"])
    return {"updated": "2027-01-01T05:20:00+09:00", "pool_size": len(ranked), "items": items or ranked, "all_unit_prices": [x["unit_price"] for x in ranked],
            "sub": {"shoryo": small, **sub}, **small_data(ranked, CAT["small"])}


def test_select_sub_keeps_the_limit_itself():
    assert [x["code"] for x in select_sub(BIG + SMALL, {"max_total": 5000})] == ["s1", "s2", "s3", "s4", "s5"]


def test_budget_takes_the_cheapest_unit_price_within_the_payment():
    ranked = sorted(BIG + SMALL, key=lambda x: x["unit_price"])
    assert {k: v["code"] for k, v in pick_budget(ranked).items()} == {"1000": "s3", "2000": "s1", "3000": "mid"}
    assert {k: v["code"] for k, v in pick_budget([SMALL[4]]).items()} == {"2000": "s5", "3000": "s5"}  # 2,000円ちょうどは「以内」に入る


def test_same_pick_becomes_one_card():
    d = data()
    html = build.budget_cards(CAT, {**d, "budget": {"1000": SMALL[2], "2000": SMALL[2], "3000": BIG[1]}})
    assert re.findall(r"<h3>(.*?)</h3>", html) == ["1,000円・2,000円以内", "3,000円以内"]
    assert html.count(build.M["button"]) == html.count('rel="nofollow sponsored noopener"') == 2


def test_under_three_items_no_page_and_no_entry():
    assert build.small_rows(CAT, data(SMALL[:2])) == [] and build.small_entry(CAT, data(SMALL[:2])) == ""
    assert len(build.small_rows(CAT, data(SMALL[:3]))) == 3
    assert build.small_rows({**CAT, "small": None}, data()) == []


def test_search_status():
    assert build.small_search(CAT, data(SMALL[:4]))[0] == "thin"
    assert build.small_search(CAT, data()) == ("ok", "/rice/shoryo/")
    assert build.small_search(CAT, data(items=SMALL)) == ("same", "/rice/")
    assert build.small_search(CAT, data(**{"5kg": SMALL})) == ("same", "/rice/5kg/")
    assert build.small_search(CAT, data(regular=SMALL)) == ("ok", "/rice/shoryo/")  # 検索に出さないページは本家にしない


def test_entry_hidden_when_the_best_is_the_same_item():
    assert "5kg以下の最安は<b>1,880円</b>（1kgあたり376円）" in build.small_entry(CAT, data())
    assert build.small_entry(CAT, data(items=[SMALL[0], *BIG])) == ""


def test_bulk_compare_uses_the_shown_numbers():
    text = build.bulk_compare(CAT, data())
    assert "20kg 5,280円、1kgあたり264円" in text and "112円高く" in text and "3,400円少なく" in text
    assert build.bulk_compare({**CAT, "mixed": True}, data()) == "" and build.bulk_compare(CAT, data(items=SMALL)) == ""


def test_small_items_do_not_change_examples_and_charts():
    assert [x["code"] for x in build.shelf_rows({"items": BIG, "sub": {"shoryo": SMALL, "5kg": SMALL[:1]}})] == ["big", "mid", "s1"]


@pytest.mark.parametrize("n,page,robots", [(2, False, False), (4, True, True), (5, True, False)])
def test_built_pages(tmp_path, monkeypatch, n, page, robots):
    (tmp_path / "config").mkdir()
    (tmp_path / "data/items").mkdir(parents=True)
    site = {"name": "単価ナビ", "marketplace": "yahoo", "groups": [{"slug": "food", "name": "食品"}]}
    (tmp_path / "config/categories.json").write_text(json.dumps({"site": site, "categories": [CAT]}), encoding="utf-8")
    (tmp_path / "data/items/rice.json").write_text(json.dumps(data(SMALL[:n])), encoding="utf-8")
    (tmp_path / "static").symlink_to(ROOT / "static")
    monkeypatch.setattr(build, "ROOT", tmp_path)
    monkeypatch.setattr(build, "OUT", tmp_path / "site")
    monkeypatch.setenv("SITE_URL", "https://example.com")
    build.main()
    f = tmp_path / "site/rice/shoryo/index.html"
    top, cat, xml = ((tmp_path / "site" / p).read_text(encoding="utf-8") for p in ("index.html", "rice/index.html", "sitemap.xml"))
    assert f.exists() == (tmp_path / "site/shoryo/index.html").exists() == ('href="shoryo/"' in top) == ("少量（5kg以下）" in cat) == page
    assert ("/rice/shoryo/" in xml) == (page and not robots)
    if page:
        html = f.read_text(encoding="utf-8")
        assert ('content="noindex"' in html) == robots
        assert "<title>お米5kg以下の安い順ランキング｜1回の支払い額と1kgあたりで比較【毎日更新】｜単価ナビ</title>" in html
        assert "ItemList" not in html and html.count('"@type": "BreadcrumbList"') == 1
    assert "<title>お米の安い順ランキング｜1kgあたりの値段で比較【毎日更新】｜単価ナビ</title>" in cat


def test_pack_label_only_when_the_name_settles_it():
    from unitparse import pack_label
    assert pack_label("水 ミネラルウォーター 2リットル 6本 ラベルレス 2l", "volume", 12000) == "2L×6本"
    assert pack_label("炭酸水 500ml×48本 (24本×2ケース)", "volume", 24000) == "500ml×48本"
    assert pack_label("オートミール 500g×2", "weight", 1000) == "500g×2"
    assert pack_label("お米 5kg", "weight", 5000) == "" and pack_label("お米 5kg×1袋", "weight", 5000) == ""
