#!/usr/bin/env python3
"""Phase margin and bandwidth over capacitor spread and PVT, per setting.

    study.py <klt sim outdir> <result dir>

Writes settings.csv (every band / interval / f_ref / trim code), filter.csv,
mos_cv.csv, pvt.csv.gz
(every PVT point of every setting) and summary.json.
"""

import csv
import gzip
import io
import itertools
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import grid as g
from loop import Data, Loop

# IHP SG13CMOS5L process specification Rev. 0.2, section 3.7: inter-metal area
# capacitance min/target/max 54/68/82 aF/um^2.
SPREAD = (82 - 54) / 2 / 68
# Same document, section 3.6: HV gate oxide 6.8/7.3/7.8 nm (C goes as 1/t).
# C is proportional to 1/t, so the factors are not symmetric about 1.
MOS_FACTORS = (7.3 / 7.8, 7.3 / 6.8)
PM_MIN = 45.0
MOS_CANDIDATES = ("hvnmos", "hvpmos")
# Codes a sibling decision record assigns to one operating point.
DECIDED = {("00", "mid", 4.5): 3.75, ("00", "low", 4.5): 11.0}

DATA = None


def corners(s):
    """The two capacitors and the wiring capacitance, each low or high, which
    covers moving together and moving apart, plus the unperturbed point."""
    return [(1.0, 1.0, 1.0)] + list(itertools.product((1 - s, 1 + s), repeat=3))


def points(band, interval, fref):
    """PVT points where this operating point exists, and those where it does not."""
    reach, missed = [], []
    for mos, res, temp in itertools.product(g.MOS, g.RES, g.TEMPS):
        kv = DATA.kvco(mos, res, temp, band, interval)
        n = round(kv[1] / (fref * 1e6)) if kv else None
        if kv and g.N_RANGE[0] <= n <= g.N_RANGE[1]:
            reach.append((mos, res, temp, kv[0], n))
        else:
            missed.append(f"{mos}/{res}/{temp}")
    return reach, missed


def loop_for(p, interval, code):
    mos, res, temp, kvco, n = p
    v = g.midpoint(interval)
    for state in ("up", "dn"):
        yield Loop(DATA, mos, res, temp, interval, code,
                   DATA.icp[mos, temp, code, v, state], kvco, n)


def evaluate(loops, ks, c1=None):
    """(lowest PM, highest fc, k at lowest PM) over pump states and scalings."""
    pm_lo, fc_hi, k_lo = 999.0, 0.0, None
    for lp in loops:
        for k in ks:
            fc, pm = lp.margins(k, None if c1 is None else c1(k))
            if pm < pm_lo:
                pm_lo, k_lo = pm, k
            fc_hi = max(fc_hi, fc)
    return pm_lo, fc_hi, k_lo


def mos_c1(c):
    """c1 argument for evaluate() with a MOS capacitor of value c as the large
    capacitor. filter_z scales it by k1 itself, so do not apply k here."""
    return lambda k: c


def tolerated(all_loops, ok, ranked):
    """Largest spread s (up to 0.9) with ok() true at every point; None if it
    already fails unperturbed. Bisected on the worst points, then confirmed."""
    if not all(ok(evaluate(lp, [(1, 1, 1)])) for lp in all_loops):
        return None
    subset = ranked[:6]
    while True:
        lo, hi = 0.0, 0.9
        if all(ok(evaluate(lp, corners(hi))) for lp in subset):
            lo = hi
        for _ in range(9):
            mid = 0.5 * (lo + hi)
            if lo == 0.9:
                break
            if all(ok(evaluate(lp, corners(mid))) for lp in subset):
                lo = mid
            else:
                hi = mid
        failing = [lp for lp in all_loops if not ok(evaluate(lp, corners(lo)))]
        if not failing:
            return lo
        subset = subset + failing


def setting(args):
    band, interval, fref, code = args
    reach, missed = points(band, interval, fref)
    ceiling = fref * 1e6 / 10
    rows, loops = [], []
    for p in reach:
        lp = list(loop_for(p, interval, code))
        loops.append(lp)
        pm0, fc0, _ = evaluate(lp, [(1, 1, 1)])
        pm, fc, k = evaluate(lp, corners(SPREAD))
        rows.append(dict(band=band, interval=interval, fref_mhz=fref, code_ua=code,
                         mos=p[0], res=p[1], temp_c=p[2], n=p[4],
                         kvco_mhz_per_v=round(p[3] / 1e6, 2),
                         pm_nom_deg=round(pm0, 3), fc_nom_khz=round(fc0 / 1e3, 1),
                         pm_min_deg=round(pm, 3), fc_max_khz=round(fc / 1e3, 1),
                         k_at_pm_min="/".join(f"{x:.3f}" for x in k)))
    by_pm = sorted(range(len(rows)), key=lambda i: rows[i]["pm_min_deg"])
    by_fc = sorted(range(len(rows)), key=lambda i: -rows[i]["fc_max_khz"])
    s_pm = tolerated(loops, lambda r: r[0] >= PM_MIN, [loops[i] for i in by_pm])
    s_fc = tolerated(loops, lambda r: r[1] < ceiling, [loops[i] for i in by_fc])
    w_pm, w_fc = rows[by_pm[0]], rows[by_fc[0]]
    ident = lambda r: f"{r['mos']}/{r['res']}/{r['temp_c']}"
    return dict(
        band=band, interval=interval, fref_mhz=fref, code_ua=code,
        points_run=len(rows), points_unreachable=len(missed),
        pm_nom_min_deg=min(r["pm_nom_deg"] for r in rows),
        fc_nom_max_khz=max(r["fc_nom_khz"] for r in rows),
        pm_min_deg=w_pm["pm_min_deg"], pm_margin_deg=round(w_pm["pm_min_deg"] - PM_MIN, 3),
        pm_min_at=ident(w_pm), pm_min_k=w_pm["k_at_pm_min"],
        fc_max_khz=w_fc["fc_max_khz"], fc_over_limit=round(w_fc["fc_max_khz"] * 1e3 / ceiling, 3),
        fc_max_at=ident(w_fc),
        tolerated_spread_pm="fails at 0" if s_pm is None else round(s_pm, 3),
        tolerated_spread_fc="fails at 0" if s_fc is None else round(s_fc, 3),
        passes=w_pm["pm_min_deg"] >= PM_MIN and w_fc["fc_max_khz"] * 1e3 < ceiling,
    ), rows, missed


def score(s):
    return min((s["pm_min_deg"] - PM_MIN) / PM_MIN, 1 - s["fc_over_limit"])


def detail(best):
    """For one operating point's chosen code: sampled-loop margin, a finer
    interior scan of the spread box, and the MOS capacitors in place of C1."""
    band, interval, fref, code = (best[k] for k in ("band", "interval", "fref_mhz", "code_ua"))
    reach, _ = points(band, interval, fref)
    v = g.midpoint(interval)
    loops = [(p, lp) for p in reach for lp in loop_for(p, interval, code)]
    worst = sorted(loops, key=lambda x: evaluate([x[1]], corners(SPREAD))[0])[:4]
    axis = [1 + SPREAD * t for t in (-1, -0.5, 0, 0.5, 1)]
    interior = min(evaluate([lp], list(itertools.product(axis, repeat=3)))[0]
                   for _, lp in worst)
    sampled = []
    for _, lp in worst:
        for k in corners(SPREAD):
            fc, pm = lp.sampled_margins(fref * 1e6, k)
            sampled.append(-999.0 if pm is None else pm)
    # Extracted wiring capacitance may overlap the MoM model's own substrate
    # term, so also evaluate with it removed.
    bare = [(k1, k2, 0.0) for k1, k2 in itertools.product((1 - SPREAD, 1, 1 + SPREAD), repeat=2)]
    pm_bare, fc_bare, _ = evaluate([lp for _, lp in loops], bare)
    out = dict(passes_no_wiring_c=pm_bare >= PM_MIN and fc_bare < fref * 1e5,
               pm_no_wiring_c_deg=round(pm_bare, 3), fc_no_wiring_c_khz=round(fc_bare / 1e3, 1),
               pm_interior_min_deg=round(interior, 3),
               pm_sampled_min_deg=round(min(sampled), 2), mos={})
    ref_c1 = DATA.lf["typ", 27][1].at(1e6)[0].imag / (2 * 3.141592653589793 * 1e6)
    for name in MOS_CANDIDATES:
        scale = ref_c1 / DATA.mc["CAP", "tt", 27, name, 1.5]
        ks = [(1.0, 1.0, 1.0)] + list(itertools.product(
            MOS_FACTORS, (1 - SPREAD, 1 + SPREAD),
            (1 - SPREAD, 1 + SPREAD)))
        pm_lo, fc_hi, cs, leak = 999.0, 0.0, [], []
        for p, lp in loops:
            c = DATA.mc["CAP", p[0], p[2], name, v] * scale
            cs.append(c)
            leak.append(abs(DATA.mc["LEAK", p[0], p[2], name, v]) * scale)
            pm, fc, _ = evaluate([lp], ks, mos_c1(c))
            pm_lo, fc_hi = min(pm_lo, pm), max(fc_hi, fc)
        out["mos"][name] = dict(pm_min_deg=round(pm_lo, 3), fc_max_khz=round(fc_hi / 1e3, 1),
                                c_min_pf=round(min(cs) * 1e12, 3),
                                c_max_pf=round(max(cs) * 1e12, 3),
                                leak_max_a=max(leak),
                                passes=pm_lo >= PM_MIN and fc_hi < fref * 1e5)
    return out


def init(out):
    global DATA
    DATA = Data(Path(out))


def write_csv(path, rows, compress=False):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    data = buf.getvalue().encode()
    path.write_bytes(gzip.compress(data, mtime=0) if compress else data)


def filter_table():
    """Filter zero from the measured elements, at zero and +/- spread."""
    par, rows = DATA.par, []
    for res, temp in itertools.product(g.RES, g.TEMPS):
        yr, yc = DATA.lf[res, temp]
        r1 = (-1 / yr.at(1e5)[1]).real
        c1, c2 = (y.imag / 6.283185307e5 for y in yc.at(1e5))
        series = r1 + par["RNZ_t1"] + par["RNZ_t0"] + par["RVSS_t0"]
        for name, k in (("low", 1 - SPREAD), ("nominal", 1.0), ("high", 1 + SPREAD)):
            cz = k * (c1 + par["CNZ"])
            rows.append(dict(res=res, temp_c=temp, capacitors=name, r1_ohm=round(r1, 1),
                             c1_device_pf=round(k * c1 * 1e12, 4),
                             c2_device_pf=round(k * c2 * 1e12, 4),
                             zero_khz=round(1 / (6.283185307 * series * cz) / 1e3, 2)))
    return rows


def mos_table():
    """C(V) and gate leakage of each MOS candidate (700 um^2), all corners."""
    rows = []
    for name, v in itertools.product(MOS_CANDIDATES, sorted({k[4] for k in DATA.mc})):
        cs = {(m, t): DATA.mc["CAP", m, t, name, v] for m in g.MOS for t in g.TEMPS}
        rows.append(dict(device=name, v=v, c_tt27_pf=round(cs["tt", 27] * 1e12, 4),
                         c_min_pf=round(min(cs.values()) * 1e12, 4),
                         c_max_pf=round(max(cs.values()) * 1e12, 4),
                         leak_abs_max_a=f"{max(abs(DATA.mc['LEAK', m, t, name, v]) for m in g.MOS for t in g.TEMPS):.3g}"))
    return rows


def main(out, dest):
    init(out)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    err = DATA.check_composition()
    if err > 1e-3:
        raise SystemExit(f"composed filter differs from full ngspice AC by {err:.2e}")
    todo = [(b, i, f, c) for b in g.BANDS for i in g.INTERVALS for f in g.FREFS_MHZ
            if points(b, i, f)[0] for c in g.TRIMS_UA]
    with Pool(2, init, (out,)) as pool:
        results = pool.map(setting, todo, chunksize=4)
        settings = [r[0] for r in results]
        best, missed = [], {}
        for key, group in itertools.groupby(
                settings, key=lambda s: (s["band"], s["interval"], s["fref_mhz"])):
            group = list(group)
            best.append(max(group, key=score))
        for r in results:
            missed["/".join(map(str, (r[0]["band"], r[0]["interval"], r[0]["fref_mhz"])))] = r[2]
        decided = [s for s in settings
                   if DECIDED.get((s["band"], s["interval"], s["fref_mhz"])) == s["code_ua"]]
        for s, d in zip(best + decided, pool.map(detail, best + decided)):
            s.update(d)
    write_csv(dest / "settings.csv", [{k: v for k, v in s.items()
                                       if k not in ("mos", "pm_interior_min_deg",
                                                    "pm_sampled_min_deg", "passes_no_wiring_c",
                                                    "pm_no_wiring_c_deg",
                                                    "fc_no_wiring_c_khz")} for s in settings])
    write_csv(dest / "pvt.csv.gz", [row for r in results for row in r[1]], compress=True)
    write_csv(dest / "filter.csv", filter_table())
    write_csv(dest / "mos_cv.csv", mos_table())
    never = [f"{b}/{i}/{f}" for b in g.BANDS for i in g.INTERVALS for f in g.FREFS_MHZ
             if not points(b, i, f)[0]]
    summary = dict(spread=SPREAD, mos_factors=MOS_FACTORS, composition_error=err,
                   best=best, decided=decided, unreachable_everywhere=never,
                   unreachable_points=missed,
                   c1_pf=DATA.lf["typ", 27][1].at(1e6)[0].imag / 6.283185307e6 * 1e12,
                   c2_pf=DATA.lf["typ", 27][1].at(1e6)[1].imag / 6.283185307e6 * 1e12,
                   parasitics=DATA.par)
    (dest / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"{len(settings)} settings, {len(best)} operating points, "
          f"{sum(s['passes'] for s in best)} pass at +/-{SPREAD:.3f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
