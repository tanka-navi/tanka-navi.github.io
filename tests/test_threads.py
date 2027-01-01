import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import threads_publish as t  # noqa: E402


def test_texts_are_pr_labeled_short_and_rotate():
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    data = {"items": [{"unit_price": p, "total": 10000, "price": p * 10} for p in (200, 300, 350)],
            "all_unit_prices": [200, 300, 350, 400, 500, 600, 700], "updated": "2026-12-22T05:00:00+09:00"}
    seen, texts = set(), set()
    for i in range(30):
        day = dt.date(2026, 12, 22) + dt.timedelta(days=i)
        cat = t.pick(cats, day)
        assert not cat.get("mixed") and cat["slug"] != t.pick_category(cats, day)["slug"]
        text = t.make_text(cat, data, day)
        assert text.split("\n")[0].endswith("｜PR") and len(text) <= t.LIMIT and "200円" in text and "400円" in text
        seen.add(cat["slug"]); texts.add(text)
    assert len(seen) >= 4 and len(texts) >= 8
    assert t.make_text(cats[0], {**data, "items": []}, dt.date(2026, 12, 22)) is None


def test_clean_name():
    from providers import clean_name
    assert clean_name("ローズ &amp; マグノリア 400g×36袋&lt;br&gt;【送料無料】") == "ローズ & マグノリア 400g×36袋 【送料無料】"


def test_bad_link_card_falls_back_to_url_in_text(monkeypatch):
    import pytest
    sent, monkey = [], {"code": "4279047"}

    def call(method, path, params):
        if path == "me/threads":
            sent.append(params)
            return {"id": "b"}
        if path == "b":
            return {"status": "FINISHED"}
        if "link_attachment" in sent[-1]:
            raise RuntimeError(f"Threads API 400: {monkey['code']}")
        return {"id": "m"}
    monkeypatch.setattr(t, "_call", call)
    monkeypatch.setattr(t.time, "sleep", lambda s: None)
    assert t.publish("本文", "https://e.com/rice/") == "m"
    assert len(sent) == 2 and sent[1] == {"media_type": "TEXT", "text": "本文\nhttps://e.com/rice/", "topic_tag": t.TOPIC}
    monkey["code"] = "other"
    with pytest.raises(RuntimeError):
        t.publish("本文", "https://e.com/rice/")
    assert len(sent) == 3


def test_posts_without_topic_when_it_is_refused(monkeypatch):
    sent = []

    def call(method, path, params):
        if path == "me/threads":
            sent.append(params)
            if "topic_tag" in params:
                raise RuntimeError("Threads API 400 (me/threads): Invalid parameter topic_tag")
            return {"id": "b"}
        return {"status": "FINISHED"} if path == "b" else {"id": "m"}
    monkeypatch.setattr(t, "_call", call)
    monkeypatch.setattr(t.time, "sleep", lambda s: None)
    assert t.publish("本文", "https://e.com/rice/") == "m"
    assert len(sent) == 2 and "topic_tag" not in sent[1] and sent[1]["link_attachment"]


def test_wording_changes_every_day():
    """同じ言い方が2日続かず、どの型も分析で見分けられる（実データ）。"""
    import measure
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    kinds = []
    for i in range(60):
        day = dt.date(2027, 1, 2) + dt.timedelta(days=i)
        cat = t.pick(cats, day)
        text = t.make_text(cat, json.loads((ROOT / f"data/items/{cat['slug']}.json").read_text(encoding="utf-8")), day)
        assert text and any(w in text for w in ("？", "教えて", "聞きたい"))
        kinds.append(measure.kind(text.split("\n")[0]))
    assert all(a != b for a, b in zip(kinds, kinds[1:])) and "その他" not in kinds and len(set(kinds)) == 6
