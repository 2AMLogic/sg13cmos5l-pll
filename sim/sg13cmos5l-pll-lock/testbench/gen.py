#!/usr/bin/env python3
"""Write the `klt sim` requests of the whole-PLL lock bench (issues #3, #29).

    python3 gen.py <workdir>     (after sim/tools/fetch-reuse.py; needs PDK_ROOT)

`pll_top` carries its own `bias_trim`, fed by an ideal 10 uA into IREF. One
request per entry of RUNS, in <workdir>/<name>/. Two operating points:

* 9.375 MHz, N = 64 -- the point of the earlier ideal-bias run (RECORD-001).
  spec/trim-rule.md has no entry for it; code 3 is nominally the same 10 uA.
* 9 MHz, N = 66 -- a point the trim rule lists, band 00, code 2.

Each has a control with the deliberately wrong code 7 (80 uA).
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "sim"))
from harness import reuse  # noqa: E402

BLOCKS = ("pfd", "cp", "loop_filter", "vco", "divider_chain", "lock_detector")
PINNED_NETLISTS = tuple(f"design/sg13cmos5l/netlist/{b}.spice" for b in BLOCKS)
LOCAL_NETLISTS = ("bias_trim.spice", "pll_top.spice")
VDD = 3.3
TSTOP = "10000n"
# Fleet limits. The SG13CMOS5L image has only the default profile, which kills
# a job at 3600 s, and klt refuses `simlong` for this PDK
# (klayout-tools#12105). So each start is a job of its own: alone, with its
# four threads, a start took 1708 to 1947 s; three sharing a job took up to
# 2777 s each (RECORD-002).
JOB_CEILING_S = 3600
UNIT_TIMEOUT_S = JOB_CEILING_S - 200
UNITS_PER_JOB = 1
# sibling operating point (row7/pll_3v3.cir), ground, supply
STARTS = {"warm": 1.23, "cold_low": 0.0, "cold_high": VDD}
RUNS = {
    "trim-code3": {"fref": 9.375e6, "n": 64, "code": 3, "starts": ["warm", "cold_low", "cold_high"]},
    "trim-code7-wrong": {"fref": 9.375e6, "n": 64, "code": 7, "starts": ["warm"]},
    "rule-code2": {"fref": 9e6, "n": 66, "code": 2, "starts": ["warm"]},
    "rule-code7-wrong": {"fref": 9e6, "n": 66, "code": 7, "starts": ["warm"]},
}
FLOPS = [f"xd{i}.xdff{x}" for i in range(6) for x in "qm"] + ["xfrt"]


def bench(run):
    fref, n, code = run["fref"], run["n"], run["code"]
    lines = [f"* pll_top closed loop, mos_tt 27 C 3.3 V, f_ref {fref:g} Hz, N {n}, band 00, "
             f"trim code {code}", ".param vc0=1.23"]
    lines += [f".include {b}.spice" for b in BLOCKS]
    lines += [f".include {name}" for name in LOCAL_NETLISTS]
    lines += [".global sub!", "Vsub sub! 0 dc 0"]
    lines += [f"Vdd_{d} vdd_{d} 0 dc {VDD}" for d in ("pfd", "cp", "bias", "vco", "div", "ld")]
    half = 0.5 / fref - 100e-12
    lines += [f"Vref ref 0 pulse(0 {VDD} 0 100p 100p {half:.6e} {1 / fref:.6e})",
              "Vb0 b0 0 dc 0", "Vb1 b1 0 dc 0"]
    lines += [f"Vp{i} p{i} 0 dc {VDD * ((n - 64) >> i & 1):g}" for i in range(6)]
    lines += [f"Vt{i} t{i} 0 dc {VDD * (code >> i & 1):g}" for i in range(3)]
    lines += ["* external reference current, into IREF (DR-001)",
              "Iref vdd_bias iref dc 10u",
              "Xpll ref p0 p1 p2 p3 p4 p5 b0 b1 t2 t1 t0 iref clk lock",
              "+ vdd_pfd vdd_cp vdd_bias vdd_vco vdd_div vdd_ld 0 0 pll_top",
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
            crossings("t_clk", "v(clk)", 5000, "7800n"),
            crossings("t_lock", "v(lock)", 1000)]
    out += [meas(f"{p}_avg", f"avg v(xpll.{p}) from=8000n to={TSTOP}")
            for p in ("ibp", "icp", "ibn", "icn")]
    out += [meas("iref_avg", f"avg v(iref) from=8000n to={TSTOP}")]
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
            "save_vectors": ["v(ref)", "v(xpll.fb)", "v(xpll.vctrl)", "v(clk)", "v(lock)",
                             "v(iref)", "v(xpll.ibp)", "v(xpll.icp)", "v(xpll.ibn)", "v(xpll.icn)"],
            "timeout_s": UNIT_TIMEOUT_S,
        },
        "backend": "batch",
        # no image_profile: klt routes the request to the image of models.pdk
        "batch": {"capacity_wait_s": 600, "job_timeout_s": JOB_CEILING_S,
                  "max_units_per_job": UNITS_PER_JOB},
    }


def main():
    work = Path(sys.argv[1])
    pinned = reuse.load_inputs(PINNED_NETLISTS)
    for name, run in RUNS.items():
        out = work / name
        out.mkdir(parents=True, exist_ok=True)
        for item in pinned:
            (out / Path(item.path).name).write_bytes(item.data)
        for local in LOCAL_NETLISTS:
            (out / local).write_bytes((ROOT / "design/netlist" / local).read_bytes())
        (out / "tb.sp").write_text(bench(run))
        (out / f"{name}.request.json").write_text(
            json.dumps(request("tb.sp", run["starts"]), indent=1) + "\n")


if __name__ == "__main__":
    main()
