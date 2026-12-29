"""Static checks on the charge-pump bias source (DR-001). No simulator needed."""
import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GEN = _load(ROOT / "design" / "gen_bias_trim.py", "gen_bias_trim")
BENCH = _load(ROOT / "sim" / "sg13cmos5l-bias-trim" / "testbench" / "gen_requests.py", "gen_requests")
NETLIST = (ROOT / "design" / "netlist" / "bias_trim.spice").read_text()


def _instances():
    """{subckt: [words, ...]} of the exported netlist."""
    out, current = {}, None
    for line in NETLIST.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0].lower() == ".subckt":
            current = words[1]
            out[current] = []
        elif words[0].lower() == ".ends":
            current = None
        elif current and words[0][0] in "xX":
            out[current].append(words)
    return out


class BiasTrimTest(unittest.TestCase):
    def test_schematics_match_generator(self):
        for name, text in GEN.files().items():
            self.assertEqual((ROOT / "design" / name).read_text(), text, name)

    def test_netlist_has_every_generated_device(self):
        exported = _instances()
        for cell, devices in GEN.subckts().items():
            self.assertEqual(
                {d.split()[0].lower() for d in devices},
                {w[0].lower() for w in exported[cell]}, cell)

    def test_segments_give_the_required_codes(self):
        currents = [GEN.code_of(c) for c in range(8)]
        self.assertEqual(currents, BENCH.CODES_UA)
        self.assertTrue(all(units > 0 for units in GEN.SEGMENTS))

    def test_decoder_is_a_thermometer(self):
        gates = {
            "bt_inv": lambda a: not a,
            "bt_nand2": lambda a, b: not (a and b),
            "bt_nor2": lambda a, b: not (a or b),
        }
        logic = [w for w in _instances()["bias_trim"] if w[-1] in gates]
        for code in range(8):
            nets = {f"B{i}": bool(code >> i & 1) for i in range(3)}
            pending = list(logic)
            while pending:
                ready = [w for w in pending if all(n in nets for n in w[1:-4])]
                self.assertTrue(ready, "combinational loop or floating input")
                for w in ready:
                    nets[w[-4]] = gates[w[-1]](*(nets[n] for n in w[1:-4]))
                    pending.remove(w)
            for k in range(1, 8):
                self.assertEqual(nets[f"t{k}"], code >= k, f"code {code} t{k}")

    def test_mismatch_is_enabled_on_every_transistor(self):
        # the PDK mismatch subckts default to mm_ok=0, which is no mismatch at all
        for line in re.findall(r"^X.*sg13_hv_[np]mos.*$", NETLIST, re.M):
            self.assertIn("mm_ok=1", line)

    def test_mc_summary_matches_resistor_mismatch_setup(self):
        tb = Path(BENCH.__file__).parent
        request = json.loads((tb / "mc.request.json").read_text())
        process, = request["corners"]["process"]
        self.assertIn({"lib": f"{BENCH.NG}/models/cornerRES.lib", "section": "res_typ_mismatch"},
                      process["sections"])
        resistors = [w for w in _instances()["bias_trim"] if "rppd" in w]
        self.assertCountEqual([w[0] for w in resistors], ["XRN", "XRP"])
        for words in resistors:
            self.assertIn("mm_ok=1", words, words[0])

        analyzer = _load(tb / "analyze.py", "bias_trim_analysis")
        report = tb.parent / "corners" / "20261228-231800-ce4b8a0" / "mc.report.json.gz"
        lines = []
        with tempfile.TemporaryDirectory() as out:
            analyzer.analyze_mc(analyzer.load(report), Path(out), [], lines)
        summary = "\n".join(lines)
        self.assertIn("`res_typ_mismatch`", summary)
        self.assertEqual(set(re.findall(r"mm_ok=\d+", summary)), {"mm_ok=1"})

    def test_committed_decks_match_generator(self):
        tb = ROOT / "sim" / "sg13cmos5l-bias-trim" / "testbench"
        self.assertEqual((tb / "tb_dc.sp").read_text(), BENCH.dc_deck())
        self.assertEqual((tb / "tb_startup.sp").read_text(), BENCH.startup_deck())


if __name__ == "__main__":
    unittest.main()
