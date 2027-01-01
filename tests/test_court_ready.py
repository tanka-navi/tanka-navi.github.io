import datetime as dt
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "reel"))
import court  # noqa: E402

DAY = dt.date(2027, 1, 3)
SIDE = {"small": {"pay": 2590, "total": "5kg", "price": 518}, "big": {"pay": 6980, "total": "24kg", "price": 291}}
REEL = {"name": "お米", "per": "1kgあたり", "date": "1月1日", "category": "rice", "credit": court.CREDIT, "side": SIDE}


@pytest.fixture
def box(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    (work / "reel.json").write_text(json.dumps(REEL), encoding="utf-8")
    (work / "reel.mp4").write_bytes(b"movie")
    monkeypatch.setattr(court, "SPECIAL", tmp_path / "special")
    monkeypatch.setattr(court.sk.rb, "OUT", tmp_path / "site")
    monkeypatch.setenv("SITE_URL", "https://example.com")
    court.pack(work, str(DAY))
    return tmp_path


def test_same_price_goes_live(box, monkeypatch):
    monkeypatch.setattr(court, "make_court", lambda *a: REEL)
    assert court.ready(DAY) == 0
    meta = json.loads((box / "site/ig/reel.json").read_text(encoding="utf-8"))
    assert meta["date"] == "2027-01-03" and meta["format"] == "court" and "side" not in meta
    assert meta["video"] == "https://example.com/ig/2027-01-03/reel.mp4"
    assert (box / "site/ig/2027-01-03/reel.mp4").read_bytes() == b"movie"
    for sns in ("caption", "caption_tiktok"):
        assert "PR" in meta[sns].split("\n")[0] and "VOICEVOX:小夜/SAYO" in meta[sns] and "AI音声" in meta[sns]


@pytest.mark.parametrize("now", [None, {**REEL, "side": {**SIDE, "big": {**SIDE["big"], "pay": 7480}}}])
def test_changed_price_falls_back(box, monkeypatch, now):
    monkeypatch.setattr(court, "make_court", lambda *a: now)
    assert court.ready(DAY) == 1
    assert not (box / "site").exists()


def test_other_days_make_the_usual_skit(box):
    assert court.ready(DAY + dt.timedelta(days=1)) == 1
