#!/usr/bin/env python3
"""Apply the lock criterion to `klt sim` reports of the whole-PLL bench (issue #3).

    python3 lock.py NAME=REPORT.json [NAME=REPORT.json ...] [-o verdicts.json]
                    [--window NAME=SECONDS]

The reference frequency, of which the limits are fractions, is measured from
the run's own reference edges. `--fref` overrides it. A report file that does
not exist is listed as `no_verdict` and the exit status is 1.

`--window` states the simulated length of a request that did not run the
bench's 10 us; the criterion itself does not change.

Criterion (sg13g2-pll `pvt_metrics.py` / RECORD-005, unchanged): for each
reference cycle, |delta f| / f_ref < 1 % and |phase error| < 5 % of T_ref;
locked means such a run of at least 20 consecutive cycles AND all of the last
20 cycles inside both limits. The lock flag is reported, never graded
(sg13g2-pll#296).

Verdicts: `locked`, `not_locked`, or `no_verdict` (the run errored, stopped
short of the window, was truncated, or has no usable edges). A run without a
verdict is never counted as not locked.
"""
import argparse
import json
import sys
from pathlib import Path

TSTOP = 10e-6
HOLD_N = 20
DF_LIMIT = 0.01
PH_LIMIT = 0.05


def reference_frequency(ref):
    """Mean frequency of the ideal source, rounded to drop interpolation noise."""
    return float(f"{(len(ref) - 1) / (ref[-1] - ref[0]):.6g}")


def trace(ref, fb, fref):
    """[(t_ref, delta_f / f_ref, phase error / T_ref)], one per reference cycle."""
    out = []
    if len(ref) < 2 or not fb:
        return out
    for r0, r1 in zip(ref, ref[1:]):
        nearest = min(fb, key=lambda e: abs(e - r1))
        prior = max((e for e in fb if e < nearest), default=None)
        if prior is None:
            continue
        df = (1.0 / (nearest - prior) - 1.0 / (r1 - r0)) / fref
        out.append((r1, df, (nearest - r1) * fref))
    return out


def inside(row):
    return abs(row[1]) < DF_LIMIT and abs(row[2]) < PH_LIMIT


def grade(ref, fb, tstop=TSTOP, fref=None):
    """Verdict and statistics for one pair of rising-edge time series."""
    def none(reason):
        return {"verdict": "no_verdict", "reason": reason}

    if len(ref) >= 2:
        fref = fref or reference_frequency(ref)
    if len(ref) < 2 or ref[-1] < tstop - 1.5 / fref:
        return none("reference edges do not reach the end of the window")
    if len(fb) < 2:
        return none("fewer than two feedback edges")
    rows = trace(ref, fb, fref)
    if len(rows) < HOLD_N:
        return none(f"only {len(rows)} comparable reference cycles")
    run = best = 0
    start = None
    for i, row in enumerate(rows):
        run = run + 1 if inside(row) else 0
        if run > best:
            best, start = run, rows[i - run + 1][0]
    final = rows[-HOLD_N:]
    locked = best >= HOLD_N and all(map(inside, final))
    return {
        "verdict": "locked" if locked else "not_locked",
        "cycles": len(rows),
        "longest_run_cycles": best,
        "longest_run_start_s": start,
        # first cycle of the run that lasts to the end of the window
        "settled_at_s": settled(rows) if locked else None,
        "final20_max_abs_df_frac": max(abs(r[1]) for r in final),
        "final20_max_abs_phase_frac": max(abs(r[2]) for r in final),
        "final20_mean_phase_frac": sum(r[2] for r in final) / HOLD_N,
    }


def settled(rows):
    first = None
    for row in reversed(rows):
        if not inside(row):
            break
        first = row[0]
    return first


def frequency(edges, since):
    window = [e for e in edges if e >= since]
    return (len(window) - 1) / (window[-1] - window[0]) if len(window) > 1 else None


def grade_corner(corner, tstop=TSTOP, fref=None):
    """Grade one `klt sim` report row."""
    meas = {m["name"]: m for m in corner.get("measurements", [])}
    values = {n: m.get("value") for n, m in meas.items() if not m.get("crossings")}
    edges = {n: m["crossings"] for n, m in meas.items() if m.get("crossings")}
    out = {"corner_id": corner.get("corner_id"), "klt_status": corner.get("status"),
           "params": corner.get("params"), "measured": values}
    if corner.get("status") != "pass":
        codes = [d.get("code") for d in corner.get("diagnostics") or []]
        return {**out, "verdict": "no_verdict",
                "reason": f"klt status {corner.get('status')!r} {codes}"}
    missing = [n for n in ("t_ref", "t_fb", "t_clk") if n not in edges]
    if missing:
        return {**out, "verdict": "no_verdict", "reason": f"no edge series {missing}"}
    if any(e.get("truncated") for e in edges.values()):
        return {**out, "verdict": "no_verdict", "reason": "truncated edge series"}
    times = {n: e.get("times") or [] for n, e in edges.items()}
    if len(times["t_ref"]) >= 2:
        fref = fref or reference_frequency(times["t_ref"])
    out.update(grade(times["t_ref"], times["t_fb"], tstop, fref))
    out["fref_hz"] = fref
    since = tstop - min(2e-6, tstop / 3)  # 8 us of the 10 us window
    out["window_s"] = tstop
    out["f_vco_hz_tail"] = frequency(times["t_clk"], since)
    out["f_fb_hz_tail"] = frequency(times["t_fb"], since)
    out["lock_flag_rising_edges_s"] = times.get("t_lock")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("reports", nargs="+", metavar="NAME=REPORT")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--window", action="append", default=[], metavar="NAME=SECONDS")
    parser.add_argument("--fref", action="append", default=[], metavar="NAME=HZ")
    args = parser.parse_args()
    frefs = {n: float(f) for n, f in (s.split("=", 1) for s in args.fref)}
    results = []
    windows = {n: float(s) for n, s in (w.split("=", 1) for w in args.window)}
    missing = 0
    for item in args.reports:
        name, path = item.split("=", 1)
        if not Path(path).is_file():
            missing += 1
            results.append({"request": name, "verdict": "no_verdict",
                            "reason": f"no report file {path}"})
            continue
        data = Path(path).read_bytes()
        if path.endswith(".gz"):
            import gzip
            data = gzip.decompress(data)
        corners = json.loads(data).get("corners") or []
        if not corners:
            results.append({"request": name, "verdict": "no_verdict",
                            "reason": "report has no corner rows"})
        results += [{"request": name, **grade_corner(c, windows.get(name, TSTOP), frefs.get(name))}
                    for c in corners]
    text = json.dumps(results, indent=1) + "\n"
    if args.output:
        args.output.write_text(text)
    sys.stdout.write(text)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
