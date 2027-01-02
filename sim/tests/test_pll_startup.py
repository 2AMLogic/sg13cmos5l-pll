"""Supply startup grading needs both an observed full window and usable edges."""
import copy
import gzip
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BENCH = Path(__file__).resolve().parents[1] / "sg13cmos5l-pll-lock"
sys.path.insert(0, str(BENCH / "testbench"))
import startup
import startup_result


class Stimuli(unittest.TestCase):
    def test_every_pin_has_a_source_and_no_node_is_preset(self):
        for name in startup.REQUESTS:
            with self.subTest(name=name):
                case = startup.settings(name)
                deck = startup.bench(case)
                # Only a supplies-up comparison is preset, and it never ramps.
                ups = {unit["params"]["up"] for unit in case["units"]}
                self.assertEqual(ups, {1} if case["presets"] else {0})
                preset = re.search(r"(?m)^\s*\.(ic|nodeset)\b|\buic\b", deck.lower())
                self.assertEqual(bool(preset), case["presets"])
                self.assertEqual(name.endswith("_up"), case["presets"])
                cards = [line.split() for line in deck.splitlines()]
                driven = {c[1] for c in cards if c[0][0] in "VB" and c[2] == "0"}
                joined = deck.replace("\n+", "")
                pins = re.search(r"(?m)^Xpll (.*) pll_top$", joined).group(1).split()
                for pin in pins:
                    if pin not in ("0", "clk", "lock", "iref"):
                        self.assertIn(pin, driven)
                # IREF is fed from VDD_BIAS through its ammeter, never above the supply.
                self.assertIn("Biref vdd_bias irefx i=10u*min(1,max(0,(v(vdd_bias)-v(iref))/0.3))",
                              deck)
                self.assertIn("Viref irefx iref 0", deck)
                rails = [line for line in deck.splitlines() if line.startswith("Vvdd_")]
                self.assertEqual(len(rails), 6)
                for line in rails:
                    self.assertTrue(line.endswith("pwl(0 {up*3.3} {t_start} {up*3.3} {t_end} 3.3)"))
                # A static high pin or the reference is the supply times a 0/1 factor.
                for line in deck.splitlines():
                    if line.startswith("B") and " v=" in line:
                        self.assertRegex(line, r"v=(v\(refdrive\)\*)?v\(vdd_\w+\)$")

    def test_units_and_their_parameters(self):
        names = []
        for name in startup.REQUESTS:
            case = startup.settings(name)
            lists = startup.param_lists(case)
            self.assertEqual({len(v) for v in lists.values()}, {len(case["units"])})
            for i, unit in enumerate(case["units"]):
                names.append(unit["name"])
                self.assertEqual({k: v[i] for k, v in lists.items()}, unit["params"])
                self.assertEqual(unit["supplies_up"], unit["name"].endswith("_up"))
                self.assertEqual(unit["ramp_end_ns"] - unit["ramp_start_ns"],
                                 startup.RAMP_NS[unit["ramp"]])
                if unit["order"] == "late":
                    self.assertGreater(unit["ref_start_ns"], unit["ramp_end_ns"])
                else:
                    self.assertLess(unit["ref_start_ns"], unit["ramp_start_ns"])
        self.assertEqual(len(names), len(set(names)))
        # issue #32: both ramps and both reference orders at nominal, two corners,
        # the XRSTART control, and a supplies-up comparison for each non-nominal case
        for unit in ("tt_fast_early", "tt_fast_late", "tt_slow_early", "tt_slow_late",
                     "ss_slow_late", "ff_fast_early", "xrstart_open_fast_early"):
            self.assertIn(unit, names)
        for unit in ("ss_slow_late", "ff_fast_early"):
            self.assertIn(unit + "_up", names)
        self.assertIn("ring_open_fast_early", names)

    def test_request_fits_the_fleet_profile_and_saves_the_required_vectors(self):
        with patch.dict(os.environ, {"PDK_ROOT": "/pdk"}):
            for name in startup.REQUESTS:
                case = startup.settings(name)
                req = startup.request(case)
                self.assertEqual(req["backend"], "batch")
                self.assertNotIn("image_profile", req["batch"])
                self.assertLessEqual(req["batch"]["job_timeout_s"], 3600)
                self.assertLess(req["options"]["timeout_s"], req["batch"]["job_timeout_s"])
                self.assertGreater(req["batch"]["capacity_wait_s"], 0)
                # one unit, alone in its job: a shared job runs slower and a
                # job killed at the ceiling loses every unit in it
                self.assertEqual(len(case["units"]), 1)
                self.assertEqual(req["batch"]["max_units_per_job"], 1)
                self.assertEqual(case["units"][0]["name"],
                                 name.replace("_open", "_open_fast_early"))
                self.assertEqual(req["corners"]["temperature_c"], [case["temp_c"]])
                sections = req["corners"]["process"][0]["sections"]
                self.assertEqual(sections[0], "mos_" + case["mos"])
                self.assertEqual(sections[1]["section"], "res_" + case["res"])
                self.assertEqual(sections[2]["section"], "cap_typ")
                saved = set(req["options"]["save_vectors"])
                for node in ("xpll.xvco.xbias.vb1", "xpll.xvco.xbias.vb2", "xpll.xvco.vbp",
                             "xpll.xvco.vbn", "xpll.ibp", "xpll.icp", "xpll.ibn", "xpll.icn",
                             "iref", "xpll.vctrl", "clk", "xpll.fb", *startup.RAILS):
                    self.assertIn(f"v({node})", saved)
        self.assertEqual(startup.settings("ss_slow_late")["temp_c"], -40)
        self.assertEqual(startup.settings("ff_fast_early")["temp_c"], 125)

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
        # supplies up: the synthetic rails are steady. A second, ramped unit
        # stands for one the fleet did not return.
        cls.case = startup.settings("ff_fast_early_up")
        cls.case["units"].insert(0, startup.settings("ff_fast_early")["units"][0])
        cls.case.update(mos="tt", temp_c=27)
        cls.unit = cls.case["units"][1]

        # Real passing and swapped edge series from the old supplies-up record.
        # Pair them with synthetic analog vectors solely to exercise the grader.
        def report(name):
            with gzip.open(BENCH / f"reports/{name}.sim.json.gz", "rt") as f:
                data = json.load(f)
            data["corners"] = data["corners"][:1]
            data["corners"][0]["params"] = dict(cls.unit["params"])
            return data

        cls.locked, cls.swapped = report("lock"), report("swapped")
        names = ["time", *startup.VECTORS]
        steady = [0.0] * len(names)
        for node, value in ((startup.BIAS + ".vb1", 0.69), (startup.BIAS + ".vb2", 2.88),
                            (startup.BIAS + ".n2s", 0.3), *((r, startup.VDD) for r in startup.RAILS)):
            steady[names.index(f"v({node})")] = value
        steady[names.index("i(viref)")] = 10e-6
        cls.names = names
        cls.wave = {"variables": [dict(index=i, name=n) for i, n in enumerate(names)],
                    "points": [[i * 2e-9, *steady[1:]] for i in range(5001)]}

    def grade(self, report, wave=None, unit=None):
        return startup_result.grade(self.case, unit or self.unit, report,
                                    self.wave if wave is None else wave)

    def with_bias_off(self):
        wave = copy.deepcopy(self.wave)
        for p in wave["points"]:
            for node, value in ((".vb1", startup.VDD), (".vb2", 0.0), (".n2s", 0.0)):
                p[self.names.index(f"v({startup.BIAS}{node})")] = value
        return wave

    def test_original_lock_criterion(self):
        result = self.grade(self.locked)
        self.assertEqual((result["verdict"], result["start"]), ("locked", "started"))
        self.assertEqual(result["vco_reference"], "conducting")
        self.assertAlmostEqual(result["tail_iref_ua"], 10)
        self.assertAlmostEqual(result["lock_time_after_ready_s"],
                               result["settled_at_s"] - 300e-9)
        self.assertEqual(len(result["clk_hz_by_bin"]), 40)
        self.assertEqual(len(result["vctrl_v_at_bin_end"]), 40)
        result = self.grade(self.swapped)
        self.assertEqual((result["verdict"], result["start"], result["clock"]),
                         ("not_locked", "started", "oscillating"))

    def test_complete_silent_clock_is_a_failure_to_start(self):
        report = copy.deepcopy(self.locked)
        for m in report["corners"][0]["measurements"]:
            if m["name"] in ("t_clk", "t_fb"):
                m.update(value=0, crossings=dict(times=[], edges=[], truncated=False))
        result = self.grade(report, self.with_bias_off())
        self.assertEqual((result["verdict"], result["start"], result["clock"]),
                         ("not_locked", "failed_to_start", "no_repeated_clk"))
        self.assertTrue(result["vco_bias_at_off_point_tail"])
        self.assertEqual(result["vco_reference"], "off")
        self.assertIsNone(result["tail_clk_hz"])

    def test_stalled_clock_and_running_clock_without_feedback(self):
        report = copy.deepcopy(self.locked)
        edges = {m["name"]: m for m in report["corners"][0]["measurements"]}
        edges["t_fb"].update(value=0, crossings=dict(times=[], edges=[], truncated=False))
        result = self.grade(report)
        self.assertEqual((result["verdict"], result["start"], result["reason"]),
                         ("not_locked", "started", "fewer than two feedback edges"))
        edges["t_clk"].update(value=2, crossings=dict(times=[1e-6, 1.002e-6],
                                                      edges=["rise", "rise"], truncated=False))
        result = self.grade(report)
        self.assertEqual((result["verdict"], result["start"], result["clock"]),
                         ("not_locked", "failed_to_start", "clk_stopped"))

    def test_bias_at_its_off_point_is_a_failure_to_start(self):
        result = self.grade(self.locked, self.with_bias_off())
        self.assertEqual((result["verdict"], result["start"], result["clock"]),
                         ("not_locked", "failed_to_start", "oscillating"))

    def test_vco_reference_is_read_apart_from_start(self):
        # the XRSTART control's shape: no drop across the reference resistor,
        # `vb1` and `vb2` 0.3 V from the rails, and a running clock
        wave = copy.deepcopy(self.wave)
        for p in wave["points"]:
            for node, value in ((".vb1", 2.996), (".vb2", 0.295), (".n2s", 1.1e-6)):
                p[self.names.index(f"v({startup.BIAS}{node})")] = value
        result = self.grade(self.locked, wave)
        self.assertEqual((result["start"], result["clock"], result["vco_reference"]),
                         ("started", "oscillating", "off"))
        self.assertFalse(result["vco_bias_at_off_point_tail"])
        for p in wave["points"][-10:]:
            p[self.names.index(f"v({startup.BIAS}.n2s)")] = 0.05
        self.assertEqual(self.grade(self.locked, wave)["vco_reference"], "indeterminate")

    def test_incomplete_runs_are_ungraded(self):
        def verdict(report, wave=None, unit=None):
            return self.grade(report, wave, unit)["verdict"]

        self.assertEqual(verdict({"error": {"message": "upload failed"}}), "no_verdict")
        self.assertEqual(verdict(self.locked, {}), "no_verdict")
        for points in (self.wave["points"][:-50], self.wave["points"][::5]):
            self.assertEqual(verdict(self.locked, dict(self.wave, points=points)), "no_verdict")
        # the ramped unit has no row in this report, and its rails would not start at 0 V
        self.assertEqual(verdict(self.locked, unit=self.case["units"][0]), "no_verdict")
        report = copy.deepcopy(self.locked)
        report["corners"][0]["params"] = dict(self.case["units"][0]["params"])
        self.assertIn("supply endpoints", self.grade(report, unit=self.case["units"][0])["reason"])
        local = copy.deepcopy(self.locked)
        local["environment"]["backend"]["resolved"] = "local"
        self.assertEqual(verdict(local), "no_verdict")
        self.assertEqual(startup_result.grade(self.case, self.unit, local, self.wave,
                                              require_batch=False)["verdict"], "locked")
        report = copy.deepcopy(self.locked)
        row = report["corners"][0]
        next(m for m in row["measurements"] if m["name"] == "t_clk")["crossings"]["truncated"] = True
        self.assertEqual(verdict(report), "no_verdict")
        row["status"] = "error"
        self.assertEqual(verdict(report), "no_verdict")
        report = copy.deepcopy(self.locked)
        report["corners"][0]["temperature_c"] = 125
        self.assertEqual(verdict(report), "no_verdict")

    def test_collection_archives_each_unit_and_regrades_the_same(self):
        with tempfile.TemporaryDirectory() as tmp:
            work, record = Path(tmp) / "work", Path(tmp) / "record"
            (work / "out").mkdir(parents=True)
            (work / "case.json").write_text(json.dumps(self.case))
            (work / "klt.exit").write_text("0\n")
            report = copy.deepcopy(self.locked)
            (work / "out/up.raw.json").write_text(json.dumps(self.wave))
            report["corners"][0]["artifacts"] = {"waveform": str(work / "out/up.raw.json")}
            (work / "out/report.json").write_text(json.dumps(report))
            result = startup_result.collect(work, record)
            # one unit has its row and waveform; the other was never returned
            self.assertEqual(result["ff_fast_early_up"]["verdict"], "locked")
            self.assertEqual(result["ff_fast_early"]["verdict"], "no_verdict")
            self.assertEqual(startup_result.regrade(record), result)
            self.assertEqual(json.loads((record / "verdicts.json").read_text()), result)
            self.assertTrue((record / "ff_fast_early_up.waveform.json.gz").is_file())
            self.assertFalse((record / "ff_fast_early.waveform.json.gz").exists())

    def test_error_receipts_survive_collection_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            work, record = Path(tmp) / "work", Path(tmp) / "record"
            (work / "out").mkdir(parents=True)
            (work / "case.json").write_text(json.dumps(self.case))
            (work / "klt.exit").write_text("1\n")
            (work / "out/report.json").write_text(json.dumps({"error": {"message": "refused"}}))
            expected = {unit["name"]: {"verdict": "no_verdict", "reason": "refused"}
                        for unit in self.case["units"]}
            self.assertEqual(startup_result.collect(work, record), expected)
            self.assertEqual(startup_result.regrade(record), expected)
            with self.assertRaises(FileExistsError):
                startup_result.collect(work, record)


ATTEMPTS = BENCH / "corners/20270101-210116-5d0a731"


class ArchivedAttempts(unittest.TestCase):
    """The committed fleet attempts of RECORD-006, graded again."""

    def test_every_attempt_regrades_to_what_it_recorded(self):
        records = sorted(p.parent for p in ATTEMPTS.glob("*/case.json"))
        self.assertGreaterEqual(len(records), 15)
        for record in records:
            with self.subTest(record=record.name):
                archived = json.loads((record / "verdicts.json").read_text())
                regraded = startup_result.regrade(record)
                self.assertEqual(set(regraded), set(archived))
                for unit, old in archived.items():
                    # a field added to the grader later does not change a recorded one
                    self.assertEqual({key: regraded[unit][key] for key in old}, old)

    def test_attempts_ran_the_recorded_netlists_and_controls_a_build_copy(self):
        # What RECORD-006 was taken on. These are the record's values, not the
        # current design's: the pin and the top may move on without it.
        subblocks = "ed38c2847a5e5288d55516b733421a5e5ed4a6c4"
        top = "c1ff8d4a11c448684bffe86a9693c93c27bb5f3bd03d09a928d76a8b5de7d691"
        bias = "620765c63c8b24f4f69ce2e8f88b886c09dffaa832f3161c64d85bac31423a51"
        vco = "cbca345d40c5be4b8c8686451c53304600b29fbde6b0349c8d306e11092435c8"
        for path in sorted(ATTEMPTS.glob("*/case.json")):
            case = json.loads(path.read_text())
            with self.subTest(record=path.parent.name):
                self.assertEqual(case["subblock_commit"], subblocks)
                self.assertEqual(case["netlist_level"], "schematic")
                self.assertEqual((case["top_sha256"], case["bias_trim_sha256"]), (top, bias))
                unchanged = case["vco_sha256"] == vco
                # an injected fault is in the attempt's own copy of the VCO netlist
                self.assertEqual(unchanged, case["fault"] is None)
                self.assertEqual((path.parent / "vco.spice").exists(), not unchanged)
                deck = (path.parent / "tb.sp").read_text().lower()
                preset = re.search(r"(?m)^\s*\.(ic|nodeset)\b|\buic\b", deck)
                self.assertEqual(bool(preset), path.parent.name.endswith("_up"))

    def test_xrstart_control_oscillates_unlocked_with_its_reference_off(self):
        result = startup_result.regrade(ATTEMPTS / "xrstart_open-attempt2")
        v = result["xrstart_open_fast_early"]
        self.assertEqual((v["verdict"], v["start"], v["clock"], v["vco_reference"]),
                         ("not_locked", "started", "oscillating", "off"))
        self.assertLess(v["tail_vco_reference_drop_v"][1], 1e-5)

    def test_the_six_unmodified_cases_of_issue_32_locked(self):
        # (attempt, unit, ready in ns): both ramps and both reference orders at
        # nominal, slow-cold and fast-hot
        for record, unit, ready_ns in (("tt_fast_early", "tt_fast_early", 300),
                                       ("tt_fast_late-attempt2", "tt_fast_late", 550),
                                       ("tt_slow_early", "tt_slow_early", 2250),
                                       ("tt_slow_late-attempt2", "tt_slow_late", 2500),
                                       ("ss_slow_late-attempt2", "ss_slow_late", 2500),
                                       ("ff_fast_early-attempt2", "ff_fast_early", 300)):
            case = json.loads((ATTEMPTS / record / "case.json").read_text())
            self.assertIsNone(case["fault"])
            # the first attempt predates the `presets` field; its deck is checked above
            self.assertFalse(case.get("presets", False))
            v = startup_result.regrade(ATTEMPTS / record)[unit]
            self.assertEqual((v["verdict"], v["start"], v["clock"], v["vco_reference"]),
                             ("locked", "started", "oscillating", "conducting"), record)
            self.assertGreater(v["tail_vco_reference_drop_v"][0], 1.0)
            self.assertAlmostEqual(v["ready_s"], ready_ns * 1e-9)
            self.assertGreaterEqual(v["longest_run_cycles"], 20)
            self.assertAlmostEqual(v["lock_time_after_ready_s"], v["settled_at_s"] - v["ready_s"])
            self.assertAlmostEqual(v["tail_iref_ua"], 10, places=3)

    def test_ring_open_control_is_a_failure_to_start(self):
        # the whole 10 µs window, one `CLK` rise (the output following the
        # supply) and none after the ramp
        record = ATTEMPTS / "ring_open-attempt3"
        v = startup_result.regrade(record)["ring_open_fast_early"]
        self.assertEqual((v["verdict"], v["start"], v["clock"], v["vco_reference"]),
                         ("not_locked", "failed_to_start", "no_repeated_clk", "off"))
        self.assertEqual((v["clk_rises"], v["clk_rises_after_ramp"]), (1, 0))
        self.assertIsNone(v["tail_clk_hz"])
        self.assertEqual(v["clk_hz_by_bin"], [None] * 40)
        wave = startup_result.read_gz(record / "ring_open_fast_early.waveform.json.gz")
        self.assertEqual((wave["points"][0][0], wave["points"][-1][0]), (0.0, 10e-6))
        # the control is a build copy: the pinned VCO netlist is not the one it ran
        case = json.loads((record / "case.json").read_text())
        healthy = json.loads((ATTEMPTS / "tt_fast_early/case.json").read_text())
        self.assertNotEqual(case["vco_sha256"], healthy["vco_sha256"])
        self.assertEqual(case["top_sha256"], healthy["top_sha256"])
        self.assertIn("XS1 GND_VCO VBP VBN ring1", (record / "vco.spice").read_text())

    def shortened(self, record, unit, keep):
        """The verdict of an archived unit with its waveform cut by `keep`."""
        with tempfile.TemporaryDirectory() as tmp:
            copy_ = Path(tmp) / "record"
            shutil.copytree(ATTEMPTS / record, copy_)
            path = copy_ / f"{unit}.waveform.json.gz"
            wave = startup_result.read_gz(path)
            wave["points"] = keep(wave["points"])
            with gzip.open(path, "wt") as f:
                json.dump(wave, f)
            return startup_result.regrade(copy_)[unit]

    def test_shortened_fleet_trace_is_ungraded(self):
        for record, unit in (("ring_open-attempt3", "ring_open_fast_early"),
                             ("xrstart_open-attempt2", "xrstart_open_fast_early"),
                             ("tt_fast_early", "tt_fast_early")):
            whole = self.shortened(record, unit, lambda points: points)
            self.assertNotEqual(whole["verdict"], "no_verdict")
            window = "waveform does not cover the acquisition window"
            for keep, reason in (
                    (lambda points: points[:-1], window),
                    (lambda points: points[:len(points) // 2], window),
                    (lambda points: points[1000:], window),
                    # both ends kept, every other point between them dropped
                    (lambda points: points[:-1:2] + points[-1:],
                     "invalid time sequence or gap in the archived waveform")):
                cut = self.shortened(record, unit, keep)
                self.assertEqual(cut, {"verdict": "no_verdict", "reason": reason}, record)

    def test_fleet_report_with_a_short_reference_series_is_ungraded(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_ = Path(tmp) / "record"
            shutil.copytree(ATTEMPTS / "ring_open-attempt3", copy_)
            report = startup_result.read_gz(copy_ / "report.json.gz")
            ref = next(m for m in report["corners"][0]["measurements"] if m["name"] == "t_ref")
            ref["crossings"]["times"] = ref["crossings"]["times"][:40]
            ref["value"] = 40
            with gzip.open(copy_ / "report.json.gz", "wt") as f:
                json.dump(report, f)
            self.assertEqual(startup_result.regrade(copy_)["ring_open_fast_early"], {
                "verdict": "no_verdict",
                "reason": "insufficient or irregular reference after supplies and REF are up"})


if __name__ == "__main__":
    unittest.main()
