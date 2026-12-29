#!/usr/bin/env python3
"""The issue #6 capacitor-spread study with the extracted VCO (issue #23).

    study_ext.py <baseline grid dir> <vco sim outdir> <result dir>

<baseline grid dir> is the unpacked grid.tar.gz of the baseline record: its pump,
filter and MOS-capacitor outputs are reused unchanged. <vco sim outdir> holds
vco_asis/report.json (and optionally vco_ext/) from gen_vco.py; the other VCO points come from the
VCO range bench's committed results.csv. The loop model is study.py / loop.py
unchanged. What differs:

* frequencies come from the extracted VCO (arm `asis`; `ext`, decap removed, is
  run separately into diagnostic_decap_removed/ when its report is present);
* reference values below the baseline grid are added;
* N is an integer in 64..127 with N x f_ref inside the interval's measured
  frequency range (the baseline only rounded f_mid / f_ref).

No simulation.
"""

import csv
import gzip
import itertools
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import grid as g
import study
from loop import Data

VCO_BENCH = g.REPO / "sim/sg13cmos5l-vco-range"
sys.path.insert(0, str(VCO_BENCH / "testbench"))
from analyze import PAIRED, judge  # noqa: E402

BASELINE_ID = "20261229-004034-0de45fd"
BASELINE_FREFS = g.FREFS_MHZ
ADDED_FREFS = (1.5, 1.8, 2.15, 2.5, 3.0)
FREFS = ADDED_FREFS + BASELINE_FREFS
PVT = tuple(itertools.product(g.MOS, g.RES, g.TEMPS))


# ---------------------------------------------------------------- VCO curves

def key_of(process, temp, b1, b0, vctrl):
    mos, _, res = process.partition("-res")
    return mos, res or PAIRED[mos], int(temp), f"{int(b1)}{int(b0)}", float(vctrl)


def vco_curves(arm, outdir):
    """{(mos, res, temp, band, vctrl): (MHz or None, verdict, source)} at 3.3 V,
    and the worst relative difference of the repeated points."""
    curves = {}
    with open(VCO_BENCH / "corners/results.csv") as fh:
        for r in csv.DictReader(fh):
            if r["arm"] != arm or r["kind"] not in ("main", "cross") or float(r["vdd"]) != g.VDD:
                continue
            k = key_of(r["process"], r["temp_c"], r["b1"], r["b0"], r["vctrl"])
            if k[3] in g.BANDS:
                f = float(r["freq_mhz"]) if r["verdict"] == "ok" else None
                curves[k] = (f, r["verdict"], r["request"])
    report = json.loads((outdir / f"vco_{arm}" / "report.json").read_text())
    repeat = []
    for c in report["corners"]:
        p = c["params"]
        row = {x["name"]: x.get("value") for x in c["measurements"]}
        verdict, f = judge(row, g.VDD)
        if c["status"] != "pass":
            verdict = f"sim-{c['status']}"
        k = key_of(c["process"], c["temperature_c"], p["b1on"], p["b0on"], p["vc"])
        if k in curves:
            old = curves[k][0]
            if old is None or verdict != "ok":
                raise SystemExit(f"{arm} {k}: repeated point is {verdict}, committed {old}")
            repeat.append(abs(f / old - 1))
        else:
            curves[k] = (f if verdict == "ok" else None, verdict, f"issue23_vco_{arm}")
    return curves, (len(repeat), max(repeat))


# ---------------------------------------------------------------- operating points

def classify(data, mos, res, temp, band, interval, fref):
    """(status, kvco Hz/V, N, f_lo Hz, f_hi Hz); status is ok, unreachable,
    unmeasured (a curve sample is missing) or nonmonotonic."""
    v0, v1 = g.INTERVALS[interval]
    f0 = data.fvco.get((mos, res, temp, band, v0))
    f1 = data.fvco.get((mos, res, temp, band, v1))
    if f0 is None or f1 is None:
        return "unmeasured", None, None, None, None
    if f1 <= f0:
        return "nonmonotonic", None, None, f0, f1
    ref = fref * 1e6
    lo = max(math.ceil(f0 / ref), g.N_RANGE[0])
    hi = min(math.floor(f1 / ref), g.N_RANGE[1])
    if lo > hi:
        return "unreachable", None, None, f0, f1
    n = min(max(round(0.5 * (f0 + f1) / ref), lo), hi)
    return "ok", (f1 - f0) / (v1 - v0), n, f0, f1


def points(band, interval, fref):
    """Replaces study.points()."""
    reach, missed = [], []
    for mos, res, temp in PVT:
        status, kvco, n, f0, f1 = classify(study.DATA, mos, res, temp, band, interval, fref)
        if status == "ok":
            if not f0 <= n * fref * 1e6 <= f1:
                raise SystemExit(f"N x f_ref outside the interval: {mos}/{res}/{temp}")
            reach.append((mos, res, temp, kvco, n))
        else:
            missed.append(f"{mos}/{res}/{temp}")
    return reach, missed


def init(grid_out, fvco):
    study.DATA = Data(Path(grid_out))
    study.DATA.fvco = fvco  # the schematic VCO of the baseline grid is dropped
    study.points = points
    g.FREFS_MHZ = FREFS


def limiter(loops, reach, s, which):
    """PVT point on the boundary at spread s: lowest PM or highest fc."""
    ks = study.corners(s)
    vals = [study.evaluate(lp, ks)[which] for lp in loops]
    i = (min if which == 0 else max)(range(len(vals)), key=vals.__getitem__)
    return "/".join(map(str, reach[i][:3]))


def setting(args):
    band, interval, fref, code = args
    try:
        best, rows, missed = study.setting(args)
    except ValueError as err:  # no unity-gain crossing
        return args, None, str(err)
    reach, _ = points(band, interval, fref)
    loops = [list(study.loop_for(p, interval, code)) for p in reach]
    for name, which in (("pm", 0), ("fc", 1)):
        s = best[f"tolerated_spread_{name}"]
        at0 = s == "fails at 0"
        best[f"spread_{name}_set_by"] = ("search limit" if s == 0.9 else
                                         limiter(loops, reach, 0.0 if at0 else s, which))
    bounds = {(p[0], p[1], p[2]): classify(study.DATA, p[0], p[1], p[2], band, interval, fref)
              for p in reach}
    for row in rows:
        _, _, n, f0, f1 = bounds[row["mos"], row["res"], row["temp_c"]]
        row.update(f_lo_mhz=round(f0 / 1e6, 3), f_hi_mhz=round(f1 / 1e6, 3),
                   n_fref_mhz=round(n * fref, 3),
                   baseline_n_rule=int(round(0.5 * (f0 + f1) / (fref * 1e6)) == n))
    return args, (best, rows), None


# ---------------------------------------------------------------- study

def ident(s):
    return s["band"], s["interval"], s["fref_mhz"]


def run(arm, grid_out, outdir, dest):
    curves, repeat = vco_curves(arm, outdir)
    fvco = {k: (None if v[0] is None else v[0] * 1e6) for k, v in curves.items()}
    init(grid_out, fvco)
    dest.mkdir(parents=True, exist_ok=True)

    curve_rows, interval_rows = [], []
    for (mos, res, temp), band in itertools.product(PVT, g.BANDS):
        for v in g.VCO_VCTRL:
            f, verdict, source = curves.get((mos, res, temp, band, v), (None, "not-run", ""))
            curve_rows.append(dict(mos=mos, res=res, temp_c=temp, band=band, vctrl=v,
                                   freq_mhz="" if f is None else round(f, 4),
                                   verdict=verdict, source=source))
        for name, (v0, v1) in g.INTERVALS.items():
            f0, f1 = (fvco.get((mos, res, temp, band, v)) for v in (v0, v1))
            ok = f0 is not None and f1 is not None
            interval_rows.append(dict(
                mos=mos, res=res, temp_c=temp, band=band, interval=name,
                f_lo_mhz=round(f0 / 1e6, 3) if ok else "",
                f_hi_mhz=round(f1 / 1e6, 3) if ok else "",
                kvco_mhz_per_v=round((f1 - f0) / (v1 - v0) / 1e6, 2) if ok else ""))
    study.write_csv(dest / "vco_curves.csv", curve_rows)
    study.write_csv(dest / "vco_intervals.csv", interval_rows)

    tuples = list(itertools.product(g.BANDS, g.INTERVALS, FREFS))
    coverage = []
    for band, interval, fref in tuples:
        cells = {f"{m}/{r}/{t}": classify(study.DATA, m, r, t, band, interval, fref)
                 for m, r, t in PVT}
        ns = [c[2] for c in cells.values() if c[0] == "ok"]
        by = lambda status: " ".join(k for k, c in cells.items() if c[0] == status)
        coverage.append(dict(
            band=band, interval=interval, fref_mhz=fref,
            grid="added" if fref in ADDED_FREFS else "baseline",
            points_modeled=len(ns), n_min=min(ns, default=""), n_max=max(ns, default=""),
            unreachable=by("unreachable"), unmeasured=by("unmeasured"),
            nonmonotonic=by("nonmonotonic")))
    study.write_csv(dest / "coverage.csv", coverage)

    todo = [(*ident(c), code) for c in coverage if c["points_modeled"] for code in g.TRIMS_UA]
    with Pool(2, init, (grid_out, fvco)) as pool:
        results = pool.map(setting, todo, chunksize=1)
        failed = [dict(zip(("band", "interval", "fref_mhz", "code_ua"), a), error=e)
                  for a, _, e in results if e]
        good = [r for _, r, _ in results if r]
        settings = [r[0] for r in good]
        best = [max(grp, key=study.score) for _, grp in
                ((k, list(v)) for k, v in itertools.groupby(settings, key=ident))]
        decided = [s for s in settings if study.DECIDED.get(ident(s)) == s["code_ua"]]
        chosen = [dict(s) for s in best + decided]
        for s, d in zip(chosen, pool.map(study.detail, chosen)):
            s.update(d)
    best, decided = chosen[:len(best)], chosen[len(best):]

    study.write_csv(dest / "settings.csv", settings)
    study.write_csv(dest / "pvt.csv.gz", [row for r in good for row in r[1]], compress=True)
    study.write_csv(dest / "operating_points.csv",
                    [{k: v for k, v in s.items() if k != "mos"} |
                     {f"{n}_{k}": s["mos"][n][k] for n in study.MOS_CANDIDATES
                      for k in ("pm_min_deg", "fc_max_khz", "passes")} for s in best])

    summary = dict(
        arm=arm, spread=study.SPREAD, composition_error=study.DATA.check_composition(),
        repeated_points=repeat[0], repeated_points_max_rel_diff=repeat[1],
        curve_samples=len(curve_rows),
        curve_samples_missing=sum(r["freq_mhz"] == "" for r in curve_rows),
        tuples=len(tuples), tuples_modeled=len(best),
        tuples_modeled_all_45=sum(s["points_run"] == 45 for s in best),
        passes=sum(s["passes"] for s in best),
        passes_all_45=sum(s["passes"] and s["points_run"] == 45 for s in best),
        passes_by_code={str(c): sum(s["passes"] for s in settings if s["code_ua"] == c)
                        for c in g.TRIMS_UA},
        failed_settings=failed, best=best, decided=decided,
        baseline_n_rule=baseline_n_rule(dest),
        comparison=compare(dest, best))
    (dest / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"{arm}: {len(settings)} settings, {len(best)} operating points, "
          f"{summary['passes']} pass, {len(failed)} failed settings, "
          f"repeat {repeat[0]} points within {repeat[1]:.2e}")


# ---------------------------------------------------------------- baseline

def read_pvt(path):
    """{tuple: {pvt: {code: (pm_min, fc_max kHz)}}}"""
    out = {}
    with gzip.open(path, "rt") as fh:
        for r in csv.DictReader(fh):
            t = r["band"], r["interval"], float(r["fref_mhz"])
            p = r["mos"], r["res"], int(r["temp_c"])
            out.setdefault(t, {}).setdefault(p, {})[float(r["code_ua"])] = (
                float(r["pm_min_deg"]), float(r["fc_max_khz"]))
    return out


def best_on(rows, pvts, fref):
    """Best code over the given PVT points: (passes, code, min PM, max fc)."""
    scored = []
    for code in g.TRIMS_UA:
        if not all(code in rows[p] for p in pvts):
            continue
        pm = min(rows[p][code][0] for p in pvts)
        fc = max(rows[p][code][1] for p in pvts)
        score = min((pm - study.PM_MIN) / study.PM_MIN, 1 - fc / (fref * 100))
        scored.append((score, pm >= study.PM_MIN and fc < fref * 100, code, pm, fc))
    return max(scored)[1:]


def cells(pvt):
    """{(band, interval, pvt): some (f_ref, code) passes over the spread}."""
    out = {}
    for (band, interval, fref), by_pvt in pvt.items():
        for p, codes in by_pvt.items():
            ok = any(pm >= study.PM_MIN and fc < fref * 100 for pm, fc in codes.values())
            out[band, interval, p] = out.get((band, interval, p), False) or ok
    return out


def compare_cells(dest, old, new):
    """Like for like without a shared f_ref: per band, interval and PVT point."""
    o, n = cells(old), cells(new)
    rows = []
    for band, interval in itertools.product(g.BANDS, g.INTERVALS):
        keys = [(band, interval, p) for p in PVT]
        both = [k for k in keys if k in o and k in n]
        rows.append(dict(band=band, interval=interval,
                         baseline_modeled=sum(k in o for k in keys),
                         new_modeled=sum(k in n for k in keys), shared=len(both),
                         shared_baseline_pass=sum(o[k] for k in both),
                         shared_new_pass=sum(n[k] for k in both)))
    study.write_csv(dest / "comparison_cells.csv", rows)
    return {k: sum(r[k] for r in rows) for k in rows[0] if k not in ("band", "interval")}


def baseline_n_rule(dest):
    """The same results restricted to the points the baseline's N rule keeps,
    N = round(f_mid / f_ref), so the effect of the wider rule is visible."""
    kept = {}
    with gzip.open(dest / "pvt.csv.gz", "rt") as fh:
        for r in csv.DictReader(fh):
            if r["baseline_n_rule"] == "1":
                t = r["band"], r["interval"], float(r["fref_mhz"])
                p = r["mos"], r["res"], int(r["temp_c"])
                kept.setdefault(t, {}).setdefault(p, {})[float(r["code_ua"])] = (
                    float(r["pm_min_deg"]), float(r["fc_max_khz"]))
    passing = [t for t, rows in kept.items() if best_on(rows, sorted(rows), t[2])[0]]
    return dict(points=sum(map(len, kept.values())), tuples=len(kept),
                passing=["/".join(map(str, t)) for t in sorted(passing)])


def compare(dest, best):
    """Tuples of the same name, then band / interval / PVT cells."""
    old = read_pvt(g.EXP / "corners" / BASELINE_ID / "pvt.csv.gz")
    new = read_pvt(dest / "pvt.csv.gz")
    rows = []
    for t in sorted(set(old) | set(new)):
        o, n = old.get(t, {}), new.get(t, {})
        common = sorted(set(o) & set(n))
        row = dict(band=t[0], interval=t[1], fref_mhz=t[2],
                   baseline_points=len(o), new_points=len(n), common_points=len(common))
        for label, src, pvts in (("baseline_own", o, sorted(o)), ("new_own", n, sorted(n)),
                                 ("baseline_common", o, common), ("new_common", n, common)):
            res = best_on(src, pvts, t[2]) if pvts else None
            row[f"{label}_pass"] = "" if res is None else res[0]
            row[f"{label}_code_ua"] = "" if res is None else res[1]
            row[f"{label}_pm_deg"] = "" if res is None else res[2]
            row[f"{label}_fc_khz"] = "" if res is None else res[3]
        rows.append(row)
    study.write_csv(dest / "comparison.csv", rows)
    both = [r for r in rows if r["baseline_points"] and r["new_points"]]
    same = [r for r in rows if r["common_points"]]
    return dict(
        cells=compare_cells(dest, old, new),
        baseline_tuples=sum(bool(r["baseline_points"]) for r in rows),
        new_tuples=sum(bool(r["new_points"]) for r in rows),
        shared_tuples=len(both),
        shared_baseline_pass=sum(r["baseline_own_pass"] for r in both),
        shared_new_pass=sum(r["new_own_pass"] for r in both),
        common_tuples=len(same),
        common_baseline_pass=sum(r["baseline_common_pass"] for r in same),
        common_new_pass=sum(r["new_common_pass"] for r in same),
        common_pass_to_fail=[f"{r['band']}/{r['interval']}/{r['fref_mhz']}" for r in same
                             if r["baseline_common_pass"] and not r["new_common_pass"]],
        common_fail_to_pass=[f"{r['band']}/{r['interval']}/{r['fref_mhz']}" for r in same
                             if not r["baseline_common_pass"] and r["new_common_pass"]],
        baseline_only=[f"{r['band']}/{r['interval']}/{r['fref_mhz']}" for r in rows
                       if not r["new_points"]],
        new_only=[f"{r['band']}/{r['interval']}/{r['fref_mhz']}" for r in rows
                  if not r["baseline_points"]])


def main(grid_out, outdir, dest):
    outdir, dest = Path(outdir), Path(dest)
    run("asis", grid_out, outdir, dest)
    if (outdir / "vco_ext" / "report.json").is_file():
        run("ext", grid_out, outdir, dest / "diagnostic_decap_removed")
    else:
        print("ext: no report, the decap-removed diagnostic is not run")


if __name__ == "__main__":
    main(*sys.argv[1:4])
