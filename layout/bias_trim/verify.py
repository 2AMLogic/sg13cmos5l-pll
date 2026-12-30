#!/usr/bin/env python3
"""DRC, LVS, their negative controls and extraction of bias_trim (issue #30).

    PDK_ROOT=<pinned PDK tree> python3 layout/bias_trim/verify.py

klt is the commit pinned in layout/toolchain.json, run through uvx. Writes
reports/ (DRC, LVS, controls, extraction) and the extracted netlist. Exits
non-zero if the cell is not clean and matching, or if a control is not caught.
"""
import gzip
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import bias_trim_layout as L

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "reports"
PIN = json.loads((HERE.parent / "toolchain.json").read_text())["klt_install"]
LVS_REQUEST = json.loads((HERE / "lvs.request.json").read_text())
#: Planted layout errors: (name, netlist line start, old, new). The layout is
#: drawn from the edited text and compared with the committed netlist.
LVS_CONTROLS = [
    ("mos_width", "XMSN1 ", "w=2u", "w=2.5u"),
    ("resistor_length", "XRN ", "l=72u", "l=70u"),
]


def klt(cwd, *args, ok=(0,)):
    result = subprocess.run(["uvx", "--from", PIN, "klt", *args], cwd=cwd,
                            capture_output=True, text=True)
    if result.returncode not in ok:
        sys.exit(f"klt {args[0]} exit {result.returncode}:\n{result.stdout[-3000:]}{result.stderr}")
    return json.loads(result.stdout)


def save(name, report):
    (REPORTS / name).write_text(json.dumps(report, indent=1) + "\n")


def drc(cwd, gds):
    return klt(cwd, "drc", str(gds), "--deck", "sg13cmos5l", "--format", "json", ok=(0, 3))


def lvs(cwd, request):
    path = Path(cwd) / "request.json"
    path.write_text(json.dumps(request))
    try:
        return klt(cwd, "lvs", str(path), "--format", "json", ok=(0, 3))
    finally:
        path.unlink()


def summary(report):
    return {"status": report["status"], "counts": report.get("counts"),
            "error_categories": report.get("category_error_counts")}


def main():
    REPORTS.mkdir(exist_ok=True)
    data, _ = L.generate(L.NETLIST.read_text())  # must be the committed stream
    if data != L.GDS.read_bytes():
        sys.exit("bias_trim.gds is stale; rerun bias_trim_layout.py")

    clean = drc(HERE, L.GDS.name)
    save("drc.json", clean)
    match = lvs(HERE, LVS_REQUEST)
    for key in ("device_correspondence", "net_correspondence", "timing"):
        match.pop(key, None)
    save("lvs.json", match)

    controls = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # DRC: two Metal1 squares 0.10 um apart, outside the cell
        planted = L.build(L.NETLIST.read_text())
        x = planted["width"] + 5000
        planted["shapes"] += [L.rect(L.M1, x, 0, x + 500, 500),
                              L.rect(L.M1, x + 600, 0, x + 1100, 500)]
        (tmp / "planted_drc.gds").write_bytes(L.gds_bytes(planted))
        report = drc(tmp, "planted_drc.gds")
        controls["drc_metal1_space"] = {"status": report["status"],
                                        "rule_counts": report["rule_counts"]}
        for name, start, old, new in LVS_CONTROLS:
            lines = L.NETLIST.read_text().splitlines(keepends=True)
            hits = [i for i, s in enumerate(lines) if s.startswith(start) and old in s]
            if len(hits) != 1:
                sys.exit(f"control {name}: line not found")
            lines[hits[0]] = lines[hits[0]].replace(old, new)
            (tmp / "planted.gds").write_bytes(L.generate("".join(lines))[0])
            request = json.loads(json.dumps(LVS_REQUEST))
            request["layout"]["file"] = str(tmp / "planted.gds")
            request["reference"]["netlist"] = str(L.NETLIST)
            controls[f"lvs_{name}"] = {"planted": f"{start}{old} -> {new}",
                                       **summary(lvs(tmp, request))}

        # extraction, from a copy so that no absolute path enters the report
        (tmp / "bias_trim.gds").write_bytes(L.GDS.read_bytes())
        ex = klt(tmp, "extract", "bias_trim.gds", "--deck", "sg13cmos5l", "--parasitics",
                 "--pdk", "ihp-sg13cmos5l", "--top", "bias_trim", "--format", "json",
                 "-o", "ex.spice")
        (HERE / "bias_trim.extracted.spice.gz").write_bytes(
            gzip.compress((tmp / "ex.spice").read_bytes(), mtime=0))
    par = ex["parasitics"]
    save("extract.json", {
        "status": ex["status"], "device_counts": ex["device_counts"],
        "pin_count": ex["pin_count"], "net_count": ex["net_count"],
        "parasitics": {k: par[k] for k in (
            "r_count", "c_count", "cc_count", "total_resistance_ohm",
            "total_capacitance_ff", "total_coupling_capacitance_ff",
            "distributed_rc", "model_revision")},
        "warning_count": len(ex["warnings"]),
        "warnings_truncated": [str(w)[:300] for w in ex["warnings"]], "provenance": ex["provenance"]})
    save("controls.json", controls)

    failed = [n for n, ok in (
        ("drc", clean["status"] == "clean"), ("lvs", match["status"] == "match"),
        ("drc control", controls["drc_metal1_space"]["status"] != "clean"),
        *((f"lvs control {n}", controls[f"lvs_{n}"]["status"] == "mismatch")
          for n, *_ in LVS_CONTROLS)) if not ok]
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")
    print("DRC clean, LVS match, every planted error caught")


if __name__ == "__main__":
    main()
