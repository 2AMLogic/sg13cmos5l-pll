#!/usr/bin/env python3
"""Generate the bias-trim decks and `klt sim` requests (DR-001 evidence).

    python3 sim/tools/fetch-reuse.py          # the locked charge pump
    python3 sim/sg13cmos5l-bias-trim/testbench/gen_requests.py

Three requests, all schematic level:

* dc      -- every code, up and down, VOUT swept, 5 MOS x 3 R x 3 T x 3 VDD
* mc      -- one bias instance swept through all eight codes under device
             mismatch, so adjacent codes share one mismatch draw
* startup -- transient from all nodes at 0 V with a supply ramp, pump output
             included, same PVT grid

The PDK is reached through the git-ignored link sim/build/pdk -> $PDK_ROOT, and
its files are staged to the worker, so the run uses the pinned revision and the
OSDI objects of the submitting host. (A literal $PDK_ROOT/... path would be
resolved against the worker image instead.)
"""
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LOCK = json.loads((ROOT / "reuse.lock.json").read_text())["sources"][0]
CP = f"../../build/reuse/{LOCK['commit']}/design/sg13cmos5l/netlist/cp.spice"
BIAS = "../../../design/netlist/bias_trim.spice"
NG = "../../build/pdk/ihp-sg13cmos5l/libs.tech/ngspice"
MOS = ["tt", "ff", "ss", "sf", "fs"]
RES = ["typ", "bcs", "wcs"]
TEMPS = [-40, 27, 125]
VDDS = [3.0, 3.3, 3.6]
CODES_UA = [2.5, 3.75, 5, 10, 11, 20, 40, 80]
NPTS = 21          # VOUT points: 0.3 V ... VDD - 0.4 V
IREF_UA = 10


def instance(tag, code, iref_node, bits=None):
    """One bias, with a 0 V ammeter in every pin. `bits` overrides `code`."""
    bits = bits or " ".join("vdd" if code >> i & 1 else "0" for i in (2, 1, 0))
    return [
        f"X{tag} {iref_node} {bits} ibp{tag} icp{tag} ibn{tag} icn{tag} vdd 0 bias_trim",
        f"Vibp{tag} pbp{tag} ibp{tag} 0", f"Vicp{tag} pcp{tag} icp{tag} 0",
        f"Vibn{tag} ibn{tag} pbn{tag} 0", f"Vicn{tag} icn{tag} pcn{tag} 0",
    ]


def dc_deck():
    d = ["* bias_trim + locked cp: all codes, VOUT swept, up and down",
         f".include {BIAS}", f".include {CP}",
         "Vdd vdd 0 3.3", "Vs s 0 0", "Vsel sel 0 0",
         "* sel=0: DN on (pump sinks). sel=1: UP on (pump sources).",
         "Bup up 0 v=v(sel)*v(vdd)", "Bdn dn 0 v=(1-v(sel))*v(vdd)"]
    for c in range(8):
        d += [f"Iref{c} vdd iref{c} {IREF_UA}u", *instance(c, c, f"iref{c}"),
              f"Xcp{c} up dn pbp{c} pcp{c} pbn{c} pcn{c} vo{c} vdd 0 cp",
              f"Bvo{c} vx{c} 0 v=0.3+v(s)*(v(vdd)-0.7)", f"Vo{c} vx{c} vo{c} 0"]
    return "\n".join(d) + "\n"


def dc_measurements():
    m = []
    mid = NPTS // 2
    for c in range(8):
        for pin in ("ibp", "icp", "ibn", "icn"):
            m.append((f"c{c}_{pin}_a", f"i(v{pin}{c})[{mid}]"))
        for node in ("pbp", "pcp", "pbn", "pcn"):
            m.append((f"c{c}_v{node}", f"v({node}{c})[{mid}]"))
        for k in range(NPTS):
            m.append((f"c{c}_dn{k:02d}", f"i(vo{c})[{k}]"))
            m.append((f"c{c}_up{k:02d}", f"-i(vo{c})[{NPTS + k}]"))
    return m


def mc_deck():
    # One instance for all codes: the mismatch draw is made when the circuit is
    # read, so it stays fixed while the DC sweep steps the code.
    # sel=0: DN on (pump sinks). sel=1: UP on (pump sources).
    d = ["* bias_trim + locked cp: one instance, code swept, up and down",
         f".include {BIAS}", f".include {CP}",
         "Vdd vdd 0 3.3", "Vcode code 0 0", "Vsel sel 0 0",
         "Bup up 0 v=v(sel)*v(vdd)", "Bdn dn 0 v=(1-v(sel))*v(vdd)"]
    d += [f"Bb{i} b{i} 0 v=v(vdd)*(floor((v(code)+0.25)/{1 << i})"
          f"-2*floor((v(code)+0.25)/{2 << i}))" for i in range(3)]
    d += [f"Iref0 vdd iref0 {IREF_UA}u", *instance(0, None, "iref0", "b2 b1 b0"),
          "Xcp0 up dn pbp0 pcp0 pbn0 pcn0 vo0 vdd 0 cp",
          "Bvo0 vx0 0 v=0.3+0.5*(v(vdd)-0.7)", "Vo0 vx0 vo0 0"]
    return "\n".join(d) + "\n"


def mc_measurements():
    """Sweep point k is code k with DN on, point 8 + k is code k with UP on."""
    m = []
    for c in range(8):
        m += [(f"c{c}_{pin}_a", f"i(v{pin}0)[{c}]") for pin in ("ibp", "icp", "ibn", "icn")]
        m += [(f"c{c}_dn10", f"i(vo0)[{c}]"), (f"c{c}_up10", f"-i(vo0)[{8 + c}]")]
    return m


def startup_deck():
    # a: IREF source starts with the supply (its compliance ends at VDD).
    # b: supply up first, IREF switched on at 30 us.
    iref = f"{IREF_UA}u*min(1,max(0,(v(vdd)-v({{n}}))/0.3))"
    d = ["* bias_trim + locked cp: start from all nodes at 0 V",
         f".include {BIAS}", f".include {CP}",
         "Vdd vdd 0 pwl(0 0 10u 3.3)", "Ven en 0 pwl(0 0 30u 0 31u 1)"]
    for tag, code, late in (("a0", 0, False), ("a7", 7, False), ("b0", 0, True), ("b7", 7, True)):
        gate = "v(en)*" if late else ""
        d += [f"Biref{tag} vdd iref{tag} i={gate}{iref.format(n=f'iref{tag}')}",
              *instance(tag, code, f"iref{tag}"),
              f"Xcp{tag} 0 0 pbp{tag} pcp{tag} pbn{tag} pcn{tag} vo{tag} vdd 0 cp",
              # the pump output starts unpowered and follows the supply up to 1.5 V
              f"Bvo{tag} vo{tag} 0 v=min(v(vdd),1.5)"]
    return "\n".join(d) + "\n"


def startup_measurements():
    m = []
    for tag, code in (("a0", 0), ("a7", 7), ("b0", 0), ("b7", 7)):
        # initial condition: the pump output at the first time step
        m.append({"name": f"{tag}_vout_t0_v",
                  "spice": f".meas tran {tag}_vout_t0_v find v(vo{tag}) at=20n"})
        for pin in ("ibp", "icp", "ibn", "icn"):
            vec = f"i(v{pin}{tag})"
            for label, t in (("t60", "60u"), ("t100", "100u")):
                m.append({"name": f"{tag}_{pin}_{label}_a",
                          "spice": f".meas tran {tag}_{pin}_{label}_a find {vec} at={t}"})
    return m


def request(netlist, analysis, measurements, process, temps, vdds, extra=None, timeout_s=900):
    req = {
        "engine": "ngspice",
        "netlist": netlist,
        "netlist_source": "schematic",
        "models": {"lib": f"{NG}/models/cornerMOShv.lib"},
        "analysis": analysis,
        "measurements": measurements,
        "corners": {"process": process, "temperature_c": temps, "supply_v": {"vdd": vdds}},
        "options": {
            "osdi_preload": [f"{NG}/osdi/{n}.osdi"
                             for n in ("psp103", "psp103_nqs", "r3_cmc", "mosvar")],
            "stage_model_inputs": True,
            "ngspice_init": ["set numdgt=10", "set num_threads=1"],
            "timeout_s": timeout_s,
            "keep_artifacts": True,
        },
        "backend": "batch",
        "batch": {"capacity_wait_s": 600, "job_timeout_s": 3400},
    }
    req.update(extra or {})
    return req


def bundle(mos, res, suffix=""):
    return {"name": f"{mos}_r{res}{suffix}",
            "sections": [f"mos_{mos}{suffix}",
                         {"lib": f"{NG}/models/cornerRES.lib", "section": f"res_{res}{suffix}"}]}


def write(name, text):
    (HERE / name).write_text(text)


def link_pdk():
    link = ROOT / "sim" / "build" / "pdk"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink():
        link.unlink()
    link.symlink_to(Path(os.environ["PDK_ROOT"]).resolve())


def main():
    link_pdk()
    grid = [bundle(m, r) for m in MOS for r in RES]
    write("tb_dc.sp", dc_deck())
    exprs = [{"name": n, "expr": e, "unit": "V" if "_vp" in n else "A"} for n, e in dc_measurements()]
    write("dc.request.json", json.dumps(request(
        "tb_dc.sp", {"kind": "dc", "args": "Vs 0 1 0.05 Vsel 0 1 1"}, exprs,
        grid, TEMPS, VDDS), indent=1) + "\n")
    write("tb_mc.sp", mc_deck())
    write("mc.request.json", json.dumps(request(
        "tb_mc.sp", {"kind": "dc", "args": "Vcode 0 7 1 Vsel 0 1 1"},
        [{"name": n, "expr": e, "unit": "A"} for n, e in mc_measurements()],
        [bundle("tt", "typ", "_mismatch")], TEMPS, [3.3],
        extra={"monte_carlo": {"n": 100, "seed": 5, "vary": "mismatch",
                               "quantiles": [0.5, 50, 99.5]}}), indent=1) + "\n")
    write("tb_startup.sp", startup_deck())
    su = request("tb_startup.sp", {"kind": "tran", "args": "20n 100u uic"},
                 startup_measurements(), grid, TEMPS, VDDS)
    su["corners"]["supply_waveforms"] = ["vdd"]
    write("startup.request.json", json.dumps(su, indent=1) + "\n")


if __name__ == "__main__":
    main()
