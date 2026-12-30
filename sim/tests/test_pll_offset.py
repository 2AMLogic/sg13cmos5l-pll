"""The phase-offset attribution analysis (issue #31) on synthetic edge series."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sg13cmos5l-pll-lock/testbench"))
import offset  # noqa: E402
import offset_gen  # noqa: E402

T = 1 / offset.FREF


def corner(late, d_up=0.4e-9, d_dn=0.5e-9, width=0.8e-9):
    """A locked report row: FB `late` seconds after REF, UP and DN falling together."""
    ref = [2e-6 + i * T for i in range(int(3e-6 / T) + 1) if 2e-6 + i * T < 5e-6]
    fb = [r + late for r in ref]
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

    def test_unlocked_run_has_no_offset(self):
        run = offset.analyse(corner(20e-9))
        self.assertEqual(run["verdict"], "not_locked")
        self.assertNotIn("phase_s", run)

    def test_errored_run_is_no_verdict(self):
        self.assertEqual(offset.analyse({"status": "error"})["verdict"], "no_verdict")

    def test_shares_and_hand_calculation(self):
        shift = (offset.IDN_INJECT - offset.IDN) / offset.IUP * 0.8e-9
        phases = {"base100": 2e-9, "base50": 1.98e-9, "mm": 1.999e-9, "leak": 2e-9,
                  "reset": 1.5e-9, "filter": 1.9e-9, "inject": 2e-9 + shift}
        out = offset.summarise({n: offset.analyse(corner(p)) for n, p in phases.items()})
        self.assertAlmostEqual(out["timestep_error_s"], 0.02e-9, delta=1e-13)
        self.assertAlmostEqual(out["sum_of_four_s"], 0.601e-9, delta=1e-13)
        self.assertAlmostEqual(out["residual_after_sum_s"], 1.399e-9, delta=1e-13)
        self.assertTrue(out["hand"]["agrees"])

    def test_all_four_together_is_compared_with_the_sum(self):
        phases = {"base100": 2e-9, "mm": 1.9e-9, "leak": 2e-9, "reset": 1.5e-9,
                  "filter": 1.9e-9, "all4": 1.0e-9}
        out = offset.summarise({n: offset.analyse(corner(p)) for n, p in phases.items()})
        self.assertAlmostEqual(out["residual_after_all4_s"], 1.0e-9, delta=1e-13)
        self.assertAlmostEqual(out["interaction_s"], 0.3e-9, delta=1e-13)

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


if __name__ == "__main__":
    unittest.main()
