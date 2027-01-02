#!/usr/bin/env python3
"""Archive one startup request's attempt, or re-grade its archived report and waveforms.

    python3 startup_result.py <new record dir> --collect <workdir>
    python3 startup_result.py <record dir>
    python3 startup_result.py --table <directory of record dirs>

Each unit of the request gets one of `locked`, `not_locked` or `no_verdict`.
A unit that errored, stopped short, or lacks a vector or an edge series is
`no_verdict`, never one of the others. A graded unit also says whether the PLL
started (`start`): `failed_to_start` means no repeated clock, a clock that
stopped, or a VCO bias still at its off point at the end. Bias, clock and lock
are also reported each on its own: `vco_reference` (`conducting`, `off` or
`indeterminate`), `clock` and `verdict`.
"""
import argparse
import gzip
import json
import math
import shutil
from pathlib import Path

import lock
from startup import BIAS, FREF, RAILS, VECTORS, write_json

TAIL_S = 2e-6
BIN_S = 250e-9
DIGITS = 5  # significant digits kept in an archived waveform sample
SETTLE_V = 0.1
# The VCO's self-biased reference, from the drop across its resistor (`n2s`)
# over the tail: off below 1 mV throughout, conducting above 0.1 V throughout.
REFERENCE_OFF_V, REFERENCE_ON_V = 1e-3, 0.1
SETTLE_NODES = ("iref", "xpll.xbias.vg", "xpll.ibp", "xpll.icp", "xpll.ibn", "xpll.icn",
                BIAS + ".vb1", BIAS + ".vb2", "xpll.xvco.vbp", "xpll.xvco.vbn", "xpll.vctrl")


def no_verdict(reason):
    return {"verdict": "no_verdict", "reason": reason}


def find_row(report, case, unit):
    """The report row of one unit, or the reason there is none."""
    def same(row):
        params = row.get("params") or {}
        try:
            return all(float(params[key]) == value for key, value in unit["params"].items())
        except (KeyError, TypeError, ValueError):
            return False

    if report.get("error"):
        return None, report["error"].get("message", "klt error")
    rows = [row for row in report.get("corners") or [] if same(row)]
    if len(rows) != 1:
        return None, f"expected one report row for the unit, got {len(rows)}"
    return rows[0], None


def edge_series(row, stop):
    """{name: rising-edge times}, or the reason a series is unusable."""
    measures = {m["name"]: m for m in row.get("measurements") or []}
    times = {}
    for name in ("t_ref", "t_fb", "t_clk", "t_lock"):
        m = measures.get(name, {})
        series = m.get("crossings") or {}
        edges = series.get("times")
        if (m.get("status") != "pass" or series.get("truncated") is not False
                or not isinstance(edges, list) or m.get("value") != len(edges)):
            return None, f"missing, incomplete or truncated {name}"
        if (any(not 0 <= t <= stop + 1e-12 for t in edges)
                or any(b <= a for a, b in zip(edges, edges[1:]))):
            return None, f"invalid {name} timestamps"
        times[name] = edges
    return times, None


def binned_frequency(edges, stop):
    """Mean rising-edge rate in each BIN_S of the window (Hz), None without two edges."""
    out = []
    for i in range(round(stop / BIN_S)):
        window = [t for t in edges if i * BIN_S <= t < (i + 1) * BIN_S]
        out.append((len(window) - 1) / (window[-1] - window[0]) if len(window) > 1 else None)
    return out


def sampled(points, index, stop):
    """The vector at the end of each BIN_S (nearest archived sample)."""
    out, j = [], 0
    for i in range(1, round(stop / BIN_S) + 1):
        while j + 1 < len(points) and points[j + 1][0] <= i * BIN_S + 1e-12:
            j += 1
        out.append(points[j][index])
    return out


def settled_at(points, index, tail, tolerance=SETTLE_V):
    """The time from which the vector stays within `tolerance` of its mean over
    the tail: 0.0 if it never left, None if it is still outside during the tail."""
    rows = [p[index] for p in points if p[0] >= tail]
    mean = sum(rows) / len(rows)
    last = max((i for i, p in enumerate(points) if abs(p[index] - mean) > tolerance), default=-1)
    if last < 0:
        return 0.0
    if points[last][0] >= tail or last + 1 >= len(points):
        return None
    return points[last + 1][0]


def grade(case, unit, report, wave, require_batch=True):
    """Verdict and observations of one unit."""
    row, reason = find_row(report, case, unit)
    if row is None:
        return no_verdict(reason)
    if require_batch and report.get("environment", {}).get("backend", {}).get("resolved") != "batch":
        return no_verdict("missing batch provenance")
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
    step = case["maxstep_ps"] * 1e-12
    if not points or not 0 <= points[0][0] <= step or abs(points[-1][0] - stop) > 1e-12:
        return no_verdict("waveform does not cover the acquisition window")
    if any(len(p) != len(cols) or not all(map(math.isfinite, p)) for p in points):
        return no_verdict("invalid waveform sample")
    gap = case["waveform_decimate"] * step + 1e-12
    if any(not 0 < b[0] - a[0] <= gap for a, b in zip(points, points[1:])):
        return no_verdict("invalid time sequence or gap in the archived waveform")
    vdd = case["vdd_v"]
    initial = vdd if unit["supplies_up"] else 0
    for name in RAILS:
        index = cols[f"v({name})"]
        if abs(points[0][index] - initial) > 1e-3 or abs(points[-1][index] - vdd) > 1e-3:
            return no_verdict(f"{name} did not cover the specified supply endpoints")
    times, reason = edge_series(row, stop)
    if times is None:
        return no_verdict(reason)

    # Both units of a pair are graded from the same instant: supplies at the
    # endpoint (as scheduled for the ramped unit) and the reference running.
    ramp_end = unit["ramp_end_ns"] * 1e-9
    ready = max(unit["ref_start_ns"] * 1e-9, ramp_end)
    ref = [t for t in times["t_ref"] if t >= ready]
    fb = [t for t in times["t_fb"] if t >= ready]
    if (len(ref) <= lock.HOLD_N or stop - ref[-1] > 1.5 / FREF or
            any(abs((b - a) * FREF - 1) > lock.DF_LIMIT for a, b in zip(ref, ref[1:]))):
        return no_verdict("insufficient or irregular reference after supplies and REF are up")

    def col(node):
        return cols[f"v({node})"]

    clk = times["t_clk"]
    tail = stop - TAIL_S
    tail_rows = [p for p in points if p[0] >= tail]
    rail, vb1, vb2, n2s = (col(n) for n in ("vdd_vco", BIAS + ".vb1", BIAS + ".vb2", BIAS + ".n2s"))
    bias_off = all(abs(p[rail] - p[vb1]) < 0.05 and abs(p[vb2]) < 0.05
                   and abs(p[n2s]) < 0.001 for p in tail_rows)
    # Read on its own, and not part of `start`: the XRSTART control oscillates
    # with this reference off and `vb1`, `vb2` 0.3 V from the rails (RECORD-006).
    drop = [p[n2s] for p in tail_rows]
    reference = ("off" if max(map(abs, drop)) < REFERENCE_OFF_V else
                 "conducting" if min(drop) > REFERENCE_ON_V else "indeterminate")
    powered = [t for t in clk if t >= ramp_end]
    if len(powered) < 2:
        clock = "no_repeated_clk"
    elif powered[-1] < stop - 1 / FREF:
        clock = "clk_stopped"
    else:
        clock = "oscillating"
    started = clock == "oscillating" and not bias_off
    end = points[-1]
    iref = cols["i(viref)"]
    result = {
        "start": "started" if started else "failed_to_start",
        "clock": clock, "vco_bias_at_off_point_tail": bias_off,
        "vco_reference": reference, "tail_vco_reference_drop_v": [min(drop), max(drop)],
        "ready_s": ready,
        "clk_rises": len(clk), "clk_rises_after_ramp": len(powered),
        "first_clk_edge_s": clk[0] if clk else None,
        "first_fb_edge_s": times["t_fb"][0] if times["t_fb"] else None,
        "tail_clk_hz": lock.frequency(clk, tail), "tail_fb_hz": lock.frequency(fb, tail),
        "tail_iref_ua": 1e6 * sum(p[iref] for p in tail_rows) / len(tail_rows),
        "tail_vctrl_v": [f(p[col("xpll.vctrl")] for p in tail_rows) for f in (min, max)],
        "end_v": {node: end[col(node)] for node in (
            "xpll.vctrl", "iref", "xpll.ibp", "xpll.icp", "xpll.ibn", "xpll.icn",
            BIAS + ".vb1", BIAS + ".vb2", BIAS + ".n2s", "xpll.xvco.vbp", "xpll.xvco.vbn", "lock")},
        # last time each node was more than SETTLE_V from its mean of the last 2 µs
        "within_100mv_from_s": {node: settled_at(points, col(node), tail)
                                for node in SETTLE_NODES},
        "iref_first_99pct_s": next((p[0] for p in points if p[iref] >= 0.99e-5), None),
        "lock_flag_rising_edges_s": times["t_lock"],
        "bin_s": BIN_S,
        "clk_hz_by_bin": binned_frequency(clk, stop),
        "vctrl_v_at_bin_end": sampled(points, col("xpll.vctrl"), stop),
        "vdd_vco_v_at_bin_end": sampled(points, rail, stop),
    }
    if not started or len(fb) < 2:
        return {**result, "verdict": "not_locked",
                "reason": ("fewer than two feedback edges" if started else
                           "VCO bias at its off point" if clock == "oscillating" else clock)}
    graded = lock.grade(ref, fb, stop, FREF)
    if graded.get("settled_at_s") is not None:
        graded["lock_time_after_ready_s"] = graded["settled_at_s"] - ready
    return {**result, **graded}


def read_gz(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def regrade(record, require_batch=True):
    """{unit name: verdict} for an archived attempt."""
    try:
        case = json.loads((record / "case.json").read_text())
    except (OSError, ValueError) as exc:
        return {"?": no_verdict(str(exc))}
    try:
        report = read_gz(record / "report.json.gz")
    except (OSError, EOFError, ValueError) as exc:
        return {unit["name"]: no_verdict(f"no report: {exc}") for unit in case["units"]}
    out = {}
    for unit in case["units"]:
        wave = record / f'{unit["name"]}.waveform.json.gz'
        try:
            out[unit["name"]] = grade(case, unit, report,
                                      read_gz(wave) if wave.is_file() else None, require_batch)
        except (OSError, EOFError, ValueError, KeyError, IndexError, TypeError) as exc:
            out[unit["name"]] = no_verdict(str(exc))
    return out


def archive_waveform(path, dest):
    """Keep klt's `variables` and `points`; round samples (not time) to DIGITS."""
    wave = json.loads(path.read_text())
    slim = {"variables": wave["variables"], "significant_digits": DIGITS,
            "points": [[p[0], *(float(f"{v:.{DIGITS}g}") for v in p[1:])]
                       for p in wave["points"]]}
    with dest.open("xb") as out:
        with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as zipped:
            zipped.write(json.dumps(slim, separators=(",", ":")).encode())


def portable(text, work):
    """Drop this host's build directory from paths: artifact paths become relative
    to the attempt's output directory (as `klt sim --portable-paths` writes them)
    and the others to the attempt itself. Nothing else is changed."""
    root = str(work.resolve()) + "/"
    return text.replace(root + "out/", "").replace(root, "")


def collect(work, record, require_batch=True):
    case = json.loads((work / "case.json").read_text())
    record.mkdir(parents=True, exist_ok=False)
    names = ["case.json", "tb.sp", "request.json", "klt.log", "klt.exit"]
    if case.get("fault"):
        names.append("vco.spice")  # the build copy with the injected fault
    for name in names:
        if (work / name).exists():
            shutil.copyfile(work / name, record / name)
    log = record / "klt.log"
    if log.exists():
        log.write_text(portable(log.read_text(), work))
    report = work / "out" / "report.json"
    if not report.is_file():
        report = work / "stdout.json"  # `klt sim --format json` prints the same report
    if report.is_file() and report.stat().st_size:
        text = portable(report.read_text(), work)
        with (record / "report.json.gz").open("xb") as out:
            with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as zipped:
                zipped.write(text.encode())
        try:
            data = json.loads(text)
        except ValueError:
            data = {}
        for unit in case["units"]:
            row, _ = find_row(data, case, unit)
            wave = ((row or {}).get("artifacts") or {}).get("waveform")
            if wave and not Path(wave).is_absolute():
                wave = work / "out" / wave
            if wave and Path(wave).is_file():
                try:
                    archive_waveform(Path(wave), record / f'{unit["name"]}.waveform.json.gz')
                except (ValueError, KeyError, IndexError, TypeError):
                    pass  # an unreadable waveform leaves the unit without a verdict
    result = regrade(record, require_batch)
    write_json(record / "verdicts.json", result)
    return result


def table(records):
    """Markdown rows of every unit under a directory of attempts, re-graded."""
    def num(value, scale=1.0, digits=3):
        return "none" if value is None else f"{value * scale:.{digits}f}"

    lines = ["| Unit | Attempt | Verdict | Start | First `CLK` rise (µs) | In limits from (µs) "
             "| After ready (µs) | `CLK`, last 2 µs (MHz) | `VCTRL`, last 2 µs (V) "
             "| Last 20: max \\|phase\\| / T_ref | `vb1` / `vb2` / `VBP` / `VBN` at end (V) "
             "| `IREF` (µA) |", "|" + "---|" * 12]
    for record in sorted(p.parent for p in Path(records).glob("*/case.json")):
        for name, v in regrade(record).items():
            if v["verdict"] == "no_verdict":
                # one table cell: the first line of the reason, shortened
                reason = v["reason"].splitlines()[0].replace("|", "/")
                reason = reason if len(reason) <= 160 else reason[:157] + "..."
                lines.append(f"| `{name}` | `{record.name}` | **no verdict** | {reason} "
                             + "| " * 8 + "|")
                continue
            end = v["end_v"]
            bias = " / ".join(f"{end[n]:.3f}" for n in (
                BIAS + ".vb1", BIAS + ".vb2", "xpll.xvco.vbp", "xpll.xvco.vbn"))
            phase = v.get("final20_max_abs_phase_frac")
            lines.append(
                f"| `{name}` | `{record.name}` | **{v['verdict'].replace('_', ' ')}** "
                f"| {v['start'].replace('_', ' ')} ({v['clock']}; VCO reference "
                f"{v['vco_reference']}) "
                f"| {num(v['first_clk_edge_s'], 1e6)} | {num(v.get('settled_at_s'), 1e6)} "
                f"| {num(v.get('lock_time_after_ready_s'), 1e6)} | {num(v['tail_clk_hz'], 1e-6, 2)} "
                f"| {v['tail_vctrl_v'][0]:.3f} to {v['tail_vctrl_v'][1]:.3f} "
                f"| {'n/a' if phase is None else f'{100 * phase:.2f} %'} | {bias} "
                f"| {v['tail_iref_ua']:.3f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("record", type=Path)
    parser.add_argument("--collect", metavar="WORK", type=Path)
    parser.add_argument("--table", action="store_true",
                        help="RECORD is a directory of attempts; print one row per unit")
    parser.add_argument("--local-ok", action="store_true",
                        help="grade a report without batch provenance (debug probes only)")
    args = parser.parse_args()
    if args.table:
        print(table(args.record))
        raise SystemExit(0)
    result = (collect(args.collect, args.record, not args.local_ok) if args.collect
              else regrade(args.record, not args.local_ok))
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if any(v["verdict"] == "no_verdict" for v in result.values()) else 0)
