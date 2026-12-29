#!/usr/bin/env python3
"""Write the `klt sim` requests for the VCO range bench (issue #4).

Usage: gen.py <workdir>   (after sim/tools/fetch-reuse.py)

The grid is declared here, before any run. Requests are written to
<workdir>/<name>.request.json with their netlists beside them; run.sh submits
them.
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
ROOT = BENCH.parents[1]
REUSE = ROOT / "sim/build/reuse/ed38c2847a5e5288d55516b733421a5e5ed4a6c4"
SNAP = BENCH / "netlist-snapshots"

VCTRL = [0.3, 0.9, 1.5, 2.1, 2.7]
TEMPS = [-40, 27, 125]
SUPPLIES = [2.97, 3.3, 3.63]  # 3.63 V is above the PDK's HV rating: see #14

# MOS corner -> (resistor section, capacitor section), declared pairing.
PAIR = {"tt": ("typ", "typ"), "ss": ("wcs", "wcs"), "ff": ("bcs", "bcs"),
        "sf": ("typ", "typ"), "fs": ("typ", "typ")}
# Crossed resistor corners, the check that the pairing is not hiding the bound.
CROSS = {"ss": ("bcs", "wcs"), "ff": ("wcs", "bcs")}


def bundle(name, mos, res, cap):
    base = "libs.tech/ngspice/models/"
    return {"name": name, "sections": [
        f"mos_{mos}",
        {"lib": base + "cornerRES.lib", "section": f"res_{res}"},
        {"lib": base + "cornerCAP.lib", "section": f"cap_{cap}"}]}


def pins(netlist, top):
    lines = netlist.read_text().splitlines()
    for i, line in enumerate(lines):
        if line.lower().startswith(f".subckt {top} "):
            card = line
            for more in lines[i + 1:]:
                if not more.startswith("+"):
                    break
                card += more[1:]
            return card.split()[2:]
    raise SystemExit(f"no .subckt {top} in {netlist}")


SCHEMATIC = {
    "sch": REUSE / "design/sg13cmos5l/netlist/vco.spice",
    "schold": REUSE / "sim/sg13cmos5l-vco-kvco-table/netlist-snapshots/vco.spice",
}


def ngspice_cards(text):
    """Make the cards of klt 729ee531 parseable. It writes PDK resistors as 3-node `R` cards, which ngspice
    cannot parse (klayout-tools#1157). Respell them as the PDK subcircuit call;
    nodes, model, W and L are unchanged. It also writes hierarchical net names
    with `_` for `.` (klayout-tools#2145) and gives its MoM capacitor's size in
    microns, not metres (klayout-tools#2355). A no-op on the pinned extractor."""
    text = re.sub(r"(?m)^(X\S+ \S+ \S+ cap_cmom\w) PARAMS: W=([\d.]+) L=([\d.]+)$",
                  r"\1 w=\2u l=\3u mmin=1 mmax=4 feed=double", text)
    text = "\n".join(
        ln if ln.startswith("*") else
        re.sub(r"(?<![\w.])[A-Za-z_][\w$]*(?:\.[A-Za-z_][\w$]*)+",
               lambda m: m[0].replace(".", "_"), ln)
        for ln in text.split("\n"))
    return re.sub(r"(?m)^R(\S+) (\S+) (\S+) (\S+) [-+\d.eE]+ (r\w+) L=(\S+) W=(\S+)$",
                  lambda m: f"X{m[1]} {m[2]} {m[3]} {m[4]} {m[5]} "
                            f"w={m[7].lower()} l={m[6].lower()} m=1 b=0", text)


ATTRIBUTION = ("sch", "schold",
               "20260921-klt729ee531", "20260921-klt06e558f0",
               "20261225-klt729ee531", "20261225-klt06e558f0",
               "20261225-nodecap-klt06e558f0")
# Netlists that also get each class of parasitic removed in turn.
STRIPPED = ("20260921-klt06e558f0", "20261225-klt06e558f0",
            "20261225-nodecap-klt06e558f0")
ARMS = {"sch": "sch", "ext": "20261225-nodecap-klt06e558f0",
        "asis": "20261225-klt06e558f0"}
VTH = 1.5  # crossing level; inside the swing at every supply, period unaffected


def stripped(text):
    """{tag: netlist text} with one class of parasitic removed (R -> 1 mohm,
    C -> 1 aF; deleting the capacitors outright stalls the solver)."""
    lines = text.splitlines()
    rails = re.compile(r"^R(VDD_VCO|GND_VCO)_t\d+ (\S+) (\S+) \S+$")
    star = re.compile(r"^R(?!vsubs)[A-Za-z]\w*_t\d+ (\S+) (\S+) \S+$")
    out = {
        "noRrail": [rails.sub(r"R\1\2_x \2 \3 1m", ln) for ln in lines],
        "noR": [star.sub(lambda m: f"R{m[1]}_x {m[1]} {m[2]} 1m", ln) for ln in lines],
        "noC": [re.sub(r"^(C\S+ \S+ \S+) \S+$", r"\1 1e-18", ln) for ln in lines],
    }
    out["devonly"] = [re.sub(r"^(C\S+ \S+ \S+) \S+$", r"\1 1e-18", ln) for ln in out["noR"]]
    return {tag: "\n".join(v) + "\n" for tag, v in out.items()}


def dut(work, variant, text, tag):
    """One device under test with private names. Returns (cards, ring nodes).

    `tag` is "" for a single-DUT deck, else a suffix for subcircuits and nodes.
    """
    schematic = variant.split("-")[0] in ("sch", "schold")
    if schematic:
        for name in ("vco_bias", "vco_stage", "inv2x_hv", "vco"):
            text = re.sub(rf"(?m)^(\.subckt\s+){name}(?=\s)", rf"\g<1>{name}{tag}", text)
            text = re.sub(rf"(?m)^(X.*\s){name}(\s*)$", rf"\g<1>{name}{tag}\2", text)
        inst = f"Xdut VCTRL B0 B1 CLK VDD_VCO GND_VCO vco{tag}"
        ring = [f"v(xdut.ring{i})" for i in range(1, 6)]
    else:
        text = ngspice_cards(text)
        path = work / "pins.tmp"
        path.write_text(text)
        nodes = pins(path, "pll_vco")
        path.unlink()
        text = re.sub(r"(?mi)^(\.(?:subckt|ends)\s+)pll_vco\b", rf"\g<1>pll_vco{tag}", text)
        inst = "Xdut " + " ".join(nodes) + f" pll_vco{tag}"
        ring = [f"v(ring{i})" for i in range(1, 6)]
    (work / f"{variant}{tag}.sp").write_text(text)
    return f".include {variant}{tag}.sp", inst, ring


def deck(work, name, variants):
    """One testbench over the netlists in `variants` ({tag: (variant, text)}).

    With several, the `sel` parameter instantiates exactly one of them per
    point, so they share no matrix and all drive the same CLK node.
    """
    lines = [f"* VCO open loop: {name}",
             ".param vsup=3.3 vc=1.5 b0on=0 b1on=0 sel=0",
             "Vdd VDD_VCO 0 dc {vsup}",
             "Vgnd GND_VCO 0 dc 0",
             "Vc VCTRL 0 dc {vc}",
             "Vb0 B0 0 dc {b0on*vsup}",
             "Vb1 B1 0 dc {b1on*vsup}",
             "Vsubs vsubs 0 dc 0",
             "Vsub sub! 0 dc 0",
             ".global sub! vsubs"]
    chosen = []
    for index, (tag, (variant, text)) in enumerate(variants.items()):
        include, inst, ring = dut(work, variant, text, tag)
        ic = ".ic " + " ".join(f"{n}={v}" for n, v in zip(ring, [3.0, 0, 3.0, 0, 0]))
        lines.append(include)
        chosen.append((index, [inst, ic]))
    for index, cards in chosen:
        lines += cards if len(chosen) == 1 else [f".if (sel == {index})", *cards, ".endif"]
    (work / f"tb_{name}.sp").write_text("\n".join(lines) + "\n")
    return f"tb_{name}.sp"


def meas():
    edge = f"trig v(clk) val={VTH} rise={{a}} td=15n targ v(clk) val={VTH} rise={{b}} td=15n"
    cards = {"per4_s": edge.format(a=3, b=7), "late4_s": edge.format(a=7, b=11),
             "vhi_v": "max v(clk) from=20n to=300n", "vlo_v": "min v(clk) from=20n to=300n"}
    return [{"name": k, "spice": f".meas tran {k} {v}"} for k, v in cards.items()]


def request(work, name, variants, process, temps, params, step="20p", timeout=600):
    req = {
        "engine": "ngspice",
        "netlist": deck(work, name, variants),
        "models": {"pdk": "ihp-sg13cmos5l",
                   "lib": "libs.tech/ngspice/models/cornerMOShv.lib"},
        "corners": {"process": process, "temperature_c": temps, "params": params},
        "analysis": {"kind": "tran", "args": f"{step} 300n"},
        "measurements": meas(),
        "options": {
            "stage_model_inputs": True,
            "osdi_preload": [
                os.environ["PDK_ROOT"] + "/ihp-sg13cmos5l/libs.tech/ngspice/osdi/" + o
                for o in ("psp103.osdi", "psp103_nqs.osdi", "mosvar.osdi",
                          "r3_cmc.osdi", "cap_cmomi.osdi")],
            "timeout_s": timeout,
            "threads_per_worker": 1,
        },
    }
    (work / f"{name}.request.json").write_text(json.dumps(req, indent=1) + "\n")


def grid(vsup, vctrl, b0, b1):
    """The cross product, row by row: klt zips `corners.params` by index."""
    rows = [(s, v, x, y) for s in vsup for y in b1 for x in b0 for v in vctrl]
    return {name: [row[i] for row in rows]
            for i, name in enumerate(("vsup", "vc", "b0on", "b1on"))}


def netlist_text(variant):
    path = SCHEMATIC.get(variant) or SNAP / f"layout-{variant}.spice"
    return path.read_text()


def main():
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=True)
    full = [bundle(c, c, *PAIR[c]) for c in PAIR]
    full += [bundle(f"{c}-res{r}", c, r, cap) for c, (r, cap) in CROSS.items()]
    # Main grid, one job per arm: (5 paired + 2 crossed bundles) x 3 T x
    # 3 supplies x 4 bands x 5 VCTRL.
    for arm, variant in ARMS.items():
        request(work, f"main_{arm}", {"": (variant, netlist_text(variant))}, full, TEMPS,
                grid(SUPPLIES, VCTRL, [0, 1], [0, 1]))
    # The other 8 MOS x resistor pairs, so that all 5 x 3 are covered at every
    # supply and temperature (135 points, as DR-001 in PR #10 lists them). VCTRL
    # endpoints only: the main grid shows the curves are monotonic.
    done = {(c, PAIR[c][0]) for c in PAIR} | {(c, r) for c, (r, _) in CROSS.items()}
    rest = [bundle(f"{c}-res{r}", c, r, r) for c in PAIR for r in ("typ", "bcs", "wcs")
            if (c, r) not in done]
    for arm, variant in ARMS.items():
        request(work, f"fill_{arm}", {"": (variant, netlist_text(variant))}, rest, TEMPS,
                grid(SUPPLIES, [VCTRL[0], VCTRL[-1]], [0, 1], [0, 1]))
    # Attribution: every netlist side by side in one deck, tt 27 C 3.3 V band 00.
    variants = [(v, netlist_text(v)) for v in ATTRIBUTION]
    variants += [(f"{base}-{tag}", text) for base in STRIPPED
                 for tag, text in stripped(netlist_text(base)).items()]
    point = grid([3.3], [0.3, 0.9, 1.5, 1.65, 2.1, 2.7], [0], [0])
    rows = len(point["vc"])
    point = {k: v * len(variants) for k, v in point.items()}
    point["sel"] = [i for i in range(len(variants)) for _ in range(rows)]
    request(work, "attr", {f"_{i}": v for i, v in enumerate(variants)},
            [bundle("tt", "tt", "typ", "typ")], [27], point)
    (work / "attr.names.json").write_text(
        json.dumps([v for v, _ in variants], indent=1) + "\n")
    # Timestep convergence on the fastest corner: one unit each, so klt keeps it local.
    fast = [bundle("ff", "ff", "bcs", "bcs")]
    for arm in ("sch", "ext"):
        for step in ("20p", "5p"):
            request(work, f"conv_{arm}_{step}", {"": (ARMS[arm], netlist_text(ARMS[arm]))},
                    fast, [-40], grid([3.63], [2.7], [1], [1]), step)


if __name__ == "__main__":
    main()
