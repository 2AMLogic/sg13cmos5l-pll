#!/usr/bin/env python3
"""Attribute the static phase offset from `klt sim` reports (issue #31).

    python3 offset.py REPORT.json[.gz] ... [-o offset.json]
    python3 offset.py --batch-dir OUT [-o offset.json]

Each report corner is one variant of `offset_gen.py`, named by its process entry.
Phase uses all REF–FB pairs in the final 2 us, leaving a guard at the end for
the last feedback edge:

    phase = t(FB rise) - t(REF rise), positive when FB is late

On cycles with both detector pulses, the exact identity is

    phase = (w_UP - w_DN) - (d_DN - d_UP) + (fall_DN - fall_UP)

where w is pulse width and d is the delay from REF or FB to the corresponding
detector output. `overlap` is the time both outputs are high. A static share or hand comparison needs both of its runs to be
`settled`: locked, with the mean phase of each third of the window within
40 ps of the others. Cause shares use base100 minus the variant, except reset
and skew, which use their matched buffered reference reset_ref. `filter` is the
AC response alone: both sides have the same DC drain. The hand calculation for
`inject` is

    shift = (I_DN(inject) - I_DN(base)) / I_UP * w_DN

(positive: more DN current makes FB later), accepted within 25 %. The same
calculation is made for the ideal pump (`ipump_inject` against `ipump`), whose DN
current alone is raised by the same factor: a control that can pass.
"""
import argparse
import gzip
import json
import statistics
from bisect import bisect_left
from pathlib import Path

import lock
from offset_gen import IDN, IDN_INJECT, IUP, K_INJECT, REQUESTS

FREF = 9.375e6  # the operating point of RECORD-001
SINCE, TSTOP = 3e-6, 5e-6
WINDOW_END = TSTOP - 0.6 / FREF
MIN_CYCLES = 10
# Largest spread of the block means of a settled window: just inside the hand
# calculation's pass band (25 % of about 165 ps).
SETTLE_BLOCKS, SETTLE_TOL_S = 3, 40e-12
CAUSES = {"mm": "charge-pump up/down DC mismatch", "leak": "leakage",
          "reset": "detector reset delay",
          "filter": "loop-filter AC response"}
HAND_TOL = 0.25


def pulses(edges, node):
    """Complete pulses, rejecting a fall from a later pulse or REF period."""
    rises, falls = (edges[f"t_{node}_{e}"] for e in ("rise", "fall"))
    for rise, next_rise in zip(rises, [*rises[1:], TSTOP]):
        idx = bisect_left(falls, rise)
        if idx < len(falls) and falls[idx] < min(next_rise, rise + 1 / FREF):
            yield rise, falls[idx]


def detector_rows(pairs, edges):
    up, dn = (list(pulses(edges, node)) for node in ("up", "dn"))
    for ref, fb in pairs:
        u = next((p for p in up if ref <= p[0] <= ref + 5e-9), None)
        d = next((p for p in dn if fb <= p[0] <= fb + 5e-9), None)
        if u is not None and d is not None:
            yield {"pulse_phase": fb - ref, "w_up": u[1] - u[0], "w_dn": d[1] - d[0],
                   "d_up": u[0] - ref, "d_dn": d[0] - fb, "fall_skew": d[1] - u[1],
                   "overlap": max(0.0, min(u[1], d[1]) - max(u[0], d[0]))}


def analyse(corner):
    if corner.get("status") != "pass":
        codes = [d.get("code") for d in corner.get("diagnostics") or []]
        return {"verdict": "no_verdict",
                "reason": f"klt status {corner.get('status')!r} {codes}"}
    meas = {m["name"]: m for m in corner.get("measurements", [])}
    crossings = {n: m["crossings"] for n, m in meas.items() if m.get("crossings")}
    truncated = {n for n, c in crossings.items() if c.get("truncated")}
    if truncated & {"t_ref", "t_fb"}:
        return {"verdict": "no_verdict", "reason": "truncated REF or FB edge series"}
    edges = {n: c.get("times") or [] for n, c in crossings.items() if n not in truncated}
    graded = lock.grade(edges.get("t_ref", []), edges.get("t_fb", []), TSTOP, FREF)
    out = {"verdict": graded["verdict"], "reason": graded.get("reason"),
           "final20_max_abs_df_frac": graded.get("final20_max_abs_df_frac"),
           "vctrl": {k: meas.get(f"vc_{k}", {}).get("value") for k in ("avg", "max", "min")}}
    if graded["verdict"] != "locked":
        return out  # an unlocked run has no static offset
    pairs = [(ref, min(edges["t_fb"], key=lambda t: abs(t - ref))) for ref in edges["t_ref"]
             if SINCE <= ref < WINDOW_END]
    if len(pairs) < MIN_CYCLES:
        return {**out, "verdict": "no_verdict",
                "reason": f"only {len(pairs)} REF–FB pairs in the analysis window"}
    phase = [fb - ref for ref, fb in pairs]
    out["cycles"] = len(pairs)
    out["phase_s"] = statistics.fmean(phase)
    out["phase_stdev_s"] = statistics.stdev(phase)
    out["phase_frac"] = out["phase_s"] * FREF
    half = len(phase) // 2
    out["drift_s"] = statistics.fmean(phase[half:]) - statistics.fmean(phase[:half])
    n = len(phase)
    blocks = [statistics.fmean(phase[i * n // SETTLE_BLOCKS:(i + 1) * n // SETTLE_BLOCKS])
              for i in range(SETTLE_BLOCKS)]
    out["phase_block_span_s"] = max(blocks) - min(blocks)
    out["settled"] = out["phase_block_span_s"] <= SETTLE_TOL_S
    missing = {f"t_{node}_{e}" for node in ("up", "dn") for e in ("rise", "fall")} - edges.keys()
    rows = list(detector_rows(pairs, edges)) if not missing else []
    out["pulse_cycles"] = len(rows)
    if missing:
        out["pulse_reason"] = f"missing or truncated detector crossings: {', '.join(sorted(missing))}"
    elif len(rows) < MIN_CYCLES:
        out["pulse_reason"] = f"only {len(rows)} cycles with both UP and DN pulses"
    else:
        for key in ("pulse_phase", "w_up", "w_dn", "d_up", "d_dn", "fall_skew", "overlap"):
            out[f"{key}_s"] = statistics.fmean(r[key] for r in rows)
    for node in ("upx", "dnx"):  # charge-pump drive, before the pump's own inverters
        if all(f"t_{node}_{e}" in edges for e in ("rise", "fall")):
            widths = [fall - rise for rise, fall in pulses(edges, node)
                      if SINCE <= rise < WINDOW_END]
            out[f"{node}_pulses"] = len(widths)
            out[f"w_{node}_s"] = statistics.fmean(widths) if widths else None
    return out


def summarise(runs):
    phase = {n: r["phase_s"] for n, r in runs.items() if r.get("settled")}
    out = {}
    unsettled = sorted(n for n, r in runs.items() if "phase_s" in r and not r.get("settled"))
    if unsettled:
        out["unsettled"] = unsettled  # raw statistics stay in runs; no share or agreement
    if "ipump" in phase and "ipump_inject" in phase:  # needs no transistor-pump baseline
        out["hand_ideal_pump"] = hand(K_INJECT - 1, runs["ipump_inject"].get("w_dn_s"),
                                      phase["ipump_inject"] - phase["ipump"])
    if "base100" not in phase:
        return out
    base = phase["base100"]
    out["baseline_s"] = base
    steps = {n: phase[n] for n in ("base50", "base25") if n in phase}
    if steps:
        out["timestep_shift_s"] = {n: base - v for n, v in steps.items()}
        out["timestep_error_s"] = max(abs(base - v) for v in steps.values())
    buffered = {"reset", "skew", "all4", "allideal"}
    shares = {}
    for name in (*CAUSES, "skew", "ipump", "all4", "allideal"):
        reference = "reset_ref" if name in buffered else "base100"
        if reference in phase and name in phase:
            shares[name] = phase[reference] - phase[name]
    out["share_s"] = shares
    if "reset_ref" in phase:
        out["reset_buffer_shift_s"] = base - phase["reset_ref"]
    if CAUSES.keys() <= shares.keys():
        out["sum_of_four_s"] = sum(shares[c] for c in CAUSES)
        out["residual_after_sum_s"] = base - out["sum_of_four_s"]
    if "all4" in phase:
        out["residual_after_all4_s"] = phase["all4"]  # offset left with all four ideal
        if "sum_of_four_s" in out:  # compare combined and individual changes without the buffer shift
            out["interaction_s"] = shares["all4"] - out["sum_of_four_s"]
    if "inject" in phase:
        base_w_dn = runs["base100"].get("w_dn_s")
        out["hand"] = {**hand((IDN_INJECT - IDN) / IUP, runs["inject"].get("w_dn_s"),
                              phase["inject"] - base),
                       "mm_predicted_shift_s": ((IDN - IUP) / IUP * base_w_dn
                                                if base_w_dn is not None else None)}
    return out


def hand(mismatch, w_dn, measured):
    """Compare a simulated shift with (DN current change / UP current) x DN pulse width."""
    predicted = mismatch * w_dn if w_dn is not None else None
    ratio = measured / predicted if predicted else None
    return {"w_dn_s": w_dn, "predicted_shift_s": predicted, "simulated_shift_s": measured,
            "ratio": ratio, "agrees": abs(ratio - 1) <= HAND_TOL if ratio is not None else None}


def collect_reports(reports):
    runs, errors = {}, {}
    for path, expected in reports:
        try:
            data = path.read_bytes()
            if path.suffix == ".gz":
                data = gzip.decompress(data)
            corners = json.loads(data)["corners"]
            names = {c["process"] for c in corners}
            if len(names) != len(corners) or names & runs.keys():
                raise ValueError("duplicate process rows")
            if not names:
                raise ValueError("report has no corner rows")
            if expected is not None and names != expected.keys():
                errors[str(path)] = (f"missing processes {sorted(expected.keys() - names)}, "
                                     f"unexpected processes {sorted(names - expected.keys())}")
            runs.update({c["process"]: analyse(c) for c in corners
                         if expected is None or c["process"] in expected})
        except (OSError, EOFError, ValueError, TypeError, KeyError) as exc:
            errors[str(path)] = str(exc)
    return runs, errors


def batch_reports(batch_dir):
    """The report of every batch-set member, and the members that have two.

    klt names a member's directory after the request file with `.request.json`
    stripped; clients before that left `.request` on. If both directories exist,
    nothing says which attempt is meant, so neither is read.
    """
    reports, errors = [], {}
    for stem, (_, processes) in REQUESTS.items():
        current, legacy = (batch_dir / f"offset-{stem}{suffix}" for suffix in ("", ".request"))
        if current.exists() and legacy.exists():
            errors[str(current / "report.json")] = (
                f"ambiguous batch member: {legacy.name} also exists, neither was read")
        else:
            reports.append(((legacy if legacy.exists() else current) / "report.json", processes))
    return reports, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("reports", nargs="*", type=Path, metavar="REPORT")
    parser.add_argument("--batch-dir", type=Path, help="check every report expected from one batch set")
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    if bool(args.reports) == (args.batch_dir is not None):
        parser.error("supply report paths or --batch-dir")
    ambiguous = {}
    if args.batch_dir is not None:
        reports, ambiguous = batch_reports(args.batch_dir)
    else:
        reports = [(path, None) for path in args.reports]
    runs, errors = collect_reports(reports)
    errors.update(ambiguous)
    result = {"runs": runs, "summary": summarise(runs)}
    if errors:
        result["report_errors"] = errors
    text = json.dumps(result, indent=1) + "\n"
    if args.output:
        args.output.write_text(text)
    print(text, end="")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
