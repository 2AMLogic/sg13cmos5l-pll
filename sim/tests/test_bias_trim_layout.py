"""The committed bias_trim layout against its netlist (issue #30). No klt needed.

DRC and LVS themselves are rerun by layout/bias_trim/verify.py; here the
committed reports are checked to be about the committed files.
"""
import gzip
import hashlib
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "bias_trim_layout", ROOT / "layout" / "bias_trim" / "bias_trim_layout.py")
L = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(L)

SPICE = L.NETLIST.read_text()
REPORTS = L.HERE / "reports"


def _json(name):
    return json.loads((REPORTS / name).read_text())


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BiasTrimLayout(unittest.TestCase):
    def test_committed_layout_is_the_netlist_drawn(self):
        data, report = L.generate(SPICE)
        self.assertEqual(data, L.GDS.read_bytes())
        self.assertEqual(report, L.REPORT.read_text())

    def test_a_changed_netlist_no_longer_corresponds(self):
        for old, new in (("XMSN1 IREF t1 gn1 VSS sg13_hv_nmos w=2u",
                          "XMSN1 IREF t1 gn1 VSS sg13_hv_nmos w=2.5u"),
                         ("XMSN1 IREF t1", "XMSN1 IREF t2")):
            self.assertIn(old, SPICE)
            self.assertNotEqual(L.generate(SPICE.replace(old, new))[0], L.GDS.read_bytes())

    def test_drc_and_lvs_reports_are_clean_and_about_these_files(self):
        drc, lvs = _json("drc.json"), _json("lvs.json")
        self.assertEqual(drc["status"], "clean")
        self.assertEqual(drc["provenance"]["input"]["content_hash"], f"sha256:{_sha(L.GDS)}")
        self.assertEqual(lvs["status"], "match")
        self.assertEqual(lvs["environment"]["layout_sha256"], _sha(L.GDS))
        self.assertEqual(lvs["environment"]["reference_sha256"], _sha(L.NETLIST))
        self.assertTrue(lvs["options"]["compare_mos_flavour"])
        devices = json.loads(L.REPORT.read_text())["devices"]
        self.assertEqual(lvs["counts"]["devices"]["matched"], devices)
        compared = {c["class"]: c["compared"] for c in lvs["device_parameter_coverage"]}
        self.assertEqual(compared, {"nfet__hv": ["L", "W"], "pfet__hv": ["L", "W"],
                                    "rppd": ["R", "L", "W"]})

    def test_planted_errors_were_caught(self):
        controls = _json("controls.json")
        self.assertIn("metal1.space.1", controls["drc_metal1_space"]["rule_counts"])
        for name in ("lvs_mos_width", "lvs_resistor_length"):
            self.assertEqual(controls[name]["status"], "mismatch")

    def test_every_segment_is_centred_on_its_reference(self):
        report = json.loads(L.REPORT.read_text())
        self.assertEqual(len(report["matching"]), 4)
        for family in report["matching"].values():
            self.assertEqual(sorted(family["segments"]), [str(k) for k in range(8)])
            for offset in family["segments"].values():
                self.assertEqual((offset["dx_um"], offset["dy_um"]), (0.0, 0.0))

    def test_every_device_is_near_a_tap(self):
        layout = L.build(SPICE)
        for kind in "np":
            taps = [r["y"] + 500 for r in layout["rows"]
                    if r["type"] == "tap" and r["pol"] == kind]
            for row in layout["rows"]:
                if row["type"] == "dev" and row["kind"] == kind:
                    for y in (row["y"] + 200, row["y"] + row["dev_h"]):
                        self.assertLessEqual(min(abs(y - t) for t in taps), 20000)

    def test_extracted_netlist_has_every_device(self):
        text = gzip.decompress(
            (L.HERE / "bias_trim.extracted.spice.gz").read_bytes()).decode()
        devices = [s for s in text.splitlines()
                   if s.startswith("X") and (" sg13_hv_" in s or " rppd " in s)]
        self.assertEqual(len(devices), json.loads(L.REPORT.read_text())["devices"])


if __name__ == "__main__":
    unittest.main()
