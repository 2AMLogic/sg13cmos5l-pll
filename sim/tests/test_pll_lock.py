"""Whole-PLL lock criterion and netlist staleness check (issue #3)."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sim.harness import reuse

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "pll_lock", ROOT / "sim/sg13cmos5l-pll-lock/testbench/lock.py")
lock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lock)

netlist_spec = importlib.util.spec_from_file_location("pll_netlist", ROOT / "design/netlist.py")
netlist = importlib.util.module_from_spec(netlist_spec)
netlist_spec.loader.exec_module(netlist)

T = 1 / 9.375e6
REF = [i * T for i in range(94)]


class Criterion(unittest.TestCase):
    def test_aligned_edges_lock(self):
        self.assertEqual(lock.grade(REF, [t + 0.01 * T for t in REF])["verdict"], "locked")

    def test_phase_offset_outside_limit_is_not_locked(self):
        self.assertEqual(lock.grade(REF, [t + 0.08 * T for t in REF])["verdict"], "not_locked")

    def test_frequency_offset_is_not_locked(self):
        fb = [i * T * 1.03 for i in range(92)]
        self.assertEqual(lock.grade(REF, fb)["verdict"], "not_locked")

    def test_lock_lost_at_the_end_is_not_locked(self):
        fb = REF[:-3] + [t + 0.2 * T for t in REF[-3:]]
        result = lock.grade(REF, fb)
        self.assertEqual(result["verdict"], "not_locked")
        self.assertGreaterEqual(result["longest_run_cycles"], lock.HOLD_N)

    def test_dead_feedback_is_not_locked_but_no_feedback_is_no_verdict(self):
        self.assertEqual(lock.grade(REF, REF[:30])["verdict"], "not_locked")
        self.assertEqual(lock.grade(REF, [])["verdict"], "no_verdict")

    def test_short_simulation_is_no_verdict(self):
        self.assertEqual(lock.grade(REF[:40], REF[:40])["verdict"], "no_verdict")

    def test_limits_scale_with_the_stated_reference_frequency(self):
        ref = [i / 9e6 for i in range(91)]
        fb = [t + 0.01 / 9e6 for t in ref]
        self.assertEqual(lock.grade(ref, fb, fref=9e6)["verdict"], "locked")
        late = [t + 0.051 / 9e6 for t in ref]
        self.assertEqual(lock.grade(ref, late, fref=9e6)["verdict"], "not_locked")

    def test_reference_frequency_is_measured_from_the_edges(self):
        ref = [i / 9e6 + 50e-12 for i in range(91)]
        result = lock.grade(ref, [t + 0.049 / 9e6 for t in ref])
        self.assertEqual(result["verdict"], "locked")
        self.assertAlmostEqual(result["final20_max_abs_phase_frac"], 0.049)
        self.assertEqual(lock.reference_frequency(ref), 9e6)
        self.assertEqual(lock.reference_frequency(REF), 9.375e6)

    def test_errored_run_is_no_verdict(self):
        row = lock.grade_corner({"status": "error", "measurements": []})
        self.assertEqual(row["verdict"], "no_verdict")


class TopNetlist(unittest.TestCase):
    def test_bias_trim_drives_the_charge_pump(self):
        cards = dict((c.split()[0], c.split()) for c in
                     (ROOT / "design/netlist/pll_top.spice").read_text().splitlines()
                     if c.startswith("X"))
        bias, cp = cards["XBIAS"], cards["XCP"]
        self.assertEqual(bias[-1], "bias_trim")
        # bias_trim IREF B2 B1 B0 IBP ICP IBN ICN VDD VSS
        self.assertEqual(bias[1:5], ["IREF", "T2", "T1", "T0"])
        # cp up dn IBP ICP IBN ICN out VDD VSS
        self.assertEqual(bias[5:9], cp[3:7])


class RunScript(unittest.TestCase):
    """run.sh against stubs: a failed submission shows nothing from earlier."""

    def test_failed_batch_keeps_status_and_ignores_earlier_reports(self):
        bench = "sim/sg13cmos5l-pll-lock/testbench"
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / bench).mkdir(parents=True)
            for name in ("run.sh", "lock.py"):
                shutil.copy(ROOT / bench / name, tree / bench / name)
            for stub in ("sim/tools/fetch-reuse.py", "design/netlist.py", f"{bench}/gen.py"):
                (tree / stub).parent.mkdir(parents=True, exist_ok=True)
                (tree / stub).write_text("")
            stale = tree / "sim/build/pll-lock/out/trim-code3/report.json"
            stale.parent.mkdir(parents=True)
            stale.write_text('{"corners": [{"corner_id": "stale", "status": "pass"}]}')
            (tree / "klt").write_text("#!/bin/sh\nexit 2\n")
            (tree / "klt").chmod(0o755)
            env = {**os.environ, "PDK_ROOT": tmp, "PATH": f"{tmp}:{os.environ['PATH']}"}
            proc = subprocess.run(["bash", str(tree / bench / "run.sh")], env=env,
                                  capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertNotIn("stale", proc.stdout)
        self.assertEqual(proc.stdout.count('"no_verdict"'), 4)


class LocalInclude(unittest.TestCase):
    def test_committed_include_is_accepted(self):
        netlist.check_include((ROOT / "design/netlist/bias_trim.spice").read_text())

    def test_active_cards_outside_a_subcircuit_are_rejected(self):
        text = (ROOT / "design/netlist/bias_trim.spice").read_text()
        for extra in ("Cload clk 0 10p", "  .param x=1", "* note\n+ Cload clk 0 10p",
                      ".subckt bias_trim a\n.ends"):
            with self.assertRaises(netlist.NetlistError, msg=extra):
                netlist.check_include(f"{text}\n{extra}\n")

    def test_comment_does_not_hide_a_continuation(self):
        cards = netlist.definitions(".subckt a x\nR1 x 0 1k\n* note\n+ m=2\n.ends\n")
        self.assertEqual(cards["a"][1], "R1 x 0 1k m=2")

    def test_only_a_pinned_device_can_omit_exported_mm_ok(self):
        device = "X1 d g s b sg13_hv_nmos w=4u"
        exported = [device + " mm_ok=1"]
        self.assertTrue(netlist.pinned_cards_match(exported, [device]))
        self.assertFalse(netlist.pinned_cards_match([device], exported))
        self.assertFalse(netlist.pinned_cards_match(exported, [device + " mm_ok=0"]))
        cards = netlist.definitions(".subckt local d g s b\n" + exported[0] + "\n.ends")
        self.assertEqual(cards["local"][1], exported[0])


def can_netlist():
    if not (shutil.which("klt") and shutil.which("xschem") and os.environ.get("PDK_ROOT")):
        return False
    return all(reuse.cache_path(e).is_file() for p, e in reuse.lock_entries().items()
               if p.startswith("design/"))


@unittest.skipUnless(can_netlist(), "needs klt, xschem, PDK_ROOT and the fetched inputs")
class NetlistStaleness(unittest.TestCase):
    def check(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "design/netlist.py"), "--check", *args],
                              capture_output=True, text=True).returncode

    def test_committed_netlist_matches_the_schematic(self):
        self.assertEqual(self.check(), 0)

    def test_missing_mismatch_parameter_in_bias_and_decoder_fails(self):
        lines = netlist.LOCAL.read_text().splitlines()
        for index, line in enumerate(lines):
            if line.startswith(("XMNRC ", "XMP ")):
                lines[index] = line.replace(" mm_ok=1", "")
        with tempfile.TemporaryDirectory() as tmp:
            altered = Path(tmp) / "bias_trim.spice"
            altered.write_text("\n".join(lines) + "\n")
            with patch.object(netlist, "LOCAL", altered):
                _, differing = netlist.export()
        self.assertEqual(differing, ["bias_trim", "bt_inv"])

    def test_altered_netlist_fails(self):
        text = (ROOT / "design/netlist/pll_top.spice").read_text()
        with tempfile.TemporaryDirectory() as tmp:
            altered = Path(tmp) / "pll_top.spice"
            altered.write_text(text.replace("\nXCP up dn ", "\nXCP dn up "))
            self.assertEqual(self.check("--netlist", str(altered)), 3)


if __name__ == "__main__":
    unittest.main()
