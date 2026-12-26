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
