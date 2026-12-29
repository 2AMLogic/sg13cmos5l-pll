"""Checks on the pll_top floorplan and the area bound (DR-004). No klt needed."""
import hashlib
import importlib.util
import itertools
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "floorplan", ROOT / "layout" / "floorplan" / "floorplan.py")
FP = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(FP)
REPORT = json.loads(FP.REPORT.read_text())
BOUND_MM2 = 1.20


def overlaps(a, b):
    return (a[0] < b[0] + b[2] - 1e-6 and b[0] < a[0] + a[2] - 1e-6
            and a[1] < b[1] + b[3] - 1e-6 and b[1] < a[1] + a[3] - 1e-6)


class Functions(unittest.TestCase):
    def test_pack_finds_the_tight_rectangle(self):
        width, height, placed = FP.pack({"a": [(4, 1)], "b": [(2, 1)], "c": [(2, 1)]})
        self.assertEqual(width * height, 8)
        for a, b in itertools.combinations(placed.values(), 2):
            self.assertFalse(overlaps(a, b))

    def test_flatten_expands_hierarchy_and_multiplicity(self):
        spice = (".subckt leaf A\nXM a b c d sg13_hv_nmos w=2u l=0.5u m=3\n.ends\n"
                 ".subckt top A\nX1 A leaf\nX2 A leaf\nMP a b c d pfet L=1U W=6U\n.ends\n")
        self.assertEqual(FP.flatten(spice, "top"),
                         {("nmos", 2.0, 0.5, 1): 6, ("pmos", 6.0, 1.0, 1): 1})


class CommittedFloorplan(unittest.TestCase):
    def test_every_instance_is_placed(self):
        instances = dict(re.findall(
            r"^X(\w+) .* (\w+)$",
            (ROOT / "design/netlist/pll_top.spice").read_text(), re.M))
        # the six sub-blocks with layouts, and bias_trim, placed from its netlist
        self.assertEqual(set(instances.values()), set(FP.GDS) | {"bias_trim"})
        self.assertLessEqual(set(FP.GDS) | {"bias_trim", "decap_extra"},
                             set(REPORT["placement_um"]))

    def test_bias_trim_is_the_drawn_cell(self):
        entry = REPORT["bias_trim"]
        bias = FP.flatten((ROOT / "design/netlist/bias_trim.spice").read_text(), "bias_trim")
        self.assertEqual(entry["devices"], sum(bias.values()))
        self.assertEqual(entry["gds_sha256"],
                         hashlib.sha256(FP.BIAS_GDS.read_bytes()).hexdigest())
        placed = REPORT["placement_um"]["bias_trim"]
        self.assertEqual((placed["w"], placed["h"]),
                         (entry["width_um"], entry["height_um"]))
        self.assertEqual(entry["footprint_um2"], round(FP.footprint_um2(bias), 1))

    def test_placements_fit_without_overlap(self):
        outline = REPORT["outline"]
        boxes = [[p["x"], p["y"], p["w"], p["h"]] for p in REPORT["placement_um"].values()]
        for x, y, w, h in boxes:
            self.assertLessEqual(x + w, outline["width_um"] + 1e-6)
            self.assertLessEqual(y + h, outline["height_um"] + 1e-6)
        for a, b in itertools.combinations(boxes, 2):
            self.assertFalse(overlaps(a, b))
        self.assertEqual(outline["area_mm2"],
                         round(outline["width_um"] * outline["height_um"] / 1e6, 4))

    def test_record_and_readme_state_the_bound_and_the_measurement(self):
        area = REPORT["outline"]["area_mm2"]
        self.assertLessEqual(area, BOUND_MM2)
        for path in ("README.md", "spec/decision-records/DR-004-area-bound.md"):
            text = (ROOT / path).read_text()
            self.assertIn(f"≤ {BOUND_MM2:.2f} mm²", text, path)
            self.assertIn(f"{area} mm²", text, path)


if __name__ == "__main__":
    unittest.main()
