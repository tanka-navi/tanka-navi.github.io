import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "reel"))
import court  # noqa: E402

R = court.sk.RATE


class Trim(unittest.TestCase):
    def test_edges_and_long_rest_are_cut_but_speech_stays(self):
        talk = [9000, -9000] * (R // 4)  # 0.5秒
        y = court.trim([0] * R + talk + [0] * R + talk + [0] * R)
        self.assertAlmostEqual(len(y) / R, .5 + .3 + .5 + .12, delta=.03)
        self.assertGreater(sum(1 for v in y if abs(v) == 9000), len(talk) * 2 - R * .02)

    def test_short_rest_is_untouched(self):
        talk = [9000, -9000] * (R // 4)
        y = court.trim(talk + [0] * (R // 5) + talk)
        self.assertAlmostEqual(len(y) / R, 1.2, delta=.02)


if __name__ == "__main__":
    unittest.main()
