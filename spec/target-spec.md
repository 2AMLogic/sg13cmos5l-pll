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
are candidates. #4 has reported the VCO characterization in DR-002.

A supported output frequency or reference/N combination also needs the
divider's retimed `FB` edge to be captured on a permitted VCO edge, for each
polarity. A correct pulse count alone does not show this. The permitted edge is
**OPEN**: #18 records the capture edge of both polarities at every point, and no
upper frequency is declared supported until a decision record states the
permitted edge and the record shows it is met (DR-001 B11).

The reference frequency row closes only when #11 shows the supported
reference/N combinations acquiring lock in closed loop. The window from #4 is a
candidate.

## Rows

Status is one of:

- **RATIFIED**: binding once the PR that set the mark has passed review and the
  operator has ratified it; ratified on merge.
- **PROPOSED**: a design target awaiting ratification. Verification is pending.
- **OPEN**: the requirement remains unsettled. Where available, the row points
  to candidate values for planning.

| Parameter | Target | Stretch | Status | Test condition and load | Basis, or issue that closes it |
|---|---|---|---|---|---|
| Supply | 3.3 V ± 10 % (2.97 to 3.63 V), `sg13_hv` devices in every internal domain | — | PROPOSED | all temperatures and corners; extracted; load as per the row being checked | DR-001 B1; voltage, geometry and temperature limits: #14 |
| Temperature | −40 °C to 125 °C (simulated device temperature) | — | RATIFIED | all supplies and corners; extracted; load as per the row being checked | DR-001 B2 |
| Process corners | 5 MOS × 3 resistor corners, capacitors nominal plus the #6 spread where it matters | — | RATIFIED | all supplies and temperatures; extracted; load as per the row being checked | DR-001 B3 |
| Output frequency range | OPEN. Extracted VCO candidate: 273.5 to 399.3 MHz | — | OPEN | all 135 points; extracted; ≤ 50 fF external load | DR-002 (#4); extracted divider #18, supply #14 |
| Reference frequency | OPEN. For a given N, divide the VCO candidate window by N | — | OPEN | all 135 points; extracted; loop closed, N = 64 to 127; ≤ 50 fF external load | DR-002 (#4); closed-loop acceptance #11 |
| Reference input signal | CMOS square wave, rising-edge triggered, 30 % to 70 % duty. Low ≤ 0.3 × `VDD`, high ≥ 0.7 × `VDD` | — | PROPOSED | all 135 points; extracted; driven at `REF` relative to the PFD supply and ground | DR-001 B4; levels and edge rate #7 |
| Multiplication ratio N | 64 to 127, every integer | — | PROPOSED | all 135 points; extracted; at each output frequency in the supported range; ≤ 50 fF external load | DR-001 B5; extracted all-code `FB` edge sweep #18; closed loop #11 |
| Band selection | Use a static band and charge-pump trim setting for each reference/N pair. Candidate VCO band is `11`. A trim-code table is pending | — | PROPOSED | all 135 points; extracted; hold the selected codes across corners for each pair | DR-001 B14; band characterization #4; setting table #5; stability #6 |
| Loop bandwidth | below one tenth of the reference frequency, at every supported setting | — | PROPOSED | all 135 points with the #6 capacitor spread; extracted loop filter; charge-pump output connected | DR-001 B6; extracted-loop sweep: #6 |
| Phase margin | ≥ 45° at every supported setting | — | PROPOSED | all 135 points with the #6 capacitor spread; extracted loop filter; charge-pump output connected | DR-001 B6; extracted-loop sweep: #6 |
| Lock time | < 100 µs from cold start. Lock requires both `abs(Δf / f_ref) < 0.01` and `abs(Δt_phase) < 0.05 × T_ref` on each of at least 20 consecutive reference cycles through the end of the run | — | PROPOSED | all 135 points; extracted; ≤ 50 fF external load | DR-001 B10; #7 |
| Period jitter | ≤ 1.0 % RMS of the mean output period with an ideal reference and the supply ripple below | — | PROPOSED | all 135 points; extracted; locked; ≤ 50 fF external load | DR-003; extracted-PLL grading #7 |
| Integrated jitter and phase noise | not specified | — | PROPOSED | none | DR-001 B9 |
| Reference spur | ≤ −55 dBc for the larger first reference sideband at `f_out ± f_ref` | — | PROPOSED | all 135 points; extracted; locked; ideal reference and quiet rails; ≤ 50 fF external load; statistical: charge-pump device mismatch at \|mean\| + 3σ, ≥ 200 draws per point | DR-001 B15; #7 |
| Supply sensitivity | ≤ 50 mV peak-to-peak supply ripple from 100 kHz to 100 MHz. Stay locked from 2.97 to 3.63 V with ≤ 0.50 V of `VCTRL` travel inside its usable window | — | PROPOSED | all temperatures and corners; extracted; fixed band and trim; ≤ 50 fF external load | DR-003; extracted-PLL grading #7; supply envelope #14 |
| Output duty cycle | 45 % to 55 % | — | PROPOSED | all 135 points; extracted; whole output range; ≤ 50 fF external load | DR-001 B7; measured by #7 |
| Output levels | high ≥ 0.9 × `VDD`, low ≤ 0.1 × `VDD` into ≤ 50 fF | — | PROPOSED | all 135 points; extracted; whole output range; ≤ 50 fF external load plus the on-die divider input; `CLK` is driven from `VDD_VCO` / `GND_VCO` | DR-001 B8; loaded-level measurement: #7 |
| Lock flag | Active-low `LOCK` with valid clocks. Assert at 11 % to 25 % and release at 18 % to 37 % of `T_ref`, for either phase-error sign | — | PROPOSED | all 135 points; extracted; both sweep directions; detector driven through the PFD | DR-001 B16; source block [sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296); paired mismatch #12 |
| Power | ≤ 12 mW total at 320 MHz output (`REF` = 5 MHz, N = 64) | — | PROPOSED | all 135 points; extracted; locked; all supply domains summed; ≤ 50 fF external load | DR-001 B17; #7 |
| Area | ≤ 0.60 mm² assembled macro footprint | — | PROPOSED | `pll_top` boundary including bias, trim, decoupling, guard rings and routing | DR-001 B17; #9 |
| Standby and power-down | not specified: no power-down mode in the first version | — | PROPOSED | none | DR-001 B9 |

## Candidate operating points

[DR-002](decision-records/DR-002-vco-output-range.md) puts the extracted VCO
candidate at approximately 273.5 to 399.3 MHz in band `11`, common to all 135
design points on the layout characterized there. For a given N, the candidate
reference window is approximately 273.5/N to 399.3/N MHz. About 2.15 to 6.24 MHz
has at least one candidate N. The common interval across all 64 codes is empty.

| REF (MHz) | N | CLK (MHz) |
|---|---|---|
| 2.5 | 120 | 300 |
| 5 | 64 | 320 |
| 6 | 64 | 384 |

These are VCO-derived planning points. Whole-PLL operation at each point
remains unverified. A support claim needs the supply and model evidence (#14),
the permitted divider edge (#18), the band and trim settings (#5), and
closed-loop acceptance (#11). The VCO re-floorplan (#17) will require a new
characterization before its range is used.

A raw low `LOCK` can occur with idle inputs. Qualify clock presence and
fresh acquisition independently before treating it as ready (DR-001 B16).
The period-jitter and spur budgets let a digital clock consumer compare
candidate macros if its timing budget uses those quantities. Sampling clocks,
RF local oscillators and other uses with integrated-jitter or phase-noise
limits need separate evidence (DR-001 B9).

## Sibling open points

Each of R-0 to R-13 in the sibling draft, as it applies here.

| Point | Ruling | Here |
|---|---|---|
| R-0 unratified records underneath | answered | No row rests on a sibling record's status. Each target has its own basis in DR-001 |
| R-1 schematic or post-layout band | answered | Extracted across all corners. DR-002 records this repo's candidate VCO range (#4) |
| R-2 closed-loop and mismatch evidence | adopted | Lock time, spur and power have proposed budgets (#7). Paired lock-detector mismatch is tracked in #12 |
| R-3 divider retiming | adopted | The extracted divider must divide correctly across the output range. The permitted `FB` capture edge is OPEN (DR-001 B11). #18; fixes go to `sg13g2-pll` |
| R-4 Kvco bound and band rule | answered | No Kvco ceiling row: it is a design quantity, covered by the loop rows. Band rule is its own row (#5) |
| R-5 reference input levels | adopted | Proposed levels in the reference-input row. #7 verifies the electrical interface |
| R-6 loop coverage and trim table | answered | Partial corner coverage does not count. This repo owns the trim rule (#5) and the stability proof (#6) |
| R-7 jitter and supply-sensitivity method | adopted | DR-003 covers the method and proposed budgets (#8, closed). #7 owns grading them on the extracted PLL |
| R-8 duty cycle fails at −40 °C | answered | 45 % to 55 % is kept, not relaxed. A fault in the VCO is fixed in `sg13g2-pll` |
| R-9 incomplete operating box | answered | "Test conditions" above; the proposed supply endpoints are 2.97 and 3.63 V (#14) |
| R-10 rows with no measurement | answered | Levels and area have proposed targets (#7, #9). Phase noise and standby remain unspecified |
| R-11 two lock-detector sizings | not applicable | This repo uses only the SG13CMOS5L cells |
| R-12 no charge-pump mismatch limit | answered | No separate mismatch limit row: it is a block-internal quantity. The spur row includes charge-pump mismatch (DR-001 B15, #7). The lock-time row is graded without mismatch and does not bound it; #12 measures static phase offset against the lock detector on paired draws |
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
