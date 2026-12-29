#!/usr/bin/env python3
"""Closed-loop transient check of the loop model.

    tran.py predict    model prediction (no simulator) -> tran/prediction.json
    tran.py decks      transistor-level decks and `klt sim` request -> _build/tran
    tran.py compare <outdir>   measured response against the committed prediction
    tran.py package <outdir> <dest>   reduce a run to what is committed

Circuit: pinned schematic PFD, charge pump and VCO, the extracted loop filter,
and an XSPICE divide-by-64 (the pinned divider is NOT in this loop). The
reference frequency steps by +1 % once the loop has locked. The prediction
uses an ideal three-state PFD, ideal pump pulses, a linear VCO and a lumped
filter, with inputs measured before the transient was run.
"""

import hashlib
import json
import math
import re
import sys
from pathlib import Path

import grid as g
from gen_decks import MODELS, extracted_netlist
from loop import parasitics

sys.path.insert(0, str(g.REPO))
from sim.harness import reuse  # noqa: E402

# Inputs, tt / res_typ / 27 C. VCO: local probe at VCTRL 1.1, 1.2, 1.3 V,
# band 00 (585.119, 605.670, 626.934 MHz). Filter: resistor 2-port and
# capacitor AC of unit lf_typ_27. Pump capacitance: unit cp_tt_27.
F0, KVCO = 605.6697e6, 209.07e6
N, VLOCK, ICP = 64, 1.2, 5.0e-6
FREF = F0 / N
STEP = 0.01
R1, C1, C2, CR_END, CCP = 347641.4, 1.69120e-12, 0.100153e-12, 42.18e-15, 13e-15
T_STEP, T_END = 6e-6, 9.5e-6
CASES = {"nominal": 1.0, "caps_low": 0.794}

# Agreement limits, fixed before the transient was run.
LIMITS = {"final_step_pct": 15.0, "overshoot_points": 10.0,
          "t_peak_pct": 25.0, "t_first_cross_pct": 25.0}

PRED = g.EXP / "tran" / "prediction.json"


def model(k):
    """VCTRL(t) of the linear model, one sample per reference period."""
    p = parasitics()
    ca = k * (C2 + p["CVCTRL"]) + CR_END + CCP
    cb = k * (C1 + p["CNZ"]) + CR_END
    dt = 0.1e-9
    t, va, vb = -6e-6, VLOCK, VLOCK
    ph_ref, ph_fb, up, dn = 0.5, 0.5, False, False
    out_t, out_v, acc, n = [], [], 0.0, 0
    while t < T_END - T_STEP:
        fref = FREF * (1 + STEP if t >= 0 else 1)
        nr = ph_ref + fref * dt
        nf = ph_fb + (F0 + KVCO * (va - VLOCK)) / N * dt
        if int(nr) > int(ph_ref):
            up = True
        if int(nf) > int(ph_fb):
            dn = True
        if up and dn:
            up = dn = False
        ph_ref, ph_fb = nr, nf
        i = ICP * (up - dn)
        ir = (va - vb) / R1
        va += (i - ir) / ca * dt
        vb += ir / cb * dt
        t += dt
        acc += va
        n += 1
        if n * dt >= 1.0 / FREF:
            out_t.append(t - 0.5 / FREF)
            out_v.append(acc / n)
            acc, n = 0.0, 0
    return out_t, out_v


def metrics(ts, vs):
    """Step-response figures of a per-reference-period average, step at t=0."""
    before = [v for t, v in zip(ts, vs) if -1e-6 <= t < 0]
    after = [v for t, v in zip(ts, vs) if ts[-1] - 1e-6 <= t]
    v0, v1 = sum(before) / len(before), sum(after) / len(after)
    post = [(t, v) for t, v in zip(ts, vs) if t >= 0]
    t_peak, peak = max(post, key=lambda x: x[1])
    cross = next((t for t, v in post if v >= v1), None)
    return {"v_before": v0, "final_step_v": v1 - v0,
            "overshoot_pct": 100 * (peak - v1) / (v1 - v0),
            "t_peak_s": t_peak, "t_first_cross_s": cross,
            "ripple_before_v": max(before) - min(before)}


def judge(pred, meas):
    rows = [("final_step_pct", 100 * (meas["final_step_v"] / pred["final_step_v"] - 1)),
            ("overshoot_points", meas["overshoot_pct"] - pred["overshoot_pct"]),
            ("t_peak_pct", 100 * (meas["t_peak_s"] / pred["t_peak_s"] - 1)),
            ("t_first_cross_pct",
             100 * (meas["t_first_cross_s"] / pred["t_first_cross_s"] - 1))]
    return [{"figure": n, "difference": d, "limit": LIMITS[n],
             "agrees": abs(d) <= LIMITS[n]} for n, d in rows]


def predict():
    PRED.parent.mkdir(exist_ok=True)
    doc = {"limits": LIMITS, "fref_hz": FREF, "icp_a": ICP, "kvco_hz_per_v": KVCO,
           "n": N, "step_fraction": STEP,
           "cases": {name: metrics(*model(k)) for name, k in CASES.items()}}
    PRED.write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps(doc, indent=1))


def subckts():
    """PFD, pump and VCO netlists with repeated identical subcircuits dropped."""
    names = [f"design/sg13cmos5l/netlist/{n}.spice" for n in ("pfd", "cp", "vco")]
    seen, out = set(), []
    for item in reuse.load_inputs(names):
        for m in re.finditer(r"(?ms)^\.subckt (\S+) .*?^\.ends[^\n]*$", item.data.decode()):
            if m[1] not in seen:
                seen.add(m[1])
                out.append(m[0])
    return "\n".join(out) + "\n"


def filter_netlist(k):
    lf = extracted_netlist()
    if k != 1.0:
        lf = re.sub(r"(?m)^(X[12] .*)$", rf"\1 m={k}", lf)
        lf = re.sub(r"(?m)^(C(?:NZ|VCTRL) \S+ \S+) (\S+)$",
                    lambda m: f"{m[1]} {float(m[2]) * k:.8g}", lf)
    return lf


def deck(k):
    t0 = T_STEP
    lines = [
        f"* sg13cmos5l-loop-cap-spread closed loop, capacitor factor {k}",
        f'.lib "{MODELS}/cornerMOShv.lib" mos_tt',
        f'.lib "{MODELS}/cornerRES.lib" res_typ',
        f'.lib "{MODELS}/cornerCAP.lib" cap_typ',
        ".option scale=1 temp=27", ".global sub!", "Vsub sub! 0 dc 0",
        ".include blocks.spice", ".include lf.spice",
        f"Vdd vdd 0 dc {g.VDD}",
        f"Bref ref 0 v = {g.VDD / 2}*(1+tanh(40*sin(2*pi*{FREF:.10g}*"
        f"(time+{STEP}*max(0,time-{t0:g})))))",
        "Xpfd ref fb up dn vdd 0 pfd",
        "Xcp up dn ibp icp ibn icn vctrl vdd 0 cp",
        f"Irefbp ibp 0 dc {ICP:g}", f"Irefcp icp 0 dc {ICP:g}",
        f"Irefbn 0 ibn dc {ICP:g}", f"Irefcn 0 icn dc {ICP:g}",
        "Xlf nz vctrl 0 0 pll_loop_filter",
        "Vb0 b0 0 dc 0", "Vb1 b1 0 dc 0",
        "Xvco vctrl b0 b1 clk vdd 0 vco",
        "* divide by 64: six XSPICE toggle stages",
        "abr [clk] [d0] adc1",
        ".model adc1 adc_bridge(in_low=1.4 in_high=1.9 rise_delay=10p fall_delay=10p)",
        "Vlo lo 0 dc 0", "abl [lo] [dlo] adc1",
    ]
    # aff data clk set reset out nout; stage i is clocked by the previous nout
    for i in range(1, 7):
        clk = "d0" if i == 1 else f"nq{i - 1}"
        lines.append(f"aff{i} nq{i} {clk} dlo dlo q{i} nq{i} tff")
    lines += [
        ".model tff d_dff(clk_delay=50p set_delay=50p reset_delay=50p ic=0"
        " rise_delay=50p fall_delay=50p)",
        "abo [q6] [fb] dac1",
        f".model dac1 dac_bridge(out_low=0 out_high={g.VDD} t_rise=200p t_fall=200p)",
        f".ic v(vctrl)={VLOCK} v(nz)={VLOCK} v(xvco.ring1)=0.5",
        ".save v(vctrl) v(ref) v(fb)",
        ".control", "set num_threads=1",
    ]
    lines += [f"pre_osdi $PDK_ROOT/{g.PDK}/libs.tech/ngspice/osdi/{n}.osdi"
              for n in ("psp103", "psp103_nqs", "r3_cmc", "mosvar", "cap_cmomi", "cap_cmomf")]
    lines += [f"tran 20p {T_END:g} 0 20p", "linearize v(vctrl)",
              "set wr_singlescale", "set wr_vecnames=0", "wrdata vctrl.dat v(vctrl)",
              ".endc", ".end"]
    return "\n".join(lines) + "\n"


def decks():
    root = g.BUILD / "tran"
    units = []
    for name, k in CASES.items():
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "blocks.spice").write_text(subckts())
        (d / "lf.spice").write_text(filter_netlist(k))
        (d / f"{name}.spice").write_text(deck(k))
        units.append({"id": name, "deck": f"{name}/{name}.spice",
                      "outputs": ["vctrl.dat"], "timeout_s": 1730})
    req = {"engine": "ngspice", "models": {"pdk": g.PDK}, "decks": units,
           "options": {"max_workers": 2},
           "batch": {"capacity_wait_s": 600}}
    (root / "request.json").write_text(json.dumps(req, indent=1) + "\n")


def measured(path):
    """Per-reference-period average of the simulated VCTRL, time from the step."""
    ts, vs, acc, n, start = [], [], 0.0, 0, 0.0
    for t, v in g.read_cols(path):
        acc += v
        n += 1
        if t - start >= 1.0 / FREF:
            ts.append(start + 0.5 / FREF - T_STEP)
            vs.append(acc / n)
            acc, n, start = 0.0, 0, t
    return ts, vs


def package(out, dest):
    """Keep each run's per-reference-period averages and the raw file's hash."""
    for name in CASES:
        raw = f"{out}/{name}/vctrl.dat"
        with open(raw, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        ts, vs = measured(raw)
        d = Path(dest) / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "vctrl_avg.csv").write_text(
            f"# raw vctrl.dat sha256 {digest}; t_from_step_s,vctrl_v\n"
            + "".join(f"{t:.10e},{v:.10e}\n" for t, v in zip(ts, vs)))


def averages(out, name):
    stored = Path(out) / name / "vctrl_avg.csv"
    if not stored.exists():
        return measured(f"{out}/{name}/vctrl.dat")
    rows = [line.split(",") for line in stored.read_text().splitlines()[1:]]
    return [float(r[0]) for r in rows], [float(r[1]) for r in rows]


def compare(out):
    pred = json.loads(PRED.read_text())
    result = {}
    for name in CASES:
        meas = metrics(*averages(out, name))
        result[name] = {"measured": meas, "judgement": judge(pred["cases"][name], meas)}
    print(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    if sys.argv[1] == "predict":
        predict()
    elif sys.argv[1] == "decks":
        decks()
    elif sys.argv[1] == "package":
        package(sys.argv[2], sys.argv[3])
    else:
        compare(sys.argv[2])
