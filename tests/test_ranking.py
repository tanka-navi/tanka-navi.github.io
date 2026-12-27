import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fetch import build_ranking, select_sub  # noqa: E402

CAT = {"unit": "weight", "ng_words": ["選べる"], "min_total": 2000, "max_total": 60000}


def item(code, name, price, postage=0, reviews=0):
    return {"code": code, "name": name, "price": price, "free_shipping": postage == 0,
            "url": f"https://example.invalid/{code}", "review_count": reviews,
            "review_avg": 4.5, "point_rate": 1, "shop": "s", "image": ""}


def test_ranking_filters_and_sorts():
    raw = [
        item("a", "米 5kg", 4000),             # 800円/kg
        item("b", "米 10kg (5kg×2袋)", 7000),  # 700円/kg
        item("b", "米 10kg (5kg×2袋)", 7000),  # 重複
        item("c", "米 5kg", 3000, postage=1),  # 送料別 → 除外
        item("d", "選べる 米 5kg 10kg", 3000),  # NGワード
        item("e", "米 おいしい", 1000),         # 容量不明
        item("f", "米 1kg", 500),               # 範囲外
    ]
    ranked, stats = build_ranking(CAT, raw)
    assert [r["code"] for r in ranked] == ["b", "a"]
    assert ranked[0]["unit_price"] == 700.0
    assert {k: stats[k] for k in ("fetched", "ng", "unparsed", "postage", "out_of_range")} == \
        {"fetched": 7, "ng": 1, "unparsed": 1, "postage": 1, "out_of_range": 1}
    assert stats["unparsed_samples"] == ["米 おいしい"]


def test_select_sub():
    items = [
        {"name": "無洗米 10kg", "total": 10000},
        {"name": "コシヒカリ 5kg", "total": 5000},
        {"name": "ｺｼﾋｶﾘ 無洗米 5kg", "total": 5000},
    ]
    assert [i["name"] for i in select_sub(items, {"total": 10000})] == ["無洗米 10kg"]
    assert len(select_sub(items, {"include": ["コシヒカリ"]})) == 2  # 半角カナも一致
    assert len(select_sub(items, {"include": ["無洗米"], "exclude": ["10kg"]})) == 1
    assert len(select_sub(items, {"min_total": 6000})) == 1


def test_yahoo_normalize():
    from providers import Yahoo
    hit = {"name": "米 5kg", "code": "shop_1", "price": 3000, "url": "https://example.invalid/1",
           "shipping": {"code": 2, "name": "送料無料"}, "review": {"rate": 4.2, "count": 10},
           "image": {"medium": "https://example.invalid/m.jpg"}, "seller": {"name": "店"},
           "point": {"lyLimitedBonusTimes": 2}}
    n = Yahoo.normalize(hit)
    assert n["free_shipping"] is True and n["price"] == 3000 and n["shop"] == "店" and n["point_rate"] == 2
    hit["shipping"]["code"] = 3  # 条件付き送料無料は対象外
    assert Yahoo.normalize(hit)["free_shipping"] is False


def test_off_category_and_duplicates():
    cat = {"unit": "weight", "ng_words": ["鳥"], "must_include": ["米"], "min_total": 2000, "max_total": 60000}
    raw = [
        item("a", "鳥の餌 砕米 20kg", 3000),       # NGワード
        item("b", "強力粉 25kg", 6000),           # 必須の語（米）を含まない
        item("c", "米 10kg", 5000, reviews=3),
        item("d", "米 10kg 送料無料", 5000, reviews=9),  # 同じ店・価格・容量の重複
    ]
    ranked, stats = build_ranking(cat, raw)
    assert [r["code"] for r in ranked] == ["d"]
    assert stats["ng"] == 1 and stats["off_category"] == 1 and stats["duplicates"] == 1


def test_same_product_from_other_shops_is_shown_once():
    cat = {"unit": "weight", "ng_words": [], "min_total": 2000, "max_total": 60000}
    raw = [
        {**item("a", "パスタ 5kg『送料無料』", 2000, reviews=1), "shop": "A店"},
        {**item("b", "パスタ  5kg 『送料無料』", 2000, reviews=8), "shop": "B店"},  # 空白だけ違う
        {**item("c", "パスタ 5kg『送料無料』", 2100, reviews=9), "shop": "C店"},  # 値段が違う
        {**item("d", "別のパスタ 5kg", 2000), "shop": "D店"},  # 商品名が違う
    ]
    ranked, stats = build_ranking(cat, raw)
    assert [r["code"] for r in ranked] == ["b", "d", "c"]
    assert stats["duplicates"] == 1


def test_outlier_is_excluded():
    cat = {"unit": "weight", "ng_words": [], "min_total": 1000, "max_total": 60000}
    raw = [item(str(i), f"米 5kg 銘柄{i}", 2500 + i * 10) for i in range(12)]  # 約500円/kg
    raw.append(item("x", "米 10kg 読み間違い", 800))  # 80円/kg（中央値の2割未満）
    ranked, stats = build_ranking(cat, raw)
    assert "x" not in [r["code"] for r in ranked]
    assert stats["outliers"] == 1


def test_outlier_check_can_be_disabled():
    cat = {"unit": "weight", "ng_words": [], "min_total": 1000, "max_total": 60000, "outlier_ratio": 0}
    raw = [item(str(i), f"米 5kg 銘柄{i}", 2500 + i * 10) for i in range(12)]
    raw.append(item("x", "米 10kg", 800))
    ranked, _ = build_ranking(cat, raw)
    assert ranked[0]["code"] == "x"


def test_select_sub_review_rankings():
    ranked = [  # 単価の安い順に並んでいる前提
        {"name": "米 5kg", "total": 5000, "unit_price": 600, "review_avg": 3.9, "review_count": 500},
        {"name": "米 5kg", "total": 5000, "unit_price": 700, "review_avg": 4.5, "review_count": 40},
        {"name": "米 5kg", "total": 5000, "unit_price": 800, "review_avg": 4.6, "review_count": 10},
        {"name": "米 5kg", "total": 5000, "unit_price": 900, "review_avg": 4.3, "review_count": 40},
    ]
    toprated = select_sub(ranked, {"min_review_avg": 4.2, "min_review_count": 30})
    assert [x["unit_price"] for x in toprated] == [700, 900]
    popular = select_sub(ranked, {"sort": "review_count"})
    # 件数の多い順。同数（40件）は単価の安い順のまま
    assert [x["unit_price"] for x in popular] == [600, 700, 900, 800]
