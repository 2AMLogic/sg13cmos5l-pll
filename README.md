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
Design stage: spec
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

**The whole PLL is in the specification phase.** A nominal schematic smoke test of the pinned
VCO measured a 1.41962 ns clock period. The extracted VCO characterization
gives a candidate frequency window for planning.
[Smoke test](sim/sg13cmos5l-vco-smoke/records/20261228-205139-e88dda1.md) · [Extracted VCO record](spec/decision-records/DR-002-vco-output-range.md)

**Not here yet:**

- **Local sub-block designs.** The six sub-blocks (phase detector, charge pump, loop
  filter, VCO, divider, lock detector) already exist for SG13CMOS5L in
  [sg13g2-pll](https://github.com/2AMLogic/sg13g2-pll/tree/main/design/sg13cmos5l). They have layouts there; the
  divider layout needs a redraw after a design change
  ([sg13g2-pll#735](https://github.com/2AMLogic/sg13g2-pll/issues/735)). This repo
  uses the sub-blocks by pinned reference and owns the top-level integration.
- **A whole PLL.** No top-level cell joins the six blocks, on any PDK flavor in
  that repo. That assembly, and proving it as one circuit, is this repo's work.
- **A bias source.** The charge pump takes its reference currents from pins, and
  the trim that sets them is not drawn.
- **A supported frequency range.** The candidate extracted VCO window still
  needs supply, divider and closed-loop evidence (issues #14, #18 and #11).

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

## Target specification

[`spec/target-spec.md`](spec/target-spec.md) gives each row's test condition
and basis. A row binds only when marked RATIFIED. The proposed budgets and
the [candidate operating points](spec/target-spec.md#candidate-operating-points)
are for integration planning. For example, 5 MHz × 64 = 320 MHz lies inside
the extracted VCO window. Whole-PLL operation at that point remains unverified.
The temperature row specifies simulated device temperature. Automotive
qualification is outside the specification.

| Parameter | Target | Stretch | Status |
|---|---|---|---|
| Supply | 3.3 V ± 10 % (2.97 to 3.63 V), `sg13_hv` devices in every internal domain | — | PROPOSED |
| Temperature | −40 °C to 125 °C (simulated device temperature) | — | RATIFIED |
| Process corners | 5 MOS × 3 resistor corners, capacitors nominal plus the #6 spread where it matters | — | RATIFIED |
| Output frequency range | OPEN. Extracted VCO candidate: 273.5 to 399.3 MHz | — | OPEN |
| Reference frequency | OPEN. For a given N, divide the VCO candidate window by N | — | OPEN |
| Reference input signal | CMOS square wave, rising-edge triggered, 30 % to 70 % duty. Low ≤ 0.3 × `VDD`, high ≥ 0.7 × `VDD` | — | PROPOSED |
| Multiplication ratio N | 64 to 127, every integer | — | PROPOSED |
| Band selection | Use a static band and charge-pump trim setting for each reference/N pair. Candidate VCO band is `11`. A trim-code table is pending | — | PROPOSED |
| Loop bandwidth | below one tenth of the reference frequency, at every supported setting | — | PROPOSED |
| Phase margin | ≥ 45° at every supported setting | — | PROPOSED |
| Lock time | < 100 µs from cold start. Lock requires both `abs(Δf / f_ref) < 0.01` and `abs(Δt_phase) < 0.05 × T_ref` on each of at least 20 consecutive reference cycles through the end of the run | — | PROPOSED |
| Period jitter | ≤ 1.0 % RMS of the mean output period with an ideal reference and the supply ripple below | — | PROPOSED |
| Integrated jitter and phase noise | not specified | — | PROPOSED |
| Reference spur | ≤ −55 dBc for the larger first reference sideband at `f_out ± f_ref` | — | PROPOSED |
| Supply sensitivity | ≤ 50 mV peak-to-peak supply ripple from 100 kHz to 100 MHz. Stay locked from 2.97 to 3.63 V with ≤ 0.50 V of `VCTRL` travel inside its usable window | — | PROPOSED |
| Output duty cycle | 45 % to 55 % | — | PROPOSED |
| Output levels | high ≥ 0.9 × `VDD`, low ≤ 0.1 × `VDD` into ≤ 50 fF | — | PROPOSED |
| Lock flag | Active-low `LOCK` with valid clocks. Assert at 11 % to 25 % and release at 18 % to 37 % of `T_ref`, for either phase-error sign | — | PROPOSED |
| Power | ≤ 12 mW total at 320 MHz output (`REF` = 5 MHz, N = 64) | — | PROPOSED |
| Area | ≤ 0.60 mm² assembled macro footprint | — | PROPOSED |
| Standby and power-down | not specified: no power-down mode in the first version | — | PROPOSED |

A separate EE reviewer and a separate market reviewer, neither the author of the
PR or of the design, read centrally pinned instructions and record their reviews
against the PR's current head; the operator then ratifies, and the
`2am/ratification` status turns green. The review instructions are not stored in
this repo, and a new push to the PR starts the reviews over.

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
