#!/usr/bin/env python3
"""Archive one startup attempt, or re-grade its archived report and waveforms."""
import argparse
import gzip
import json
import math
import shutil
from pathlib import Path

import lock
from startup import BIAS, RAILS, VECTORS, write_json


def no_verdict(reason):
    return {"verdict": "no_verdict", "reason": reason}


def grade(case, report, wave, exit_code):
    rows = report.get("corners") or []
    if report.get("error"):
        return no_verdict(report["error"].get("message", "klt error"))
    if exit_code:
        return no_verdict(f"klt exited {exit_code}")
    if len(rows) != 1:
        return no_verdict(f"expected one corner, got {len(rows)}")
    if report.get("environment", {}).get("backend", {}).get("resolved") != "batch":
        return no_verdict("missing batch provenance")
    row = rows[0]
    if row.get("status") != "pass":
        return no_verdict(f"klt status {row.get('status')!r}: {row.get('diagnostics')}")
    if (row.get("process"), row.get("temperature_c")) != (case["mos"], case["temp_c"]):
        return no_verdict("corner does not match the case")
    if not wave:
        return no_verdict("missing waveform")
    points = wave["points"]
    cols = {var["name"]: var["index"] for var in wave["variables"]}
    if cols.get("time") != 0 or not set(VECTORS).issubset(cols):
        return no_verdict("missing time or voltage/current vectors")
    stop = case["stop_ns"] * 1e-9
    if not points or not 0 <= points[0][0] <= 50e-12 or abs(points[-1][0] - stop) > 1e-12:
        return no_verdict("waveform does not cover the acquisition window")
    if any(len(p) != len(cols) or not all(map(math.isfinite, p)) for p in points):
        return no_verdict("invalid waveform sample")
    if any(not 0 < b[0] - a[0] <= 201e-12 for a, b in zip(points, points[1:])):
        return no_verdict("invalid time sequence or gap in the 200 ps waveform")
    initial = case["vdd_v"] if case["supplies_up"] else 0
    for name in RAILS:
        index = cols[f"v({name})"]
        if abs(points[0][index] - initial) > 1e-3 or abs(points[-1][index] - case["vdd_v"]) > 1e-3:
            return no_verdict(f"{name} did not cover the specified supply endpoints")

    times = {}
    measures = {m["name"]: m for m in row["measurements"]}
    for name in ("t_ref", "t_fb", "t_clk"):
        m = measures.get(name, {})
        series = m.get("crossings") or {}
        edges = series.get("times")
        if (m.get("status") != "pass" or series.get("truncated") is not False
                or not isinstance(edges, list) or m.get("value") != len(edges)):
            return no_verdict(f"missing, incomplete or truncated {name}")
        if (any(not 0 <= t <= stop + 1e-12 for t in edges)
                or any(b <= a for a, b in zip(edges, edges[1:]))):
            return no_verdict(f"invalid {name} timestamps")
        times[name] = edges

    ready_ns = max(case["ref_start_ns"], case["ramp_end_ns"])
    ref = [t for t in times["t_ref"] if t >= ready_ns * 1e-9]
    fb = [t for t in times["t_fb"] if t >= ready_ns * 1e-9]
    if (len(ref) <= lock.HOLD_N or stop - ref[-1] > 1.5 / lock.FREF or
            any(abs((b - a) * lock.FREF - 1) > lock.DF_LIMIT for a, b in zip(ref, ref[1:]))):
        return no_verdict("insufficient or irregular reference after supplies and REF are up")

    clk = times["t_clk"]
    tail = stop - 2e-6
    tail_rows = [p for p in points if p[0] >= tail]
    vdd, vb1, vb2, n2s = (cols[f"v({n})"] for n in
                           ("vdd_vco", BIAS + ".vb1", BIAS + ".vb2", BIAS + ".n2s"))
    bias_off = all(abs(p[vdd] - p[vb1]) < 0.05 and abs(p[vb2]) < 0.05
                   and abs(p[n2s]) < 0.001 for p in tail_rows)
    powered = [t for t in clk if t >= case["ramp_end_ns"] * 1e-9]
    if len(powered) < 2:
        clock = "no_repeated_clk"
    elif powered[-1] < stop - 1 / lock.FREF:
        clock = "clk_stopped"
    else:
        clock = "oscillating"
    result = {"clock": clock, "bias_near_off_point_tail": bias_off,
              "vctrl_end_v": points[-1][cols["v(xpll.vctrl)"]],
              "clk_rises": len(clk), "clk_rises_after_ramp": len(powered),
              "first_clk_edge_s": clk[0] if clk else None,
              "tail_clk_hz": lock.frequency(clk, tail), "tail_fb_hz": lock.frequency(fb, tail)}
    if clock != "oscillating" or len(fb) < 2:
        return {**result, "verdict": "not_locked",
                "reason": clock if clock != "oscillating" else "fewer than two feedback edges"}
    return {**result, **lock.grade(ref, fb, stop)}


def read_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def regrade(record):
    try:
        case = json.loads((record / "case.json").read_text())
        report = read_gz(record / "report.json.gz")
        wave = record / "waveform.json.gz"
        return grade(case, report, read_gz(wave) if wave.is_file() else None,
                     int((record / "klt.exit").read_text()))
    except (OSError, EOFError, ValueError, KeyError, IndexError, TypeError) as exc:
        return no_verdict(str(exc))


def archive(path, dest):
    with path.open("rb") as src, dest.open("xb") as out:
        with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as zipped:
            shutil.copyfileobj(src, zipped)


def collect(work, record):
    record.mkdir(parents=True, exist_ok=False)
    for name in ("case.json", "tb.sp", "request.json", "klt.log", "klt.exit"):
        if (work / name).exists():
            shutil.copyfile(work / name, record / name)
    out = work / "out"
    # Each request is one corner and each attempt has a fresh output directory.
    report = out / "report.json"
    if report.is_file():
        archive(report, record / "report.json.gz")
    waves = list(out.rglob("waveform.raw.json"))
    if len(waves) == 1:
        archive(waves[0], record / "waveform.json.gz")
    result = regrade(record)
    write_json(record / "verdict.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("--collect", metavar="WORK", type=Path)
    args = parser.parse_args()
    result = collect(args.collect, args.record) if args.collect else regrade(args.record)
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if result["verdict"] == "no_verdict" else 0)
