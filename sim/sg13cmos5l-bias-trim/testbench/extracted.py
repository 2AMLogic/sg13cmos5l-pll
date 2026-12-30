#!/usr/bin/env python3
"""Trim currents of the extracted bias_trim against the schematic (issue #30).

    PDK_ROOT=<pinned tree with OSDI> python3 sim/sg13cmos5l-bias-trim/testbench/extracted.py OUT

Runs gen_requests.mc_deck() -- one bias instance with its code swept through all
eight values, the locked cp on its pins at mid control voltage -- at one nominal
point (tt, res_typ, no mismatch, 27 C, 3.3 V), locally: once with the schematic
netlist and once with layout/bias_trim/bias_trim.extracted.spice.gz in its
place. Writes the two reports and currents.csv to OUT. The DC grid's deck holds
eight instances; with the extracted netlist that is about 100k nodes each, so
the one-instance deck is used.
"""
import csv
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

import gen_requests as G

SCHEMATIC_PORTS = "IREF B2 B1 B0 IBP ICP IBN ICN VDD VSS"
EXTRACTED = G.ROOT / "layout/bias_trim/bias_trim.extracted.spice.gz"
WORK = G.ROOT / "sim/build/bias_trim_extracted"
PINS = ("ibp", "icp", "ibn", "icn")


def adapt(text):
    """The extracted netlist under the schematic's name and port order.

    Only names change: `\\$n` becomes `n<n>` because `$` starts a comment in
    ngspice, and the substrate global is tied to ground.
    """
    text = text.replace("\\$", "n").replace("$", "n")
    head = re.search(r"^\.SUBCKT bias_trim (.*)$", text, re.M)
    ports = head.group(1).split()
    if sorted(ports) != sorted(SCHEMATIC_PORTS.split()):
        raise ValueError(f"extracted ports differ: {ports}")
    text = text.replace(head.group(0), head.group(0).replace("bias_trim", "bias_trim_ex", 1))
    text = re.sub(r"^\.ENDS bias_trim\b", ".ENDS bias_trim_ex", text, flags=re.M)
    return (text + f"\n.subckt bias_trim {SCHEMATIC_PORTS}\n"
            f"Xex {' '.join(ports)} bias_trim_ex\n.ends\nVsubs vsubs 0 0\n")


def run(name, deck, netlist_source, out):
    (WORK / f"{name}.sp").write_text(deck)
    currents = [{"name": f"c{c}_{p}_a", "expr": f"i(v{p}0)[{c}]", "unit": "A"}
                for c in range(8) for p in PINS]
    request = G.request(f"{name}.sp", {"kind": "dc", "args": "Vcode 0 7 1 Vsel 0 1 1"},
                        currents, [G.bundle("tt", "typ")], [27], [3.3], timeout_s=3000)
    request = json.loads(json.dumps(request).replace("../../build/", "../"))
    request["netlist_source"] = netlist_source
    del request["batch"]
    request["backend"] = "local"
    (WORK / f"{name}.request.json").write_text(json.dumps(request, indent=1))
    result = subprocess.run(
        ["klt", "sim", f"{name}.request.json", "--backend", "local", "--format", "json",
         "-o", f"{name}.out"], cwd=WORK, capture_output=True, text=True)
    if not result.stdout.lstrip().startswith("{"):
        sys.exit(f"klt sim {name} exit {result.returncode}:\n{result.stdout}{result.stderr}")
    text = result.stdout.replace(str(G.ROOT), "<repo>").replace(str(Path.home()), "<home>")
    report = json.loads(text)
    (out / f"{name}.report.json.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    corner, = report["corners"]
    values = {m["name"]: m["value"] for m in corner["measurements"]}
    if len(values) != len(currents) or any(v is None for v in values.values()):
        sys.exit(f"{name}: missing measurements ({result.returncode}): {values}")
    return values


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    G.link_pdk()
    # WORK is as deep as testbench/, so the include of the netlist still holds
    deck = G.mc_deck().replace("../../build/", "../")
    include = f".include {G.BIAS}\n"
    if include not in deck:
        sys.exit("deck no longer includes the schematic netlist")
    (WORK / "bias_trim.extracted.spice").write_text(
        adapt(gzip.decompress(EXTRACTED.read_bytes()).decode()))
    schematic = run("schematic", deck, "schematic", out)
    extracted = run("extracted", deck.replace(include, ".include bias_trim.extracted.spice\n"),
                    "extracted", out)
    with (out / "currents.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["code", "pin", "nominal_ua", "schematic_ua", "extracted_ua",
                    "extracted_vs_schematic_pct", "extracted_vs_nominal_pct"])
        for c in range(8):
            for p in PINS:
                s, e = schematic[f"c{c}_{p}_a"] * 1e6, extracted[f"c{c}_{p}_a"] * 1e6
                nom = G.CODES_UA[c]
                w.writerow([c, p, nom, f"{s:.5f}", f"{e:.5f}", f"{100 * (e / s - 1):+.3f}",
                            f"{100 * (abs(e) / nom - 1):+.3f}"])
    print((out / "currents.csv").read_text())


if __name__ == "__main__":
    main()
