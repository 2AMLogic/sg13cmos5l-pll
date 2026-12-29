"""The MOS capacitor's spread factor must reach the loop filter exactly once.

Run from the repo root:  python3 -m unittest discover -s sim/tests -t .
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "sg13cmos5l-loop-cap-spread" / "testbench"))

import study  # noqa: E402


class FakeLoop:
    """Records the large capacitance filter_z would use: k1 * c1."""

    def __init__(self):
        self.seen = []

    def margins(self, k, c1=None):
        self.seen.append(k[0] * c1)
        return 1e5, 60.0


class MosSpread(unittest.TestCase):
    def test_factor_applied_once(self):
        lp = FakeLoop()
        study.evaluate([lp], [(0.5, 1, 1), (2.0, 1, 1)], study.mos_c1(4.0))
        self.assertEqual(lp.seen, [2.0, 8.0])

    def test_factors_follow_oxide_limits(self):
        lo, hi = study.MOS_FACTORS
        self.assertAlmostEqual(lo, 7.3 / 7.8)
        self.assertAlmostEqual(hi, 7.3 / 6.8)


if __name__ == "__main__":
    unittest.main()
