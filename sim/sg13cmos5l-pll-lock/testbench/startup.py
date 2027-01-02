#!/usr/bin/env python3
"""Generate one whole-PLL zero-supply start request for klt sim (issue #32).

    python3 startup.py <new workdir> <request name>   (needs PDK_ROOT)

One request is one deck, one process corner, one temperature and one unit: a
simulated run, which is one fleet job. The unit sets three deck parameters: the
ramp time, whether the reference starts after the ramp, and `up` (1 = supplies
at 3.3 V from time zero).
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import gen
from gen import BLOCKS, LOCAL_NETLISTS, PINNED_NETLISTS, ROOT, VDD
from harness import reuse

# RECORD-002's comparison point: 9.375 MHz, N = 64, band 00, trim code 3.
POINT = gen.RUNS["trim-code3"]
FREF, DIVIDE, CODE = POINT["fref"], POINT["n"], POINT["code"]
IREF_UA = 10
COMPLIANCE_V = 0.3
# Start the ramp while an already-running reference would be high.
RAMP_START_NS = 250
RAMP_NS = {"fast": 50, "slow": 2000}
REF_GAP_NS = 250
STOP_NS = 10000
MAXSTEP_PS = 100
DECIMATE = 20
# The only fleet profile for this PDK stops a job at 3600 s (klayout-tools#12107).
# One thread took 2967 s of that for 10 µs. Four threads is the setting of
# RECORD-002, and a job holds one unit, as in the lock bench (gen.py): three
# 10 µs starts sharing a job took 1.5 times as long as one alone, and a job
# killed at the ceiling loses every unit in it.
JOB_CEILING_S, UNITS_PER_JOB = gen.JOB_CEILING_S, gen.UNITS_PER_JOB
THREADS = 4
RAILS = ("vdd_pfd", "vdd_cp", "vdd_bias", "vdd_vco", "vdd_div", "vdd_ld")
PINS = ("xpll.ibp", "xpll.icp", "xpll.ibn", "xpll.icn")
VCO = "xpll.xvco"
BIAS = VCO + ".xbias"
NODES = (*RAILS, "refdrive", "ref", "iref", *PINS, "xpll.xbias.vg",
         BIAS + ".vb1", BIAS + ".vb2", BIAS + ".n2s", VCO + ".vbp", VCO + ".vbn",
         VCO + ".ring1", "xpll.vctrl", "xpll.up", "xpll.dn", "clk", "xpll.fb", "lock")
VECTORS = [f"v({n})" for n in NODES] + ["i(viref)"]
# MOS corner -> (resistor corner, temperature). Capacitors are cap_typ throughout.
CORNERS = {"tt": ("typ", 27), "ss": ("wcs", -40), "ff": ("bcs", 125)}


def _request(mos, *units, fault=None, stop_ns=STOP_NS, presets=False):
    return dict(mos=mos, units=units, fault=fault, stop_ns=stop_ns, presets=presets)


# A unit is (ramp, reference order, up); `up` = 1 holds the supplies at 3.3 V.
# The first `tt_slow` attempt was one request of two units. It is two requests
# now, so that neither 12 µs run shares its job.
# The slow-ramp units get a longer window: after the fast ramp the loop was
# inside the limits only 5.2 µs after the supply, and it must hold for 20 cycles.
# A supplies-up comparison carries RECORD-002's presets, because ngspice finds
# no DC operating point of the powered PLL without them (first attempt of
# `tt_fast_early`). It is a separate deck: no ramped deck has a preset.
REQUESTS = {
    "tt_fast_early": _request("tt", ("fast", "early", 0)),
    "tt_fast_late": _request("tt", ("fast", "late", 0)),
    "tt_slow_early": _request("tt", ("slow", "early", 0), stop_ns=12000),
    "tt_slow_late": _request("tt", ("slow", "late", 0), stop_ns=12000),
    "ss_slow_late": _request("ss", ("slow", "late", 0), stop_ns=13000),
    "ff_fast_early": _request("ff", ("fast", "early", 0)),
    "xrstart_open": _request("tt", ("fast", "early", 0), fault="xrstart_open"),
    "ring_open": _request("tt", ("fast", "early", 0), fault="ring_open"),
    "ss_slow_late_up": _request("ss", ("slow", "late", 1), presets=True),
    "ff_fast_early_up": _request("ff", ("fast", "early", 1), presets=True),
}


def unit(prefix, ramp, order, up):
    """One simulated run: its deck parameters and the times the grader uses."""
    end = RAMP_START_NS + RAMP_NS[ramp]
    late = int(order == "late")
    return dict(name=f"{prefix}_{ramp}_{order}" + ("_up" if up else ""), ramp=ramp, order=order,
                params={"ramp_ns": RAMP_NS[ramp], "late": late, "up": up},
                supplies_up=bool(up), ramp_start_ns=RAMP_START_NS, ramp_end_ns=end,
                ref_start_ns=late * (end + REF_GAP_NS))


def settings(name):
    spec = REQUESTS[name]
    mos, fault = spec["mos"], spec["fault"]
    res, temp = CORNERS[mos]
    return dict(name=name, mos=mos, res=res, cap="typ", temp_c=temp, vdd_v=VDD,
                fref_hz=FREF, divide=DIVIDE, trim_code=CODE, stop_ns=spec["stop_ns"],
                maxstep_ps=MAXSTEP_PS, waveform_decimate=DECIMATE, fault=fault,
                presets=spec["presets"], units=[unit(fault or mos, *u) for u in spec["units"]])


def param_lists(case):
    """klt zips `corners.params` by index: element i of each list is unit i."""
    return {key: [u["params"][key] for u in case["units"]]
            for key in ("ramp_ns", "late", "up")}


def bench(case):
    first = case["units"][0]["params"]
    period = 1 / FREF
    lines = [
        "* Whole schematic PLL with bias_trim: start from zero supply, or the "
        "supplies-up comparison (up=1)",
        f'.param ramp_ns={first["ramp_ns"]} late={first["late"]} up={first["up"]}',
        f".param t_start={RAMP_START_NS}e-9",
        ".param t_end={t_start+ramp_ns*1e-9}",
        f".param t_ref={{late*(t_end+{REF_GAP_NS}e-9)}}",
        *[f".include {b}.spice" for b in BLOCKS],
        *[f".include {name}" for name in LOCAL_NETLISTS],
        ".global sub!", "Vsub sub! 0 0",
        "* six ideal supplies, ramped together; up=1 holds them at the endpoint",
        *[f"V{n} {n} 0 pwl(0 {{up*{VDD}}} {{t_start}} {{up*{VDD}}} {{t_end}} {VDD})"
          for n in RAILS],
        "* REF: a 0-to-1 generator times the instantaneous PFD supply",
        f"Vdrive refdrive 0 pulse(0 1 {{t_ref}} 100p 100p {0.5 * period - 100e-12:.12g} "
        f"{period:.12g})",
        "Bref ref 0 v=v(refdrive)*v(vdd_pfd)",
        "* band 00 and the divider program are low; high trim bits follow VDD_BIAS",
        "Vb0 b0 0 0", "Vb1 b1 0 0",
    ]
    for i in range(6):
        high = (DIVIDE - 64) >> i & 1
        lines.append(f"Bp{i} p{i} 0 v=v(vdd_div)" if high else f"Vp{i} p{i} 0 0")
    for i in range(3):
        high = CODE >> i & 1
        lines.append(f"Bt{i} t{i} 0 v=v(vdd_bias)" if high else f"Vt{i} t{i} 0 0")
    lines += [
        f"* external reference: {IREF_UA} uA from VDD_BIAS into IREF, rolled off linearly",
        f"* below {COMPLIANCE_V} V of headroom (the law of sim/sg13cmos5l-bias-trim, DR-001)",
        f"Biref vdd_bias irefx i={IREF_UA}u*min(1,max(0,(v(vdd_bias)-v(iref))/{COMPLIANCE_V}))",
        "Viref irefx iref 0",
        "Xpll ref p0 p1 p2 p3 p4 p5 b0 b1 t2 t1 t0 iref clk lock",
        "+ vdd_pfd vdd_cp vdd_bias vdd_vco vdd_div vdd_ld 0 0 pll_top",
    ]
    if case["presets"]:
        warm = gen.STARTS["warm"]
        lines += ["* supplies-up comparison only: the presets of RECORD-002's operating-point start",
                  f".ic v(xpll.vctrl)={warm} v(xpll.xlf.nz)={warm}",
                  ".ic v(xpll.xvco.ring1)=0.5"]
        lines += [f".ic v(xpll.xdiv.{f}.m)=0 v(xpll.xdiv.{f}.s)=0" for f in gen.FLOPS]
    return "\n".join(lines) + "\n"


def control_vco(text, fault):
    if not fault:
        return text
    # Only a generated build input changes. Fail closed on pin drift.
    start = "XRSTART VDD vb2 VSS rhigh w=0.5u l=8u m=1 b=0\n"
    stage = "XS1 ring5 VBP VBN ring1 VDD_VCO GND_VCO vco_stage\n"
    if text.count(start) != 1:
        raise ValueError("expected one pinned XRSTART card")
    text = text.replace(start, "")
    if fault == "ring_open":
        if text.count(stage) != 1:
            raise ValueError("expected one pinned ring-stage feedback connection")
        text = text.replace(stage, stage.replace("ring5", "GND_VCO"))
    return text


def request(case):
    req = gen.request("tb.sp", ["warm"])  # models, OSDI preload and staging as in the lock bench
    base = "libs.tech/ngspice/models/"
    req["netlist_source"] = "schematic"
    req["corners"] = {
        "process": [{"name": case["mos"], "sections": [
            "mos_" + case["mos"],
            {"lib": base + "cornerRES.lib", "section": "res_" + case["res"]},
            {"lib": base + "cornerCAP.lib", "section": "cap_" + case["cap"]}]}],
        "temperature_c": [case["temp_c"]],
        "params": param_lists(case)}
    step = f'{case["maxstep_ps"]}p'
    req["analysis"] = {"kind": "tran", "args": f'{step} {case["stop_ns"]}n 0 {step}'}
    req["measurements"] = [
        {"name": name, "unit": None, "crossings": {
            "signal": signal, "edge": "rise", "level": VDD / 2, "max": maximum}}
        for name, signal, maximum in (("t_ref", "v(ref)", 500), ("t_fb", "v(xpll.fb)", 2000),
                                      ("t_clk", "v(clk)", 20000), ("t_lock", "v(lock)", 1000))]
    req["options"].update(
        ngspice_init=["set numdgt=12", f"set num_threads={THREADS}"], save_vectors=VECTORS,
        waveforms=True, keep_artifacts=True, waveform_decimate=case["waveform_decimate"],
        waveform_max_bytes=512 * 1024 * 1024, timeout_s=JOB_CEILING_S - 200)
    # klt refuses `simlong` for this PDK (klayout-tools#12105), so the request
    # names no profile and states the default profile's ceiling.
    req["batch"] = {"capacity_wait_s": 600, "job_timeout_s": JOB_CEILING_S,
                    "max_units_per_job": UNITS_PER_JOB}
    return req


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def generate(work, name):
    pin = json.loads((ROOT / "sim/toolchain.json").read_text())["pdk_version"]
    blocks = reuse.load_inputs(PINNED_NETLISTS)
    case = settings(name)
    work.mkdir(parents=True, exist_ok=False)
    for block in blocks:
        text = block.data.decode()
        if Path(block.path).stem == "vco":
            text = control_vco(text, case["fault"])
        (work / Path(block.path).name).write_text(text)
    for local in LOCAL_NETLISTS:
        (work / local).write_bytes((ROOT / "design/netlist" / local).read_bytes())
    (work / "tb.sp").write_text(bench(case))
    write_json(work / "request.json", request(case))
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    case.update(repo_commit=commit, subblock_commit=blocks[0].commit, pdk_commit=pin,
                netlist_level="schematic", bias="bias_trim, ideal IREF",
                top_sha256=sha256(work / "pll_top.spice"),
                bias_trim_sha256=sha256(work / "bias_trim.spice"),
                vco_sha256=sha256(work / "vco.spice"))
    write_json(work / "case.json", case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("work", type=Path)
    parser.add_argument("request", choices=REQUESTS)
    args = parser.parse_args()
    generate(args.work, args.request)
