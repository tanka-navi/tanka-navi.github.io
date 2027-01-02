import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from ig_build import make_post, pick_category  # noqa: E402

CAT = {"slug": "rice", "name": "お米", "unit": "weight", "guide": "選び方の説明。"}


def data(n):
    items = [{"name": f"米{i}", "shop": "店", "total": 10000, "price": 4000 + i * 100,
              "unit_price": 400 + i * 10} for i in range(n)]
    return {"updated": "2026-12-19T05:30:00+09:00", "items": items,
            "all_unit_prices": [x["unit_price"] for x in items]}


def test_post_has_pr_and_real_numbers():
    post = make_post(CAT, data(10), dt.date(2026, 12, 19))
    assert "｜PR" in post["caption"].split("\n")[0]
    assert "400円/kg" in post["caption"]
    assert len(post["slides"]) == 5
    assert all('class="pr"' in s for s in post["slides"])
    assert all("{" not in s.split("<style>")[1].split("</style>")[1] for s in post["slides"])


def test_no_post_without_enough_data():
    assert make_post(CAT, data(3), dt.date(2026, 12, 19)) is None


def test_rotation_changes_daily():
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    d = dt.date(2026, 12, 19)
    assert pick_category(cats, d) != pick_category(cats, d + dt.timedelta(days=1))


def test_reel_script_uses_only_real_numbers():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("reel_build", Path(__file__).resolve().parents[1] / "scripts/reel/build.py")
    reel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reel)
    items = [{"unit_price": p, "total": 10000, "price": p * 10, "shop": "店"} for p in (200, 300, 350)]
    cat = {"slug": "rice", "name": "お米", "unit": "weight"}
    data = {"items": items, "all_unit_prices": [200, 300, 350, 400, 500, 600, 700], "updated": "2026-12-22T05:00:00+09:00"}
    r = reel.make_script(cat, data)
    assert (r["count"], r["median"], r["off"]) == (7, 400, 50)
    assert [t["price"] for t in r["top"]] == [200, 300, 350]
    assert r["credit"].startswith("VOICEVOX:")
    assert "おこめ" in r["lines"][0]["say"]
    assert reel.make_script(cat, {**data, "items": items[:2]}) is None
    tie = [{"unit_price": p, "total": 10000, "price": 1000, "shop": "店"} for p in (75.6, 75.6, 76.4, 80, 90)]
    assert [t["price"] for t in reel.make_script(cat, {**data, "items": tie})["top"]] == [76, 80, 90]
    import datetime as dt
    cats = [{"slug": s, "mixed": s == "protein"} for s in ("rice", "water", "sparkling", "pasta", "coffee", "protein")]
    days = [dt.date(2026, 12, 21) + dt.timedelta(days=i) for i in range(70)]
    picks = [(d, reel.pick_reel_category(cats, d)) for d in days]
    assert {d.weekday() for d, c in picks if c} == set(range(7))
    assert {c["slug"] for _, c in picks if c} == {"rice", "water", "sparkling", "pasta", "coffee"}
    assert all(c["slug"] != reel.pick_category(cats, d)["slug"] for d, c in picks if c and d < reel.SEASON_START)  # 画像投稿は12/25で停止（D38）
    qdata = {**data, "items": [{**items[0], "total": 20000, "price": 4000, "name": "米 20kg"}, *items[1:]],
             "sub": {"s": [{"unit_price": 400, "total": 5000, "price": 2000, "shop": "店", "name": "米 5kg"}]}}
    for i in (0, 1):  # A と B は日ごとに入れ替わり、答えは必ず単価の安いほう
        q = reel.make_quiz(cat, qdata, dt.date(2026, 12, 24) + dt.timedelta(days=i))
        assert q["side"][q["answer"]]["price"] == 200 and q["side"][q["tag"]]["price"] == 400
        assert q["side"][q["tag"]]["pay"] < q["side"][q["answer"]]["pay"]
        qc = reel.make_caption(q)
        assert "｜PR" in qc.split("\n")[0] and "VOICEVOX:" in qc and "200円/kg" in qc
    assert reel.make_quiz(cat, data, dt.date(2026, 12, 24)) is None
    days = [d for i in range(120) if reel.reel_index(d := dt.date(2026, 12, 24) + dt.timedelta(i)) is not None]
    assert [reel.pick_format(d) for d in days[:4]] == ["quiz", "chart", "ranking", "quiz"]
    kinds = [reel.pick_format(d) for d in days]
    assert max(kinds.count(f) for f in reel.FORMATS) - min(kinds.count(f) for f in reel.FORMATS) <= 1
    real = json.loads((reel.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    days = [dt.date(2026, 12, 21) + dt.timedelta(days=i) for i in range(150)]  # 遅れて始まるカテゴリも一巡するように
    picks = [c["slug"] for d in days if (c := reel.pick_reel_category(real, d))]
    assert all(len(set(picks[i:i + 6])) == 6 for i in range(len(picks) - 5)) and len(set(picks)) == sum(not c.get("mixed") for c in real)
    assert reel.reel_index(dt.date(2026, 12, 22)) is None and reel.reel_index(dt.date(2026, 12, 24)) == 1
    many = [{"url": f"u{i}", "unit_price": 200 + i * 10, "total": (5000, 10000, 20000)[i % 3], "price": 1, "shop": "店"} for i in range(24)]
    ch = reel.make_chart(cat, {**data, "items": many, "all_unit_prices": [x["unit_price"] for x in many]})
    assert [x["total"] for x in ch["rows"]] == ["5kg", "10kg", "20kg"] and {k: v for k, v in ch["rows"][0].items() if k != "g"} == {"total": "5kg", "low": 1250, "mid": 1580}
    assert "｜PR" in reel.make_caption(ch).split("\n")[0] and "VOICEVOX:" in reel.make_caption(ch)
    assert reel.make_chart(cat, data) is None
    cap = reel.make_caption(r)
    assert "プロフィール" not in reel.make_caption(r, "tiktok") and "｜PR" in reel.make_caption(r, "tiktok").split("\n")[0]
    assert "｜PR" in cap.split("\n")[0] and "VOICEVOX:" in cap


def test_accent_fixes_read_naturally():
    """「安いのは」を切らない、「90円」は ジュ の後で下げる、12 はひと続き（D55）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("reel_build", ROOT / "scripts/reel/build.py")
    reel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reel)
    f = reel.fix_accent
    assert f("ヤス'イ/ノワ'、ド'ッチ？") == "ヤス'イノワ、ド'ッチ？"
    assert f("ゴヒャク'/キュウジュウ'エン") == "ゴヒャク'/キュウジュ'ウエン"
    assert f("ジュウ'/ニリ'ットル") == "ジュウニリ'ットル" and f("ロクジュウ'/ヨ'エン") == "ロクジュ'ウ/ヨ'エン"
    assert f("ト'リ/ムネ'ニ/ク'") == "トリムネ'ニク"


def test_reel_upload_is_retried_but_published_once(monkeypatch, tmp_path):
    """動画の受け取りに失敗したら作り直す。公開は1回だけで、記録も残す（12/30 に実際に失敗した）。"""
    import datetime as dt
    import json
    import ig_publish as ig
    import pytest
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()
    calls, fails = [], [2]

    def upload(uri, body):
        if fails[0]:
            fails[0] -= 1
            raise RuntimeError("動画のアップロード 400")
    monkeypatch.setattr(ig, "_call", lambda m, path, a: calls.append(path) or {"id": "1", "permalink": ""})
    monkeypatch.setattr(ig, "_upload", upload)
    took = [False]

    def wait(box, tries=30):  # エラーの返事のあと（tries が小さい）は、受け取れていたときだけ通る
        if tries < 30 and not took[0]:
            raise RuntimeError("コンテナの処理に失敗しました: ERROR")
    monkeypatch.setattr(ig, "_wait_finished", wait)
    monkeypatch.setattr(ig.time, "sleep", lambda s: None)
    monkeypatch.setattr(ig, "_fetch", lambda u: json.dumps({"date": today, "category": "rice", "format": "skit", "caption": "c", "video": "v"}).encode() if u.endswith("skit.json") else b"mp4")
    monkeypatch.setattr(ig, "POSTED", tmp_path / "p.json")
    for k, v in {"IG_USER_ID": "9", "IG_ACCESS_TOKEN": "dummy", "SITE_URL": "https://e.com", "SLOT": "skit"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("REDO", raising=False)
    assert ig.post_reel() == 0 and ig.post_reel() == 0
    assert calls.count("9/media") == 3 and calls.count("9/media_publish") == 1
    assert list(json.loads(ig.POSTED.read_text())) == [f"{today}-skit-reel"]
    ig.POSTED.unlink()
    calls.clear()
    fails[0] = 9
    with pytest.raises(RuntimeError):
        ig.post_reel()
    assert "9/media_publish" not in calls and not ig.POSTED.exists()
    # 400 と返っても入れ物が FINISHED なら、作り直さずにそのまま1回だけ公開する
    calls.clear()
    took[0] = True
    assert ig.post_reel() == 0
    assert calls.count("9/media") == 1 and calls.count("9/media_publish") == 1
