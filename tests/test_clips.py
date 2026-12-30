import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import clip_publish as cp  # noqa: E402

CLIPS = json.loads((ROOT / "static/clips/clips.json").read_text(encoding="utf-8"))


def test_clip_texts_fit_and_disclose():
    for name, c in CLIPS.items():
        assert (ROOT / f"static/clips/{name}.mp4").exists()
        assert cp.weight(c["x"]) <= 280, (name, cp.weight(c["x"]))
        assert len(c["threads"]) + 60 <= 500
        for t in (c["x"], c["threads"]):
            assert t.split("\n")[0].endswith("｜PR") and "VOICEVOX" in t and "CG" in t and "時点" in t


def test_same_clip_is_not_posted_twice(tmp_path, monkeypatch):
    p = tmp_path / "x.json"
    monkeypatch.setattr(cp.xp, "POSTED", p)
    calls = []
    monkeypatch.setattr(cp, "to_x", lambda n, c: calls.append(n) or ({"buffer_post_id": "1"}, "1"))
    monkeypatch.setattr(cp, "confirm", lambda s, i: None)
    monkeypatch.setattr(sys, "argv", ["clip_publish.py", "x", "night-camera"])
    assert cp.main() == 0 and cp.main() == 0 and calls == ["night-camera"]
