# Target specification — sg13cmos5l-pll

- **Status**: partially ratified: only rows marked RATIFIED below bind
- **Decision record**: [DR-001](decision-records/DR-001-initial-target-spec.md)
- **Sibling draft read**: [`sg13g2-pll` `spec/target-spec.md` at `ed38c284`](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/spec/target-spec.md)
  (marked DRAFT there)

The rows state requirements. Extracted verification is still pending.

## Test conditions

Every row is checked under these conditions unless the row says otherwise.

| Condition | Value |
|---|---|
| Circuit | **extracted** (post-layout parasitics) whole PLL, or the extracted block the row names. A schematic result does not show a row is met |
| PDK | SG13CMOS5L from [IHP-Open-PDK at `f7bca326`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l) (`f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`). Every PDK file named here is the `ihp-sg13cmos5l` path at that commit. A pin move needs a decision record |
| Supply `VDD` | 2.97, 3.30 and 3.63 V. `VDD` is one level applied to all supply pins (including `VDD_VCO`) together. These are design targets: none is yet established as a supported operating voltage for the devices used (Supply row PROPOSED, #14; DR-001 B1) |
| Ground | all ground pins (`VSS`, `GND_VCO`) tied at 0 V |
| Temperature | −40, 27 and 125 °C (simulation device temperature) |
| MOS corners | `mos_tt`, `mos_ff`, `mos_ss`, `mos_fs`, `mos_sf` (`cornerMOShv.lib`) |
| Resistor corners | `res_typ`, `res_bcs`, `res_wcs` (`cornerRES.lib`) |
| Capacitors | `cap_typ` (`cornerCAP.lib`). The PDK has no capacitor spread; a row that depends on a capacitor applies the assumed spread from issue #6 and states it. Until #6 states it, such a row cannot be graded |
| Combination | every supply × temperature × MOS × resistor point, 135 in all. All 135 are run and reported. A run with no result is not a pass |
| Statistics | device mismatch is not part of the corner set; a statistical row states its own sample plan |
| Model validity | Check every HV MOS instance in the netlist being graded against the pinned model ranges. NMOS L = 0.45–10 µm, PMOS L = 0.40–10 µm, and W = 0.30–10 µm for both. Report each out-of-range dimension. A row relying on that result requires independent evidence supporting each extrapolation (#14, DR-001 B1). |

A frequency row means the range that **all** points of the supply envelope
support. That envelope is not settled, so no output or reference frequency
range, and no reference/N combination, is declared supported until #14 has set
it (DR-001 B12). #4 and #11 report all 135 points in the meantime; their results
are candidates.

A supported output frequency or reference/N combination also needs the
divider's retimed `FB` edge to be captured on a permitted VCO edge, for each
polarity. A correct pulse count alone does not show this. The permitted edge is
**OPEN**: #4 records the capture edge of both polarities at every point, and no
upper frequency is declared supported until a decision record states the
permitted edge and the record shows it is met (DR-001 B11).

The reference frequency row closes only when #11 shows the supported
reference/N combinations acquiring lock in closed loop. The window from #4 is a
candidate.

## Rows

Status is one of:

- **RATIFIED**: binding once the PR that set the mark has passed review and the
  operator has ratified it; ratified on merge.
- **PROPOSED**: has a target, not yet binding.
- **OPEN**: no defensible number yet; the closing issue is named.

| Parameter | Target | Stretch | Status | Test condition and load | Basis, or issue that closes it |
|---|---|---|---|---|---|
| Supply | 3.3 V ± 10 % (2.97 to 3.63 V), `sg13_hv` devices in every internal domain | — | PROPOSED | all temperatures and corners; extracted; load as per the row being checked | DR-001 B1; voltage, geometry and temperature limits: #14 |
| Temperature | −40 °C to 125 °C | — | RATIFIED | all supplies and corners; extracted; load as per the row being checked | DR-001 B2 |
| Process corners | 5 MOS × 3 resistor corners, capacitors nominal plus the #6 spread where it matters | — | RATIFIED | all supplies and temperatures; extracted; load as per the row being checked | DR-001 B3 |
| Output frequency range | OPEN | — | OPEN | all 135 points; extracted; ≤ 50 fF external load | #4 |
| Reference frequency | OPEN | — | OPEN | all 135 points; extracted; loop closed, N = 64 to 127; ≤ 50 fF external load | #4 (candidate window), #11 (closed-loop acceptance) |
| Reference input signal | CMOS square wave, rising-edge triggered, 30 % to 70 % duty; input high and low levels OPEN | — | PROPOSED | all 135 points; extracted; driven at `REF` | DR-001 B4; levels: #7 |
| Multiplication ratio N | 64 to 127, every integer | — | PROPOSED | all 135 points; extracted; at each output frequency in the supported range; ≤ 50 fF external load | DR-001 B5; extracted all-code `FB` edge sweep: #4; closed loop: #11 |
| Band selection | OPEN. `B0`, `B1` are static inputs; the rule for setting them and the charge-pump trim is not written | — | OPEN | all 135 points; extracted | #5 (rule), #4 (frequency per band) |
| Loop bandwidth | below one tenth of the reference frequency, at every supported setting | — | PROPOSED | all 135 points with the #6 capacitor spread; extracted loop filter; charge-pump output connected | DR-001 B6; extracted-loop sweep: #6 |
| Phase margin | ≥ 45° at every supported setting | — | PROPOSED | all 135 points with the #6 capacitor spread; extracted loop filter; charge-pump output connected | DR-001 B6; extracted-loop sweep: #6 |
| Lock time | OPEN. Proposed lock requires both `abs(Δf / f_ref) < 0.01` and `abs(Δt_phase) < 0.05 × T_ref` on each of at least 20 consecutive reference cycles through the end of the run | — | OPEN | all 135 points; extracted; cold start; ≤ 50 fF external load | #7; criterion: DR-001 B10 |
| Period jitter | OPEN | — | OPEN | all 135 points; extracted; locked; ≤ 50 fF external load; supply ripple to be stated | #8 |
| Integrated jitter and phase noise | not specified | — | PROPOSED | none | DR-001 B9 |
| Reference spur | OPEN | — | OPEN | all 135 points; extracted; locked; ≤ 50 fF external load | #7 |
| Supply sensitivity | OPEN | — | OPEN | all temperatures and corners; extracted; ripple and DC excursion to be stated | #8 |
| Output duty cycle | 45 % to 55 % | — | PROPOSED | all 135 points; extracted; whole output range; ≤ 50 fF external load | DR-001 B7; measured by #7 |
| Output levels | high ≥ 0.9 × `VDD`, low ≤ 0.1 × `VDD` into ≤ 50 fF | — | PROPOSED | all 135 points; extracted; whole output range; ≤ 50 fF external load plus the on-die divider input; `CLK` is driven from `VDD_VCO` / `GND_VCO` | DR-001 B8; loaded-level measurement: #7 |
| Lock flag | OPEN. Polarity and thresholds are unsettled in the source block | — | OPEN | all 135 points; extracted | [sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296) |
| Power | OPEN, to be stated at a named output frequency | — | OPEN | all 135 points; extracted; locked; all supply domains summed; ≤ 50 fF external load | #7 |
| Area | OPEN | — | OPEN | assembled layout; no electrical condition | #9 |
| Standby and power-down | not specified: no power-down mode in the first version | — | PROPOSED | none | DR-001 B9 |

## Sibling open points

Each of R-0 to R-13 in the sibling draft, as it applies here.

| Point | Ruling | Here |
|---|---|---|
| R-0 unratified records underneath | answered | No row rests on a sibling record's status. Each target has its own basis in DR-001 |
| R-1 schematic or post-layout band | answered | Extracted, all corners. No sibling frequency is carried. #4 |
| R-2 closed-loop and mismatch evidence | adopted | Lock time, spur and power stay OPEN (#7). The paired lock-detector mismatch margin is #12; sg13g2-pll#296 excludes Monte Carlo |
| R-3 divider retiming | adopted | Not relaxed. The output range may not exceed what the extracted divider divides correctly. The permitted `FB` capture edge is OPEN (DR-001 B11). #4; fixes go to `sg13g2-pll` |
| R-4 Kvco bound and band rule | answered | No Kvco ceiling row: it is a design quantity, covered by the loop rows. Band rule is its own row (#5) |
| R-5 reference input levels | adopted | Row "Reference input signal"; levels OPEN (#7) |
| R-6 loop coverage and trim table | answered | Partial corner coverage does not count. This repo owns the trim rule (#5) and the stability proof (#6) |
| R-7 jitter and supply-sensitivity method | adopted | Both rows stay, OPEN, method first (#8) |
| R-8 duty cycle fails at −40 °C | answered | 45 % to 55 % is kept, not relaxed. A fault in the VCO is fixed in `sg13g2-pll` |
| R-9 incomplete operating box | answered | "Test conditions" above; the proposed supply endpoints are 2.97 and 3.63 V (#14) |
| R-10 rows with no measurement | answered | Levels have a target; area OPEN (#9); phase noise and standby not specified |
| R-11 two lock-detector sizings | not applicable | This repo uses only the SG13CMOS5L cells |
| R-12 no charge-pump mismatch limit | not applicable | A block-internal quantity. Its effects are bounded by the lock-criterion and spur rows |
| R-13 union or intersection window | adopted | Intersection, on the extracted circuit |

## Boundary with `sg13g2-pll`

The choice of owners and its reason are DR-001 B13.

| Item | Owner |
|---|---|
| Sources of the six SG13CMOS5L sub-blocks (`design/sg13cmos5l/`) and their layouts (`layout/sg13cmos5l-pll/`) | `sg13g2-pll` |
| Top-level cell, bias and trim circuits, whole-PLL benches and layout, this specification | this repo |

A fault inside a sub-block is filed and fixed in `sg13g2-pll`. This repo then
moves its pinned commit with a decision record. No cell is copied here and
edited.
