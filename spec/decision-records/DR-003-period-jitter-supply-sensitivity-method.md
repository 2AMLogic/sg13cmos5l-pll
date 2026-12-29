# DR-003: method for period jitter and supply sensitivity, and proposed targets

- **Status**: proposed
- **Date**: 2026-12-28
- **Decided by**: Builder agent, issue #8
- **Scope**: the "Period jitter" and "Supply sensitivity" rows that
  [DR-001](https://github.com/2AMLogic/sg13cmos5l-pll/pull/10) leaves OPEN. It
  proposes targets, so it needs the EE and market reviews. It does not edit
  `spec/target-spec.md`, which is not on `main` yet.

## Context

ngspice `.tran` has no intrinsic device noise.
[`gf180-pll` DR-020](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/decision-records/DR-020-random-period-jitter-is-not-obtainable-on-this-toolchain.md)
concluded that random period jitter was not obtainable.
[DR-032](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/decision-records/DR-032-random-period-jitter-bounded-over-the-grid.md)
and
[DR-033](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/decision-records/DR-033-in-band-random-period-jitter-bounded-over-the-grid.md)
(both proposed there) narrow that: with explicit noise sources calibrated at
each device's **maximum** density, plus small-signal analysis for slow nets,
the random part can be **bounded**, though not estimated. Their numbers are for
another circuit and process and are not used here. Their method is adopted.

[`sg13g2-pll`'s jitter bench](https://github.com/2AMLogic/sg13g2-pll/tree/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-vco-period-jitter)
injects calibrated sources into the free-running **schematic** VCO (netlist
snapshot of `c62d98c9`, older first output buffer). Its result is a
white-thermal floor without flicker, bias, buffer or supply noise. It is not a
bound and is not used to grade anything here.

## Decision

### 1. Quantity

Period jitter is the RMS of single output periods about their mean, in percent
of the mean period, with the loop locked. A simulated figure uses at least
1000 periods and at least 10 reference cycles, and names its netlist level
(schematic or extracted), commit, simulator version and PDK revision.

### 2. Each mechanism

"Bounded" means an upper limit. "Excluded" means it is not in the simulated
figure, and the figure's label must say so.

| Mechanism | Disposition | How |
|---|---|---|
| Control ripple, reference feed-through, divider pattern | **estimated** | closed-loop `.tran`, no noise sources |
| Supply ripple (deterministic) | **estimated** | the same run with a sine on `VDD` at the target amplitude, swept over 100 kHz to 100 MHz |
| DC supply excursion (deterministic) | **estimated** | `VCTRL` at lock at 2.97, 3.30 and 3.63 V with band and trim codes held |
| Thermal noise, VCO ring and output buffer | **bounded** | transient with a source per device at its maximum `.noise` density over the trajectory |
| Bias generator, thermal and flicker | **bounded** | `.noise` at the DC operating point, times measured static frequency sensitivity, through the loop transfer. Its nets are slow, so a transient window does not hold it; DR-032 found it the largest term |
| Flicker, ring and buffer | **excluded** until #6 gives the loop's phase margin, then bounded | DR-032's loop-error-transfer factor, derived again for this loop |
| Charge pump, PFD, divider, lock detector noise | **bounded**, owed | DR-033's loop-referred `.noise` route |
| Loop-filter resistor | **bounded** | equipartition (kT/C) through the VCO gain |
| Reference jitter | **excluded** | every figure assumes an ideal reference |
| Random supply noise | **excluded** | only the ripple condition is covered |
| Substrate and package coupling, real flicker level, measured jitter | **left to silicon** | — |

Random terms add in quadrature. Random and deterministic parts add in
quadrature (known case K6). While flicker is excluded, a random figure is a
"white-thermal bound" and **cannot by itself show the row is met**.

The loop transfer must be computed for this loop. A first-order loop lowers
period jitter (K5); a second-order loop with peaking can raise it.

### 3. Controls on every run

- A noise-off run of the same deck, recorded.
- The noise-on result must exceed 10 times the noise-off result. Otherwise no
  noise was injected, or the solver floor hides it, and the run is a
  **failure**, not a low-jitter result.
- A fixed seed, recorded.

### 4. Known case

[`sim/jitter-method-known-case`](../../sim/jitter-method-known-case/) uses
behavioural circuits with closed-form answers and no PDK. Expected values and
limits were committed before the graded run. All 14 checks pass
([RECORD-001](../../sim/jitter-method-known-case/records/RECORD-001-known-cases.md)):
white-noise period jitter within 2.1 % of the closed form, the cyclostationary
case within 4.7 % (limit 6 %), and noise-off at 0.6 % of noise-on.

It shows the source calibration against `.noise`, the period extraction, the
white-noise formula, the stationary-at-maximum inequality, deterministic
ripple, quadrature addition, a first-order locked loop and the noise-off
control. It does **not** show: flicker treatment, a sensitivity that varies
over the cycle (the inequality then rests on
`∫h²S dt ≤ max S · ∫h² dt`), the maximum-density search on real devices, or
the bias-generator analysis. Each needs its own control when first applied.

One finding carries over: an event switch in the oscillator left a solver
floor of 4.2 ps (local debug probe), above the K4 limit (5 % of K1,
2.42 ps in this run). The noise-off control is what finds this.

## Proposed targets

To be entered as PROPOSED rows in `spec/target-spec.md` after it is on `main`
and these are reviewed. All are conditions on the **extracted** circuit over
the spec's 135 points.

| Row | Proposed target |
|---|---|
| Period jitter | ≤ 1.0 % of the output period RMS, locked, ideal reference, supply ripple as below |
| Supply sensitivity, ripple | condition: ≤ 50 mV peak to peak on `VDD`, 100 kHz to 100 MHz |
| Supply sensitivity, DC | stays locked over 2.97 to 3.63 V with band and trim held; `VCTRL` travel ≤ 0.50 V, inside the usable window |

**Period jitter, 1.0 %.** Public source:
[`gf180-pll` `spec/pll.md`](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#period-jitter).
Allocation: supply ripple 0.50 %, random 0.50 %, which leaves
`√(1.0² − 0.50² − 0.50²) = 0.71 %` for loop ripple.

**Ripple and DC.** Arithmetic in
[`sim/supply-pushing-arithmetic`](../../sim/supply-pushing-arithmetic/), from
the sibling's **schematic** VCO sweep (pre-buffer-change netlist, fixed
`VCTRL`, 3.0 to 3.6 V):

- Largest static pushing `S = 0.162 /V`.
- A sine of peak-to-peak `V`, slow against the output period, gives
  `rms/T = S·V / (2√2)`. The 0.50 % share allows 87 mV. **50 mV** is proposed
  (0.29 %). The margin is a judgement, for what the arithmetic omits:
  extraction, supply paths in other blocks, and pushing at ripple frequency.
- Holding frequency over 0.66 V needs at most 0.387 V of `VCTRL` travel
  (interior points, `Kvco` by central difference over 1.2 V, pushing scaled
  linearly to 0.66 V). **0.50 V** is proposed. The usable window itself is not
  set here (#4).

## Consequences

- Both rows stay OPEN as results: nothing here measures the PLL.
- Applying the method needs the harness (#2), a locked whole-PLL netlist (#3,
  then the extracted one), the loop result (#6) and the control window (#4).
- If the extracted VCO's pushing breaks either supply number, a later record
  changes it with that evidence. It is not relaxed to make a run pass.
