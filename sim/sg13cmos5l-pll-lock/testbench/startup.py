#!/usr/bin/env python3
"""Generate one whole-PLL supply start or its supplies-up comparison for klt sim."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from gen import BLOCKS, FREF, ROOT, VDD
from harness import pdk, reuse

# Start the ramp while an already-running reference would be high.
RAMP_START_NS = 250
RAMP_NS = {"fast": 50, "slow": 2000}
REF_GAP_NS = 250
STOP_NS = 10000
RAILS = ("vdd_pfd", "vdd_cp", "vdd_vco", "vdd_div", "vdd_ld")
PINS = ("ibp", "icp", "ibn", "icn")
VCO = "xpll.xvco"
BIAS = VCO + ".xbias"
NODES = (*RAILS, "refdrive", "ref", *PINS, BIAS + ".vb1", BIAS + ".vb2",
         BIAS + ".n2s", VCO + ".vbp", VCO + ".vbn", "xpll.vctrl", "clk", "xpll.fb")
VECTORS = [f"v({n})" for n in NODES] + [f"i(v{pin})" for pin in PINS]
CORNERS = {"tt": ("typ", 27), "ss": ("wcs", -40), "ff": ("bcs", 125)}
# (MOS corner, ramp, reference order, fault injection)
CASES = {f"tt_{r}_{order}": ("tt", r, order, None)
         for r in RAMP_NS for order in ("early", "late")}
CASES.update({
    "ss_slow_late": ("ss", "slow", "late", None),
    "ff_fast_early": ("ff", "fast", "early", None),
    "xrstart_open": ("tt", "fast", "early", "xrstart_open"),
    "ring_open": ("tt", "fast", "early", "ring_open"),
})


def settings(name, supplies_up):
    mos, ramp, order, fault = CASES[name]
    res, temp = CORNERS[mos]
    end = RAMP_START_NS + RAMP_NS[ramp]
    return dict(name=name, supplies_up=supplies_up, mos=mos, res=res, temp_c=temp,
                vdd_v=VDD, ramp_start_ns=RAMP_START_NS, ramp_end_ns=end,
                ref_start_ns=0 if order == "early" else end + REF_GAP_NS,
                stop_ns=STOP_NS, fault=fault)


def bench(case):
    rail = (f"dc {VDD}" if case["supplies_up"] else
            f'pwl(0 0 {case["ramp_start_ns"]}n 0 {case["ramp_end_ns"]}n {VDD})')
    lines = ["* Whole schematic PLL, zero-supply startup or supplies-up comparison",
             *[f".include {b}.spice" for b in BLOCKS], ".include pll_top.spice",
             ".global sub!", "Vsub sub! 0 0",
             *[f"V{n} {n} 0 {rail}" for n in RAILS],
             f'Vdrive refdrive 0 pulse(0 1 {case["ref_start_ns"]}n 100p 100p '
             f'{0.5 / FREF - 100e-12:.12g} {1 / FREF:.12g})',
             "Bref ref 0 v=v(refdrive)*v(vdd_pfd)"]
    lines += [f"V{n} {n} 0 0" for n in ("b0", "b1", *(f"p{i}" for i in range(6)))]
    # Ideal 10 uA at full supply with a 300 mV compliance roll-off. The
    # ammeters read positive both for the PMOS sinks and the NMOS sources.
    for pin in PINS:
        if pin in ("ibp", "icp"):
            terminals, meter, headroom = f"src_{pin} 0", f"{pin} src_{pin}", f"v({pin})"
        else:
            terminals, meter = f"vdd_cp src_{pin}", f"src_{pin} {pin}"
            headroom = f"(v(vdd_cp)-v({pin}))"
        lines += [f"B{pin} {terminals} i=10u*v(vdd_cp)/{VDD}*min(1,max(0,{headroom}/0.3))",
                  f"V{pin} {meter} 0"]
    lines += ["Xpll ref p0 p1 p2 p3 p4 p5 b0 b1 ibp icp ibn icn clk lock",
              "+ vdd_pfd vdd_cp vdd_vco vdd_div vdd_ld 0 0 pll_top",
              # Restrict stored output to the 50 ps print grid. Internal
              # integration is still adaptive (tmax=50 ps).
              ".option interp"]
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


def request(case, models):
    measures = [{"name": name, "crossings": {"signal": signal, "edge": "rise",
                 "level": VDD / 2, "max": maximum}} for name, signal, maximum in
                (("t_ref", "v(ref)", 500), ("t_fb", "v(xpll.fb)", 2000),
                 ("t_clk", "v(clk)", 20000))]
    return {
        "engine": "ngspice", "backend": "batch", "netlist": "tb.sp",
        "netlist_source": "schematic",
        "models": {"pdk": models.variant, "lib": str(models.lib_for("mos"))},
        "corners": {"process": [{"name": case["mos"], "sections": [
            "mos_" + case["mos"],
            {"lib": str(models.lib_for("res")), "section": "res_" + case["res"]},
            {"lib": str(models.lib_for("cap")), "section": "cap_typ"}]}],
            "temperature_c": [case["temp_c"]]},
        "analysis": {"kind": "tran", "args": f'50p {case["stop_ns"]}n 0 50p'},
        "measurements": measures,
        "options": {"stage_model_inputs": True, "osdi_preload": [str(p) for p in models.osdi_paths],
                    "ngspice_init": ["set numdgt=12", "set num_threads=1"],
                    "save_vectors": VECTORS, "waveforms": True, "keep_artifacts": True,
                    "waveform_decimate": 4, "waveform_max_bytes": 256 * 1024 * 1024,
                    "timeout_s": 7000},
        "batch": {"image_profile": "simlong", "job_timeout_s": 7200},
    }


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def generate(work, name, supplies_up):
    models = pdk.find_pdk()
    pin = json.loads((ROOT / "sim/toolchain.json").read_text())["pdk_version"]
    if models.version != pin or models.missing_osdi():
        raise ValueError(f"need PDK {pin} with OSDI objects, found {models.version}, "
                         f"missing {models.missing_osdi()}")
    blocks = reuse.load_inputs([f"design/sg13cmos5l/netlist/{b}.spice" for b in BLOCKS])
    case = settings(name, supplies_up)
    work.mkdir(parents=True, exist_ok=False)
    for block in blocks:
        text = block.data.decode()
        if Path(block.path).stem == "vco":
            text = control_vco(text, case["fault"])
        (work / Path(block.path).name).write_text(text)
    top = (ROOT / "design/netlist/pll_top.spice").read_bytes()
    (work / "pll_top.spice").write_bytes(top)
    (work / "tb.sp").write_text(bench(case))
    write_json(work / "request.json", request(case, models))
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    case.update(repo_commit=commit, subblock_commit=blocks[0].commit, pdk_commit=pin,
                netlist_level="schematic", charge_pump_bias="ideal",
                top_sha256=hashlib.sha256(top).hexdigest(),
                vco_sha256=hashlib.sha256((work / "vco.spice").read_bytes()).hexdigest())
    write_json(work / "case.json", case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--supplies-up", action="store_true")
    args = parser.parse_args()
    generate(args.work, args.case, args.supplies_up)
