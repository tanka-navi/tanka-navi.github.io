import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from unitparse import parse_total  # noqa: E402


@pytest.mark.parametrize("name,kind,n", [
    ("トイレットペーパー ダブル 50m×12ロール×8パック", "length", 4800),
    ("トイレットペーパー ダブル 2倍巻き 50m 12ロール×8パック（96ロール）", "length", 4800),
    ("トイレットペーパー シングル 130m 48ロール 芯なし 114mm", "length", 6240),
    ("トイレットロール 25ｍ 96ロール（12ロール入×8袋）", "length", 2400),
    ("トイレットペーパー 60m 6R×8パック 48R", "length", 2880),
    ("ティッシュペーパー 200組（400枚）5箱×12パック 60箱", "pair", 12000),
    ("ティッシュ 150組 60個", "pair", 9000),
    ("ゴミ袋 45L 半透明 100枚×6冊", "sheet", 600),
    ("ゴミ袋 45L 10枚入×60冊 600枚", "sheet", 600),
])
def test_pieces_ok(name, kind, n):
    assert parse_total(name, kind) == pytest.approx(n * {"length": 10, "pair": 10, "sheet": 100}[kind])


@pytest.mark.parametrize("name,kind", [
    ("トイレットペーパー 50m 12ロール 6パック", "length"),      # 72ロールか12ロールか確かめられない
    ("トイレットペーパー 50m 12ロール×6パック 2ケース", "length"),  # 2倍かもしれない
    ("トイレットペーパー 25m 50m 12ロール", "length"),
    ("トイレットペーパー 12ロール ダブル", "length"),
    ("ティッシュ 400枚 5箱", "pair"),                     # 組か枚か分からない
])
def test_pieces_reject(name, kind):
    assert parse_total(name, kind) is None


def test_new_categories_start_later_and_keep_announced_order():
    import datetime as dt
    import importlib.util
    import json
    from build import ROOT
    from ig_build import active
    from unitparse import piece_label
    spec = importlib.util.spec_from_file_location("reel_build", ROOT / "scripts/reel/build.py")
    reel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reel)
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    assert not any("since" in c for c in active(cats, dt.date(2026, 12, 26)))
    got = [reel.pick_reel_category(cats, dt.date(2026, 12, 24) + dt.timedelta(days=i))["slug"] for i in range(8)]
    assert got == ["sparkling", "vegetable-juice", "water", "rice", "detergent", "coffee", "tea", "sparkling"]  # 投稿済みと予告済み
    assert piece_label("トイレットペーパー ダブル 75m 6ロール×8パック", "length") == "75m×48ロール"
    assert piece_label("お米 5kg", "weight") == ""


def test_conditional_shipping_is_excluded():
    from fetch import CONDITIONAL
    for bad in ("2980円以上で注文可能 洗剤", "(あわせ買い2999円以上で送料無料)洗剤", "洗剤【条件付送料無料】"):
        assert CONDITIONAL.search(bad)
    assert not CONDITIONAL.search("洗剤 送料無料(沖縄を除く) まとめ買い")


def test_one_set_of_n():
    assert parse_total("柔軟剤 超特大 1335mL 1セット(1個×6)", "volume") == 8010


def test_sets_of_different_sizes_are_unparsed():
    assert parse_total("【1kgＸ4袋＋5L希釈容器 セット】マイソフトコンク 食器用洗剤", "volume") is None
    assert parse_total("ダウニー 本体900ml×1本+詰替800ml×4袋", "volume") is None
    assert parse_total("チキン １．６ｋｇ×２袋＋白身魚 １．６ｋｇ×１袋", "weight") is None
    assert parse_total("薬用泡ハンドソープ 4L 殺菌+消毒 シトラスフルーティ 4000ml", "volume") == 4000


def test_cosmetics_are_compared_per_100ml():
    import build
    name = "化粧水 詰め替え 400ml×2袋"
    total = parse_total(name, "ml100")
    assert total == 8000 and build.fmt_total(total, "ml100") == "800ml" and build.fmt_total(20000, "ml100") == "2L"
    assert build.pack_of({"name": name, "total": total}, "ml100") == "400ml×2袋"
    assert 1600 / (total / 1000) == 200  # 800mlで1,600円なら、100mlあたり200円


def test_single_pack_of_face_masks():
    from unitparse import parse_single_pack as one
    assert one("公式 ルルルン ハイドラ マスク 28枚入 大容量") == 2800 and one("マスク 30枚入 ３０P") == 3000
    for name in ("マスク 30枚 2袋", "マスク 10種 100枚 セット / 1枚37円", "マスク 12枚入（2点セット 計24枚）", "マスク 31枚入 2P"):
        assert one(name) is None, name
