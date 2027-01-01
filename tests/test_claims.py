"""化粧品などの商品名から、効き目の言葉だけが外れる（D100）。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from claims import CLAIMS, GROUPS, strip_claims  # noqa: E402


def test_claims_are_removed_but_product_stays():
    assert strip_claims("メラノCC 薬用しみ対策 美白化粧水 170ml") == "メラノCC 薬用 化粧水 170ml"
    assert strip_claims("【医薬部外品】シワ改善 毛穴・ニキビケア 化粧水 500ml") == "【医薬部外品】 化粧水 500ml"
    assert strip_claims("エイジングケア化粧水 皮膚科医監修 楽天1位") == "化粧水"
    assert strip_claims("ハトムギ化粧水 500ml×2本 しっとり") == "ハトムギ化粧水 500ml×2本 しっとり"
    assert strip_claims("しみこむ化粧水 No.12 クマ柄") == "しみこむ化粧水 No.12 クマ柄"


def test_no_claims_left_in_saved_names():
    for c in json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]:
        if c.get("group") in GROUPS:
            d = json.loads((ROOT / f"data/items/{c['slug']}.json").read_text(encoding="utf-8"))
            for it in [x for rows in [d["items"], *d["sub"].values()] for x in rows]:
                assert not CLAIMS.search(it["name"]), it["name"]
