import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from unitparse import parse_total  # noqa: E402


@pytest.mark.parametrize(
    "name,kind,expected",
    [
        ("【送料無料】令和7年産 コシヒカリ 5kg 新潟県産", "weight", 5000),
        ("米 10kg（5kg×2袋）送料無料 ブレンド米", "weight", 10000),
        ("無洗米 5kg×2袋 計10kg", "weight", 10000),
        ("お米 5kg x 4袋 20kg", "weight", 20000),
        ("ミネラルウォーター 2L×9本 送料無料", "volume", 18000),
        ("天然水 500ml×24本×2ケース", "volume", 24000),
        ("天然水 ５００ｍｌ ２４本入り", "volume", 12000),
        ("炭酸水 1L 15本 ラベルレス", "volume", 15000),
        ("強炭酸水 500ml*48本", "volume", 24000),
        ("スパゲッティ 1.6mm 5kg 業務用", "weight", 5000),
        ("コーヒー豆 1kg (500g×2袋)", "weight", 1000),
        ("ホエイプロテイン 1,000g ココア味", "weight", 1000),
        ("プロテイン 3kg", "weight", 3000),
        ("米 15kg 令和8年産 白米 15キロ 5kg 3袋 送料無料", "weight", 15000),  # 総量と内訳が離れている
        ("強炭酸水 48本 炭酸水 500ml 24本入×2ケース 48本入", "volume", 24000),  # 48 = 24×2
        ("天然水 2Lペットボトル×6本(1ケース)", "volume", 12000),
        ("日田天領水 ２Ｌ ペットボトル １ケース（１０本）", "volume", 20000),
        ("天然水 2L 12本 国産 6本 2箱", "volume", 24000),
        ("サントリー 天然水 2L 2000ml ペットボトル 9本 1ケース", "volume", 18000),
        ("『お一人様2袋限り』 バリラ No.5 5kg 業務用 パスタ", "weight", 5000),  # 購入制限は数量ではない
        ("マンデリンコーヒー１・５ｋｇ 特別焙煎", "weight", 1500),  # 「・」が小数点
    ],
)
def test_parse_ok(name, kind, expected):
    assert parse_total(name, kind) == pytest.approx(expected)


@pytest.mark.parametrize(
    "name,kind",
    [
        ("お米 美味しい 送料無料", "weight"),  # 容量なし
        ("天然水 500ml 2L 選べる", "volume"),  # どちらか不明
        ("天然水 500ml 24本 2ケース", "volume"),  # 離れた本数が複数で曖昧
        ("お米 5kg", "volume"),  # 種類違い
        ("米 10kg 5kg 3袋", "weight"),  # 内訳と総量が合わない
        ("富士ミネラルウォーター 2L／6本入 ★10個パック", "volume"),  # 6本と10個の関係が不明
        ("アクアミルム 2Lペットボトル×6本入×(2ケース)", "volume"),  # 書き方が特殊で確実に読めない
    ],
)
def test_parse_reject(name, kind):
    assert parse_total(name, kind) is None


def test_each_size_without_a_count_is_skipped():
    from unitparse import parse_total
    assert parse_total("珈琲福袋(しゃち・青・赤・金/各500g)/珈琲豆", "weight") is None
    assert parse_total("コーヒー 2種 各500g×2袋", "weight") == 1000
