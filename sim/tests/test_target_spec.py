"""Keep the published PLL targets and their decision record consistent."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SPEC = (ROOT / "spec/target-spec.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DR = (ROOT / "spec/decision-records/DR-001-initial-target-spec.md").read_text(encoding="utf-8")


def parameter_rows(document):
    """Read the shared four columns of the parameter table, in order."""
    table = document.split("| Parameter |", 1)[1].split("\n\n", 1)[0]
    return [
        [cell.strip() for cell in line.strip("|").split("|")][:4]
        for line in table.splitlines()[2:]
    ]


class TargetSpecTests(unittest.TestCase):
    def test_readme_mirrors_parameter_table(self):
        self.assertEqual(parameter_rows(README), parameter_rows(SPEC))

    def test_boundary_cites_its_basis(self):
        boundary = SPEC.split("## Boundary with `sg13g2-pll`", 1)[1].split("\n## ", 1)[0]
        self.assertIn("DR-001 B13", boundary)
        self.assertIn("**B13, sub-block ownership.**", DR)

    def test_model_geometry_bounds(self):
        # cornerMOShv.lib at f7bca326, lines 67–69.
        condition = next(line for line in SPEC.splitlines() if line.startswith("| Model validity |"))
        supply_decision = DR.split("**B1,", 1)[1].split("**B2,", 1)[0]
        for bound in ("NMOS L = 0.45–10 µm", "PMOS L = 0.40–10 µm", "W = 0.30–10 µm"):
            with self.subTest(bound=bound):
                self.assertIn(bound, condition)
                self.assertIn(bound, supply_decision)

    def test_lock_inequalities_use_error_magnitudes(self):
        # RECORD-005 at ed38c284, lines 132–135.
        lock_row = next(row for row in parameter_rows(SPEC) if row[0] == "Lock time")
        lock_decision = DR.split("**B10,", 1)[1].split("**B11,", 1)[0]
        for bound in ("abs(Δf / f_ref) < 0.01", "abs(Δt_phase) < 0.05 × T_ref"):
            with self.subTest(bound=bound):
                self.assertIn(bound, lock_row[1])
                self.assertIn(bound, lock_decision)
