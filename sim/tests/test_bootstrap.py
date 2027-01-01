"""Bootstrap failure paths: pins, locked inputs, OSDI files, dropped models.

Run from the repo root:  python3 -m unittest discover -s sim/tests -t .
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sim.harness import cli, reuse, runner
from sim.harness.corners import build_grid, resolve_corners
from sim.harness.pdk import PdkNotFound, find_pdk
from sim.harness.testbench import freeze, load

SIM_DIR = Path(__file__).resolve().parents[1]
SMOKE = SIM_DIR / "sg13cmos5l-vco-smoke"
VCO = "design/sg13cmos5l/netlist/vco.spice"
PIN = json.loads((SIM_DIR / "toolchain.json").read_text())["pdk_version"]
CONFIG = json.loads((SIM_DIR / "pdk.json").read_text())

# A valid period and exit 0, plus whatever warning the test asks for.
FAKE_NGSPICE = """#!/bin/sh
[ "$1" = --version ] && { echo "** ngspice-47 : fake"; exit 0; }
touch "$(dirname "$0")/launched"
echo "$FAKE_WARNING"
echo "m_clk_period_s = 1.4196200000e-09"
echo "m_delta_vs_sibling_pct = 0.0000000000e+00"
"""


class PdkDiscovery(unittest.TestCase):
    @mock.patch("sim.harness.pdk.BUILTIN_SEARCH_ROOTS", ("~/builtin",))
    def test_variant_root_precedence_and_sources(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, {"HOME": tmp, "PDK_ROOT": "~/env"}, clear=True),
        ):
            base = Path(tmp)
            (base / "pdk.json").write_text(
                json.dumps({**CONFIG, "search_roots": ["~/local"]})
            )
            variant = CONFIG["default_variant"]
            candidates = [
                (base / "env" / variant, "PDK_ROOT"),
                (base / "local" / variant, "search_root:~/local"),
                (base / "builtin" / variant, "search_root:~/builtin"),
            ]
            for path, _ in candidates:
                model = path / CONFIG["model_lib"]
                model.parent.mkdir(parents=True)
                model.touch()

            for path, source in candidates:
                with self.subTest(source=source):
                    pdk = find_pdk(base)
                    self.assertEqual((pdk.path, pdk.source), (path, source))
                (path / CONFIG["model_lib"]).unlink()

            with self.assertRaises(PdkNotFound) as caught:
                find_pdk(base)
            attempts = str(caught.exception).split("\n\n", 1)[0].splitlines()[1:]
            self.assertEqual(attempts, [f"  {path}" for path, _ in candidates])

    def test_pdk_root_hit_ignores_malformed_search_roots(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, {"PDK_ROOT": tmp}, clear=True),
        ):
            base = Path(tmp)
            (base / "pdk.json").write_text(json.dumps(CONFIG))
            (base / "pdk.local.json").write_text(json.dumps({"search_roots": True}))
            path = base / CONFIG["default_variant"]
            model = path / CONFIG["model_lib"]
            model.parent.mkdir(parents=True)
            model.touch()

            pdk = find_pdk(base)
            self.assertEqual((pdk.path, pdk.source), (path, "PDK_ROOT"))


class Sandbox(unittest.TestCase):
    """A fake PDK tree, a fake ngspice and a synthetic lock, all in a tmpdir."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.pdk_dir = self.tmp / "pdk" / "ihp-sg13cmos5l"
        for key, sections in (("model_lib", tuple(f"mos_{c}" for c in ("tt", "ff", "ss", "fs", "sf"))), ("res_lib", ("res_typ",)),
                              ("cap_lib", ("cap_typ",))):
            lib = self.pdk_dir / CONFIG[key]
            lib.parent.mkdir(parents=True, exist_ok=True)
            lib.write_text("".join(f".LIB {s}\n.ENDL {s}\n" for s in sections))
        osdi = self.pdk_dir / CONFIG["osdi_dir"]
        osdi.mkdir(parents=True)
        for name in CONFIG["osdi"]:
            (osdi / name).touch()
        (self.pdk_dir / ".pdk-revision").write_text(PIN + "\n")

        self.netlist = b".subckt vco VCTRL B0 B1 CLK VDD_VCO GND_VCO\n.ends\n"
        entry = reuse.LockedInput("o/r", "c0ffee", VCO, "")
        self.cached = reuse.cache_path(entry, self.tmp / "cache")
        self.cached.parent.mkdir(parents=True)
        self.cached.write_bytes(self.netlist)
        lock = self.tmp / "reuse.lock.json"
        lock.write_text(json.dumps({"sources": [{"repo": "o/r", "commit": "c0ffee", "files": [
            {"path": VCO, "sha256": hashlib.sha256(self.netlist).hexdigest()}]}]}))

        self.fake = self.tmp / "ngspice"
        self.fake.write_text(FAKE_NGSPICE)
        self.fake.chmod(0o755)
        for patch in (
            mock.patch.object(reuse, "LOCK_PATH", lock),
            mock.patch.object(reuse, "CACHE_DIR", self.tmp / "cache"),
            mock.patch.object(runner, "NGSPICE", str(self.fake)),
            mock.patch.dict(os.environ, {"SG13CMOS5L_PDK_PATH": str(self.pdk_dir),
                                         "FAKE_WARNING": ""}),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self):
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            code = cli.main(["run", str(SMOKE), "--no-write",
                             "--workdir", str(self.tmp / "work")])
        return code, out.getvalue() + err.getvalue()

    def frozen_tb(self):
        tb = load(SMOKE)
        freeze(tb, Path(tempfile.mkdtemp(dir=self.tmp)))
        return tb

    def point(self):
        return build_grid(resolve_corners(["tt"]), [27], [3.3])[0]

    def test_clean_run_passes(self):
        code, output = self.run_cli()
        self.assertEqual(code, 0, output)

    def test_missing_osdi_fails_with_diagnostic(self):
        (self.pdk_dir / CONFIG["osdi_dir"] / "psp103.osdi").unlink()
        code, output = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("required OSDI file missing", output)
        self.assertIn("psp103.osdi", output)
        self.assertFalse((self.tmp / "launched").exists())
        result = runner.run_point(self.frozen_tb(), find_pdk(SIM_DIR), self.point(), self.tmp / "p")
        self.assertEqual(result.status, "error")
        self.assertIn("psp103.osdi", result.message)

    def test_ignored_model_fails_despite_exit_zero_and_valid_period(self):
        os.environ["FAKE_WARNING"] = "Unknown model type psp103va - ignored"
        result = runner.run_point(self.frozen_tb(), find_pdk(SIM_DIR), self.point(), self.tmp / "p")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.measurements["clk_period_s"], 1.41962e-9)
        self.assertIn("dropped a device model", result.message)
        code, output = self.run_cli()
        self.assertEqual(code, 1, output)
        self.assertIn("psp103va", output)

    def test_mismatched_locked_input_fails_before_simulating(self):
        self.cached.write_bytes(self.netlist + b"* edited\n")
        code, output = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("does not match the reuse.lock.json entry", output)
        self.assertFalse((self.tmp / "launched").exists())

    def test_unfrozen_locked_input_is_not_launched(self):
        tb = load(SMOKE)
        self.cached.write_bytes(self.netlist + b"* edited after load\n")
        with self.assertRaisesRegex(ValueError, "not frozen"):
            runner.run_point(tb, find_pdk(SIM_DIR), self.point(), self.tmp / "p")
        self.assertFalse((self.tmp / "launched").exists())

    def test_frozen_locked_input_ignores_later_cache_edits(self):
        tb = self.frozen_tb()
        self.cached.write_bytes(self.netlist + b"* edited after load\n")
        deck = runner.compose_deck(tb, find_pdk(SIM_DIR), self.point())
        self.assertNotIn(str(self.cached), deck)
        self.assertEqual(tb.locked_include_paths[0].read_bytes(), self.netlist)

    def test_modified_git_checkout_is_refused(self):
        (self.pdk_dir / ".pdk-revision").unlink()
        root = self.pdk_dir.parent
        # A model file reached through a symlink into a sibling variant.
        target = root / "ihp-sg13g2" / "cornerMOShv.lib"
        target.parent.mkdir()
        lib = self.pdk_dir / CONFIG["model_lib"]
        lib.rename(target)
        lib.symlink_to(target)

        def git(*args):
            return subprocess.run(
                ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                capture_output=True, text=True, check=True).stdout.strip()

        git("init", "-q")
        git("add", "-A", "--", ".", ":!*.osdi")
        git("commit", "-qm", "pdk")
        head = git("rev-parse", "HEAD")
        pdk = find_pdk(SIM_DIR)
        self.assertEqual(pdk.version, head)  # untracked OSDI files do not count
        original = target.read_text()
        target.write_text(original + "* edited\n")
        self.assertEqual(pdk.version, head + "-dirty")
        code, output = self.run_cli()
        self.assertEqual(code, 3, output)
        self.assertFalse((self.tmp / "launched").exists())
        git("add", "-u")
        self.assertEqual(pdk.version, head + "-dirty")  # staged counts too

    def test_pdk_path_with_a_space_is_quoted(self):
        moved = self.tmp / "PDK checkout"
        (self.tmp / "pdk").rename(moved)
        os.environ["SG13CMOS5L_PDK_PATH"] = str(moved / "ihp-sg13cmos5l")
        code, output = self.run_cli()
        self.assertEqual(code, 0, output)
        deck = runner.compose_deck(self.frozen_tb(), find_pdk(SIM_DIR), self.point())
        self.assertIn(f"pre_osdi '{moved}/ihp-sg13cmos5l/", deck)

    def test_manifest_evidence_states_no_run_results(self):
        evidence = json.dumps(load(SMOKE).evidence.as_dict())
        for claim in ("is 0 to", "moved the period", "store marker", "Operating point"):
            self.assertNotIn(claim, evidence)

    def test_undefined_section_is_refused(self):
        (self.pdk_dir / CONFIG["res_lib"]).write_text(".LIB res_other\n.ENDL\n")
        code, output = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("'res_typ' is not defined", output)

    def test_other_pdk_revision_is_refused(self):
        (self.pdk_dir / ".pdk-revision").write_text("0" * 40 + "\n")
        code, output = self.run_cli()
        self.assertEqual(code, 3, output)
        self.assertFalse((self.tmp / "launched").exists())

    def test_store_marker_must_name_the_variant(self):
        (self.pdk_dir / ".pdk-revision").unlink()
        marker = self.pdk_dir / ".pdk-store.json"
        marker.write_text(json.dumps({"name": "ihp-sg13cmos5l", "version": PIN}))
        self.assertEqual(find_pdk(SIM_DIR).version, PIN)
        marker.write_text(json.dumps({"name": "ihp-sg13g2", "version": PIN}))
        self.assertEqual(find_pdk(SIM_DIR).version, "unknown")


@unittest.skipUnless(shutil.which("ngspice"), "ngspice not on PATH")
class RealNgspiceDroppedModel(unittest.TestCase):
    """The warning text the harness matches is the one ngspice really prints.

    ngspice 47 also fails a deck that *instantiates* such a model, so the
    exit-0 case is covered by the fake simulator above.
    """

    def test_unknown_model_warning_is_matched(self):
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "t.sp"
            deck.write_text("* t\n.model foo psp103va\nN1 d g 0 0 foo\nV1 d 0 1\nV2 g 0 1\n"
                            ".control\nop\n.endc\n.end\n")
            proc = subprocess.run(["ngspice", "-b", str(deck)], cwd=tmp,
                                  capture_output=True, text=True, check=False)
        self.assertRegex(proc.stdout + proc.stderr, runner._IGNORED_MODEL_RE)


if __name__ == "__main__":
    unittest.main()
