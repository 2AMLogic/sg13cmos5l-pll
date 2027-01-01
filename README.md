# sg13cmos5l-pll

A phase-locked loop on the [IHP SG13CMOS5L](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/dev/ihp-sg13cmos5l) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — xschem + ngspice, with layout, DRC, and LVS through klayout-tools. The
divider is full custom, so no RTL or place-and-route flow is used today.

It takes a slow, clean reference clock and produces a faster clock locked to a
chosen whole-number multiple of it.

## Status

```
Area (measured, post-layout): not yet measured
Design stage: schematic-sim
```

<!-- The two fields above are correct as they stand for a repo where nothing is
     built yet, so there is nothing to fill in here — only to keep current. They
     are a fixed-location summary a chip-level integrator reads without parsing
     the prose below, so the keys, their spelling, and their order do not change.

     Area (measured, post-layout): the as-built area of a DRC-clean,
     LVS-matched layout, as a number with units (e.g. 1.059 mm²), taken from
     this repo's own committed measurement. Never a target, a plan, or an
     estimate — the ratified bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

**Early design.** `design/pll_top` joins the six sub-blocks and the charge-pump
bias trim, and the schematic locks with the trim supplying the bias (`mos_tt`,
27 °C, 3.3 V, 600 MHz;
[record](sim/sg13cmos5l-pll-lock/records/RECORD-002-lock-with-bias-trim.md)).
Nothing has been taped out or measured. The sub-blocks (phase detector, charge
pump, loop filter, VCO, divider, lock detector) come from
[sg13g2-pll](https://github.com/2AMLogic/sg13g2-pll/tree/main/design/sg13cmos5l)
by pinned reference. Upstream has landed the
[compact divider layout and nominal extraction](https://github.com/2AMLogic/sg13g2-pll/pull/810).
[Extracted corner qualification](https://github.com/2AMLogic/sg13g2-pll/issues/735)
is still open.

**Not here yet:**

- **Whole-PLL results beyond one point.** No PVT grid, no extracted netlist, no
  top-level layout. A [floorplan](layout/floorplan/) places the sub-block
  layouts and `bias_trim` and sizes what is not drawn; it is not routed or
  checked as a whole.
- **A verified bias beyond nominal.** The bias trim
  ([DR-001](spec/decision-records/DR-001-charge-pump-bias-source.md), proposed:
  external 10 µA reference, on-chip mirrors and 3-bit trim) is in `pll_top` and
  has run in the closed loop at the nominal corner only, schematic level, with
  an ideal reference current and supplies present from time zero. The closed
  loop has not been powered up from zero. The bias cell has a
  [layout](layout/bias_trim/) (DRC clean on a partial deck, LVS match, extracted
  currents checked at one nominal point only) that is not routed into a top
  level. The
  [trim rule](spec/trim-rule.md) covers only points the sibling simulated.
- **A frequency range that survives layout.** Issue #4 measured a slower
  extracted VCO at the pinned revision. The
  [VCO re-floorplan](https://github.com/2AMLogic/sg13g2-pll/pull/761)
  has merged upstream. This repository still uses the earlier revision in
  [reuse.lock.json](reuse.lock.json) and has no verified output range.

**Not planned for the first version:** a fractional divider, an LC oscillator, a
1.2 V core, spread spectrum and a power-down mode.

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a ratified spec and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using IHP SG13CMOS5L, not just this repo.

## Target specification (DRAFT — engineering to ratify, see issue #1)

| Parameter | Target | Stretch | Source of the draft |
|---|---|---|---|
| Supply | 3.3 V ± 10 %, `sg13_hv` devices in every internal domain | — | [sg13g2-pll draft spec](https://github.com/2AMLogic/sg13g2-pll/blob/main/spec/target-spec.md), rows 0 and 18 |
| Temperature | −40 °C to 125 °C | — | sg13g2-pll benches; not yet ratified there |
| Output frequency range | OPEN. Must be stated for the extracted VCO, at every PVT point | — | issue #4. Schematic-only range in sg13g2-pll: 445 to 1562 MHz across corners, not usable as a target |
| Reference frequency | OPEN. Follows from the output range and N, taking the range every corner supports | — | sg13g2-pll DR-014 |
| Multiplication ratio N | 64 to 127, every integer | — | sg13g2-pll row 3 |
| Loop bandwidth | below one tenth of the reference frequency | — | sg13g2-pll row 6 |
| Phase margin | ≥ 45° at every supported setting | — | sg13g2-pll row 6 |
| Lock time | OPEN. Lock means frequency error < 1 % and phase error < 5 % of the reference period, held | — | criterion from sg13g2-pll `sim/sg13cmos5l-closed-loop-real-divider`; no time bound exists |
| Period jitter | OPEN | — | needs a transient-noise method for the locked loop |
| Reference spur | OPEN | — | sg13g2-pll row 10 |
| Output duty cycle | 45 % to 55 % | — | sg13g2-pll row 13 |
| Output levels | high ≥ 0.9 × `VDD`, low ≤ 0.1 × `VDD` into ≤ 50 fF | — | sg13g2-pll row 14 |
| Lock flag | OPEN. Polarity and thresholds are unsettled in the source block | — | [sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296) |
| Power | OPEN, stated at a named output frequency | — | sg13g2-pll row 11 |
| Area | ≤ 1.20 mm², bounding box of `pll_top` including bias, trim, decoupling, guard rings, supply ring and routing; no pads (PROPOSED) | — | [DR-004](spec/decision-records/DR-004-area-bound.md) (#9), from an unrouted floorplan of 0.959 mm² |

Every row is a draft. A target taken from a sibling block is a starting point, not
a result: no row has been simulated in this repo. `OPEN` means there is no
defensible number yet.

Issue #1 takes this target spec through review. A separate EE reviewer and a
separate market reviewer, neither the author of the PR or of the design, read centrally pinned
instructions and record their reviews against the PR's current head; the
operator then ratifies, and the `2am/ratification` status turns green. The
review instructions are not stored in this repo, and a new push to the PR
starts the reviews over.

## Repo layout

```
design/        schematics (xschem)
flow/          synthesis + place-and-route (unused while the divider is full custom)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
rtl/           Verilog sources (none planned yet)
sim/           analog testbenches + PVT corner results
spec/          ratified spec + decision records
verification/  cocotb testbenches (none planned yet)
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
