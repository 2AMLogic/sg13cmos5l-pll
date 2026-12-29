# DR-004: PLL area bound of 1.20 mm², from the first floorplan

Status: proposed

Issue #9. This record changes a spec row, so it needs an EE review and a market
review before ratification.

Revised for issue #30: `bias_trim` is now drawn, and its box replaces the
estimate (twice the device arrays, 0.1722 mm², outline 0.9647 mm²) that this
record first carried. The bound is unchanged.

## Decision

**Area ≤ 1.20 mm²**, measured as the bounding box of `pll_top` as one macro,
including the six sub-blocks, `bias_trim`, supply decoupling, guard rings,
supply ring and inter-block routing. Test condition: width × height of the
top cell's bounding box in `klt stats`, on the assembled GDS. No pads.

## Measurement

`layout/floorplan/floorplan.py` places the pinned sub-block layouts and the
[`bias_trim` cell](../../layout/bias_trim/) unedited, with placeholder
rectangles for what is not drawn, and measures the result:

**3277.346 µm × 292.6 µm = 0.959 mm²** (aspect 11.2:1).

This is a floorplan, not a layout. Nothing between blocks is routed, no guard
ring is drawn, and the assembly has had no DRC or LVS. The outline is the smallest-area
slicing placement of these rectangles with no block rotated. It takes no
account of noise: it does not keep the divider away from the VCO or the loop
filter.

```sh
python3 sim/tools/fetch-reuse.py
python3 layout/floorplan/floorplan.py --check   # recomputes report.json
```

It needs `uvx` (klt at the `layout/toolchain.json` pin) and the
`ihp-sg13cmos5l` PDK. Numbers:
[`report.json`](../../layout/floorplan/report.json). Outline and named
rectangles: `layout/floorplan/abstract.gds`.

## Blocks

Source: `2AMLogic/sg13g2-pll` at `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`,
layout record `layout/sg13cmos5l-pll/reports/20261225-163316-cc8284e2`. That
record reports DRC clean and LVS `match` for each block against its own
reference netlist. "Matches pin" compares the devices (model, W, L, fingers,
count) of that reference with the pinned netlist. It does not compare
connections.

| Instance | Block | Width × height (µm) | Matches pin | GDS SHA-256 |
|---|---|---|---|---|
| `XPFD` | `pll_pfd` | 387.14 × 28.13 | yes | `30588e30497221d5211eec168e71a1e326a821c65e4cb43b18aab622729f16a7` |
| `XCP` | `pll_cp` | 705.06 × 21.63 | yes | `80a59b149f4342b455ffb4bdd4b72d93732fef4fa52c4b4a6d1626e88dfc577f` |
| `XLF` | `pll_loop_filter` | 873.00 × 43.55 | yes | `8a3c9e3ee57f2b414133b9a4b0ff7a0cf3a8be889940cfaa3780587565debce3` |
| `XVCO` | `pll_vco` | 545.46 × 91.55 | yes | `72577aed7432919c03b374bedae6c1b6e1a1a5ca90ced00cbec7244d2395dd30` |
| `XDIV` | `pll_divider_chain` | 2563.86 × 114.53 | **no: stale** | `7a6e5b3e85ba11c7324115fcbb60fec17e3c8803742ce12a896374874b0d0d28` |
| `XLD` | `pll_lock_detector` | 1070.87 × 55.55 | yes | `54bea524f81541c7c3be3fdad14423acf47eb7a0972c07932701c3e691ac2afc` |

The loop-filter capacitors are inside `pll_loop_filter`, and the only
decoupling capacitor in any netlist (`XCDECAP`) is inside `pll_vco`.

## How the bound splits

| Part | mm² | Basis |
|---|---|---|
| Six sub-block boxes | 0.4672 | measured |
| `bias_trim` (all 2896 unit devices, trim logic included) | 0.1003 | measured |
| Divider redraw allowance | 0.0294 | **estimate** |
| Extra supply decoupling | 0.0147 | **estimate** |
| Channels, margin and unused space in the outline | 0.3473 | **assumption** |
| **Floorplan outline** | **0.959** | |
| Contingency to the bound (25 %) | 0.241 | **judgement** |
| **Bound** | **1.20** | |

- **`bias_trim`** is 397.1 µm × 252.6 µm, 1.65 times its device footprint
  (the `cp` strip is 11.5 times). It is DRC clean against klt's curated deck,
  which skips foundry rules, and LVS `match`; see
  [the layout record](../../layout/bias_trim/README.md). Its shape was chosen
  with this outline in view: the first one drawn, 217 µm × 405 µm and smaller,
  gave 1.377 mm², over the bound, because the other blocks are long strips.
- **Divider.** The pinned netlist is a later front end than the layout: 314
  devices against 394, and 22 % less device footprint
  ([sg13g2-pll#735](https://github.com/2AMLogic/sg13g2-pll/issues/735) is
  open). The stale box is carried and widened by 10 %. A redraw could be
  smaller or larger. The pin does not move.
- **Decoupling.** No netlist gives the other supplies a capacitor. The
  allowance is three copies of the VCO's 70 µm × 70.2 µm decap cell. Nothing
  has sized it.
- **Channels** are 20 µm between blocks and a 20 µm margin around the macro,
  for guard rings, supply wires and signals.

## Sensitivity of the outline

| Change | Outline (mm²) |
|---|---|
| Channels and margin 0 µm | 0.8127 |
| Channels and margin 10 µm | 0.8852 |
| Channels and margin 40 µm | 1.1738 |

The bound covers 40 µm channels with little left. It depends on the shape of
`bias_trim`, not only its area: a tall cell next to these strips raises the
outline past the bound.

## Why 1.20 and not another number

- The outline is set mostly by block shape. The divider is 2.56 mm wide and
  the other blocks are long strips.
- 25 % covers what an unrouted floorplan leaves out: routing that does not fit
  the channels, noise separation and block growth.
- A bound at the outline itself would fail on the first of those.
- Against it: folded or re-shaped sibling layouts could make the macro far
  smaller, and then this bound is loose. It should be tightened from a routed
  layout.

## PR #10's proposed 0.60 mm²

**Not supported.** The floorplan is 1.6 times that. PR #10 added 25 % to about
0.464 mm² of block boxes. The block boxes agree (0.467 mm²), but with no
channels at all the smallest outline is 0.8127 mm².
PR #10's area row should take this record's bound, or wait for smaller layouts.
`spec/target-spec.md` is not on `main`, so this record does not create it.

## When to revisit

- The divider redraw (sg13g2-pll#735) lands.
- The VCO re-floorplan
  ([sg13g2-pll#761](https://github.com/2AMLogic/sg13g2-pll/pull/761), open)
  lands and the pin moves.
- `bias_trim` changes size or shape, or a routed `pll_top` exists.
