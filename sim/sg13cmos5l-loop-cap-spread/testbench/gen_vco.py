#!/usr/bin/env python3
"""`klt sim` requests for the extracted-VCO curve points issue #23 needs.

    PDK_ROOT=<pinned combined PDK tree> testbench/gen_vco.py <workdir>
    klt sim --batch-set <workdir>/*.request.json -o <workdir>/out \
        --wait-for-capacity 600

The VCO range bench (issue #4) sampled VCTRL 0.9, 1.5 and 2.1 V for only seven
of the fifteen MOS x resistor pairs. This fills the other eight at 3.3 V, bands
00 and 11, with that bench's own deck, netlists and measurements. VCTRL 0.3 V is
run again as a repeatability check against the committed value. Arm `asis` is
the full extraction; arm `ext` (decap instance removed) is a diagnostic.
"""

import sys
from pathlib import Path

import grid as g

sys.path.insert(0, str(g.REPO / "sim/sg13cmos5l-vco-range/testbench"))
import gen as vco  # noqa: E402

VCTRL = (0.3, 0.9, 1.5, 2.1)
ARMS = ("asis", "ext")


def main(work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    # The pairs the VCO bench ran with all five VCTRL points.
    done = ({(c, vco.PAIR[c][0]) for c in vco.PAIR}
            | {(c, r) for c, (r, _) in vco.CROSS.items()})
    rest = [vco.bundle(f"{c}-res{r}", c, r, r) for c in g.MOS for r in g.RES
            if (c, r) not in done]
    rows = [(v, int(b[1]), int(b[0])) for b in g.BANDS for v in VCTRL]
    params = {"vsup": [g.VDD] * len(rows), "vc": [r[0] for r in rows],
              "b0on": [r[1] for r in rows], "b1on": [r[2] for r in rows]}
    for arm in ARMS:
        variant = vco.ARMS[arm]
        vco.request(work, f"vco_{arm}", {"": (variant, vco.netlist_text(variant))},
                    rest, list(g.TEMPS), params)
    print(f"{len(rest) * len(g.TEMPS) * len(rows)} units per arm -> {work}")


if __name__ == "__main__":
    main(sys.argv[1])
