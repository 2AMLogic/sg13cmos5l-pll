import unittest
from types import SimpleNamespace

from sim.harness.corners import PvtPoint, build_grid, resolve_corners
from sim.harness.report import matrix_conformance


class MatrixCoverage(unittest.TestCase):
    def test_interior_holes_with_duplicate_point(self):
        corners = resolve_corners(["tt", "ss", "ff"])
        grid = build_grid(corners, [-40, 27, 125], [2.97, 3.30, 3.63])
        points = [p for p in grid if p.temp_c != 27 or p.vdd == 3.63]
        # This point rounds to the existing tt/27 C/3.63 V tuple.
        points.append(PvtPoint(corners[0], 27.0000004, 3.6300004))

        matrix = matrix_conformance(SimpleNamespace(nominal_supply_v=3.3), iter(points))

        self.assertFalse(matrix["full"])
        self.assertEqual(matrix["coverage"], {
            "complete": False,
            "expected": 27,
            "observed": 21,
            "absent": 6,
            "absent_samples": [
                {"corner": "ff", "temp_c": 27, "vdd": 2.97},
                {"corner": "ff", "temp_c": 27, "vdd": 3.30},
                {"corner": "ss", "temp_c": 27, "vdd": 2.97},
                {"corner": "ss", "temp_c": 27, "vdd": 3.30},
                {"corner": "tt", "temp_c": 27, "vdd": 2.97},
            ],
        })
