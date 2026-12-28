# DR-002: the extracted VCO range is a candidate only; re-floorplan the VCO

Status: proposed

Issue #4. Evidence:
[RECORD-001](../../sim/sg13cmos5l-vco-range/records/RECORD-001-vco-range-and-attribution.md).

## Context

On the pinned layout the extracted VCO runs at 0.36 to 0.46 of its schematic
frequency. The range common to 135 PVT points, holding with and without a
suspected extraction artifact, is **273.5 to 399.3 MHz** (schematic: 630.8 to
1077.7). The sibling's two results (0.78 and 0.39) are two layouts: wiring added
when the decoupling capacitor was placed in the signal row accounts for the
difference, not the extractor or the operating point.

## Decision

1. **Change the VCO layout, not the circuit.** Do not adopt the current layout's
   range. Ask `sg13g2-pll` to re-floorplan `pll_vco` so the decap does not set
   the ring wire length. The request and its numbers are in #17: they are **not
   yet filed on `sg13g2-pll`**, which this repo's automation cannot write to.
2. **Keep 273.5 to 399.3 MHz as the candidate window** for work that needs a
   number now, with band code `11`, and with a given N taking
   `f_ref` = 273.5/N to 399.3/N. No single `f_ref` range works with every N from
   64 to 127.
3. **No range is declared supported, and no spec row changes.** The output and
   reference frequency rows stay OPEN.

## Why not accept the range

- Most of the loss is one placement choice. The sibling's compact layout without
  the decap kept 0.78 of schematic at one point; that is not a prediction for a
  new layout with the decap.
- A long route also makes the result depend more on uncalibrated capacitance
  coefficients.
- Against accepting the change: a faster VCO asks more of the divider, whose
  extracted top frequency is unknown, and the pin must move with a new record.
  If the divider cannot follow, a slower VCO may be the better design, and this
  decision is revisited.

## Still open before any range is supported

- The supply endpoints (#14). They do not move this window's edges.
- The `FB` capture edge on an extracted divider (#18, DR-001 B11 in PR #10).
- Model extrapolation for the L = 0.28 µm ring devices (#14).
- Closed-loop acceptance of reference and N combinations (#11).
- A new layout record: repeat RECORD-001 at the new pin.
