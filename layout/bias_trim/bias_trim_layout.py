#!/usr/bin/env python3
"""Draw bias_trim from design/netlist/bias_trim.spice (issue #30).

    python3 layout/bias_trim/bias_trim_layout.py          # write the GDS and report
    python3 layout/bias_trim/bias_trim_layout.py --check  # fail if either is stale

Standard library only, so the check runs wherever the tests run.

Floorplan of the cell: horizontal rows of devices. Each row has its own Metal3
tracks over the devices, Metal2 stubs from each terminal to a track, and Metal4
trunks join the rows. The four mirror families are point-symmetric unit arrays.
DRC and LVS are run by verify.py; nothing here claims either.
"""

import argparse
import collections
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
NETLIST = REPO / "design/netlist/bias_trim.spice"
GDS = HERE / "bias_trim.gds"
REPORT = HERE / "report.json"
TOP = "bias_trim"

PORTS = ["IREF", "B2", "B1", "B0", "IBP", "ICP", "IBN", "ICN", "VDD", "VSS"]
POWER = ("VDD", "VSS")

# (layer, datatype)
ACTIV, GATPOLY, CONT, NSD, PSD = (1, 0), (5, 0), (6, 0), (7, 0), (14, 0)
M1, VIA1, M2, VIA2, M3, VIA3, M4, M4PIN = ((8, 0), (19, 0), (10, 0), (29, 0),
                                           (30, 0), (49, 0), (50, 0), (50, 2))
NWELL, TGO, SALBLOCK, EXTBLOCK, POLYRES = ((31, 0), (44, 0), (28, 0),
                                           (111, 0), (128, 0))

# All dimensions below are in nm (database unit 1 nm).
CONT_W, CONT_PITCH, ACT_ENC = 160, 340, 70
VIA, PAD = 190, 290          # via cut; landing pad / track / stub width
TRACK_PITCH = 500
M1_W = 260                   # source/drain column and tap strap
UNIT_GAP = 300               # between neighbouring unit devices' active
MIN_STUB = 500               # keeps every Metal2 shape above minimum area
TRUNK_SPACE = 300
TAP_EVERY = 28000            # tap rows: no device further than 14 um from one

#: The mirror families: (name, polarity, w, l) -> array of unit devices.
#: columns per row sets the array aspect.
FAMILIES = {
    "nmos_source": ("n", 2000, 8000, 44),
    "nmos_cascode": ("n", 4000, 1000, 180),
    "pmos_source": ("p", 4000, 8000, 44),
    "pmos_cascode": ("p", 8000, 1000, 180),
}
REFERENCE = {"nmos_source": "XMNRS", "nmos_cascode": "XMNRC",
             "pmos_source": "XMPRS", "pmos_cascode": "XMPRC"}


# --- netlist ---------------------------------------------------------------
def nm(text):
    m = re.fullmatch(r"([0-9.]+)u", text.lower())
    if not m:
        raise ValueError(f"unsupported dimension {text!r}")
    return round(float(m.group(1)) * 1000)


def parse(spice):
    subckts, current = {}, None
    for line in spice.splitlines():
        words = line.split()
        if not words or line.startswith("*"):
            continue
        if words[0].lower() == ".subckt":
            current = subckts.setdefault(words[1], {"ports": words[2:], "body": []})
        elif words[0].lower() == ".ends":
            current = None
        elif current is not None:
            current["body"].append(words)
    return subckts


def flatten(spice, top=TOP):
    """Flat devices: dicts of name, kind (n/p/r), nets, w, l, m."""
    subckts = parse(spice)
    if subckts[top]["ports"] != PORTS:
        raise ValueError(f"ports of {top} changed: {subckts[top]['ports']}")
    out = []

    def walk(cell, prefix, binding):
        def net(n):
            return binding.get(n, prefix + n)

        for words in subckts[cell]["body"]:
            params = {k.lower(): v for k, _, v in
                      (w.partition("=") for w in words if "=" in w)}
            plain = [w for w in words if "=" not in w]
            name, model, nets = prefix + plain[0], plain[-1], plain[1:-1]
            if model in subckts:
                ports = subckts[model]["ports"]
                walk(model, name + ".", dict(zip(ports, map(net, nets))))
                continue
            if model == "rppd":
                kind, nets = "r", nets  # two ends and the substrate
            elif model in ("sg13_hv_nmos", "sg13_hv_pmos"):
                kind = "n" if model.endswith("nmos") else "p"
                if int(params.get("ng", 1)) != 1:
                    raise ValueError(f"{name}: only ng=1 is drawn")
                if net(nets[3]) != {"n": "VSS", "p": "VDD"}[kind]:
                    raise ValueError(f"{name}: body is not on the rail")
            else:
                raise ValueError(f"unrecognised device: {' '.join(words)}")
            out.append({"name": name, "kind": kind, "nets": [net(n) for n in nets],
                        "w": nm(params["w"]), "l": nm(params["l"]),
                        "m": int(params.get("m", 1))})

    walk(top, "", {p: p for p in PORTS})
    return out


# --- geometry --------------------------------------------------------------
def rect(layer, x0, y0, x1, y1):
    return (layer, x0, y0, x1, y1)


def square(layer, x, y, size):
    h = size // 2
    return rect(layer, x - h, y - h, x - h + size, y - h + size)


def cuts(x, y0, y1):
    """A centred column of contacts inside active from y0 to y1."""
    n = (y1 - y0 - 2 * ACT_ENC - CONT_W) // CONT_PITCH + 1
    start = y0 + (y1 - y0 - ((n - 1) * CONT_PITCH + CONT_W)) // 2
    return [rect(CONT, x - CONT_W // 2, start + i * CONT_PITCH,
                 x + CONT_W // 2, start + i * CONT_PITCH + CONT_W) for i in range(n)]


def mos_unit(w, l):
    """(shapes, width, height, terminals) of one unit device, origin lower left.

    Terminals are (x, ylo, yhi): where a via may land for S, G, D.
    """
    ext = max(200, 520 - l // 2)           # gate edge to S/D contact centre
    side = ext + 150                       # gate edge to active edge
    length = l + 2 * side
    bot, top = 200, 200 + w
    xs, xg, xd = side - ext, side + l // 2, side + l + ext
    shapes = [rect(ACTIV, 0, bot, length, top),
              rect(GATPOLY, side, bot - 180, side + l, top + 180),
              rect(GATPOLY, xg - 150, top + 180, xg + 150, top + 500),
              square(CONT, xg, top + 340, CONT_W),
              rect(M1, xg - 150, top + 180, xg + 150, top + 520)]
    for x in (xs, xd):
        shapes += cuts(x, bot, top)
        shapes.append(rect(M1, x - M1_W // 2, bot, x + M1_W // 2, top))
    terminals = [(xs, bot + 150, top - 150), (xg, top + 350, top + 350),
                 (xd, bot + 150, top - 150)]
    return shapes, length, top + 550, terminals


def res_unit(w, l):
    """rppd, laid flat; the geometry klt's res_array draws at the pinned commit."""
    head = 560
    end = head + l
    shapes = [rect(GATPOLY, 0, 300, head, 300 + w),
              rect(GATPOLY, end, 300, end + head, 300 + w),
              rect(POLYRES, head, 300, end, 300 + w),
              rect(SALBLOCK, head, 100, end, 500 + w),
              rect(PSD, -250, 100, end + head + 250, 500 + w),
              rect(EXTBLOCK, -250, 100, end + head + 250, 500 + w)]
    mid = 300 + w // 2
    for x0 in (0, end):
        shapes.append(rect(M1, x0, 300, x0 + head, 300 + w))
        shapes.append(square(CONT, x0 + 280, mid, CONT_W))
    terminals = [(280, mid, mid), (end + 280, mid, mid)]
    return shapes, end + head, 500 + w, terminals


# --- matched arrays --------------------------------------------------------
def family_of(dev):
    for fam, (kind, w, l, _) in FAMILIES.items():
        if (dev["kind"], dev["w"], dev["l"]) == (kind, w, l):
            return fam
    return None


def segment_of(name):
    m = re.fullmatch(r"XM(IBP|ICP|IBN|ICN)[CS](\d)", name)
    return (m.group(1), int(m.group(2))) if m else (None, None)


def assign(family, devices):
    """{(row, col): device name}, point-symmetric about the array centre.

    Positions are taken as pairs (p, its 180-degree image), innermost rows
    first. Outputs of one segment (the P and N pin, or ICx/IBx) take alternate
    pairs, so each output with an even unit count has its centroid exactly on
    the array centre. An odd count is completed by one pair split between the
    two outputs, placed before the rest of the segment.
    """
    cols = FAMILIES[family][3]
    total = sum(d["m"] for d in devices)
    rows = -(-total // cols)
    rows += rows % 2
    pairs = sorted(((r, c) for r in range(rows // 2, rows) for c in range(cols)),
                   key=lambda p: (p[0], abs(2 * p[1] - (cols - 1)), p[1]))
    groups = collections.defaultdict(list)
    for d in devices:
        pin, seg = segment_of(d["name"])
        groups[d["name"] if seg is None else f"seg{seg}"].append(d)
    ref = REFERENCE[family]
    order = [k for k in ("seg4", "seg1", "seg2", ref, "seg0", "seg3", "XMPBS", "XMPBC",
                         "seg5", "seg6", "seg7") if k in groups]
    if sorted(order) != sorted(groups):
        raise ValueError(f"{family}: unexpected groups {sorted(groups)}")
    taken = iter(pairs)
    cells = {}

    def mirror(p):
        return rows - 1 - p[0], cols - 1 - p[1]

    for key in order:
        members = groups[key]
        left = {d["name"]: d["m"] for d in members}
        if len({d["m"] for d in members}) != 1:
            raise ValueError(f"{family} {key}: unequal outputs")
        if members[0]["m"] % 2:
            if len(members) != 2:
                raise ValueError(f"{family} {key}: odd unit count without a partner")
            p = next(taken)
            for name, pos in zip(left, (p, mirror(p))):
                cells[pos] = name
                left[name] -= 1
        while any(left.values()):
            for name in left:
                if left[name]:
                    p = next(taken)
                    cells[p] = cells[mirror(p)] = name
                    left[name] -= 2
    return rows, cols, cells


def centroid(points):
    return (sum(p[0] for p in points) / len(points),
            sum(p[1] for p in points) / len(points))


# --- placement -------------------------------------------------------------
def build(spice):
    devices = flatten(spice)
    by_name = {d["name"]: d for d in devices}
    fams = collections.defaultdict(list)
    loose = collections.defaultdict(list)
    for d in devices:
        fam = family_of(d)
        if fam and d["name"].startswith("XM"):
            fams[fam].append(d)
        else:
            loose[d["kind"]].append(d)
    if set(fams) != set(FAMILIES):
        raise ValueError(f"mirror families found: {sorted(fams)}")

    units = {}

    def unit(d):
        key = f"res_{d['w']}_{d['l']}" if d["kind"] == "r" else f"mos_{d['w']}_{d['l']}"
        if key not in units:
            units[key] = (res_unit if d["kind"] == "r" else mos_unit)(d["w"], d["l"])
        return key

    def packed(members):
        """One row of unrelated devices, every finger of m in netlist order."""
        row, x = [], 0
        for d in members:
            for _ in range(d["m"]):
                key = unit(d)
                row.append((key, x, d))
                x += units[key][1] + (1000 if d["kind"] == "r" else UNIT_GAP)
        return row

    arrays = {}

    def array_rows(fam):
        rows, cols, cells = assign(fam, fams[fam])
        key = unit(fams[fam][0])
        pitch = units[key][1] + UNIT_GAP
        arrays[fam] = {"rows": rows, "cols": cols, "cells": cells, "pitch": pitch,
                       "row_y": {}}
        return [(fam, r, [(key, c * pitch, by_name[cells[r, c]])
                          for c in range(cols) if (r, c) in cells])
                for r in range(rows) if any((r, c) in cells for c in range(cols))]

    plan = [("res", packed(loose["r"]))]
    plan += [("tap", "n")]
    plan += array_rows("nmos_source")
    plan += [("tap", "n")]
    plan += array_rows("nmos_cascode")
    plan += [("tap", "n"), ("logic", packed(loose["n"])), ("tap", "n"),
             ("well_edge",), ("tap", "p"), ("logic", packed(loose["p"])), ("tap", "p")]
    plan += array_rows("pmos_cascode")
    plan += [("tap", "p")]
    plan += array_rows("pmos_source")
    plan += [("tap", "p")]

    width = max(x + units[key][1] for item in plan if item[0] not in ("tap", "well_edge")
                for key, x, _ in item[-1])

    # centre narrower rows; arrays shift as a whole so symmetry is kept
    def shift(item):
        if item[0] in arrays:
            a = arrays[item[0]]
            span = (a["cols"] - 1) * a["pitch"] + units[item[2][0][0]][1]
        else:
            span = max(x + units[key][1] for key, x, _ in item[-1])
        return (width - span) // 2

    def tapped(plan):
        """Tap rows inside tall arrays, mirrored about the array's middle."""
        out = []
        for item in plan:
            if item[0] not in arrays:
                out.append(item)
                continue
            a = arrays[item[0]]
            n_rows = a["rows"]
            est = n_rows * max(units[item[2][0][0]][2] + 200, 8 * TRACK_PITCH)
            cuts_n = est // TAP_EVERY
            at = set()
            for k in range(1, cuts_n // 2 + 1):
                at |= {round(k * n_rows / (cuts_n + 1)), n_rows - round(k * n_rows / (cuts_n + 1))}
            if cuts_n % 2:
                at.add(n_rows // 2)
            if item[1] in at:
                out.append(("tap", FAMILIES[item[0]][0]))
            out.append(item)
        return out

    rows = []  # {"terms": [(net, x, ylo, yhi)], "placed": [(key, x)], ...}
    for item in tapped(plan):
        if item[0] == "well_edge":
            rows.append({"type": "gap"})
            continue
        if item[0] == "tap":
            rows.append({"type": "tap", "pol": item[1]})
            continue
        dx = shift(item)
        row = {"type": "dev", "array": item[0] if item[0] in arrays else None,
               "index": item[1] if item[0] in arrays else None,
               "kind": item[-1][0][2]["kind"], "placed": [], "terms": [],
               "dev_h": max(units[key][2] for key, _, _ in item[-1])}
        for key, x, d in item[-1]:
            row["placed"].append((key, x + dx, d["name"]))
            terminals = units[key][3]
            nets = d["nets"]
            if d["kind"] == "r":
                pins = [(nets[0], terminals[0]), (nets[1], terminals[1])]
            else:  # netlist order d g s; unit order s g d
                pins = [(nets[2], terminals[0]), (nets[1], terminals[1]),
                        (nets[0], terminals[2])]
            for net, (tx, lo, hi) in pins:
                row["terms"].append((net, x + dx + tx, lo, hi))
        rows.append(row)

    for row in rows:  # tap rows: a full-width strap with stubs to their track
        if row["type"] == "tap":
            net = {"n": "VSS", "p": "VDD"}[row["pol"]]
            row["terms"] = [(net, x, 500, 500)
                            for x in range(1000, width - 500, 10000)]
            row["dev_h"] = 900

    return finish(rows, units, width, arrays, devices)


def finish(rows, units, width, arrays, devices):
    """Trunks, tracks and all flat shapes."""
    occurs = collections.defaultdict(list)
    for i, row in enumerate(rows):
        for net, x, _, _ in row.get("terms", []):
            occurs[net].append((i, x))

    # --- Metal4 trunk positions -------------------------------------------
    used = []  # (x0, x1) including spacing

    def place(want, w):
        step = 0
        while True:
            for x in (want + step, want - step):
                lo, hi = x - w // 2, x - w // 2 + w
                if lo >= 0 and hi <= width and all(
                        hi + TRUNK_SPACE <= a or lo >= b + TRUNK_SPACE for a, b in used):
                    used.append((lo, hi))
                    return x
            step += 100
            if step > 2 * width:
                raise ValueError("no room for a trunk")

    trunks = collections.defaultdict(list)  # net -> [(x, width)]
    n_power = max(2, width // 30000)
    for net in POWER:
        for k in range(n_power):
            want = (2 * k + 1) * width // (2 * n_power) + (1500 if net == "VSS" else 0)
            trunks[net].append((place(want, 1000), 1000))
    for net in sorted(occurs, key=lambda n: (n not in PORTS, n)):
        if net in POWER:
            continue
        if net not in PORTS and len({i for i, _ in occurs[net]}) == 1:
            continue
        xs = sorted(x for _, x in occurs[net])
        w = 600 if net in PORTS else PAD
        trunks[net].append((place(xs[len(xs) // 2] // 100 * 100, w), w))

    # --- tracks (left-edge) and row heights --------------------------------
    shapes, y = [], 0
    spans = collections.defaultdict(list)  # net -> track centre y values
    row_box = []
    for row in rows:
        if row["type"] == "gap":
            row["height"] = 1600
            continue
        intervals = {}
        for net, x, _, _ in row["terms"]:
            lo, hi = intervals.get(net, (x, x))
            intervals[net] = (min(lo, x), max(hi, x))
        for net in intervals:
            xs = [x for x, _ in trunks.get(net, [])]
            if xs:
                lo, hi = intervals[net]
                if net not in POWER:
                    xs = xs[:1]
                intervals[net] = (min(lo, *xs), max(hi, *xs))
        ends, track = [], {}
        for net, (lo, hi) in sorted(intervals.items(), key=lambda kv: (kv[1], kv[0])):
            for t, end in enumerate(ends):
                if lo - end >= TRACK_PITCH:
                    break
            else:
                t = len(ends)
                ends.append(0)
            ends[t] = hi
            track[net] = t
        row["height"] = max(row["dev_h"] + 200, TRACK_PITCH * len(ends) + 200)
        row["intervals"], row["track"] = intervals, track
    # Devices sit at the bottom of their row, so a row's height is the step to the
    # next one. Mirrored steps are made equal: index symmetry is then y symmetry.
    indexed = {(r["array"], r["index"]): r for r in rows if r.get("array")}
    for (fam, index), row in indexed.items():
        other = indexed.get((fam, arrays[fam]["rows"] - 2 - index))
        if other:
            row["height"] = other["height"] = max(row["height"], other["height"])
    for row in rows:
        height = row["height"]
        if row["type"] == "gap":
            row_box.append((y, y + height))
            y += height
            continue
        intervals, track = row["intervals"], row["track"]
        row["y"] = y
        ty = {net: y + 300 + t * TRACK_PITCH for net, t in track.items()}
        for net, (lo, hi) in intervals.items():
            yy = ty[net]
            shapes.append(rect(M3, lo - PAD // 2, yy - PAD // 2,
                               max(hi + PAD // 2, lo + 500), yy + PAD // 2))
            for x, _ in trunks.get(net, []):
                if lo <= x <= hi:
                    shapes.append(square(VIA3, x, yy, VIA))
                    shapes.append(square(M4, x, yy, PAD))
                    spans[net].append(yy)
        for net, x, lo, hi in row["terms"]:
            yv = min(max(ty[net], y + lo), y + hi)
            yt = ty[net]
            a, b = min(yv, yt), max(yv, yt)
            if b - a < MIN_STUB - PAD:
                b = a + MIN_STUB - PAD
            shapes += [square(VIA1, x, yv, VIA), square(VIA2, x, yt, VIA),
                       rect(M2, x - PAD // 2, a - PAD // 2, x + PAD // 2, b + PAD // 2)]
        if row["type"] == "tap":
            shapes += tap_row(row["pol"], y, width)
        row_box.append((y, y + height))
        y += height
    total = y

    labels = []
    for net, places in trunks.items():
        for x, w in places:
            if net in PORTS:
                lo, hi = 0, total
            else:
                lo, hi = min(spans[net]) - PAD // 2, max(spans[net]) + PAD // 2
            shapes.append(rect(M4, x - w // 2, lo, x - w // 2 + w, max(hi, lo + 600)))
    for net in PORTS:
        if not trunks[net]:
            raise ValueError(f"port {net} has no trunk")
        labels.append((M4PIN, net, trunks[net][0][0], 500))

    # --- wells, implants, thick oxide --------------------------------------
    gap = next(i for i, r in enumerate(rows) if r["type"] == "gap")
    first_mos = next(i for i, r in enumerate(rows) if r["type"] == "tap")
    edge = 700
    n_top = row_box[gap - 1][1]
    p_bot = row_box[gap + 1][0]
    shapes.append(rect(TGO, -edge, row_box[first_mos][0], width + edge, n_top))
    shapes.append(rect(TGO, -edge, p_bot - 400, width + edge, total + 400))
    shapes.append(rect(NWELL, -edge, p_bot - 600, width + edge, total + 700))
    start = None
    for i in range(gap + 1, len(rows) + 1):
        is_dev = i < len(rows) and rows[i]["type"] == "dev"
        if is_dev and start is None:
            start = row_box[i][0]
        elif not is_dev and start is not None:
            shapes.append(rect(PSD, -200, start, width + 200, row_box[i - 1][1]))
            start = None

    instances = []
    for row in rows:
        if row["type"] == "dev":
            instances += [(key, x, row["y"]) for key, x, _ in row["placed"]]
            if row["array"]:
                arrays[row["array"]]["row_y"][row["index"]] = row["y"]
    return {"units": units, "instances": instances, "shapes": shapes, "labels": labels,
            "arrays": arrays, "devices": devices, "width": width, "rows": rows}


def tap_row(pol, y, width):
    """Substrate (pol n) or well (pol p) tie: active, implant, contacts, strap."""
    y0, y1 = y + 350, y + 650
    mid = y + 500
    shapes = [rect(ACTIV, 0, y0, width, y1),
              rect(PSD if pol == "n" else NSD, -100, y0 - 100, width + 100, y1 + 100),
              rect(M1, 0, mid - M1_W // 2, width, mid + M1_W // 2)]
    for x in range(ACT_ENC + CONT_W // 2, width - ACT_ENC - CONT_W // 2, CONT_PITCH):
        shapes.append(square(CONT, x, mid, CONT_W))
    return shapes


# --- record ----------------------------------------------------------------
def matching(layout):
    """Per family and output: centroid offset from the reference's, in um."""
    out = {}
    for fam, a in layout["arrays"].items():
        key = next(k for k, _, n in _placed(layout) if n == REFERENCE[fam])
        half = layout["units"][key][1] / 2
        points = collections.defaultdict(list)
        for (r, c), name in a["cells"].items():
            points[name].append((c * a["pitch"] + half, a["row_y"][r]))
        ref = centroid(points[REFERENCE[fam]])

        def offset(names):
            c = centroid([p for n in names for p in points[n]])
            return {"units": sum(len(points[n]) for n in names),
                    "dx_um": round((c[0] - ref[0]) / 1000, 3),
                    "dy_um": round((c[1] - ref[1]) / 1000, 3)}

        segments = collections.defaultdict(list)
        for name in points:
            if segment_of(name)[1] is not None:
                segments[segment_of(name)[1]].append(name)
        out[fam] = {
            "rows": a["rows"], "cols": a["cols"],
            "reference": REFERENCE[fam],
            "units": len(a["cells"]),
            "segments": {str(s): offset(sorted(ns)) for s, ns in sorted(segments.items())},
            "outputs": {n: offset([n]) for n in sorted(points)},
        }
    return out


def _placed(layout):
    for row in layout["rows"]:
        if row["type"] == "dev":
            yield from row["placed"]


def bbox(layout):
    boxes = [s[1:] for s in layout["shapes"]]
    for key, x, y in layout["instances"]:
        boxes += [(x + s[1], y + s[2], x + s[3], y + s[4])
                  for s in layout["units"][key][0]]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


# --- GDSII ------------------------------------------------------------------
def record(tag, data=b""):
    if len(data) % 2:
        data += b"\0"
    return struct.pack(">HH", len(data) + 4, tag) + data


def i2(*v):
    return struct.pack(f">{len(v)}h", *v)


def i4(*v):
    return struct.pack(f">{len(v)}i", *v)


def real8(value):
    """GDSII excess-64 base-16 floating point."""
    exponent = 64
    while value >= 1:
        value /= 16
        exponent += 1
    while value < 1 / 16:
        value *= 16
        exponent -= 1
    return bytes([exponent]) + int(value * (1 << 56)).to_bytes(7, "big")


def boundary(layer, x0, y0, x1, y1):
    return (record(0x0800) + record(0x0D02, i2(layer[0])) + record(0x0E02, i2(layer[1]))
            + record(0x1003, i4(x0, y0, x1, y0, x1, y1, x0, y1, x0, y0)) + record(0x1100))


def gds_bytes(layout):
    """A deterministic stream: one cell per unit device, placed by SREF."""
    stamp = i2(*([1970, 1, 1, 0, 0, 0] * 2))
    out = [record(0x0002, i2(600)), record(0x0102, stamp), record(0x0206, b"bias_trim"),
           record(0x0305, real8(0.001) + real8(1e-9))]

    def cell(name, body):
        out.extend([record(0x0502, stamp), record(0x0606, name.encode()), *body,
                    record(0x0700)])

    for key in sorted(layout["units"]):
        cell("bt_" + key, [boundary(*s) for s in layout["units"][key][0]])
    body = [record(0x0A00) + record(0x1206, ("bt_" + key).encode())
            + record(0x1003, i4(x, y)) + record(0x1100)
            for key, x, y in layout["instances"]]
    body += [boundary(*s) for s in layout["shapes"]]
    body += [record(0x0C00) + record(0x0D02, i2(layer[0])) + record(0x1602, i2(layer[1]))
             + record(0x1003, i4(x, y)) + record(0x1906, text.encode()) + record(0x1100)
             for layer, text, x, y in layout["labels"]]
    cell(TOP, body)
    out.append(record(0x0400))
    return b"".join(out)


def generate(spice):
    layout = build(spice)
    data = gds_bytes(layout)
    x0, y0, x1, y1 = bbox(layout)
    width, height = (x1 - x0) / 1000, (y1 - y0) / 1000
    report = {
        "netlist_sha256": hashlib.sha256(spice.encode()).hexdigest(),
        "gds_sha256": hashlib.sha256(data).hexdigest(),
        "devices": sum(d["m"] for d in layout["devices"]),
        "bbox": {"width_um": round(width, 3), "height_um": round(height, 3),
                 "area_um2": round(width * height, 1)},
        "matching": matching(layout),
    }
    return data, json.dumps(report, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="regenerate and compare with the committed files")
    args = parser.parse_args()
    data, report = generate(NETLIST.read_text())
    if args.check:
        stale = [p.name for p, want in ((GDS, data), (REPORT, report.encode()))
                 if not p.is_file() or p.read_bytes() != want]
        if stale:
            sys.exit(f"stale: {', '.join(stale)}; rerun {__file__}")
        print("layout corresponds to the netlist")
    else:
        GDS.write_bytes(data)
        REPORT.write_text(report)
        print(json.dumps(json.loads(report)["bbox"]), len(data), "bytes")


if __name__ == "__main__":
    main()
