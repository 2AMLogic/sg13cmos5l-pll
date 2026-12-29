"""PLL evidence collection through the command used after a fleet run."""
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sim.harness import reuse

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "sim/sg13cmos5l-pll-lock"
RULE = "rule-code2"
WRONG = "rule-code7-wrong"
SHORT = "rule-code2-local-3us"


class Collection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tree = Path(tmp.name)
        self.work = tree / "pass-1"
        bench = tree / "sim/pll-lock"
        self.records = bench / "records"
        self.record = self.records / "run-pass-1"
        self.collector = bench / "testbench/collect.py"
        shutil.copytree(BENCH / "testbench", self.collector.parent)
        harness = tree / "sim/harness"
        harness.mkdir()
        shutil.copyfile(ROOT / "sim/harness/reuse.py", harness / "reuse.py")

        # Exercise the real requests, decks and transients offline. Replace
        # only the six external pin bytes and their corresponding hashes.
        pins = {}
        entries = []
        replacement = {}
        for path, entry in reuse.lock_entries().items():
            if path.startswith("design/sg13cmos5l/netlist/"):
                data = f"* fixture for {path}\n".encode()
                digest = hashlib.sha256(data).hexdigest()
                pins[Path(path).name] = data
                entries.append({"path": path, "sha256": digest})
                replacement[entry.sha256] = digest
        (tree / "reuse.lock.json").write_text(json.dumps({"sources": [
            {"repo": "fixture", "commit": "fixture", "files": entries}]}))

        for name in (RULE, WRONG, SHORT):
            source = self.work / name
            source.mkdir(parents=True)
            for file, data in pins.items():
                (source / file).write_bytes(data)
            for file, suffix in (("tb.sp", "tb.spice"), ("pll_top.spice", "pll_top.spice"),
                                 ("bias_trim.spice", "bias_trim.spice")):
                shutil.copyfile(BENCH / "netlist-snapshots" / f"{name}.{suffix}", source / file)
            shutil.copy(BENCH / "reports" / f"{name}.request.json", source)
            original = BENCH / "reports" / f"{name}.sim.json.gz"
            report = json.loads(gzip.decompress(original.read_bytes()))
            for entry in report["environment"]["netlist_closure"]:
                entry["sha256"] = replacement.get(entry["sha256"], entry["sha256"])
            (source / "report.json").write_text(json.dumps(report))

    def args(self, name, actual=None):
        return f"{name}={self.work / (actual or name) / 'report.json'}"

    def collect(self, *args):
        return subprocess.run([sys.executable, self.collector, self.work, *args],
                              capture_output=True, text=True)

    def assert_rejected(self, result, message):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)
        self.assertEqual(list(self.records.iterdir()), [])

    def test_swapped_reports_rejected_even_when_the_deck_is_shared(self):
        self.assert_rejected(self.collect(self.args(WRONG, RULE)), "netlist_sha256")
        self.assert_rejected(self.collect(self.args(RULE, SHORT)), "request_identity")

    def test_all_includes_must_match(self):
        for file in ("pll_top.spice", "bias_trim.spice", "cp.spice"):
            with self.subTest(file=file):
                path = self.work / RULE / file
                original = path.read_bytes()
                path.write_bytes(original + b"* changed\n")
                result = self.collect(self.args(RULE))
                self.assert_rejected(result, "reuse.lock.json" if file == "cp.spice" else "netlist_closure")
                path.write_bytes(original)
        path = self.work / RULE / "report.json"
        report = json.loads(path.read_bytes())
        closure = report["environment"]["netlist_closure"]
        for entries in (closure[:-1], closure + closure[:1],
                        [closure[0], closure[2], closure[1], *closure[3:]]):
            report["environment"]["netlist_closure"] = entries
            path.write_text(json.dumps(report))
            self.assert_rejected(self.collect(self.args(RULE)), "netlist_closure")

    def test_requested_starts_must_match_the_reported_rows(self):
        path = self.work / RULE / f"{RULE}.request.json"
        original = path.read_bytes()
        # The deck is shared, so only the corner rows can tell these apart.
        for starts in ([0.0], [1.23, 0.0, 3.3], [1.23, 1.23], []):
            with self.subTest(starts=starts):
                request = json.loads(original)
                request["corners"]["params"]["vc0"] = starts
                path.write_text(json.dumps(request))
                self.assert_rejected(self.collect(self.args(RULE)), "corner rows differ")
        request = json.loads(original)
        request["corners"]["temperature_c"] = [125]
        path.write_text(json.dumps(request))
        self.assert_rejected(self.collect(self.args(RULE)), "corner rows differ")
        path.write_bytes(original)
        report_path = self.work / RULE / "report.json"
        report = json.loads(report_path.read_bytes())
        report_path.write_text(json.dumps({**report, "corners": report["corners"] * 2}))
        self.assert_rejected(self.collect(self.args(RULE)), "corner rows differ")
        report_path.write_text(json.dumps(report))
        result = self.collect(self.args(RULE))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_failed_collection_and_grading_leave_a_retryable_record(self):
        self.assert_rejected(self.collect(self.args(RULE), self.args(WRONG, "missing")), "missing")
        self.assert_rejected(self.collect(self.args(RULE), "--window", RULE + "=invalid"), "invalid")
        result = self.collect(self.args(RULE), self.args(WRONG), self.args(SHORT),
                              "--window", SHORT + "=3e-6")
        self.assertEqual(result.returncode, 0, result.stderr)
        reports = self.record / "reports"
        verdicts = (reports / "verdicts.json").read_bytes()
        archived = json.loads(verdicts)
        self.assertEqual(archived, json.loads(result.stdout))
        self.assertEqual([v["verdict"] for v in archived], ["locked", "not_locked", "locked"])
        self.assertEqual(archived[-1]["window_s"], 3e-6)
        for name in (RULE, WRONG, SHORT):
            self.assertEqual(gzip.decompress((reports / f"{name}.sim.json.gz").read_bytes()),
                             (self.work / name / "report.json").read_bytes())
            self.assertEqual((reports / f"{name}.request.json").read_bytes(),
                             (self.work / name / f"{name}.request.json").read_bytes())
            self.assertEqual((self.record / "netlist-snapshots" / f"{name}.tb.spice").read_bytes(),
                             (self.work / name / "tb.sp").read_bytes())
        self.assertNotEqual(self.collect(self.args(WRONG)).returncode, 0)
        self.assertEqual((reports / "verdicts.json").read_bytes(), verdicts)

    def test_concurrent_collectors_publish_one_whole_record_per_pass(self):
        other = self.work.with_name("pass-2")
        shutil.copytree(self.work, other)
        writers = [subprocess.Popen([sys.executable, self.collector, work, self.args(name)],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                   for work, name in ((self.work, RULE), (self.work, WRONG), (other, RULE))]
        results = [writer.communicate(timeout=30) for writer in writers]
        self.assertEqual(sum(w.returncode == 0 for w in writers[:2]), 1, results)
        self.assertEqual(writers[2].returncode, 0, results[2])
        self.assertEqual(set(self.records.iterdir()), {self.record, self.records / "run-pass-2"})
        winner = RULE if writers[0].returncode == 0 else WRONG
        for record, name in ((self.record, winner), (self.records / "run-pass-2", RULE)):
            reports = record / "reports"
            self.assertEqual({p.name for p in reports.iterdir()},
                             {f"{name}.request.json", f"{name}.sim.json.gz", "verdicts.json"})
            self.assertEqual(json.loads((reports / "verdicts.json").read_bytes())[0]["request"], name)
            self.assertEqual(len(list((record / "netlist-snapshots").iterdir())), 3)
