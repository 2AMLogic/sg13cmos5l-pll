#!/usr/bin/env python3
"""Decks of the static phase offset attribution (issue #31).

    python3 offset_gen.py <workdir>   (after sim/tools/fetch-reuse.py; needs PDK_ROOT)

Writes four `klt sim` requests and the DC probe deck <workdir>/dc.sp. Every
variant is the lock bench of `gen.py` with one (or a named set of) substitution
made in generated copies; nothing in the pinned cells or design/ is edited.

The circuit is the one of RECORD-001 (ideal bias sources), where the offset was
found: its deck and `pll_top` netlist are read from netlist-snapshots/. gen.py
and design/ have since moved to `bias_trim` (#29) and are not used for either.

All variants share one deck (tb.sp) that defines one `pll_top_<variant>` each. A
`klt sim` process entry selects a variant through a section of variants.lib,
which instantiates it and the NMOS bias sources. The 100 ps variants share a
request, and the 50 ps and 25 ps baselines have their own requests. The control
of the hand calculation (an ideal pump with a known mismatch) has its own too.
"""
import json
import os
import sys
from pathlib import Path

import gen
from harness import reuse

SNAPSHOTS = Path(__file__).resolve().parents[1] / "netlist-snapshots"
VC0 = 1.19          # the locked control voltage of RECORD-001
TSTOP_NS = 5000
JOB_CEILING_S, JOB_UNITS = 3600, 6  # default fleet profile; one wave on 8 cores
# DC currents at VOUT = 1.19 V from the probe (dc.sp, reports/offset-dc.log), A
IUP, IDN, IDN_INJECT = 10.000627e-6, 10.009492e-6, 12.010395e-6
# scale of IBN and ICN that makes the DN current equal the UP current
K_MATCH = 0.999107
K_INJECT = 1.2      # known larger mismatch for the hand calculation
# Signed currents into VCTRL at VC0. Normal and matched bias give the same
# pump-off current at the precision of the DC probe.
I_CP_OFF = 9.3077628991e-13
I_LF_DC = -2.380248776e-12
I_VCO_DC = 0.0
R_LF, C1_LF, C2_LF = 347.64e3, 1.6912e-12, 100.15e-15

VARIANTS = {  # name: substitutions
    "base100": (),
    "mm": ("mm",),
    "leak": ("leak",),
    "reset_ref": ("buffer",),
    "reset": ("reset",),
    "filter": ("filter",),
    "all4": ("mm", "leak", "reset", "filter"),
    "inject": ("inject",),
    "skew": ("buffer", "skew"),
    "ipump": ("ipump",),
    "allideal": ("ipump", "leak", "reset", "filter"),
    # positive control of the hand calculation: the ideal pump with a known mismatch
    "ipump_inject": ("ipump", "idn"),
}
CONTROLS = ("ipump_inject",)
REQUESTS = {  # request: (maximum time step, {process name: variant})
    "grid100": ("100p", {n: n for n in VARIANTS if n not in CONTROLS}),
    "control100": ("100p", {n: n for n in CONTROLS}),
    "step50": ("50p", {"base50": "base100"}),
    "step25": ("25p", {"base25": "base100"}),
}


def once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"expected exactly one {old!r}")
    return text.replace(old, new)


def step(node):
    """Smooth 0..1 logic value of a 3.3 V node, no delay."""
    return f"(0.5*(1+tanh((v({node})-1.65)/0.1)))"


def subckt(text, name):
    """The `.subckt name ... .ends` block of a netlist."""
    start = text.index(f"\n.subckt {name} ") + 1
    return text[start:text.index("\n.ends", start) + 1] + ".ends\n"


def pump_drive(cancel_overlap):
    """Unity-gain drive, optionally suppressed while the opposite output is high."""
    lines = []
    for node, opposite in (("up", "dn"), ("dn", "up")):
        drive = f"v({node},VSS)"
        if cancel_overlap:
            # The multiplier is exactly 1 below 1.55 V and 0 above 1.75 V.
            # Preserve the analog edge whenever the opposite output is low.
            drive += f"*min(1,max(0,(1.75-v({opposite},VSS))/0.20))"
        lines.append(f"B{node}x {node}x VSS V={drive}")
    return "\n".join(lines)


def leakage_compensation(subs):
    """Cancel the pump-off DC currents of the branches still on VCTRL."""
    pump = 0.0 if "ipump" in subs else I_CP_OFF
    filter_dc = 0.0 if "filter" in subs else I_LF_DC
    return -(pump + filter_dc + I_VCO_DC)


def top_variant(top, name, subs):
    """The buffered reference, reset and skew decks drive the pump from upx/dnx.

    The ideal filter keeps the drawn filter's DC drain unless leakage is also
    removed, so that `filter` alone changes only the AC response.
    """
    body = subckt(top, "pll_top")
    body = once(body, ".subckt pll_top ", f".subckt pll_top_{name} ")
    reset = "reset" in subs
    body = once(body, "\nXCP up dn ", f"\n{pump_drive(reset)}\nXCP up dn ")
    if "leak" in subs:
        compensation = leakage_compensation(subs)
        if compensation:
            body = once(body, "\nXCP ", f"\nIleak VSS vctrl dc {compensation:.10e}\nXCP ")
    if "filter" in subs:
        body = once(body, "\nXLF vctrl VSS loop_filter\n",
                    "\nXLF vctrl VSS loop_filter_ideal\n")
        if "leak" not in subs:
            body = once(body, "\nXCP ", f"\nIlfdc vctrl VSS dc {-I_LF_DC:.10e}\nXCP ")
    up, dn = ("upx", "dnx") if reset or "buffer" in subs else ("up", "dn")
    if "skew" in subs:
        body = once(body, "VDD_CP VSS cp\n", "VDD_CP VSS cp_skew\n")
    if "ipump" in subs:
        # the transistor pump keeps running into a source held at 1.19 V (its bias
        # pins stay loaded); an ideal pump of equal currents drives the filter
        # "idn": the ideal DN current alone is K_INJECT times the UP current
        down = f"{K_INJECT:g}*{step(dn)}" if "idn" in subs else step(dn)
        body = once(body, "\nXCP up dn IBP ICP IBN ICN vctrl ",
                    f"\nVdump vdump 0 {VC0}"
                    f"\nBip 0 vctrl I={IUP:.6e}*({step(up)}-{down})"
                    f"\nXCP {up} {dn} IBP ICP IBN ICN vdump ")
    else:
        body = once(body, "\nXCP up dn ", f"\nXCP {up} {dn} ")
    return body


def extra_cells(cp):
    skew = subckt(cp, "cp")
    skew = once(skew, ".subckt cp ", ".subckt cp_skew ")
    for side in ("UP", "DN"):
        skew = once(skew, f"XI{side} {side} {side}B VDD VSS inv_hv\n",
                    f"B{side} {side}B 0 V=3.3*(1-{step(side.lower())})\n")
    ideal = (f".subckt loop_filter_ideal VCTRL VSS\nR1 VCTRL NZ {R_LF:.6e}\n"
             f"C1 NZ VSS {C1_LF:.6e}\nC2 VCTRL VSS {C2_LF:.6e}\n.ends\n")
    return skew + ideal


def bench(cp, top):
    """The RECORD-001 deck without the pll_top instance and the NMOS bias sources."""
    text = (SNAPSHOTS / "lock.tb.spice").read_text()
    start = text.index("Irefbn ")
    instance = text[start:text.index("* initial conditions")]
    text = text.replace(instance, "")
    text = once(text, ".include pll_top.spice\n",
                ".include variants.spice\n")
    # one known PFD state at t = 0: the DC latch state is otherwise arbitrary,
    # and a substitution that changes its loading can flip it
    text += ".ic v(xpll.up)=0 v(xpll.dn)=0\n"
    cells = extra_cells(cp) + "".join(top_variant(top, n, s) for n, s in VARIANTS.items())
    return text, cells, instance


def library(instance):
    """variants.lib: one section per variant."""
    out = []
    for name, subs in VARIANTS.items():
        k = K_MATCH if "mm" in subs else K_INJECT if "inject" in subs else 1.0
        cards = once(instance, "Irefbn 0 ibn dc 10u", f"Irefbn 0 ibn dc {10 * k:.6f}u")
        cards = once(cards, "Irefcn 0 icn dc 10u", f"Irefcn 0 icn dc {10 * k:.6f}u")
        cards = once(cards, " pll_top\n", f" pll_top_{name}\n")
        out.append(f".lib {name}\n{cards}.endl {name}\n")
    return "".join(out)


def measurements():
    def edges(name, signal, edge):
        return {"name": name, "unit": None,
                "crossings": {"signal": signal, "level": 1.65, "edge": edge,
                              "max": 200, "from": "2000n"}}

    out = [{"name": f"vc_{k}", "spice": f".meas tran vc_{k} {k} v(xpll.vctrl) "
                                        f"from=3000n to={TSTOP_NS}n"}
           for k in ("avg", "max", "min")]
    out += [edges("t_ref", "v(ref)", "rise"), edges("t_fb", "v(xpll.fb)", "rise")]
    for node in ("up", "dn", "upx", "dnx"):
        out += [edges(f"t_{node}_{e}", f"v(xpll.{node})", e) for e in ("rise", "fall")]
    return out


def request(work, maxstep, processes):
    """The `klt sim` request of one entry of REQUESTS."""
    req = gen.request("tb.sp", ["warm"])
    common = req["corners"]["process"][0]["sections"]
    req["corners"]["process"] = [
        {"name": name, "sections": common + [
            {"lib": str(work / "variants.lib"), "section": variant}]}
        for name, variant in processes.items()]
    req["corners"]["params"]["vc0"] = [VC0]
    req["analysis"]["args"] = f"{maxstep} {TSTOP_NS}n 0 {maxstep}"
    req["measurements"] = measurements()
    req["options"]["save_vectors"] = [
        "v(ref)", "v(xpll.fb)", "v(xpll.vctrl)", "v(xpll.up)", "v(xpll.dn)",
        "v(xpll.upx)", "v(xpll.dnx)"]
    req["options"]["ngspice_init"] = ["set numdgt=12", "set num_threads=1"]
    # klt refuses `simlong` for this PDK (klayout-tools#12105): the fleet's
    # SG13CMOS5L image has only the default profile, whose whole-job ceiling
    # is 3600 s. One job runs at most JOB_UNITS variants, all at once.
    del req["batch"]["image_profile"]
    req["batch"]["job_timeout_s"] = JOB_CEILING_S
    req["options"]["timeout_s"] = JOB_CEILING_S - 200
    req["batch"]["max_units_per_job"] = min(len(processes), JOB_UNITS)
    return req


def dc_deck(netlists):
    models = os.environ["PDK_ROOT"] + "/ihp-sg13cmos5l/libs.tech/ngspice/models/"
    lines = ["* DC probe: pump currents, leakage and loop filter at VCTRL = 1.19 V",
             f".lib {models}cornerMOShv.lib mos_tt",
             f".lib {models}cornerRES.lib res_typ",
             f".lib {models}cornerCAP.lib cap_typ"]
    lines += [f".include {netlists}/{b}.spice" for b in ("cp", "loop_filter", "vco")]
    lines += [".global sub!", "Vsub sub! 0 0", "Vdd vdd 0 3.3"]

    def pump(n, up, dn, k=1.0):
        lines.extend([f"Vu{n} u{n} 0 {up}", f"Vd{n} d{n} 0 {dn}",
                      f"I1{n} ibp{n} 0 10u", f"I2{n} icp{n} 0 10u",
                      f"I3{n} 0 ibn{n} {10 * k:.6f}u", f"I4{n} 0 icn{n} {10 * k:.6f}u",
                      f"Vo{n} o{n} 0 {VC0}",
                      f"X{n} u{n} d{n} ibp{n} icp{n} ibn{n} icn{n} o{n} vdd 0 cp"])

    pump("up", 3.3, 0)
    pump("dn", 0, 3.3)
    pump("off", 0, 0)
    pump("match", 0, 3.3, K_MATCH)
    pump("matchoff", 0, 0, K_MATCH)
    pump("inj", 0, 3.3, K_INJECT)
    lines += [f"Vf f 0 {VC0} ac 1", "Xf f 0 loop_filter",
              f"Vg g 0 {VC0} ac 1", "R1 g nz " + f"{R_LF:.6e}", f"C1 nz 0 {C1_LF:.6e}",
              f"C2 g 0 {C2_LF:.6e}",
              f"Vv v 0 {VC0}", "Vdv vv 0 3.3", "Xv v 0 0 clk vv 0 vco",
              ".control", "set numdgt=10", "op",
              "print i(voup) i(vodn) i(vooff) i(vomatch) i(vomatchoff) i(voinj)",
              "print i(vf) i(vv)"]
    for freq in ("1meg", "9.375meg", "100meg"):
        lines += [f"ac lin 1 {freq} {freq}",
                  "print real(i(vf)) imag(i(vf)) real(i(vg)) imag(i(vg))"]
    lines += [".endc", ".end"]
    return "\n".join(lines) + "\n"


def main():
    work = Path(sys.argv[1]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    pinned = {Path(i.path).name: i.data.decode() for i in reuse.load_inputs(
        [f"design/sg13cmos5l/netlist/{b}.spice" for b in gen.BLOCKS])}
    top = (SNAPSHOTS / "lock.pll_top.spice").read_text()
    tb, cells, instance = bench(pinned["cp.spice"], "\n" + top)
    files = {**pinned, "variants.spice": cells, "variants.lib": library(instance),
             "tb.sp": tb}
    for filename, text in files.items():
        (work / filename).write_text(text)
    for stem, (maxstep, processes) in REQUESTS.items():
        req = request(work, maxstep, processes)
        (work / f"offset-{stem}.request.json").write_text(json.dumps(req, indent=1) + "\n")
    (work / "dc.sp").write_text(dc_deck(work))


if __name__ == "__main__":
    main()
