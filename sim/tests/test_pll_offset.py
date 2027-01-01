"""The phase-offset attribution analysis (issue #31): synthetic edge series, then the archive."""
import collections
import gzip
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sg13cmos5l-pll-lock/testbench"))
import offset  # noqa: E402
import offset_gen  # noqa: E402

T = 1 / offset.FREF


def corner(late, d_up=0.4e-9, d_dn=0.5e-9, width=0.8e-9):
    """A locked report row: FB `late` seconds after REF, UP and DN falling together."""
    ref = [2e-6 + i * T for i in range(int(3e-6 / T) + 1) if 2e-6 + i * T < 5e-6]
    delays = itertools.cycle(late) if isinstance(late, tuple) else itertools.repeat(late)
    fb = [r + delay for r, delay in zip(ref, delays)]
    up = [r + d_up for r in ref]
    dn = [f + d_dn for f in fb]
    fall = [d + width for d in dn]
    edges = {"t_ref": ref, "t_fb": fb, "t_up_rise": up, "t_up_fall": fall,
             "t_dn_rise": dn, "t_dn_fall": fall}
    meas = [{"name": n, "crossings": {"times": t}} for n, t in edges.items()]
    meas += [{"name": f"vc_{k}", "value": 1.19} for k in ("avg", "max", "min")]
    return {"status": "pass", "measurements": meas}


class Attribution(unittest.TestCase):
    def test_phase_and_pulse_identity(self):
        run = offset.analyse(corner(2e-9))
        self.assertEqual(run["verdict"], "locked")
        self.assertAlmostEqual(run["phase_s"], 2e-9, delta=1e-13)
        self.assertAlmostEqual((run["w_up_s"] - run["w_dn_s"]) - (run["d_dn_s"] - run["d_up_s"]),
                               run["phase_s"], delta=1e-13)
        # UP is high from 0.4 ns, DN from 2.5 ns, and both fall at 3.3 ns
        self.assertAlmostEqual(run["overlap_s"], 0.8e-9, delta=1e-13)

    def test_unlocked_run_has_no_offset(self):
        run = offset.analyse(corner(20e-9))
        self.assertEqual(run["verdict"], "not_locked")
        self.assertNotIn("phase_s", run)

    def test_missing_pulses_do_not_bias_phase_statistics_or_shares(self):
        full = corner((1.0e-9, 1.8e-9, 1.8e-9))
        sparse = corner((1.0e-9, 1.8e-9, 1.8e-9))
        for m in sparse["measurements"]:
            if m["name"] in ("t_dn_rise", "t_dn_fall"):
                m["crossings"]["times"] = [t for i, t in enumerate(m["crossings"]["times"]) if i % 3]
        base, leak = offset.analyse(full), offset.analyse(sparse)
        self.assertEqual(base["pulse_cycles"], 18)
        self.assertEqual(leak["pulse_cycles"], 12)
        self.assertAlmostEqual(leak["pulse_phase_s"], 1.8e-9, delta=1e-15)
        self.assertAlmostEqual(leak["phase_s"], 1.533333333e-9, delta=1e-15)
        for key in ("cycles", "phase_s", "phase_stdev_s", "phase_frac", "drift_s"):
            self.assertEqual(base[key], leak[key])
        self.assertEqual(offset.summarise({"base100": base, "leak": leak})["share_s"]["leak"], 0)

    def test_unsettled_window_gets_no_share_or_agreement(self):
        base = offset.analyse(corner(2e-9))
        data = corner(2e-9)
        meas = {m["name"]: m for m in data["measurements"]}
        ref = meas["t_ref"]["crossings"]["times"]
        meas["t_fb"]["crossings"]["times"] = [
            r + max(-2e-9, min(2e-9, -2e-9 + 4e-9 * (r - 3e-6) / 1.5e-6)) for r in ref]
        ramp = offset.analyse(data)
        self.assertEqual(ramp["verdict"], "locked")
        self.assertGreater(ramp["drift_s"], 2e-9)  # raw statistics are kept
        self.assertFalse(ramp["settled"])
        self.assertTrue(base["settled"])
        for name in ("mm", "inject"):
            with self.subTest(name=name):
                out = offset.summarise({"base100": base, name: ramp})
                self.assertEqual(out["unsettled"], [name])
                self.assertNotIn(name, out["share_s"])
                self.assertNotIn("hand", out)
        out = offset.summarise({"base100": ramp, "mm": base})
        self.assertNotIn("baseline_s", out)
        self.assertNotIn("share_s", out)

    def test_truncated_pulses_keep_phase_and_disable_hand_comparison(self):
        data = corner(2e-9)
        for m in data["measurements"]:
            if m["name"] == "t_dn_rise":
                m["crossings"]["truncated"] = True
        run = offset.analyse(data)
        self.assertEqual(run["verdict"], "locked")
        self.assertIn("phase_s", run)
        self.assertEqual(run["pulse_cycles"], 0)
        self.assertNotIn("w_dn_s", run)
        hand = offset.summarise({"base100": offset.analyse(corner(2e-9)), "inject": run})["hand"]
        self.assertIsNone(hand["agrees"])
        self.assertIsNotNone(hand["simulated_shift_s"])

    def test_errored_run_is_no_verdict(self):
        self.assertEqual(offset.analyse({"status": "error"})["verdict"], "no_verdict")

    def test_shares_and_hand_calculation(self):
        shift = (offset.IDN_INJECT - offset.IDN) / offset.IUP * 0.8e-9
        phases = {"base100": 2e-9, "base50": 1.98e-9, "mm": 1.999e-9, "leak": 2e-9,
                  "reset_ref": 2e-9, "reset": 1.5e-9, "filter": 1.9e-9, "inject": 2e-9 + shift}
        out = offset.summarise({n: offset.analyse(corner(p)) for n, p in phases.items()})
        self.assertAlmostEqual(out["timestep_error_s"], 0.02e-9, delta=1e-13)
        self.assertAlmostEqual(out["sum_of_four_s"], 0.601e-9, delta=1e-13)
        self.assertAlmostEqual(out["residual_after_sum_s"], 1.399e-9, delta=1e-13)
        self.assertTrue(out["hand"]["agrees"])
        self.assertNotIn("hand_ideal_pump", out)

    def test_ideal_pump_control_of_the_hand_calculation(self):
        shift = (offset_gen.K_INJECT - 1) * 0.8e-9
        for late, agrees in ((shift, True), (1.3 * shift, False)):
            with self.subTest(agrees=agrees):
                phases = {"base100": 2e-9, "ipump": 0.01e-9, "ipump_inject": 0.01e-9 + late}
                out = offset.summarise({n: offset.analyse(corner(p)) for n, p in phases.items()})
                self.assertAlmostEqual(out["hand_ideal_pump"]["predicted_shift_s"], shift, delta=1e-15)
                self.assertEqual(out["hand_ideal_pump"]["agrees"], agrees)
                self.assertNotIn("ipump_inject", out["share_s"])

    def test_ideal_pump_control_needs_no_transistor_pump_baseline(self):
        shift = (offset_gen.K_INJECT - 1) * 0.8e-9
        runs = {"ipump": offset.analyse(corner(0.01e-9)),
                "ipump_inject": offset.analyse(corner(0.01e-9 + shift))}
        self.assertTrue(offset.summarise(runs)["hand_ideal_pump"]["agrees"])
        runs["ipump_inject"]["settled"] = False
        self.assertNotIn("hand_ideal_pump", offset.summarise(runs))

    def test_all_four_together_is_compared_with_the_sum(self):
        phases = {"base100": 2e-9, "mm": 1.9e-9, "leak": 2e-9, "reset_ref": 1.7e-9,
                  "reset": 1.2e-9, "filter": 1.9e-9, "all4": 0.7e-9}
        out = offset.summarise({n: offset.analyse(corner(p)) for n, p in phases.items()})
        self.assertAlmostEqual(out["reset_buffer_shift_s"], 0.3e-9, delta=1e-13)
        self.assertAlmostEqual(out["share_s"]["reset"], 0.5e-9, delta=1e-13)
        self.assertAlmostEqual(out["share_s"]["all4"], 1.0e-9, delta=1e-13)
        self.assertAlmostEqual(out["residual_after_all4_s"], 0.7e-9, delta=1e-13)
        self.assertAlmostEqual(out["interaction_s"], 0.3e-9, delta=1e-13)

    def test_missing_reset_reference_does_not_attribute_buffering_to_reset(self):
        runs = {"base100": offset.analyse(corner(2e-9)), "reset": offset.analyse(corner(1e-9))}
        self.assertNotIn("reset", offset.summarise(runs)["share_s"])

    def test_missing_dn_pulse_does_not_lose_the_summary(self):
        runs = {n: offset.analyse(corner(2e-9)) for n in ("base100", "inject")}
        runs["inject"]["w_dn_s"] = 0.0
        out = offset.summarise(runs)
        self.assertIsNone(out["hand"]["ratio"])
        self.assertIsNone(out["hand"]["agrees"])
        self.assertIn("baseline_s", out)


class Decks(unittest.TestCase):
    def test_every_variant_builds_from_the_record_001_snapshots(self):
        netlists = offset_gen.SNAPSHOTS
        top = "\n" + (netlists / "lock.pll_top.spice").read_text()
        # stand-in for the pinned cp.spice, which is fetched and not committed
        cp = "\n.subckt cp UP DN\nXIUP UP UPB VDD VSS inv_hv\nXIDN DN DNB VDD VSS inv_hv\n.ends\n"
        tb, cells, instance = offset_gen.bench(cp, top)
        self.assertNotIn("Irefbn", tb)
        for name in offset_gen.VARIANTS:
            self.assertIn(f".subckt pll_top_{name} ", cells)
        library = offset_gen.library(instance)
        self.assertEqual(library.count(".endl "), len(offset_gen.VARIANTS))

    def test_requests_fit_the_default_fleet_profile(self):
        # klt refuses `simlong` for SG13CMOS5L, and the default profile kills a job at 3600 s
        with mock.patch.dict(os.environ, {"PDK_ROOT": "/pdk"}):
            for stem, (maxstep, processes) in offset_gen.REQUESTS.items():
                with self.subTest(request=stem):
                    req = offset_gen.request(Path("/work"), maxstep, processes)
                    self.assertNotIn("image_profile", req["batch"])
                    self.assertLessEqual(req["batch"]["job_timeout_s"], 3600)
                    self.assertLess(req["options"]["timeout_s"], req["batch"]["job_timeout_s"])
                    self.assertLessEqual(req["batch"]["max_units_per_job"], 8)  # one wave
                    self.assertEqual([p["name"] for p in req["corners"]["process"]],
                                     list(processes))
                    self.assertEqual(req["analysis"]["args"], f"{maxstep} 5000n 0 {maxstep}")

    def test_leakage_compensation_uses_only_branches_on_vctrl(self):
        top = "\n" + (offset_gen.SNAPSHOTS / "lock.pll_top.spice").read_text()
        for name, expected in (("leak", 1.44947248609e-12), ("all4", -0.93077628991e-12),
                               ("allideal", None)):
            with self.subTest(name=name):
                deck = offset_gen.top_variant(top, name, offset_gen.VARIANTS[name])
                cards = [line for line in deck.splitlines() if line.startswith("Ileak VSS vctrl dc ")]
                if expected is None:
                    self.assertEqual(cards, [])
                else:
                    self.assertEqual(len(cards), 1)
                    self.assertAlmostEqual(float(cards[0].split()[-1]), expected, delta=1e-20)

    @unittest.skipUnless(shutil.which("ngspice"), "ngspice is needed to test the reset drive")
    def test_reset_drive_matches_buffer_reference_on_nonoverlapping_edges(self):
        reference = offset_gen.pump_drive(False)
        cancelled = offset_gen.pump_drive(True).replace("upx", "upz").replace("dnx", "dnz")
        deck = f"""* Reset comparison with nonoverlap before and after simultaneous high
Vss VSS 0 0
Vup up 0 pwl(0 0 1n 0 2n 3.3 5n 3.3 6n 0)
Vdn dn 0 pwl(0 0 3n 0 4n 3.3 7n 3.3 8n 0)
{reference}
{cancelled}
.control
tran 10p 9n 0 10p
let up_error = abs(v(upz)-v(upx))
let dn_error = abs(v(dnz)-v(dnx))
meas tran up_nonoverlap max up_error from=0 to=3n
meas tran dn_nonoverlap max dn_error from=6n to=9n
meas tran up_overlap max v(upz) from=4.1n to=4.9n
meas tran dn_overlap max v(dnz) from=4.1n to=4.9n
quit
.endc
.end
"""
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "reset.sp"
            path.write_text(deck)
            run = subprocess.run(["ngspice", "-n", "-b", str(path)], capture_output=True,
                                 text=True, timeout=10, check=True)
        results = dict(line.split("=", 1) for line in run.stdout.splitlines()
                       if line.startswith(("up_", "dn_")))
        self.assertEqual({k.strip(): float(v.split()[0]) for k, v in results.items()},
                         {"up_nonoverlap": 0.0, "dn_nonoverlap": 0.0,
                          "up_overlap": 0.0, "dn_overlap": 0.0})

    def test_filter_control_keeps_the_drawn_dc_drain(self):
        top = "\n" + (offset_gen.SNAPSHOTS / "lock.pll_top.spice").read_text()
        deck = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["filter"])
        cards = [line for line in deck.splitlines() if line.startswith("Ilfdc vctrl VSS dc ")]
        self.assertEqual(len(cards), 1)
        self.assertAlmostEqual(float(cards[0].split()[-1]), -offset_gen.I_LF_DC, delta=1e-20)
        for name in ("base100", "leak", "all4", "allideal"):
            self.assertNotIn("Ilfdc", offset_gen.top_variant(top, name, offset_gen.VARIANTS[name]))

    def test_skew_deck_differs_from_its_reference_only_in_the_pump_cell(self):
        top = "\n" + (offset_gen.SNAPSHOTS / "lock.pll_top.spice").read_text()
        reference = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["reset_ref"])
        skew = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["skew"])
        self.assertEqual(skew.replace(" cp_skew\n", " cp\n"), reference)
        runs = {n: offset.analyse(corner(p)) for n, p in
                (("base100", 2e-9), ("reset_ref", 1.7e-9), ("skew", 1.6e-9))}
        self.assertAlmostEqual(offset.summarise(runs)["share_s"]["skew"], 0.1e-9, delta=1e-13)

    def test_control_deck_differs_from_the_ideal_pump_only_in_its_dn_current(self):
        top = "\n" + (offset_gen.SNAPSHOTS / "lock.pll_top.spice").read_text()
        ideal = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["ipump"])
        control = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["ipump_inject"])
        self.assertEqual(control.count("-1.2*(0.5*(1+tanh((v(dn)-1.65)/0.1)))"), 1)
        self.assertEqual(control.replace("-1.2*(0.5*", "-(0.5*"), ideal)
        # its transistor pump, which only loads the detector, keeps the nominal bias
        cards = offset_gen.library("Irefbn 0 ibn dc 10u\nIrefcn 0 icn dc 10u\nX pll_top\n")
        section = cards[cards.index(".lib ipump_inject"):]
        self.assertIn("Irefbn 0 ibn dc 10.000000u", section)
        self.assertNotIn("ipump_inject", offset_gen.REQUESTS["grid100"][1])

    def test_reset_decks_differ_only_in_overlap_suppression(self):
        top = "\n" + (offset_gen.SNAPSHOTS / "lock.pll_top.spice").read_text()
        reference = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["reset_ref"])
        reset = offset_gen.top_variant(top, "test", offset_gen.VARIANTS["reset"])
        self.assertIn("XCP upx dnx IBP", reference)
        self.assertEqual(reset.replace(offset_gen.pump_drive(True), offset_gen.pump_drive(False)),
                         reference)


class BatchReports(unittest.TestCase):
    def test_partial_batch_identifies_missing_requests_and_processes(self):
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work) / "offset-grid100.request"
            directory.mkdir()
            (directory / "report.json").write_text(json.dumps(
                {"corners": [{"process": "base100", **corner(2e-9)}]}))
            result = subprocess.run([sys.executable, offset.__file__, "--batch-dir", work],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1, result.stderr)
        data = json.loads(result.stdout)
        self.assertIn("baseline_s", data["summary"])
        errors = {Path(path).parent.name: reason for path, reason in data["report_errors"].items()}
        self.assertEqual(errors.keys(), {"offset-grid100.request", "offset-step50",
                                         "offset-step25", "offset-control100"})
        self.assertIn("missing processes", errors["offset-grid100.request"])
        self.assertIn("'reset_ref'", errors["offset-grid100.request"])

    def grade_step_members(self, step25):
        """Grade a batch with one grid100 row and step25 reports {directory: phase}."""
        members = {"offset-grid100": ("base100", 2e-9),
                   **{name: ("base25", late) for name, late in step25.items()}}
        with tempfile.TemporaryDirectory() as work:
            for name, (process, late) in members.items():
                directory = Path(work) / name
                directory.mkdir()
                if late is not None:
                    (directory / "report.json").write_text(json.dumps(
                        {"corners": [{"process": process, **corner(late)}]}))
            result = subprocess.run([sys.executable, offset.__file__, "--batch-dir", work],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 1, result.stderr)  # other members are absent
        data = json.loads(result.stdout)
        return data, {Path(p).parent.name: why for p, why in data["report_errors"].items()}

    def test_either_batch_directory_name_is_read_alone(self):
        # current klt strips `.request.json` from a batch-set member's directory name
        for name in ("offset-step25", "offset-step25.request"):
            with self.subTest(name=name):
                data, errors = self.grade_step_members({name: 2.07e-9})
                self.assertAlmostEqual(data["summary"]["timestep_error_s"], 0.07e-9, delta=1e-13)
                self.assertNotIn(name, errors)

    def test_two_directories_for_one_member_are_rejected(self):
        # None: an attempt that left no report must not promote the other one
        for current, legacy in ((2.07e-9, 2e-9), (None, 2e-9), (2.07e-9, None)):
            with self.subTest(current=current, legacy=legacy):
                data, errors = self.grade_step_members(
                    {"offset-step25": current, "offset-step25.request": legacy})
                self.assertIn("ambiguous", errors["offset-step25"])
                self.assertNotIn("base25", data["runs"])
                self.assertNotIn("timestep_error_s", data["summary"])

    def test_refused_batch_cannot_grade_a_previous_attempt(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            bench = root / "sim/sg13cmos5l-pll-lock/testbench"
            bench.mkdir(parents=True)
            runner = bench / "run-offset.sh"
            shutil.copy(Path(offset.__file__).with_name(runner.name), runner)
            previous = root / "sim/build/pll-offset/previous/out/offset-grid100.request"
            previous.mkdir(parents=True)
            (previous / "report.json").write_text(json.dumps(
                {"corners": [{"process": "base100", **corner(2e-9)}]}))
            fake = root / "bin"
            fake.mkdir()
            (fake / "python3").write_text("""#!/bin/bash
case "$1" in
    */fetch-reuse.py) exit 0 ;;
    */offset_gen.py) touch "$2/offset-grid100.request.json" ;;
    */offset.py) shift; exec "$TEST_PYTHON" "$TEST_OFFSET" "$@" ;;
    *) exit 99 ;;
esac
""")
            (fake / "klt").write_text("#!/bin/bash\necho batch_no_capacity\nexit 4\n")
            for script in fake.iterdir():
                script.chmod(0o755)
            env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}", "PDK_ROOT": work,
                   "TEST_PYTHON": sys.executable, "TEST_OFFSET": offset.__file__}
            result = subprocess.run([runner], capture_output=True, text=True, env=env, check=False)
            attempts = list((root / "sim/build/pll-offset").glob("*/offset.json"))
            self.assertEqual(len(attempts), 1)
            data = json.loads(attempts[0].read_text())
        self.assertEqual(result.returncode, 4, result.stderr)
        self.assertEqual(data["runs"], {})
        self.assertEqual(len(data["report_errors"]), len(offset_gen.REQUESTS))


def archived(name):
    return Path(offset.__file__).resolve().parents[1] / "reports" / name


def fleet_report(stem):
    return json.loads(gzip.decompress(archived(f"offset-{stem}.sim.json.gz").read_bytes()))


class ArchivedRuns(unittest.TestCase):
    """The committed fleet reports and their analysis (RECORD-004, RECORD-005)."""
    STEMS = ("step50", "grid100", "step25", "control100")
    CONTROL_JOB = "klt-sim-751603bd7fac3ef03cc1b41ab280"

    def grade(self, stems):
        result = subprocess.run(
            [sys.executable, offset.__file__,
             *(archived(f"offset-{stem}.sim.json.gz") for stem in stems)],
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)  # 1 is a report error
        return result.stdout

    def test_regrading_the_four_reports_reproduces_the_analysis(self):
        text = self.grade(self.STEMS)
        self.assertEqual(text, archived("offset.json").read_text())
        data = json.loads(text)
        self.assertNotIn("report_errors", data)
        rows = collections.Counter(c["process"] for stem in self.STEMS
                                   for c in fleet_report(stem)["corners"])
        expected = {name for _, processes in offset_gen.REQUESTS.values() for name in processes}
        self.assertEqual(len(expected), 14)
        self.assertEqual(rows, dict.fromkeys(expected, 1))  # every run exactly once
        self.assertEqual(data["runs"].keys(), expected)

    def test_the_control_leaves_the_thirteen_earlier_results_unchanged(self):
        before = json.loads(self.grade(self.STEMS[:3]))  # the analysis of RECORD-004
        after = json.loads(archived("offset.json").read_text())
        self.assertEqual(len(before["runs"]), 13)
        self.assertEqual(after["runs"].keys() - before["runs"].keys(), {"ipump_inject"})
        self.assertEqual({name: after["runs"][name] for name in before["runs"]}, before["runs"])
        summary = dict(after["summary"])
        del summary["hand_ideal_pump"]
        self.assertEqual(summary, before["summary"])

    def test_hand_calculation_agrees_for_the_ideal_pump_and_not_for_the_transistor_pump(self):
        data = json.loads(archived("offset.json").read_text())
        ideal, control = (data["runs"][name] for name in ("ipump", "ipump_inject"))
        for run in (ideal, control):
            self.assertEqual(run["verdict"], "locked")
            self.assertTrue(run["settled"])
            self.assertEqual(run["pulse_cycles"], run["cycles"])  # both detector pulses, every cycle
            self.assertNotIn("pulse_reason", run)
        hand = data["summary"]["hand_ideal_pump"]
        self.assertAlmostEqual(hand["predicted_shift_s"],
                               (offset_gen.K_INJECT - 1) * control["w_dn_s"], delta=1e-18)
        self.assertAlmostEqual(hand["simulated_shift_s"],
                               control["phase_s"] - ideal["phase_s"], delta=1e-18)
        self.assertLessEqual(abs(hand["simulated_shift_s"] / hand["predicted_shift_s"] - 1),
                             offset.HAND_TOL)
        self.assertIs(hand["agrees"], True)
        self.assertIs(data["summary"]["hand"]["agrees"], False)  # RECORD-004's failure stands

    def test_the_control_request_is_that_of_the_ideal_pump_but_for_the_variant(self):
        # `ipump` ran in grid100; only the variant, its path and the job split may differ
        control, grid = (json.loads(archived(f"offset-{stem}.request.json").read_text())
                         for stem in ("control100", "grid100"))
        (ours,) = control["corners"].pop("process")
        (theirs,) = (p for p in grid["corners"].pop("process") if p["name"] == "ipump")
        self.assertEqual(control.pop("batch").pop("max_units_per_job"), 1)
        del grid["batch"]
        self.assertEqual(control, grid)
        self.assertEqual(control["analysis"]["args"], "100p 5000n 0 100p")
        self.assertEqual((ours["name"], ours["sections"][:3]), ("ipump_inject", theirs["sections"][:3]))
        self.assertEqual([(Path(s["lib"]).name, s["section"])
                          for s in (ours["sections"][3], theirs["sections"][3])],
                         [("variants.lib", "ipump_inject"), ("variants.lib", "ipump")])

    def test_the_control_ran_the_ideal_pump_decks_with_only_its_dn_current_scaled(self):
        # the decks as run are those of the thirteen earlier runs with the control appended
        old_cells, old_lib, cells, lib = (
            (offset_gen.SNAPSHOTS / f"{stem}.variants.{kind}").read_text()
            for stem in ("offset", "offset-control100") for kind in ("spice", "lib"))
        self.assertTrue(cells.startswith(old_cells) and lib.startswith(old_lib))
        added = cells[len(old_cells):]
        self.assertEqual(added.count("-1.2*(0.5*(1+tanh((v(dn)-1.65)/0.1)))"), 1)
        self.assertEqual(added.replace("pll_top_ipump_inject ", "pll_top_ipump ")
                         .replace("-1.2*(0.5*", "-(0.5*"), offset_gen.subckt(cells, "pll_top_ipump"))
        section = old_lib[old_lib.index(".lib ipump\n"):old_lib.index(".endl ipump\n")]
        self.assertEqual(lib[len(old_lib):], section.replace("ipump", "ipump_inject")
                         + ".endl ipump_inject\n")
        # the worker's own hashes: those decks, with the bench and cells of the `ipump` job
        remote = fleet_report("control100")["environment"]["remote"]
        self.assertEqual((remote["job_id"], remote["state"], remote["exit_code"]),
                         (self.CONTROL_JOB, "done", "0"))
        (job,) = (f for f in fleet_report("grid100")["environment"]["remote"]["fleet"]
                  if "ipump/novdd/27C/params:vc0=1.19" in f["corner_ids"])

        def sha(text):
            return hashlib.sha256(text.encode()).hexdigest()

        def worker_inputs(entry):
            return ({e["sha256"] for e in entry["runner_netlist_closure"]},
                    {e["name"]: e["sha256"] for e in entry["runner_corner_section_libs"]})

        closure, libs = worker_inputs(job)
        control_closure, control_libs = worker_inputs(remote)
        self.assertEqual(len(closure), 8)  # the staged bench, six pinned cells, variants.spice
        self.assertIn(sha(old_cells), closure)
        self.assertEqual(control_closure, closure - {sha(old_cells)} | {sha(cells)})
        self.assertEqual(libs["variants.lib"], sha(old_lib))
        self.assertEqual(control_libs, {**libs, "variants.lib": sha(lib)})


if __name__ == "__main__":
    unittest.main()
