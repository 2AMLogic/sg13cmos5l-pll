#!/usr/bin/env python3
"""Turn the `klt sim` reports of the VCO range bench into the record tables.

Usage: analyze.py                 (reads ../reports/*.sim.json.gz)
Writes ../corners/results.csv and ../corners/summary.md. No simulation.
"""
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
NS = range(64, 128)


def load():
    """One row per simulated unit, every unit kept."""
    rows = []
    for path in sorted((BENCH / "reports").glob("*.sim.json.gz")):
        name = path.name.split(".sim.json")[0]
        report = json.loads(gzip.decompress(path.read_bytes()))
        kind, _, arm = name.partition("_")
        arm = arm or kind
        vdd = 3.63 if kind == "conv" else 3.3
        names = json.loads((BENCH / "reports/attr.names.json").read_text()) if kind == "attr" else []
        for c in report["corners"]:
            m = {x["name"]: x.get("value") for x in c["measurements"]}
            p = c["params"]
            row = {"request": name, "kind": kind,
                   "arm": names[p["sel"]] if names else arm, "vdd": p.get("vsup", vdd),
                   "process": c["process"], "temp_c": c["temperature_c"],
                   "vctrl": c["params"]["vc"], "b0": c["params"]["b0on"],
                   "b1": c["params"]["b1on"], "sim_status": c["status"], **m}
            # crossed resistor bundles are their own kind, so they can be told apart
            if "-res" in c["process"]:
                row["kind"] = "cross"
            row["verdict"], row["freq_mhz"] = judge(row, row["vdd"])
            rows.append(row)
    return rows


def judge(row, vdd):
    """('ok', MHz) only for a settled, full-swing oscillation."""
    per, late = row.get("per4_s"), row.get("late4_s")
    if not per or not late:
        return "no-measurement", None
    freq = 4e-6 / late
    if row["vhi_v"] < 0.9 * vdd or row["vlo_v"] > 0.1 * vdd:
        return "partial-swing", freq
    if abs(per / late - 1) > 0.005:
        return "unsettled", freq
    return "ok", freq


def merge(intervals):
    out = []
    for lo, hi in sorted(intervals):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


def intersect(a, b):
    return merge([[max(x, u), min(y, v)] for x, y in a for u, v in b if max(x, u) <= min(y, v)])


def band_intervals(rows):
    """{(process, temp, vdd): {band: (lo, hi)}} plus non-monotonic/failed bands."""
    groups = defaultdict(list)
    for r in rows:
        groups[(r["process"], r["temp_c"], r["vdd"]), f"{r['b1']}{r['b0']}"].append(r)
    table, notes = defaultdict(dict), []
    for (point, band), rs in sorted(groups.items()):
        rs.sort(key=lambda r: r["vctrl"])
        bad = [r for r in rs if r["verdict"] != "ok"]
        if bad:
            notes.append(f"{point} band {band}: " + ", ".join(
                f"VCTRL={r['vctrl']} {r['verdict']}" for r in bad))
            continue  # a band with any failed point offers nothing at that PVT point
        freqs = [r["freq_mhz"] for r in rs]
        if freqs != sorted(freqs):
            notes.append(f"{point} band {band}: frequency not monotonic in VCTRL")
        table[point][band] = (min(freqs), max(freqs))
    return table, notes


PAIRED = {"tt": "typ", "ss": "wcs", "ff": "bcs", "sf": "typ", "fs": "typ"}


def die(process):
    mos, _, res = process.partition("-res")
    return mos, res or PAIRED[mos]


def common(table):
    """The three readings of 'a range every corner supports'."""
    points = list(table)
    everything = [[0.0, 1e9]]

    any_band = everything
    for p in points:  # band may be re-chosen at every PVT point
        any_band = intersect(any_band, merge([list(v) for v in table[p].values()]))

    per_chip = everything
    for process in sorted({die(p[0]) for p in points}):  # one die: MOS and resistor corner
        mine = [p for p in points if die(p[0]) == process]
        options = []  # band fixed for one die, held over temperature and supply
        for band in ("00", "01", "10", "11"):
            one = everything
            for p in mine:
                one = intersect(one, [list(table[p][band])] if band in table[p] else [])
            options += one
        per_chip = intersect(per_chip, merge(options))

    fixed = []
    for band in ("00", "01", "10", "11"):
        one = everything
        for p in points:
            one = intersect(one, [list(table[p][band])] if band in table[p] else [])
        fixed += one
    return {"band code re-chosen at every PVT point": any_band,
            "per frequency, one code per die held over T and VDD": per_chip,
            "per frequency, one code for all dies, T and VDD": merge(fixed)}


def binding(table):
    """The PVT points that set the edges of the any-band common range."""
    top = min(table, key=lambda p: max(v[1] for v in table[p].values()))
    bot = max(table, key=lambda p: min(v[0] for v in table[p].values()))
    return (bot, min(v[0] for v in table[bot].values()),
            top, max(v[1] for v in table[top].values()))


def side_by_side(rows):
    """3.3 V, paired corners: frequency at every VCTRL, three arms per cell."""
    by, vcs = {}, sorted({r["vctrl"] for r in rows if r["kind"] == "main"})
    for r in rows:
        if r["kind"] == "main" and r["vdd"] == 3.3:
            point = (r["process"], r["temp_c"], f"{r['b1']}{r['b0']}")
            by[point, r["arm"], r["vctrl"]] = (
                f"{r['freq_mhz']:.0f}" if r["verdict"] == "ok" else r["verdict"])
    out = ["# Frequency against VCTRL at 3.3 V, MHz", "",
           "Each cell: schematic / ext / asis. Generated by `testbench/analyze.py`; "
           "all supplies and crossed resistor corners are in `results.csv`.", "",
           "| MOS | T/C | band B1B0 | " + " | ".join(f"{v} V" for v in vcs) + " |",
           "|---|---:|---|" + "---:|" * len(vcs)]
    for point in sorted({k[0] for k in by}):
        cells = [" / ".join(by[point, a, v] for a in ("sch", "ext", "asis")) for v in vcs]
        out.append(f"| {point[0]} | {point[1]} | {point[2]} | " + " | ".join(cells) + " |")
    (BENCH / "corners/side-by-side.md").write_text("\n".join(out) + "\n")


def reference(lo, hi):
    """f_ref statements in MHz for output range [lo, hi] and N = 64..127."""
    some = merge([[lo / n, hi / n] for n in NS])
    every = [lo / 64, hi / 127] if lo / 64 <= hi / 127 else None
    return some, every


def fmt(intervals):
    return ", ".join(f"{a:.2f} to {b:.2f}" for a, b in intervals) or "EMPTY"


def main():
    rows = load()
    fields = ["request", "kind", "arm", "vdd", "process", "temp_c", "vctrl", "b1", "b0",
              "sim_status", "verdict", "freq_mhz", "per4_s", "late4_s", "vhi_v", "vlo_v"]
    (BENCH / "corners").mkdir(exist_ok=True)
    with open(BENCH / "corners/results.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    side_by_side(rows)
    out = ["# VCO range: computed summary", "", "Generated by `testbench/analyze.py`. MHz.", ""]
    counts = defaultdict(int)
    for r in rows:
        counts[r["kind"], r["arm"], r["verdict"]] += 1
    out += ["## Units run", "", "| kind | arm | verdict | units |", "|---|---|---|---:|"]
    out += [f"| {k} | {a} | {v} | {n} |" for (k, a, v), n in sorted(counts.items())]

    grid = [r for r in rows if r["kind"] in ("main", "cross", "fill")]
    ranges = {}
    for label, arms, supplies in (
            ("sch", ["sch"], None), ("ext", ["ext"], None), ("asis", ["asis"], None),
            ("sch, 3.3 V only", ["sch"], [3.3]), ("ext, 3.3 V only", ["ext"], [3.3]),
            ("asis, 3.3 V only", ["asis"], [3.3]),
            ("ext, 2.97 and 3.3 V", ["ext"], [2.97, 3.3]),
            ("asis, 2.97 and 3.3 V", ["asis"], [2.97, 3.3])):
        sel = [r for r in grid if r["arm"] in arms and (not supplies or r["vdd"] in supplies)]
        if not sel:
            continue
        table, notes = band_intervals(sel)
        ranges[label] = common(table)
        bot, lo, top, hi = binding(table)
        out += ["", f"## {label}", "", f"PVT points: {len(table)}.",
                f"Highest band-bottom: {lo:.1f} at {bot}. Lowest band-top: {hi:.1f} at {top}.", ""]
        out += [f"- {k}: **{fmt(v)}**" for k, v in ranges[label].items()]
        out += [f"- excluded or flagged: {n}" for n in notes]

    out += ["", "## Range holding under both extraction readings", "",
            "Intersection of the `ext` and `asis` common ranges, and the reference range for it.", ""]
    for suffix in ("", ", 3.3 V only", ", 2.97 and 3.3 V"):
        if "ext" + suffix not in ranges:
            continue
        out.append(f"### {suffix.strip(', ') or '2.97, 3.3 and 3.63 V'}")
        out.append("")
        for key in ranges["ext" + suffix]:
            both = intersect(ranges["ext" + suffix][key], ranges["asis" + suffix][key])
            out.append(f"- {key}: output **{fmt(both)}**")
            for lo, hi in both:
                some, every = reference(lo, hi)
                out.append(f"  - f_ref with *some* N in 64..127: {fmt(some)}")
                out.append(f"  - f_ref with *every* N in 64..127: {fmt([every]) if every else 'EMPTY'}")
        out.append("")

    out += ["## Envelope over all corners (3.3 V grid, not a supported range)", "",
            "| arm | lowest | highest |", "|---|---:|---:|"]
    for arm in ("sch", "ext", "asis"):
        f = [r["freq_mhz"] for r in grid if r["arm"] == arm and r["vdd"] == 3.3 and r["verdict"] == "ok"]
        if f:
            out.append(f"| {arm} | {min(f):.1f} | {max(f):.1f} |")

    by = {(r["kind"], r["arm"], r["vdd"], r["process"], r["temp_c"], r["vctrl"], r["b1"], r["b0"]): r
          for r in grid}
    out += ["", "## Extracted / schematic frequency, matched points", "",
            "| arm | points | min | mean | max |", "|---|---:|---:|---:|---:|"]
    for arm in ("ext", "asis"):
        ratio = [r["freq_mhz"] / by[(k[0], "sch") + k[2:]]["freq_mhz"] for k, r in by.items()
                 if k[1] == arm and r["freq_mhz"] and by.get((k[0], "sch") + k[2:], {}).get("freq_mhz")]
        if ratio:
            out.append(f"| {arm} | {len(ratio)} | {min(ratio):.3f} | "
                       f"{sum(ratio) / len(ratio):.3f} | {max(ratio):.3f} |")

    attr = [r for r in rows if r["kind"] == "attr"]
    vcs = sorted({r["vctrl"] for r in attr})
    out += ["", "## Attribution: period in ns (tt, 27 C, 3.3 V, band 00)", "",
            "| netlist | " + " | ".join(f"VCTRL {v}" for v in vcs) + " |",
            "|---|" + "---:|" * len(vcs)]
    for arm in sorted({r["arm"] for r in attr}):
        cell = {r["vctrl"]: r for r in attr if r["arm"] == arm}
        out.append(f"| {arm} | " + " | ".join(
            f"{1e3 / cell[v]['freq_mhz']:.4f}" + ("" if cell[v]["verdict"] == "ok" else f" ({cell[v]['verdict']})")
            if v in cell and cell[v]["freq_mhz"] else "—" for v in vcs) + " |")

    out += ["", "## Timestep convergence (ff, -40 C, 3.63 V, band 11, VCTRL 2.7)", "",
            "| request | MHz |", "|---|---:|"]
    out += [f"| {r['request']} | {r['freq_mhz']:.2f} |" for r in rows if r["kind"] == "conv" and r["freq_mhz"]]
    (BENCH / "corners/summary.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
