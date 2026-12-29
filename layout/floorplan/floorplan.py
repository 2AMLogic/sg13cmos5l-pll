#!/usr/bin/env python3
"""Assemble the pll_top floorplan and measure its outline (issue #9).

The six sub-blocks are the pinned sibling GDS cells, placed unedited. What has
no layout (bias_trim, the divider redraw, extra supply decoupling) is a
placeholder rectangle of estimated size. This is a floorplan: nothing is
routed, and it is neither DRC- nor LVS-checked.

    python3 sim/tools/fetch-reuse.py            # once
    python3 layout/floorplan/floorplan.py       # writes report.json, abstract.gds
    python3 layout/floorplan/floorplan.py --check   # recompute and compare

klt is the commit pinned in layout/toolchain.json, run through uvx; set
KLT="/path/to/klt" to use an installed one.
"""

import argparse
import collections
import json
import math
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "sim"))
from harness import reuse  # noqa: E402

BUILD = HERE / "build"
REPORT = HERE / "report.json"
ABSTRACT = HERE / "abstract.gds"

RECORD = "layout/sg13cmos5l-pll/reports/20261225-163316-cc8284e2"
OBJECTS = "layout/sg13cmos5l-pll/reports/objects"
GDS = {  # block: SHA-256 of pll_<block>.gds in RECORD
    "pfd": "30588e30497221d5211eec168e71a1e326a821c65e4cb43b18aab622729f16a7",
    "cp": "80a59b149f4342b455ffb4bdd4b72d93732fef4fa52c4b4a6d1626e88dfc577f",
    "loop_filter": "8a3c9e3ee57f2b414133b9a4b0ff7a0cf3a8be889940cfaa3780587565debce3",
    "vco": "72577aed7432919c03b374bedae6c1b6e1a1a5ca90ced00cbec7244d2395dd30",
    "divider_chain": "7a6e5b3e85ba11c7324115fcbb60fec17e3c8803742ce12a896374874b0d0d28",
    "lock_detector": "54bea524f81541c7c3be3fdad14423acf47eb7a0972c07932701c3e691ac2afc",
}
# The VCO's own MoM decap cell, the unit for the extra-decoupling allowance.
DECAP_SHA = "068778e4cfe3e6932c50ffb64bb7faf80831ea6bd167a74d7da00720e18f4b72"

# --- assumptions (not measurements) ----------------------------------------
SPACING_UM = 20.0  # channel between blocks: guard ring, signal and supply wires
MARGIN_UM = 20.0   # around the outside: macro guard ring and supply ring
SD_PITCH_UM = 0.38      # device footprint: source/drain contact column
DEVICE_EDGE_UM = 0.60   # device footprint: added across the width / resistor
DECAP_DOMAINS = 3       # supplies with no decap in any netlist, see record
DIVIDER_ALLOWANCE = 0.10  # of the stale divider box, for the redraw (#735)
ARRAY_OVERHEAD = 2.0    # bias_trim: wiring, wells, taps around the device arrays
ARRAY_OVERHEAD_CASES = (1.5, 3.0)
SPACING_CASES_UM = (0.0, 10.0, 20.0, 40.0)
MARKER_LAYER = [189, 4]

UNITS = {"f": 1e-9, "p": 1e-6, "n": 1e-3, "u": 1.0, "m": 1e3}


def um(text):
    m = re.fullmatch(r"([0-9.eE+-]+?)([fpnum]?)", text.lower())
    return float(m.group(1)) * (UNITS[m.group(2)] if m.group(2) else 1e6)


def flatten(spice, top):
    """Counter of (model, w_um, l_um, ng) device instances under ``top``."""
    subckts, current = {}, None
    for line in spice.splitlines():
        words = line.split()
        if not words or line.startswith("*"):
            continue
        if words[0].lower() == ".subckt":
            current = subckts.setdefault(words[1].lower(), [])
        elif words[0].lower() == ".ends":
            current = None
        elif current is not None:
            current.append(words)

    def walk(name):
        total = collections.Counter()
        for words in subckts[name]:
            params = {k.lower(): v for k, _, v in
                      (w.partition("=") for w in words if "=" in w)}
            plain = [w for w in words if "=" not in w]
            if plain[-1].lower() in subckts:
                total.update(walk(plain[-1].lower()))
                continue
            model = next((m for w in reversed(plain) for m in
                          ("nmos", "pmos", "nfet", "pfet", "rppd", "rhigh", "cap_cmomi")
                          if w.lower().endswith(m)), None)
            if model is None:
                raise ValueError(f"unrecognised device: {' '.join(words)}")
            model = model.replace("fet", "mos")
            key = (model, round(um(params["w"]), 4), round(um(params["l"]), 4),
                   int(params.get("ng", 1)))
            total[key] += int(params.get("m", 1))
        return total

    return walk(top.lower())


def footprint_um2(devices):
    """Device footprints of MOS and resistors; a density yardstick only."""
    total = 0.0
    for (model, w, l, ng), count in devices.items():
        if model.endswith("mos"):
            total += count * (ng * (l + SD_PITCH_UM) + SD_PITCH_UM) * (w / ng + DEVICE_EDGE_UM)
        elif model.startswith("r"):
            total += count * (w + DEVICE_EDGE_UM) * (l + 2 * DEVICE_EDGE_UM)
    return total


def device_arrays(devices):
    """Draw each unit-device group with klt's array generators and measure it."""
    groups = []
    for (model, w, l, ng), count in sorted(devices.items()):
        path = BUILD / f"array_{model}_{w:g}_{l:g}_{ng}.gds"
        if model.endswith("mos"):
            rows = max(1, int(math.sqrt(count)))
            generator = "mos_array"
            params = {"w_um": w / ng, "l_um": l, "fingers": ng, "rows": rows,
                      "cols": math.ceil(count / rows), "gate_contact": True,
                      "flavor": "nfet" if model == "nmos" else "pfet"}
        else:
            generator = "res_array"
            params = {"width_um": w, "length_um": l, "num": count, "flavor": model}
        klt("gen", generator, "--pdk", "ihp-sg13cmos5l", "--params", json.dumps(params),
            "-o", str(path), "--format", "json")
        box = klt("stats", str(path), "--format", "json")["bbox_um"]
        groups.append({"model": model, "w_um": w, "l_um": l, "ng": ng, "units": count,
                       "box_um2": round(box["width"] * box["height"], 1)})
    return groups


def pack(items):
    """Smallest-area slicing floorplan of ``items`` ({name: [(w, h), ...]}).

    Returns (w, h, {name: (x, y, w, h)}). Blocks are not rotated; a name with
    several shapes is a soft block and the packer picks one.
    """
    names = sorted(items)
    best = {}

    def prune(shapes):
        kept, low = [], math.inf
        for shape in sorted(shapes, key=lambda s: (s[0], s[1])):
            if shape[1] < low - 1e-9:
                kept.append(shape)
                low = shape[1]
        return kept

    for mask in range(1, 1 << len(names)):
        members = [n for i, n in enumerate(names) if mask >> i & 1]
        if len(members) == 1:
            best[mask] = prune([(w, h, {members[0]: (0.0, 0.0, w, h)})
                                for w, h in items[members[0]]])
            continue
        shapes = []
        part = (mask - 1) & mask
        while part:
            other = mask ^ part
            if part > other:
                for aw, ah, a in best[part]:
                    for bw, bh, b in best[other]:
                        for dx, dy, w, h in ((aw, 0, aw + bw, max(ah, bh)),
                                             (0, ah, max(aw, bw), ah + bh)):
                            moved = {n: (x + dx, y + dy, p, q)
                                     for n, (x, y, p, q) in b.items()}
                            shapes.append((w, h, {**a, **moved}))
            part = (part - 1) & mask
        best[mask] = prune(shapes)
    return min(best[(1 << len(names)) - 1], key=lambda s: (s[0] * s[1], s[0]))


def floorplan(sizes, spacing, margin):
    """Pack with a channel between blocks and a margin around the outside."""
    w, h, placed = pack({n: [(a + spacing, b + spacing) for a, b in shapes]
                         for n, shapes in sizes.items()})
    placed = {n: (round(x + margin, 3), round(y + margin, 3),
                  round(p - spacing, 3), round(q - spacing, 3))
              for n, (x, y, p, q) in placed.items()}
    return (round(w - spacing + 2 * margin, 3),
            round(h - spacing + 2 * margin, 3), placed)


def soft(area):
    """Candidate shapes for an undrawn block: aspect (w/h) 1 to 16."""
    out = []
    for aspect in (1, 2, 4, 8, 16):
        w = math.ceil(math.sqrt(area * aspect))
        out.append((w, math.ceil(area / w)))
    return out


def klt(*args):
    command = os.environ.get("KLT")
    if command:
        command = shlex.split(command)
    else:
        pin = json.loads((REPO / "layout/toolchain.json").read_text())["klt_install"]
        command = ["uvx", "--from", pin, "klt"]
    result = subprocess.run([*command, *args], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"klt {args[0]} failed ({result.returncode}):\n{result.stdout}{result.stderr}")
    return json.loads(result.stdout)


def rect(name, w, h, layer=MARKER_LAYER):
    path = BUILD / f"{name}.gds"
    params = {"shapes": [{"layer": layer, "rect_um": [0, 0, w, h]}],
              "labels": [{"text": name, "at_um": [w / 2, h / 2], "layer": layer}]}
    klt("draw", "--params", json.dumps(params), "--cell-name", name,
        "-o", str(path), "--format", "json")
    return path


def measure():
    lock = [*(f"{OBJECTS}/{sha}" for sha in (*GDS.values(), DECAP_SHA)),
            *(f"{RECORD}/{b}.reference.spice" for b in GDS),
            *(f"design/sg13cmos5l/netlist/{b}.spice" for b in GDS)]
    inputs = {i.path: i for i in reuse.load_inputs(lock)}
    BUILD.mkdir(parents=True, exist_ok=True)

    blocks, files = {}, {}
    for block, sha in {**GDS, "decap_cell": DECAP_SHA}.items():
        files[block] = BUILD / f"pll_{block}.gds"
        files[block].write_bytes(inputs[f"{OBJECTS}/{sha}"].data)
        stats = klt("stats", str(files[block]), "--format", "json")
        box = stats["bbox_um"]
        blocks[block] = {"gds_sha256": sha, "cell": stats["top_cell"],
                         "width_um": round(box["width"], 3),
                         "height_um": round(box["height"], 3)}
    decap = blocks.pop("decap_cell")

    for block, entry in blocks.items():
        pinned = flatten(inputs[f"design/sg13cmos5l/netlist/{block}.spice"].data.decode(), block)
        drawn = flatten(inputs[f"{RECORD}/{block}.reference.spice"].data.decode(), block)
        entry["gds_matches_pinned_netlist"] = pinned == drawn
        entry["devices_pinned"] = sum(pinned.values())
        entry["devices_drawn"] = sum(drawn.values())
        entry["footprint_pinned_um2"] = round(footprint_um2(pinned), 1)
        entry["footprint_drawn_um2"] = round(footprint_um2(drawn), 1)

    bias = flatten((REPO / "design/netlist/bias_trim.spice").read_text(), "bias_trim")
    arrays = device_arrays(bias)
    array_area = sum(g["box_um2"] for g in arrays)
    bias_area = array_area * ARRAY_OVERHEAD
    # the alternative: bias_trim drawn as sparsely as the sibling draws cp
    cp = blocks["cp"]
    strip_ratio = cp["width_um"] * cp["height_um"] / cp["footprint_drawn_um2"]

    divider = blocks["divider_chain"]
    decap_area = DECAP_DOMAINS * decap["width_um"] * decap["height_um"]

    sizes = {b: [(e["width_um"], e["height_um"])] for b, e in blocks.items()}
    grown = round(divider["width_um"] * (1 + DIVIDER_ALLOWANCE), 3)
    sizes["divider_chain"] = [(grown, divider["height_um"])]
    sizes["bias_trim"] = soft(bias_area)
    sizes["decap_extra"] = soft(decap_area)

    width, height, placed = floorplan(sizes, SPACING_UM, MARGIN_UM)

    # compose the real cells and placeholders, then measure the result
    cells = {b: (files[b], blocks[b]["cell"]) for b in blocks}
    for name in ("bias_trim", "decap_extra"):
        cells[name] = (rect(name, placed[name][2], placed[name][3]), name)
    extra = round(grown - divider["width_um"], 3)
    cells["divider_redraw"] = (rect("divider_redraw", extra, divider["height_um"]),
                               "divider_redraw")
    cells["outline"] = (rect("outline", width, height, [189, 0]), "outline")
    origin = {n: placed[n][:2] for n in placed}
    origin["outline"] = (0.0, 0.0)
    origin["divider_redraw"] = (
        round(placed["divider_chain"][0] + divider["width_um"], 3),
        placed["divider_chain"][1])
    request = {
        "pdk": {"variant": "ihp-sg13cmos5l"},
        "blocks": [{"id": n, "cell": {"gds_path": str(p), "cell_name": c}}
                   for n, (p, c) in sorted(cells.items())],
        "placement": {"strategy": "explicit", "order": sorted(cells),
                      "target_bbox_um": {n: {"x": x, "y": y} for n, (x, y) in origin.items()}},
        "options": {"output": str(BUILD / "pll_top_floorplan.gds"),
                    "cell_name": "pll_top_floorplan"},
    }
    request_path = BUILD / "compose.request.json"
    request_path.write_text(json.dumps(request, indent=2))
    klt("gen-compose", str(request_path), "--format", "json")
    box = klt("stats", str(BUILD / "pll_top_floorplan.gds"), "--format", "json")["bbox_um"]
    measured = (round(box["width"], 3), round(box["height"], 3))
    if measured != (width, height):
        sys.exit(f"composed outline {measured} differs from packed {(width, height)}")

    shapes = [{"layer": [189, 0], "rect_um": [0, 0, width, height]}]
    labels = []
    for name, (x, y, w, h) in sorted(placed.items()):
        shapes.append({"layer": MARKER_LAYER, "rect_um": [x, y, round(x + w, 3), round(y + h, 3)]})
        labels.append({"text": name, "at_um": [round(x + w / 2, 3), round(y + h / 2, 3)],
                       "layer": MARKER_LAYER})
    klt("draw", "--params", json.dumps({"shapes": shapes, "labels": labels}),
        "--cell-name", "pll_top_floorplan_abstract", "-o", str(ABSTRACT), "--format", "json")

    mm2 = lambda um2: round(um2 / 1e6, 4)
    boxes = sum(e["width_um"] * e["height_um"] for e in blocks.values())
    estimates = {"bias_trim": mm2(bias_area),
                 "divider_redraw": mm2((grown - divider["width_um"]) * divider["height_um"]),
                 "decap_extra": mm2(decap_area)}
    outline = width * height
    sensitivity = {}
    for spacing in SPACING_CASES_UM:
        w, h, _ = floorplan(sizes, spacing, spacing)
        sensitivity[f"spacing_and_margin_{spacing:g}um"] = mm2(w * h)
    cases = {f"bias_overhead_{k:g}": array_area * k for k in ARRAY_OVERHEAD_CASES}
    cases["bias_as_sibling_strip"] = footprint_um2(bias) * strip_ratio
    for name, area in cases.items():
        w, h, _ = floorplan({**sizes, "bias_trim": soft(area)}, SPACING_UM, MARGIN_UM)
        sensitivity[name] = mm2(w * h)

    return {
        "sibling": {"repo": "2AMLogic/sg13g2-pll",
                    "commit": inputs[f"{OBJECTS}/{GDS['cp']}"].commit,
                    "layout_record": RECORD},
        "assumptions": {"spacing_um": SPACING_UM, "margin_um": MARGIN_UM,
                        "sd_pitch_um": SD_PITCH_UM, "device_edge_um": DEVICE_EDGE_UM,
                        "decap_domains": DECAP_DOMAINS,
                        "divider_allowance": DIVIDER_ALLOWANCE,
                        "array_overhead": ARRAY_OVERHEAD},
        "blocks": blocks,
        "decap_cell": decap,
        "bias_trim": {"devices": sum(bias.values()),
                      "arrays_um2": round(array_area, 1), "arrays": arrays,
                      "estimate_um2": round(bias_area, 1),
                      "sibling_cp_box_over_footprint": round(strip_ratio, 3)},
        "outline": {"width_um": width, "height_um": height, "area_mm2": mm2(outline)},
        "split_mm2": {"measured_block_boxes": mm2(boxes), "estimates": estimates,
                      "spacing_margin_and_dead_space":
                          mm2(outline - boxes - 1e6 * sum(estimates.values()))},
        "sensitivity_outline_mm2": sensitivity,
        "placement_um": {n: dict(zip(("x", "y", "w", "h"), placed[n])) for n in sorted(placed)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="recompute and compare with the committed report")
    args = parser.parse_args()
    committed = REPORT.read_text() if args.check else None
    text = json.dumps(measure(), indent=2) + "\n"
    if args.check:
        if text != committed:
            sys.exit("recomputed report differs from report.json")
        print("report.json reproduced")
    else:
        REPORT.write_text(text)
        outline = json.loads(text)["outline"]
        print(f"outline {outline['width_um']} x {outline['height_um']} um = "
              f"{outline['area_mm2']} mm2")


if __name__ == "__main__":
    main()
