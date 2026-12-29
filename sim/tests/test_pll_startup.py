"""Supply startup grading needs both an observed full window and usable edges."""
import copy
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "sg13cmos5l-pll-lock"
sys.path.insert(0, str(BENCH / "testbench"))
import startup
import startup_result


class Stimuli(unittest.TestCase):
    def test_supplies_up_changes_only_the_five_sources(self):
        for name in startup.CASES:
            with self.subTest(name=name):
                case = startup.settings(name, False)
                cold = startup.bench(case).splitlines()
                up = startup.bench(startup.settings(name, True)).splitlines()
                changes = [(a, b) for a, b in zip(cold, up, strict=True) if a != b]
                self.assertEqual(len(changes), len(startup.RAILS))
                for a, b in changes:
                    self.assertIn("pwl(0 0 ", a)
                    self.assertTrue(b.endswith("dc 3.3"))
                self.assertNotRegex("\n".join(cold).lower(), r"(?m)^\s*\.(ic|nodeset)\b|\buic\b")
                if name.endswith("late"):
                    self.assertGreater(case["ref_start_ns"], case["ramp_end_ns"])
                else:
                    self.assertLess(case["ref_start_ns"], case["ramp_start_ns"])

    def test_controls_change_only_the_intended_cards(self):
        ring = "XS1 ring5 VBP VBN ring1 VDD_VCO GND_VCO vco_stage\n"
        resistor = "XRSTART VDD vb2 VSS rhigh w=0.5u l=8u m=1 b=0\n"
        original = ring + resistor + ".ends\n"
        self.assertEqual(startup.control_vco(original, None), original)
        self.assertEqual(startup.control_vco(original, "xrstart_open"), ring + ".ends\n")
        self.assertEqual(startup.control_vco(original, "ring_open"),
                         ring.replace("ring5", "GND_VCO") + ".ends\n")
        with self.assertRaises(ValueError):
            startup.control_vco(original + resistor, "xrstart_open")


class Observations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Real passing and swapped edge series from the old supplies-up record.
        # Pair them with synthetic analog vectors solely to exercise the grader.
        def report(name):
            with gzip.open(BENCH / f"reports/{name}.sim.json.gz", "rt") as f:
                data = json.load(f)
            data["corners"] = data["corners"][:1]
            return data

        cls.locked, cls.swapped = report("lock"), report("swapped")
        cls.case = startup.settings("tt_fast_early", True)
        names = ["time", *startup.VECTORS]
        steady = [0.0] * len(names)
        for node in (*startup.RAILS, startup.BIAS + ".vb1"):
            steady[names.index(f"v({node})")] = startup.VDD
        cls.wave = {"variables": [dict(index=i, name=n) for i, n in enumerate(names)],
                    "points": [[i * 200e-12, *steady[1:]] for i in range(50001)]}

    def grade(self, report, wave=None):
        return startup_result.grade(self.case, report, self.wave if wave is None else wave, 0)

    def test_original_lock_criterion(self):
        self.assertEqual(self.grade(self.locked)["verdict"], "locked")
        result = self.grade(self.swapped)
        self.assertEqual((result["verdict"], result["clock"]), ("not_locked", "oscillating"))

    def test_complete_silent_clock_is_a_physical_observation(self):
        report = copy.deepcopy(self.locked)
        for m in report["corners"][0]["measurements"]:
            if m["name"] in ("t_clk", "t_fb"):
                m.update(value=0, crossings=dict(times=[], edges=[], truncated=False))
        result = self.grade(report)
        self.assertEqual((result["verdict"], result["clock"]), ("not_locked", "no_repeated_clk"))
        self.assertTrue(result["bias_near_off_point_tail"])
        self.assertIsNone(result["tail_clk_hz"])

    def test_stalled_clock_and_running_clock_without_feedback(self):
        report = copy.deepcopy(self.locked)
        edges = {m["name"]: m for m in report["corners"][0]["measurements"]}
        edges["t_fb"].update(value=0, crossings=dict(times=[], edges=[], truncated=False))
        result = self.grade(report)
        self.assertEqual((result["verdict"], result["clock"]), ("not_locked", "oscillating"))
        edges["t_clk"].update(value=2, crossings=dict(times=[1e-6, 1.002e-6],
                                                      edges=["rise", "rise"], truncated=False))
        result = self.grade(report)
        self.assertEqual((result["verdict"], result["clock"]), ("not_locked", "clk_stopped"))

    def test_incomplete_runs_are_ungraded(self):
        self.assertEqual(self.grade({"error": {"message": "upload failed"}})["verdict"], "no_verdict")
        self.assertEqual(self.grade(self.locked, {})["verdict"], "no_verdict")
        for points in (self.wave["points"][:-50], self.wave["points"][::5]):
            self.assertEqual(self.grade(self.locked, dict(self.wave, points=points))["verdict"],
                             "no_verdict")
        self.assertEqual(startup_result.grade(self.case, self.locked, self.wave, 1)["verdict"],
                         "no_verdict")
        report = copy.deepcopy(self.locked)
        row = report["corners"][0]
        next(m for m in row["measurements"] if m["name"] == "t_clk")["crossings"]["truncated"] = True
        self.assertEqual(self.grade(report)["verdict"], "no_verdict")
        row["status"] = "error"
        self.assertEqual(self.grade(report)["verdict"], "no_verdict")

    def test_error_receipts_survive_collection_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            work, record = Path(tmp) / "work", Path(tmp) / "record"
            (work / "out").mkdir(parents=True)
            (work / "case.json").write_text(json.dumps(self.case))
            (work / "klt.exit").write_text("1\n")
            (work / "out/report.json").write_text(json.dumps({"error": {"message": "refused"}}))
            expected = {"verdict": "no_verdict", "reason": "refused"}
            self.assertEqual(startup_result.collect(work, record), expected)
            self.assertEqual(startup_result.regrade(record), expected)
            with self.assertRaises(FileExistsError):
                startup_result.collect(work, record)


if __name__ == "__main__":
    unittest.main()
