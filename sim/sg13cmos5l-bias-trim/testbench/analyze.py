#!/usr/bin/env python3
"""Reduce the three `klt sim` reports of the bias-trim bench to CSVs and a summary.

    python3 -I analyze.py <dc.json[.gz]> <mc.json[.gz]> <startup.json[.gz]> <outdir>

Limits are those of spec/decision-records/DR-001. Nothing is simulated here.
Each report must hold exactly the units its request (next to this file) declares.
Exit status 1 when a unit is missing, repeated or did not finish, or a limit is
missed. With an incomplete grid nothing is written.
"""
import csv
import gzip
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

CODES = [2.5, 3.75, 5, 10, 11, 20, 40, 80]  # uA
PINS = ["ibp", "icp", "ibn", "icn"]
NPTS = 21
ERR_LIMIT = 5.0          # %
SUPPLY_LIMIT = 2.0       # %/V
CP_BAND = 10.0           # %, only used to report a compliance window
VOUT_T0_LIMIT = 0.05     # V, pump output at the first startup time step
HERE = Path(__file__).resolve().parent


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def values(corner):
    return {m["name"]: m["value"] for m in corner["measurements"]}


def finished(report, label, problems):
    good = []
    for c in report["corners"]:
        v = values(c)
        if c["status"] != "pass" or not v or any(x is None for x in v.values()):
            problems.append(f"{label}: {c['corner_id']} status {c['status']}")
        else:
            good.append((c, v))
    return good


def check_grid(report, label, problems):
    """The report's units must be exactly those of `<label>.request.json`."""
    request = json.loads((HERE / f"{label}.request.json").read_text())
    grid = request["corners"]
    samples = range(request["monte_carlo"]["n"]) if "monte_carlo" in request else [None]
    expected = {(p["name"], t, v, s) for p in grid["process"] for t in grid["temperature_c"]
                for v in grid["supply_v"]["vdd"] for s in samples}
    got = Counter((c["process"], c["temperature_c"], c["supply_v"]["vdd"],
                   (c.get("monte_carlo") or {}).get("sample_index")) for c in report["corners"])
    for what, keys in (("missing", expected - set(got)), ("unexpected", set(got) - expected),
                       ("repeated", {k for k, n in got.items() if n > 1})):
        if keys:
            problems.append(f"{label}: {len(keys)} {what} units of {len(expected)}, "
                            f"e.g. {sorted(keys, key=str)[0]}")


def pct(x, nominal):
    return (x / nominal - 1) * 100


def write_csv(path, header, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def analyze_dc(report, out, problems, lines):
    good = finished(report, "dc", problems)
    pins, cp, bysupply = [], [], defaultdict(dict)
    errors = []  # unrounded, for the limit
    nonmono = []
    for c, v in good:
        vdd = c["supply_v"]["vdd"]
        key = (c["process"], c["temperature_c"], vdd)
        for pin in PINS:
            series = [v[f"c{i}_{pin}_a"] for i in range(8)]
            if any(b <= a for a, b in zip(series, series[1:])):
                nonmono.append((*key, pin))
            for i, x in enumerate(series):
                nom = CODES[i] * 1e-6
                errors.append((pct(x, nom), *key, i, pin))
                pins.append([*key, i, pin, f"{x:.6e}", f"{pct(x, nom):.3f}",
                             f"{v[f'c{i}_vp{pin[1:]}']:.4f}"])
                bysupply[(c["process"], c["temperature_c"], i, pin)][vdd] = x
        for i in range(8):
            nom = CODES[i] * 1e-6
            vout = [0.3 + k / (NPTS - 1) * (vdd - 0.7) for k in range(NPTS)]
            up = [v[f"c{i}_up{k:02d}"] for k in range(NPTS)]
            dn = [v[f"c{i}_dn{k:02d}"] for k in range(NPTS)]
            mm = [(u - d) / ((u + d) / 2) * 100 for u, d in zip(up, dn)]
            core = [m for m, x in zip(mm, vout) if x >= 0.9 - 1e-9]
            ok = [abs(pct(u, nom)) <= CP_BAND and abs(pct(d, nom)) <= CP_BAND
                  for u, d in zip(up, dn)]
            mid = NPTS // 2
            lo = hi = mid
            if ok[mid]:
                while lo > 0 and ok[lo - 1]:
                    lo -= 1
                while hi < NPTS - 1 and ok[hi + 1]:
                    hi += 1
            window = (f"{vout[lo]:.3f}", f"{vout[hi]:.3f}") if ok[mid] else ("", "")
            cp.append([*key, i,
                       f"{pct(up[mid], nom):.3f}", f"{pct(dn[mid], nom):.3f}",
                       f"{min(pct(u, nom) for u in up):.3f}", f"{max(pct(u, nom) for u in up):.3f}",
                       f"{min(pct(d, nom) for d in dn):.3f}", f"{max(pct(d, nom) for d in dn):.3f}",
                       f"{max(mm, key=abs):.3f}", f"{max(core, key=abs):.3f}", *window])
    head = ["process", "temp_c", "vdd_v", "code"]
    write_csv(out / "pins.csv", [*head, "pin", "current_a", "error_pct", "pin_v"], pins)
    write_csv(out / "cp.csv", [*head, "up_mid_err_pct", "dn_mid_err_pct", "up_min_err_pct",
                               "up_max_err_pct", "dn_min_err_pct", "dn_max_err_pct",
                               "worst_mismatch_pct_full", "worst_mismatch_pct_from_0v9",
                               "within10pct_from_v", "within10pct_to_v"], cp)
    sens = {}
    for (proc, temp, i, pin), d in bysupply.items():
        if len(d) == 3:
            s = (max(d.values()) - min(d.values())) / (CODES[i] * 1e-6) / 0.6 * 100
            if s > sens.get((i, pin), (0,))[0]:
                sens[(i, pin)] = (s, proc, temp)

    worst_err = max(errors, key=lambda r: abs(r[0]))
    worst_sens = max(sens.items(), key=lambda kv: kv[1][0])
    lines += ["## PVT grid", "",
              f"{len(good)} of {len(report['corners'])} PVT points finished.", "",
              "### Pin currents (mid control voltage, `VOUT` = 0.3 V + half the range)", "",
              "| code | nominal uA | IBP err % (min / max) | ICP | IBN | ICN |",
              "|---|---|---|---|---|---|"]
    for i in range(8):
        cells = []
        for pin in PINS:
            e = [float(r[6]) for r in pins if r[3] == i and r[4] == pin]
            cells.append(f"{min(e):+.2f} / {max(e):+.2f}")
        lines.append(f"| {i} | {CODES[i]} | " + " | ".join(cells) + " |")
    ratios = []
    for c, v in good:
        for pin in PINS:
            ratios += [(v[f"c{i + 1}_{pin}_a"] / v[f"c{i}_{pin}_a"], i) for i in range(7)]
    lines += ["",
              f"- Worst pin error: {worst_err[0]:+.2f} % (limit ±{ERR_LIMIT} %) at "
              f"{worst_err[1]}, {worst_err[2]} C, {worst_err[3]} V, code {worst_err[4]}, {worst_err[5]}.",
              f"- Worst supply sensitivity: {worst_sens[1][0]:.2f} %/V (limit {SUPPLY_LIMIT}) at code "
              f"{worst_sens[0][0]}, {worst_sens[0][1]}, {worst_sens[1][1]}, {worst_sens[1][2]} C.",
              f"- Non-increasing steps: {len(nonmono)}. Smallest step ratio "
              f"{min(ratios)[0]:.4f} (code {min(ratios)[1]} to {min(ratios)[1] + 1}).", ""]
    if abs(worst_err[0]) > ERR_LIMIT:
        problems.append("pin current error limit missed")
    if worst_sens[1][0] > SUPPLY_LIMIT:
        problems.append("supply sensitivity limit missed")
    if nonmono:
        problems.append("non-monotonic codes")
    lines += ["### Pin voltages over the grid (mid control voltage)", "",
              "| pin | min V | max V |", "|---|---|---|"]
    for pin in PINS:
        vs = [float(r[7]) for r in pins if r[4] == pin]
        lines.append(f"| {pin.upper()} | {min(vs):.3f} | {max(vs):.3f} |")
    lines += ["", "### Charge pump output with this bias (recorded, no limit)", "",
              "Control voltage 0.3 V to `VDD` − 0.4 V, 21 points. Errors are against the code's",
              "nominal. Mismatch is (up − down) / mean; the value with the largest magnitude.", "",
              "| code | up err % mid (min/max over grid) | down err % mid | worst mismatch % full range "
              "| worst mismatch % from 0.9 V | ±10 % window held at every point, V |",
              "|---|---|---|---|---|---|"]
    for i in range(8):
        rows = [r for r in cp if r[3] == i]
        col = lambda n: [float(r[n]) for r in rows]
        lo = [r[12] for r in rows]
        if all(lo):
            # window common to every PVT point, stated against each point's VDD
            low = max(float(x) for x in lo)
            top = max(float(r[2]) - 0.4 - float(r[13]) for r in rows)
            window = f"{low:.2f} to VDD − {0.4 + top:.2f}"
        else:
            window = f"not met at mid on {sum(not x for x in lo)} points"
        lines.append(
            f"| {i} | {min(col(4)):+.2f} / {max(col(4)):+.2f} | {min(col(5)):+.2f} / "
            f"{max(col(5)):+.2f} | {max(col(10), key=abs):+.1f} | {max(col(11), key=abs):+.1f} | {window} |")
    lines.append("")


def analyze_mc(report, out, problems, lines):
    good = finished(report, "mc", problems)
    data = defaultdict(list)
    mm = defaultdict(list)
    rows, nonmono, ratios = [], 0, []
    for c, v in good:
        sample = c["monte_carlo"]["sample_index"]
        t = c["temperature_c"]
        for pin in PINS:
            series = [v[f"c{i}_{pin}_a"] for i in range(8)]
            steps = [b / a for a, b in zip(series, series[1:])]
            ratios += [(r, i, t) for i, r in enumerate(steps)]
            nonmono += sum(r <= 1 for r in steps)
            for i, x in enumerate(series):
                data[(t, i, pin)].append(pct(x, CODES[i] * 1e-6))
                rows.append([t, sample, i, pin, f"{x:.6e}"])
        for i in range(8):
            u, d = v[f"c{i}_up10"], v[f"c{i}_dn10"]
            mm[i].append((u - d) / ((u + d) / 2) * 100)
    write_csv(out / "mc_pins.csv", ["temp_c", "sample", "code", "pin", "current_a"], rows)
    lines += ["## Monte Carlo (device mismatch)", "",
              f"`mos_tt_mismatch` / `res_typ_mismatch`, 3.3 V, {len(good)} of "
              f"{len(report['corners'])} units (100 samples at each of −40, 27, 125 C).",
              "One bias instance per unit is swept through codes 0 to 7, so each step compares",
              "the same devices under one mismatch draw.",
              "Both cascode-bias resistors (`XRN` and `XRP`) use `rppd` with `mm_ok=1`,",
              "which enables local resistor mismatch in `res_typ_mismatch`.", "",
              "| code | pin error %: mean / sigma / worst (all pins and temperatures) | up-down "
              "mismatch at mid: sigma % / worst % |", "|---|---|---|"]
    for i in range(8):
        e = [x for (t, c, p), xs in data.items() if c == i for x in xs]
        lines.append(f"| {i} | {statistics.mean(e):+.2f} / {statistics.stdev(e):.2f} / "
                     f"{max(e, key=abs):+.2f} | {statistics.stdev(mm[i]):.2f} / "
                     f"{max(mm[i], key=abs):+.2f} |")
    small = min(ratios)
    lines += ["", f"- Non-increasing steps: {nonmono} of {len(ratios)}. Smallest step ratio "
              f"{small[0]:.4f} (code {small[1]} to {small[1] + 1}, {small[2]} C).", ""]
    if nonmono:
        problems.append("non-monotonic codes under mismatch")


def analyze_startup(report, out, problems, lines):
    good = finished(report, "startup", problems)
    rows, samples, vout_t0 = [], [], []
    for c, v in good:
        for tag, code in (("a0", 0), ("a7", 7), ("b0", 0), ("b7", 7)):
            vout_t0.append(v[f"{tag}_vout_t0_v"])
            for pin in PINS:
                for t in ("t60", "t100"):
                    x = v[f"{tag}_{pin}_{t}_a"]
                    samples.append((pct(x, CODES[code] * 1e-6), c["process"], c["temperature_c"],
                                    c["supply_v"]["vdd"], tag, pin, t))
                    rows.append([c["process"], c["temperature_c"], c["supply_v"]["vdd"], tag, code,
                                 pin, t, f"{x:.6e}", f"{pct(x, CODES[code] * 1e-6):.3f}"])
    write_csv(out / "startup.csv", ["process", "temp_c", "vdd_v", "case", "code", "pin", "time",
                                    "current_a", "error_pct"], rows)
    bad = [s for s in samples if abs(s[0]) > ERR_LIMIT]
    worst = max(samples, key=lambda s: abs(s[0]))
    t0 = max(vout_t0, key=abs)
    lines += ["## Startup from 0 V", "",
              f"{len(good)} of {len(report['corners'])} PVT points finished. Case `a`: `IREF` follows "
              "the supply (10 us ramp). Case `b`: `IREF` switched on at 30 us.", "",
              f"- Initial condition: the pump output follows the supply from 0 V; largest value at "
              f"the first time step (20 ns) {t0 * 1e3:.1f} mV (limit {VOUT_T0_LIMIT * 1e3:.0f} mV).",
              f"- Samples outside ±{ERR_LIMIT} % at 60 us or 100 us: {len(bad)} of {len(rows)}.",
              f"- Worst: {worst[0]:+.2f} % ({worst[4]}, {worst[5]}, {worst[6]}, {worst[1]}, "
              f"{worst[2]} C, {worst[3]} V).", ""]
    if bad:
        problems.append("startup limit missed")
    if abs(t0) > VOUT_T0_LIMIT:
        problems.append("startup did not begin with the pump output at 0 V")


def main():
    dc, mc, su, out = sys.argv[1:5]
    out = Path(out)
    problems, lines = [], []
    reports = {"dc": load(dc), "mc": load(mc), "startup": load(su)}
    for label, report in reports.items():
        check_grid(report, label, problems)
    if problems:
        print("\n".join(["Incomplete run, nothing written:", *(f"- {p}" for p in problems)]))
        return 1
    out.mkdir(parents=True, exist_ok=True)
    analyze_dc(reports["dc"], out, problems, lines)
    analyze_mc(reports["mc"], out, problems, lines)
    analyze_startup(reports["startup"], out, problems, lines)
    lines += ["## Verdict against DR-001 limits", "",
              *(["All limits met."] if not problems else [f"- {p}" for p in problems[:40]]), ""]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
