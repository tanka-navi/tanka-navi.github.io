import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import search_status, sub_summary  # noqa: E402


def rows(*prices):
    return [{"code": str(p), "unit_price": p, "price": p * 5, "total": 5000, "shop": "店"} for p in prices]


def test_thin_and_same_pages_stay_out_of_search():
    parent = rows(1, 2, 3, 4, 5, 6)
    assert search_status(rows(1, 2, 3), parent) == "thin"
    assert search_status(rows(6, 5, 4, 3, 2, 1), parent) == "same"
    assert search_status(rows(1, 2, 3, 4, 5), parent) == "ok"


def test_sub_summary_compares_with_whole_category():
    text = sub_summary("お米", "お米 5kg", rows(300, 400), 250, 500, "weight")
    assert "お米全体の最安（1kgあたり250円）より20%高く、全体の中央値（500円）より40%安い値段です" in text
    assert "いちばん安い" in sub_summary("お米", "お米 5kg", rows(250), 250, 500, "weight")
    assert "全体" not in sub_summary("ナッツ", "くるみ", rows(300), 250, None, "weight")


def test_structured_data_cannot_close_the_script_tag():
    import json
    from build import ld_script
    html = ld_script({"name": "</script><b>お米"})
    assert html.count("</script>") == 1
    assert json.loads(html.split(">", 1)[1].rsplit("</script>", 1)[0])["name"] == "</script><b>お米"


def test_regular_pages_use_the_same_words_as_the_wakeari_mark():
    import json
    from build import WAKEARI, wakeari
    from fetch import select_sub
    config = json.loads((Path(__file__).resolve().parents[1] / "config/categories.json").read_text())
    subs = [s for c in config["categories"] for s in c.get("subpages", []) if s["slug"] == "regular"]
    assert len(subs) == 2
    items = [{"name": f"{w} お米 10kg", "unit_price": 300, "total": 10000} for w in WAKEARI.pattern.split("|") + ["新米"]]
    for s in subs:
        assert s["exclude"] == WAKEARI.pattern.split("|")
        assert [x["name"] for x in select_sub(items, s) if not wakeari(x)] == ["新米 お米 10kg"] == [x["name"] for x in select_sub(items, s)]
