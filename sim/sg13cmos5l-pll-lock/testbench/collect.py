#!/usr/bin/env python3
"""Keep the evidence of one run.sh pass: requests, decks, `klt sim` reports.

    python3 collect.py <workdir> NAME=REPORT [NAME=REPORT ...]

Reports are gzipped, otherwise verbatim. The verdicts come from lock.py on the
collected copies, so they can be re-derived from what is committed. Refuses to
overwrite an existing file: recorded results are append-only.
"""
import datetime
import gzip
import subprocess
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent


def keep(path, data):
    with open(path, "xb") as handle:
        handle.write(data)


def main():
    work = Path(sys.argv[1])
    args = sys.argv[2:]
    extra = []
    flags = [i for i, a in enumerate(args) if a in ("--window", "--fref")]
    if flags:  # passed on to lock.py
        at = flags[0]
        args, extra = args[:at], args[at:]
    verdicts = BENCH / f"reports/verdicts-{datetime.date.today():%Y%m%d}.json"
    if verdicts.exists():
        sys.exit(f"{verdicts} exists: recorded results are append-only")
    collected = []
    for item in args:
        name, report = item.split("=", 1)
        source = work / name
        target = BENCH / f"reports/{name}.sim.json.gz"
        keep(target, gzip.compress(Path(report).read_bytes(), mtime=0))
        keep(BENCH / f"reports/{name}.request.json", (source / f"{name}.request.json").read_bytes())
        keep(BENCH / f"netlist-snapshots/{name}.tb.spice", (source / "tb.sp").read_bytes())
        keep(BENCH / f"netlist-snapshots/{name}.pll_top.spice",
             (source / "pll_top.spice").read_bytes())
        keep(BENCH / f"netlist-snapshots/{name}.bias_trim.spice",
             (source / "bias_trim.spice").read_bytes())
        collected.append(f"{name}={target}")
    subprocess.run([sys.executable, str(BENCH / "testbench/lock.py"), *collected,
                    *extra,
                    "-o", str(verdicts)], check=True)


if __name__ == "__main__":
    main()
