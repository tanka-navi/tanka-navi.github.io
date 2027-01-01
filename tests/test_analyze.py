import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze  # noqa: E402
import measure  # noqa: E402


def log(n, a=100, b=10):
    posts = {f"2026-12-{10 + i}": {"format": "quiz", "views": a, "likes": 1} for i in range(n)}
    posts |= {f"2026-12-{10 + i}-n": {"format": "chart", "views": b, "likes": 0} for i in range(n)}
    return {"2026-12-25": {"instagram": {"followers": 5, "posts": posts}}}


def test_waits_until_enough_posts():
    assert "まだ比べられません" in analyze.report(log(2)) and "「クイズ」" in analyze.report(log(3))
    assert "はっきりしません" in analyze.report(log(3, 100, 90))


def test_new_posts_and_missing_numbers_are_not_judged():
    l = {"2026-12-25": {"x": {"posts": {"2026-12-25": {"format": "クイズ", "impressions": 0}}}, "instagram": {"followers": 1, "posts": {"2026-12-20": {"likes": 1}}}}}
    text = analyze.report(l)
    assert "| クイズ" not in text and "未取得" in text


def test_kinds_ignore_product_name():
    assert measure.kind("お米、1kgあたりで安いのはどっち？｜PR") == measure.kind("お茶、1Lあたりで安いのはどっち？｜PR") == "クイズ"
    assert measure.kind("コーヒー1kg、1,990円と3,877円。") == measure.kind("【PR】1,990円と3,877円。") == "2つの値段" and measure.kind(None) == "その他"


def test_x_first_lines_keep_their_kind():
    """1行目を変えても、前の投稿と同じ型として比べられる（D52）。"""
    assert measure.kind("鶏むね肉の値段の目安は、1kg1,495円。") == measure.kind("鶏むね肉の値段の目安。｜PR") == "目安メモ"
    assert measure.kind("洗濯洗剤4kg、いくらなら安い？") == "早見表"


def test_compares_the_two_ways_of_asking():
    """ランキングの冒頭2種類を、3本ずつそろってから比べる（D57）。"""
    def text(n):
        posts = {f"2026-12-{i + 1:02d}": {"format": "ranking", "ask": "ab"[i % 2], "views": 300 if i % 2 else 100} for i in range(n)}
        return analyze.report({"2026-12-25": {"tiktok": {"posts": posts}}})
    assert "言い方の検証" in text(4) and "見られている型は「いくらで買ってる？」" not in text(4)
    assert "見られている型は「いくらで買ってる？」" in text(6)


def test_settle_time_and_timeline():
    at = "2026-12-30T12:00+09:00"
    p = {"at": at, "log": [["2026-12-30T16:00+09:00", 50], ["2026-12-31T00:00+09:00", 92], ["2027-01-02T13:00+09:00", 100]]}
    assert analyze.settle(p) == 12 and analyze.settle({**p, "log": p["log"][:2]}) is None
    assert "中央値 12時間（3本）" in analyze.settle_report({"x": {str(i): p for i in range(3)}})
    assert "まだ計算できません" in analyze.settle_report({"x": {"a": p}})
    row, posted = {"x": {"posts": {"a": {"impressions": 5}, "old": {"impressions": 9}}}}, {"x": {"a": {"at": at}, "old": {}}}
    t: dict = {}
    for now in ("1", "2", "3", "4"):
        t = measure.track(t, row, posted, now)
    assert t == {"x": {"a": {"at": at, "log": [["1", 5], ["4", 5]]}}}  # 変わらない間は時刻だけ進める


def test_skit_uses_real_prices_and_credits_every_voice():
    import datetime as dt
    import importlib.util
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("skit", root / "scripts/reel/skit.py")
    skit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(skit)
    made = 0
    for cat in json.loads((root / "config/categories.json").read_text(encoding="utf-8"))["categories"]:
        f = root / f"data/items/{cat['slug']}.json"
        if not f.exists():
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        r = skit.make_skit(cat, data, dt.date(2026, 12, 30))
        if not r:
            continue
        made += 1
        real = {(i["price"], round(i["unit_price"])) for rows in [data["items"], *data.get("sub", {}).values()] for i in rows}
        s, b = r["side"]["small"], r["side"]["big"]
        assert {(s["pay"], s["price"]), (b["pay"], b["price"])} <= real and s["pay"] < b["pay"] and s["price"] > b["price"]
        assert all(f"VOICEVOX:{n}" in r["credit"] for _, n, *_ in skit.VOICES.values())
        assert all("\n" not in x["sub"] and "{" not in x["sub"] and len(x["sub"]) <= 20 for x in r["lines"])  # 字幕は1行で短く
        shops = {i["shop"] for i in data["items"]}
        assert not any(x in json.dumps(r["lines"], ensure_ascii=False) for x in shops)  # 店の名前は出さない
        for sns in ("instagram", "tiktok"):
            c = skit.caption(r, sns)
            assert "PR" in c.split("\n")[0] and "VOICEVOX:青山龍星" in c and f"{s['price']:,}円" in c and "いいねとフォロー" in c and "イラスト" in c
    assert made >= 10
    at = {x: {"start": i * 3.0 + .1, "voice_end": i * 3.0 + 2.5} for i, x in enumerate(("hook", "deny", "press", "confess", "next", "reply", "twist", "site", "cta"))}
    snd = skit.sounds(at)
    assert snd == skit.sounds(at) and all(max(map(abs, w)) < 22000 for _, w in snd)  # 毎回同じ音。声より大きくしない
    quiet = [s for s, w in snd if at["twist"]["start"] - .5 < s < at["twist"]["start"] - .1]
    assert not quiet  # 驚く直前は伴奏を止める
    cats = json.loads((root / "config/categories.json").read_text(encoding="utf-8"))["categories"]

    def load(c):
        f = root / f"data/items/{c['slug']}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    log, eps = {}, []
    log.update({k: v for k, v in skit.posted().items() if k[0] < dt.date(2026, 12, 31)})
    for i in range(40):  # 1日2本を40日続ける
        d = dt.date(2026, 12, 31) + dt.timedelta(days=i)
        got = skit.plan(cats, d, load, log)
        assert len(got) == 3
        for night in (False, True):
            r = skit.make_skit(got[night], load(got[night]), d, got[night + 1], night)
            tease = next(x for x in r["lines"] if x["scene"] == "tease")
            assert r["tease"]["name"] in skit.caption(r, "instagram") and "フォロー" in tease["say"] and len(r["lines"]) == 10
            log[(d, night)] = {"category": r["category"], "next": r["next_slug"]}
            eps.append(r)
    assert [e["no"] for e in eps] == list(range(2, 82))  # 回の番号が飛ばない
    assert all(a["next_slug"] == b["category"] for a, b in zip(eps, eps[1:]))  # 予告した商品が、次の回に本当に出る（D79）
    assert all(len({e["category"] for e in eps[k:k + 10]}) == 10 for k in range(70))  # 5日間は同じ商品が出ない
    assert all(a["lines"][6]["say"] != b["lines"][6]["say"] for a, b in zip(eps, eps[1:]))  # 同じオチを続けない
    assert [e["category"] for e in eps[:3]] == ["dish-soap", "sparkling", "oatmeal"] and "逮捕" in eps[1]["lines"][6]["say"] and "カツ丼" in eps[2]["lines"][6]["say"]


def test_publishers_have_every_name_they_use():
    """投稿の途中で「名前がない」と止まらないか。投稿ずみなのに記録されないと、二重投稿になる。"""
    import ast
    import builtins
    import importlib
    for name in ("x_publish", "threads_publish", "tiktok_publish", "ig_publish", "measure"):
        mod = importlib.import_module(name)
        tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
        bound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)} | {a.arg for a in ast.walk(tree) if isinstance(a, ast.arg)}
        bound |= {n.name for n in ast.walk(tree) if isinstance(n, (ast.ExceptHandler, ast.FunctionDef)) and n.name}
        bound |= {(a.asname or a.name).split(".")[0] for a in ast.walk(tree) if isinstance(a, ast.alias)}  # 関数の中の import
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        assert not {u for u in used if u not in bound and not hasattr(mod, u) and not hasattr(builtins, u)}, name


def test_world_bottles_rounds_down():
    """1,000円ぶんの本数は切り捨て。多く見せない（D77）。"""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts/reel"))
    import world
    assert world.bottles(151.2) == 13 and world.bottles(92) == 21
    assert all(world.bottles(p) * p / 2 <= 1000 for p in range(60, 400))


def test_every_sns_has_a_growth_log(tmp_path, monkeypatch):
    """Instagram だけ記録ファイルの名前が違い、伸び方が残っていなかった（12/31）。"""
    import datetime as dt
    import measure
    (tmp_path / "data").mkdir()
    (tmp_path / "docs").mkdir()
    now = dt.datetime.now(measure.JST)
    for f, key in (("ig", f"{now:%Y-%m-%d}-reel"), ("threads", f"{now:%Y-%m-%d}")):
        (tmp_path / f"data/{f}_posted.json").write_text(json.dumps({key: {"at": now.isoformat(timespec="minutes"), "category": "rice"}}), encoding="utf-8")
    monkeypatch.setattr(measure, "ROOT", tmp_path)
    monkeypatch.setattr(measure, "OUT", tmp_path / "data/metrics.json")
    monkeypatch.setattr(measure, "TIMELINE", tmp_path / "data/timeline.json")
    monkeypatch.delenv("BUFFER_API_KEY", raising=False)
    monkeypatch.setattr(measure, "instagram", lambda: {"posts": {f"{now:%Y-%m-%d}-reel": {"views": 5}}})
    monkeypatch.setattr(measure, "threads", lambda: {"posts": {f"{now:%Y-%m-%d}": {"views": 3}}})
    assert measure.main() == 0
    got = json.loads((tmp_path / "data/timeline.json").read_text(encoding="utf-8"))
    assert set(got) == {"instagram", "threads"}


def test_followers_survive_the_next_record():
    day = measure.merge({}, measure.fans(["x=5", "tiktok=45"]))
    day = measure.merge(day, {"x": {"posts": {"2026-12-24": {"format": "クイズ", "impressions": 20}}}})
    assert day["x"]["followers"] == 5 and day["x"]["posts"] and day["tiktok"]["followers"] == 45
    assert "フォロワー 5人" in analyze.report({"2026-12-31": day})


def test_skit_lines_vary_and_answer_the_detective():
    import json
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts/reel"))
    import court
    sk = court.sk
    assert len(sk.DENY) == len(sk.HOOK) and all(len(set(d)) == 3 for d in sk.DENY)  # 問いかけごとに、かみ合う返事がある
    slugs = {c["slug"] for c in json.loads((root / "config/categories.json").read_text(encoding="utf-8"))["categories"]}
    assert set(sk.OWN) <= slugs and not set(sk.OWN) & {"adult-pants", "adult-tape", "urine-pad", "wipes"}  # 介護用品に冗談は付けない
    assert len(set(sk.OWN.values())) == len(sk.OWN)  # 同じひとことを使い回さない
