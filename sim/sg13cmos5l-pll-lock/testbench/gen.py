#!/usr/bin/env python3
"""Write the `klt sim` requests of the whole-PLL lock bench (issue #3).

    python3 gen.py <workdir>     (after sim/tools/fetch-reuse.py; needs PDK_ROOT)

Two requests share one deck body: `lock` (the circuit as drawn, started at the
sibling's operating point and cold at VCTRL = 0 V and VCTRL = supply) and
`swapped` (negative control: the charge pump's UP and DN exchanged in pll_top).
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "sim"))
from harness import reuse  # noqa: E402

BLOCKS = ("pfd", "cp", "loop_filter", "vco", "divider_chain", "lock_detector")
VDD = 3.3
FREF = 9.375e6
TSTOP = "10000n"
# sibling operating point (row7/pll_3v3.cir), ground, supply
STARTS = {"warm": 1.23, "cold_low": 0.0, "cold_high": VDD}
FLOPS = [f"xd{i}.xdff{x}" for i in range(6) for x in "qm"] + ["xfrt"]


def bench(swapped):
    lines = ["* pll_top closed loop, mos_tt 27 C 3.3 V" + (" -- UP/DN SWAPPED" if swapped else ""),
             ".param vc0=1.23"]
    lines += [f".include {b}.spice" for b in BLOCKS]
    lines += [".include pll_top.spice",
              ".global sub!",
              "Vsub sub! 0 dc 0"]
    lines += [f"Vdd_{n} vdd_{n} 0 dc {VDD}" for n in ("pfd", "cp", "vco", "div", "ld")]
    half = 0.5 / FREF - 100e-12
    lines += [f"Vref ref 0 pulse(0 {VDD} 0 100p 100p {half:.6e} {1 / FREF:.6e})",
              "Vb0 b0 0 dc 0", "Vb1 b1 0 dc 0"]
    lines += [f"Vp{i} p{i} 0 dc 0" for i in range(6)]
    lines += ["Irefbp ibp 0 dc 10u", "Irefcp icp 0 dc 10u",
              "Irefbn 0 ibn dc 10u", "Irefcn 0 icn dc 10u",
              "Xpll ref p0 p1 p2 p3 p4 p5 b0 b1 ibp icp ibn icn clk lock",
              "+ vdd_pfd vdd_cp vdd_vco vdd_div vdd_ld 0 0 pll_top",
              "* initial conditions: control voltage and the filter's internal node",
              ".ic v(xpll.vctrl)={vc0} v(xpll.xlf.nz)={vc0}",
              "* symmetry breaking: VCO ring node and the divider flops (no reset)",
              ".ic v(xpll.xvco.ring1)=0.5"]
    lines += [f".ic v(xpll.xdiv.{f}.m)=0 v(xpll.xdiv.{f}.s)=0" for f in FLOPS]
    return "\n".join(lines) + "\n"


def measurements():
    def meas(name, card):
        return {"name": name, "spice": f".meas tran {name} {card}"}

    def crossings(name, signal, maximum, start=None):
        item = {"signal": signal, "level": VDD / 2, "edge": "rise", "max": maximum}
        if start:
            item["from"] = start
        return {"name": name, "unit": None, "crossings": item}

    out = [meas("vc_start", "find v(xpll.vctrl) at=100p")]
    out += [meas(f"vc_{k}", f"{k} v(xpll.vctrl) from=8000n to={TSTOP}")
            for k in ("avg", "max", "min")]
    out += [meas(f"lock_{k}", f"{k} v(lock) from=8000n to={TSTOP}")
            for k in ("avg", "max", "min")]
    out += [crossings("t_ref", "v(ref)", 500), crossings("t_fb", "v(xpll.fb)", 2000),
            crossings("t_clk", "v(clk)", 4000, "7800n"),
            crossings("t_lock", "v(lock)", 1000)]
    return out


def request(netlist, starts):
    base = "libs.tech/ngspice/models/"
    osdi = os.environ["PDK_ROOT"] + "/ihp-sg13cmos5l/libs.tech/ngspice/osdi/"
    return {
        "engine": "ngspice",
        "netlist": netlist,
        "models": {"pdk": "ihp-sg13cmos5l", "lib": base + "cornerMOShv.lib"},
        "corners": {
            "process": [{"name": "tt", "sections": [
                "mos_tt",
                {"lib": base + "cornerRES.lib", "section": "res_typ"},
                {"lib": base + "cornerCAP.lib", "section": "cap_typ"}]}],
            "temperature_c": [27],
            "params": {"vc0": [STARTS[s] for s in starts]},
        },
        "analysis": {"kind": "tran", "args": f"100p {TSTOP} 0 100p"},
        "measurements": measurements(),
        "options": {
            "stage_model_inputs": True,
            "osdi_preload": [osdi + o for o in ("psp103.osdi", "psp103_nqs.osdi", "mosvar.osdi",
                                                "r3_cmc.osdi", "cap_cmomi.osdi")],
            "ngspice_init": ["set numdgt=12", "set num_threads=4"],
            "save_vectors": ["v(ref)", "v(xpll.fb)", "v(xpll.vctrl)", "v(clk)", "v(lock)"],
            "timeout_s": 7000,
        },
        "backend": "batch",
        "batch": {"capacity_wait_s": 600, "image_profile": "simlong", "job_timeout_s": 7200,
                  "max_units_per_job": 1},
    }


def main():
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=True)
    pinned = reuse.load_inputs(
        [f"design/sg13cmos5l/netlist/{b}.spice" for b in BLOCKS])
    for item in pinned:
        (work / Path(item.path).name).write_bytes(item.data)
    top = (ROOT / "design/netlist/pll_top.spice").read_text()
    (work / "pll_top.spice").write_text(top)
    if top.count("\nXCP up dn ") != 1:
        raise SystemExit("pll_top.spice: expected exactly one `XCP up dn` instance")
    swapped = work / "swapped"
    swapped.mkdir(exist_ok=True)
    for item in pinned:
        (swapped / Path(item.path).name).write_bytes(item.data)
    (swapped / "pll_top.spice").write_text(top.replace("\nXCP up dn ", "\nXCP dn up "))
    (work / "tb.sp").write_text(bench(False))
    (swapped / "tb.sp").write_text(bench(True))
    (work / "lock.request.json").write_text(
        json.dumps(request("tb.sp", list(STARTS)), indent=1) + "\n")
    (swapped / "swapped.request.json").write_text(
        json.dumps(request("tb.sp", ["warm"]), indent=1) + "\n")


if __name__ == "__main__":
    main()
