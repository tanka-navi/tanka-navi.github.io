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


def test_calm_name_drops_hype_but_keeps_facts():
    from build import calm_name
    assert calm_name("【1kgあたり291円から！】新米8年産 24kg (8kg×3袋) 送料無料") == "新米8年産 24kg (8kg×3袋)"
    assert calm_name("【訳あり 限定セール】無洗米 10kg") == "【訳あり 限定セール】無洗米 10kg"
    assert calm_name("送料無料！見切り品！賞味期限2027年2月 お茶 2L") == "見切り品！賞味期限2027年2月 お茶 2L"
    for keep in ("洗剤 10kg『送料無料（一部地域除く）』", "大豆 1kg×3袋【送料無料(沖縄を除く)】"):
        assert calm_name(keep) == keep


def test_region_note_moves_next_to_the_price():
    """「一部地域を除く」は、長い商品名の終わりで切れて読めなかった。値段の横へ移し、消してしまわない。"""
    from build import free_label, item_rows, row_name
    for name, label in (("洗剤 10kg『送料無料（一部地域除く）』", "送料無料（一部地域を除く）"), ("大豆 1kg×3袋【送料無料(沖縄を除く)】", "送料無料（沖縄を除く）"),
                        ("純粋蜂蜜 1kg 一部地域を除き送料無料", "送料無料（一部地域を除く）"), ("除菌ハンドソープ 4L 沖縄の香り", "送料無料")):
        assert free_label(name) == label
        assert ("除く" in row_name(name)) is False and len(row_name(name)) >= 6
    it = {"name": "洗剤 10kg『送料無料（一部地域除く）』", "shop": "店", "price": 2000, "total": 10000, "unit_price": 200, "label": "10kg",
          "url": "https://e.com/", "image": "", "review_avg": 0, "review_count": 0, "point_rate": 1}
    assert all("送料無料は<wbr>一部地域を除く" in item_rows([it], "weight", pay_first=p) for p in (False, True))


def test_video_products_lead_to_their_rankings():
    import datetime as dt
    import json
    from build import ROOT, video_picks
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    lows = {c["slug"]: (c, d["items"][0]) for c in cats if (d := json.loads((ROOT / f"data/items/{c['slug']}.json").read_text(encoding="utf-8")))["items"]}
    html = video_picks(cats, lows, dt.date(2027, 1, 1))
    links = [x.split('/"')[0] for x in html.split('<li><a href="')[1:]]
    assert links[:2] == ["olive-oil", "oatmeal"] and len(links) == len(set(links)) == 6  # 1/1 に実際に出した夜と昼
