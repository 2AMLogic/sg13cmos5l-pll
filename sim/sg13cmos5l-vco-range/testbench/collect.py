#!/usr/bin/env python3
"""Copy the `klt sim` reports of one run.sh pass into ../reports/ (gzipped,
otherwise verbatim). Refuses a request without a report rather than skipping it.
"""
import gzip
import shutil
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
W = BENCH.parents[1] / "sim/build/vco-range"

for request in sorted(W.glob("*.request.json")):
    name = request.name.removesuffix(".request.json")
    report = W / f"{name}.report.json" if name.startswith("conv_") else W / "out" / name / "report.json"
    if not report.is_file():
        raise SystemExit(f"no report for {name}: {report}")
    with open(BENCH / f"reports/{name}.sim.json.gz", "wb") as fh:
        fh.write(gzip.compress(report.read_bytes(), mtime=0))
    shutil.copy(request, BENCH / f"reports/{request.name}")
    print("collected", name)
shutil.copy(W / "attr.names.json", BENCH / "reports/attr.names.json")
