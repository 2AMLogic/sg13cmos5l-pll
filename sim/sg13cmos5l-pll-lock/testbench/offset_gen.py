#!/usr/bin/env python3
"""Decks of the static phase offset attribution (issue #31).

    python3 offset_gen.py <workdir>   (after sim/tools/fetch-reuse.py; needs PDK_ROOT)

Writes one `klt sim` request per variant under <workdir>/<variant>/ and the DC
probe deck <workdir>/dc.sp. Every variant is the lock bench of `gen.py` with one
(or a named set of) substitution made in the generated copies. Nothing in the
pinned cells or in design/ is edited.
"""
import json
import os
import sys
from pathlib import Path

import gen
from harness import reuse

VC0 = 1.19          # the locked control voltage of RECORD-001
TSTOP_NS = 5000
# DC values at VOUT = 1.19 V from the probe (dc.sp); offset.py re-checks them
IUP = 10.000627e-6
# scale of IBN and ICN that makes the DN current equal the UP current
K_MATCH = 0.999107
K_INJECT = 1.2      # known larger mismatch for the hand calculation
I_LEAK = 1.45e-12   # net current leaving VCTRL with the pump off
R_LF, C1_LF, C2_LF = 347.64e3, 1.6912e-12, 100.15e-15

VARIANTS = {  # name: (maximum time step, substitutions)
    "base100": ("100p", ()),
    "base50": ("50p", ()),
    "base25": ("25p", ()),
    "mm": ("100p", ("mm",)),
    "leak": ("100p", ("leak",)),
    "reset": ("100p", ("reset",)),
    "filter": ("100p", ("filter",)),
    "all4": ("100p", ("mm", "leak", "reset", "filter")),
    "inject": ("100p", ("inject",)),
    "skew": ("100p", ("skew",)),
    "ipump": ("100p", ("ipump",)),
    "allideal": ("100p", ("ipump", "leak", "reset", "filter")),
}


def once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"expected exactly one {old!r}")
    return text.replace(old, new)


def step(node):
    """Smooth 0..1 logic value of a 3.3 V node, no delay."""
    return f"(0.5*(1+tanh((v({node})-1.65)/0.1)))"


def substitute(subs, top, cp, lf, tb):
    if "mm" in subs or "inject" in subs:
        k = K_MATCH if "mm" in subs else K_INJECT
        tb = once(tb, "Irefbn 0 ibn dc 10u", f"Irefbn 0 ibn dc {10 * k:.6f}u")
        tb = once(tb, "Irefcn 0 icn dc 10u", f"Irefcn 0 icn dc {10 * k:.6f}u")
    if "leak" in subs:
        top = once(top, "\nXCP ", f"\nIleak 0 vctrl dc {I_LEAK:.4e}\nXCP ")
    if "filter" in subs:
        head = ".subckt loop_filter VCTRL VSS"
        start = lf.index(head)
        end = lf.index(".ends", start)
        lf = (lf[:start] + f"{head}\nR1 VCTRL NZ {R_LF:.6e}\nC1 NZ VSS {C1_LF:.6e}\n"
              f"C2 VCTRL VSS {C2_LF:.6e}\n" + lf[end:])
    if "reset" in subs:
        # the pump sees UP and DN with their common (reset) pulse cancelled
        top = once(top, "\nXCP up dn ",
                   f"\nBupx upx 0 V=3.3*{step('up')}*(1-{step('dn')})"
                   f"\nBdnx dnx 0 V=3.3*{step('dn')}*(1-{step('up')})"
                   "\nXCP upx dnx ")
    if "skew" in subs:
        for side in ("UP", "DN"):
            cp = once(cp, f"XI{side} {side} {side}B VDD VSS inv_hv\n",
                      f"B{side} {side}B 0 V=3.3*(1-{step(side.lower())})\n")
    if "ipump" in subs:
        # the transistor pump keeps running into a source held at 1.19 V (its bias
        # pins stay loaded); an ideal pump of equal currents drives the filter
        pins = "up dn"
        if "reset" in subs:
            pins = "upx dnx"
        up, dn = pins.split()
        top = once(top, f"\nXCP {pins} IBP ICP IBN ICN vctrl ",
                   f"\nVdump vdump 0 {VC0}"
                   f"\nBip 0 vctrl I={IUP:.6e}*({step(up)}-{step(dn)})"
                   f"\nXCP {pins} IBP ICP IBN ICN vdump ")
    return top, cp, lf, tb


def measurements(subs):
    def edges(name, signal, edge):
        return {"name": name, "unit": None,
                "crossings": {"signal": signal, "level": 1.65, "edge": edge,
                              "max": 200, "from": "2000n"}}

    out = [{"name": f"vc_{k}", "spice": f".meas tran vc_{k} {k} v(xpll.vctrl) "
                                        f"from=3000n to={TSTOP_NS}n"}
           for k in ("avg", "max", "min")]
    out += [edges("t_ref", "v(ref)", "rise"), edges("t_fb", "v(xpll.fb)", "rise")]
    nodes = ["up", "dn"] + (["upx", "dnx"] if "reset" in subs else [])
    for node in nodes:
        out += [edges(f"t_{node}_{e}", f"v(xpll.{node})", e) for e in ("rise", "fall")]
    return out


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
    pump("inj", 0, 3.3, K_INJECT)
    lines += [f"Vf f 0 {VC0} ac 1", "Xf f 0 loop_filter",
              f"Vg g 0 {VC0} ac 1", "R1 g nz " + f"{R_LF:.6e}", f"C1 nz 0 {C1_LF:.6e}",
              f"C2 g 0 {C2_LF:.6e}",
              f"Vv v 0 {VC0}", "Vdv vv 0 3.3", "Xv v 0 0 clk vv 0 vco",
              ".control", "set numdgt=10", "op",
              "print i(voup) i(vodn) i(vooff) i(vomatch) i(voinj)",
              "print i(vf) i(vv)"]
    for freq in ("1meg", "9.375meg", "100meg"):
        lines += [f"ac lin 1 {freq} {freq}",
                  "print real(i(vf)) imag(i(vf)) real(i(vg)) imag(i(vg))"]
    lines += [".endc", ".end"]
    return "\n".join(lines) + "\n"


def main():
    work = Path(sys.argv[1]).resolve()
    pinned = {Path(i.path).name: i.data.decode() for i in reuse.load_inputs(
        [f"design/sg13cmos5l/netlist/{b}.spice" for b in gen.BLOCKS])}
    top = (gen.ROOT / "design/netlist/pll_top.spice").read_text()
    for name, (maxstep, subs) in VARIANTS.items():
        out = work / name
        out.mkdir(parents=True, exist_ok=True)
        new_top, cp, lf, tb = substitute(subs, top, pinned["cp.spice"],
                                         pinned["loop_filter.spice"], gen.bench(False))
        # one known PFD state at t = 0: the DC latch state is otherwise arbitrary,
        # and a substitution that changes its loading can flip it
        tb += ".ic v(xpll.up)=0 v(xpll.dn)=0\n"
        files = {**pinned, "cp.spice": cp, "loop_filter.spice": lf,
                 "pll_top.spice": new_top, "tb.sp": tb}
        for filename, text in files.items():
            (out / filename).write_text(text)
        req = gen.request("tb.sp", ["warm"])
        req["corners"]["params"]["vc0"] = [VC0]
        req["analysis"]["args"] = f"{maxstep} {TSTOP_NS}n 0 {maxstep}"
        req["measurements"] = measurements(subs)
        req["options"]["save_vectors"] = ["v(ref)", "v(xpll.fb)", "v(xpll.vctrl)",
                                          "v(xpll.up)", "v(xpll.dn)"]
        if "reset" in subs:
            req["options"]["save_vectors"] += ["v(xpll.upx)", "v(xpll.dnx)"]
        (out / f"offset-{name}.request.json").write_text(json.dumps(req, indent=1) + "\n")
    netlists = work / "base100"
    (work / "dc.sp").write_text(dc_deck(netlists))


if __name__ == "__main__":
    sys.path.insert(0, str(gen.ROOT / "sim"))
    main()
