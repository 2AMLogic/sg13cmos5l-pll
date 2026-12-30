#!/usr/bin/env python3
"""Attribute the static phase offset from `klt sim` reports (issue #31).

    python3 offset.py REPORT.json[.gz] ... [-o offset.json]

Each report corner is one variant of `offset_gen.py`, named by its process entry. Over the reference cycles from 3 us to the
end of the 5 us window:

    phase = t(FB rise) - t(REF rise), positive when FB is late

and, from the detector's own edges, the identity

    phase = (w_UP - w_DN) - (d_DN - d_UP) + (fall_DN - fall_UP) residue

written here as  phase = (w_UP - w_DN) - (d_DN - d_UP)  where w is the UP or DN
pulse width and d the delay from the detector input edge (REF, FB) to its
output; the identity is exact, so it locates the offset in the pulses (what the
pump needs) or in the detector's two input paths.

Cause shares are base100 minus the run with that cause made ideal. The hand
calculation for `inject` is

    shift = (I_DN(inject) - I_DN(base)) / I_UP * w_DN

(positive: more DN current makes FB later), accepted within 25 %.
"""
import argparse
import gzip
import json
import statistics
from pathlib import Path

import lock
from offset_gen import IDN, IDN_INJECT, IUP

FREF = 9.375e6  # the operating point of RECORD-001
SINCE, TSTOP = 3e-6, 5e-6
CAUSES = {"mm": "charge-pump up/down DC mismatch", "leak": "leakage",
          "reset": "detector reset delay", "filter": "loop-filter loss"}
HAND_TOL = 0.25


def first_after(times, when):
    return next((t for t in times if t >= when), None)


def cycles(edges, up="up", dn="dn"):
    """Per reference cycle: phase, pulse widths and detector delays, in seconds."""
    out = []
    for ref in edges["t_ref"]:
        if not SINCE <= ref < TSTOP - 0.6 / FREF:
            continue
        fb = min(edges["t_fb"], key=lambda e: abs(e - ref))
        row = {"phase": fb - ref}
        for node, source in ((up, ref), (dn, fb)):
            rise = first_after(edges[f"t_{node}_rise"], source)
            fall = None if rise is None else first_after(edges[f"t_{node}_fall"], rise)
            if fall is None or rise - source > 5e-9:
                row = None
                break
            key = "up" if node == up else "dn"
            row.update({f"w_{key}": fall - rise, f"d_{key}": rise - source,
                        f"fall_{key}": fall})
        if row:
            row["fall_skew"] = row.pop("fall_dn") - row.pop("fall_up")
            out.append(row)
    return out


def analyse(corner):
    if corner.get("status") != "pass":
        codes = [d.get("code") for d in corner.get("diagnostics") or []]
        return {"verdict": "no_verdict",
                "reason": f"klt status {corner.get('status')!r} {codes}"}
    meas = {m["name"]: m for m in corner["measurements"]}
    edges = {n: m["crossings"].get("times") or [] for n, m in meas.items() if m.get("crossings")}
    if any(m["crossings"].get("truncated") for m in meas.values() if m.get("crossings")):
        return {"verdict": "no_verdict", "reason": "truncated edge series"}
    graded = lock.grade(edges.get("t_ref", []), edges.get("t_fb", []), TSTOP, FREF)
    out = {"verdict": graded["verdict"], "reason": graded.get("reason"),
           "final20_max_abs_df_frac": graded.get("final20_max_abs_df_frac"),
           "vctrl": {k: meas[f"vc_{k}"].get("value") for k in ("avg", "max", "min")}}
    if graded["verdict"] != "locked":
        return out  # an unlocked run has no static offset
    rows = cycles(edges)
    if len(rows) < 10:
        return {**out, "verdict": "no_verdict",
                "reason": f"only {len(rows)} cycles with UP and DN pulses"}
    phase = [r["phase"] for r in rows]
    out["cycles"] = len(rows)
    out["phase_s"] = statistics.fmean(phase)
    out["phase_stdev_s"] = statistics.stdev(phase)
    out["phase_frac"] = out["phase_s"] * FREF
    half = len(phase) // 2
    out["drift_s"] = statistics.fmean(phase[half:]) - statistics.fmean(phase[:half])
    for key in ("w_up", "w_dn", "d_up", "d_dn", "fall_skew"):
        out[f"{key}_s"] = statistics.fmean(r[key] for r in rows)
    if "t_upx_rise" in edges:  # idealised pulses, used by `reset` variants
        for node in ("upx", "dnx"):
            widths = []
            for rise in edges[f"t_{node}_rise"]:
                fall = first_after(edges[f"t_{node}_fall"], rise)
                if SINCE <= rise and fall is not None:
                    widths.append(fall - rise)
            out[f"{node}_pulses"] = len(widths)
            out[f"w_{node}_s"] = statistics.fmean(widths) if widths else 0.0
    return out


def summarise(runs):
    phase = {n: r["phase_s"] for n, r in runs.items() if "phase_s" in r}
    out = {}
    if "base100" not in phase:
        return out
    base = phase["base100"]
    out["baseline_s"] = base
    steps = {n: phase[n] for n in ("base50", "base25") if n in phase}
    if steps:
        out["timestep_shift_s"] = {n: base - v for n, v in steps.items()}
        out["timestep_error_s"] = max(abs(base - v) for v in steps.values())
    shares = {c: base - phase[c] for c in CAUSES if c in phase}
    out["share_s"] = {n: base - v for n, v in phase.items() if not n.startswith("base")
                      and n != "inject"}
    if len(shares) == len(CAUSES):
        out["sum_of_four_s"] = sum(shares.values())
        out["residual_after_sum_s"] = base - sum(shares.values())
    if "all4" in phase:
        out["residual_after_all4_s"] = phase["all4"]  # offset left with all four ideal
        if "sum_of_four_s" in out:  # zero if the four causes add linearly
            out["interaction_s"] = base - phase["all4"] - out["sum_of_four_s"]
    if "inject" in phase:
        w_dn = runs["inject"]["w_dn_s"]
        predicted = (IDN_INJECT - IDN) / IUP * w_dn
        measured = phase["inject"] - base
        out["hand"] = {"w_dn_s": w_dn, "predicted_shift_s": predicted,
                       "simulated_shift_s": measured,
                       # no DN pulse: nothing to compare, not a disagreement
                       "ratio": measured / predicted if predicted else None,
                       "agrees": abs(measured / predicted - 1) <= HAND_TOL if predicted else None,
                       "mm_predicted_shift_s": (IDN - IUP) / IUP * runs["base100"]["w_dn_s"]}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("reports", nargs="+", metavar="REPORT")
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    runs = {}
    for path in args.reports:
        data = Path(path).read_bytes()
        if path.endswith(".gz"):
            data = gzip.decompress(data)
        for corner in json.loads(data)["corners"]:
            runs[corner["process"]] = analyse(corner)
    text = json.dumps({"runs": runs, "summary": summarise(runs)}, indent=1) + "\n"
    if args.output:
        args.output.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
