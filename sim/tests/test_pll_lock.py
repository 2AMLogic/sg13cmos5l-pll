"""Whole-PLL lock criterion and netlist staleness check (issue #3)."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sim.harness import reuse

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "pll_lock", ROOT / "sim/sg13cmos5l-pll-lock/testbench/lock.py")
lock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lock)

T = 1 / lock.FREF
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

    def test_altered_netlist_fails(self):
        text = (ROOT / "design/netlist/pll_top.spice").read_text()
        with tempfile.TemporaryDirectory() as tmp:
            altered = Path(tmp) / "pll_top.spice"
            altered.write_text(text.replace("\nXCP up dn ", "\nXCP dn up "))
            self.assertEqual(self.check("--netlist", str(altered)), 3)


if __name__ == "__main__":
    unittest.main()
