import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import server_page as sp  # noqa: E402

CONF = json.loads((ROOT / "config/water-servers.json").read_text(encoding="utf-8"))
WATER = {"all_unit_prices": [70, 80, 100, 120, 130]}


def test_cost_matches_official_monthly_price():
    # 各社の公式ページに書かれている月額と、計算した月額が一致すること
    official = {"premium": 4082, "fujizakura": 4012, "cosmo": 4320, "aquaclara": 4340}
    assert {s["id"]: sp.cost(s)[0] for s in CONF["servers"]} == official
    assert round(sp.cost(next(s for s in CONF["servers"] if s["id"] == "fujizakura"), 2)[2]) == 155


def test_order_ignores_ad_links():
    before = [s["id"] for s in sp.ranked(CONF)]
    code = '<a href="https://px.a8.net/svt/ejp?a8mat=TEST" rel="nofollow">テスト</a>\n<img border="0" width="1" height="1" src="https://www1.a8.net/0.gif?a8mat=TEST" alt="">'
    ads = {**CONF, "servers": [{**s, "ad": code if s["id"] == "aquaclara" else ""} for s in CONF["servers"]]}
    assert [s["id"] for s in sp.ranked(ads)] == before
    body, _ = sp.page(ads, WATER)
    assert body.count(code) == 1 and sp.has_ads(ads)  # 広告コードは1文字も変えない
    assert body.count("btn source") == len(CONF["servers"]) - 1


def test_conditions_and_sources_are_always_shown():
    body, _ = sp.page(CONF, WATER)
    for s in CONF["servers"]:
        assert s["sources"] and all(u.startswith("https://") for u in s["sources"])
        assert s["cancel"] in body and s["term"] in body
    assert "倍の量を使うなら、いちばん安いのはふじざくら命水で1Lあたり155円" in body
    assert not re.search("最安保証|日本一|業界最安", body)


def test_verdict_follows_the_numbers():
    ranked = sp.ranked(CONF)
    assert "ペットボトルのほうが安い" in sp.verdict(70, 100, ranked)
    assert sp.verdict(100, 300, ranked).startswith("安いペットボトルを選べば")
    assert "サーバーのほうが安い" in sp.verdict(200, 300, ranked)
    assert not sp.is_stale(CONF, dt.date(2027, 1, 20)) and sp.is_stale(CONF, dt.date(2027, 3, 1))


def test_side_toc_marks_the_current_category(monkeypatch):
    import build
    monkeypatch.setattr(build, "TOC", [("飲み物", [("水", "/water/", "water"), ("お茶", "/tea/", "tea")])])
    page, sub, top = build.toc("../", "/water/"), build.toc("../../", "/water/2l/"), build.toc("", "/")
    assert page.count("aria-current") == 1 and 'href="../water/" class="cat-water" aria-current="page"' in page
    assert sub.count("aria-current") == 1 and 'href="../../water/" class="cat-water" aria-current="true"' in sub
    assert 'href="./" aria-current=page' in top and "aria-current" not in build.toc("../", "/water-server/")
