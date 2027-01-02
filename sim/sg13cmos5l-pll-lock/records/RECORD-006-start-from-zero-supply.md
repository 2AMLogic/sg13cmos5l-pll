# RECORD-006: the whole PLL started from zero supply (issue #32)

Exploratory. No spec row is claimed, ratified or changed. All results are
**schematic**: `pll_top` with `bias_trim`, sub-blocks at `sg13g2-pll`
`ed38c28`, 3.3 V, `REF` 9.375 MHz, N = 64, band 00, trim code 3. All six
supplies rise from 0 V together and no node is preset.

**All six cases start and lock.** Both controls come out as built: the ring
with `XRSTART` removed oscillates without locking, and the opened ring fails
to start.

| Case | Ramp | Reference | Inside the lock limits to the end from | From ready |
|---|---|---|---|---|
| nominal (`mos_tt`, `res_typ`, 27 °C) | 50 ns | running first | 5.55 µs | 5.25 µs |
| nominal | 50 ns | 250 ns after the ramp | 5.56 µs | 5.01 µs |
| nominal | 2 µs | running first | 5.65 µs | 3.40 µs |
| nominal | 2 µs | 250 ns after the ramp | 4.31 µs | 1.81 µs |
| slow-cold (`mos_ss`, `res_wcs`, −40 °C) | 2 µs | 250 ns after the ramp | 4.53 µs | 2.03 µs |
| fast-hot (`mos_ff`, `res_bcs`, 125 °C) | 50 ns | running first | 5.55 µs | 5.25 µs |

Times in the fourth column are from the start of the run; the ramp starts at
0.25 µs. Ready is the later of the end of the ramp and the first `REF` edge.

- **The oscillator is not what takes the time.** It runs before the fast ramp
  ends, and from a supply of 0.8 to 0.9 V on the slow ramp. Its bias reference
  conducts in all six runs.
- **`bias_trim` is slow to settle, and that delays lock in four of the six
  runs.** Its NMOS-side pump bias pins sag after the ramp and come within
  100 mV of their end values only at 4.5 to 5.5 µs (`IBN`) and 5.8 to 6.5 µs
  (`ICN`). In the three fast-ramp runs and in `tt_slow_early` the loop is near
  or inside the limits earlier, drifts out while those pins sag, and is inside
  to the end from 5.55 to 5.65 µs. The two late-reference slow-ramp runs
  acquire once, at 4.3 and 4.5 µs, and stay. With the bias already up,
  RECORD-002's starts took 0.32 to 1.60 µs.
- **The sag is `bias_trim`'s own.** In the ring-open control the pump never
  switches and the ring is dead, and those pins follow the same curve. Its
  cause inside `bias_trim` was not examined. DR-001 checks `bias_trim`'s
  start-up at 60 µs and 100 µs after a 10 µs ramp, so its limit does not cover
  a transient that is over by about 6 µs.
- **With `XRSTART` removed the PLL does not lock, but it does start a clock.**
  The VCO's bias reference stays off. The ring still runs through the `VCTRL`
  branch and stops at 568 MHz with `VCTRL` at the supply. So this control did
  not show a failure to start.
- **With the ring opened the bench reports `failed_to_start` and
  `not_locked`**, from a complete 10 µs trace: one `CLK` rise with the supply,
  none after the ramp. Cut copies of that trace get no verdict.
- **Every run is far shorter and steeper than a real power-up.** The fleet's
  3600 s job ceiling holds the window to 10 to 13 µs, so the slowest ramp is
  2 µs. A supply that takes tens of microseconds or longer is not covered.

## What was simulated

| Item | Value |
|---|---|
| Netlist level | **schematic** throughout; no layout parasitics |
| Top netlist | `design/netlist/pll_top.spice`, SHA-256 `c1ff8d4a11c448684bffe86a9693c93c27bb5f3bd03d09a928d76a8b5de7d691` |
| Bias | **`bias_trim`** inside `pll_top` (`design/netlist/bias_trim.spice`, SHA-256 `620765c63c8b24f4f69ce2e8f88b886c09dffaa832f3161c64d85bac31423a51`), fed by an ideal reference current into `IREF`. The bench does not drive the pump's four bias pins |
| Sub-blocks | `sg13g2-pll` commit `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`, hashes in `reuse.lock.json` |
| This repo | Decks and requests were generated at six commits, `5d0a731` to `24147b0`. Each attempt's `case.json` names its commit, and so does the [attempts table](#fleet-attempts). A unit's deck is the same in every attempt of it; the requests differ in solver threads and in how many units share a job |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l`, models staged with the request |
| Simulator | ngspice 47 on the batch fleet (runner klt 0.10.0). One thread for `tt_fast_early` (client klt 0.10.19.dev196+g24795d255fd2), four for every later run (client 0.10.19.dev207+gfda47551b0b9 on 2027-01-01, 0.10.19.dev244+g557ca43addf5 on 2027-01-02) |
| Operating point | `REF` 9.375 MHz, N = 64 (`P0`..`P5` = 0), band 00 (`B0` = `B1` = 0), trim code 3: RECORD-002's comparison point, 600 MHz out |
| Window | DC operating point, then transient 0 to 10 µs (12 µs for the nominal slow ramp, 13 µs slow-cold), maximum step 100 ps |
| Presets | none in a ramped deck: no `.ic`, `.nodeset`, `uic`, symmetry kick or noise source |

## Every source

| Source | Law |
|---|---|
| `VDD_PFD`, `VDD_CP`, `VDD_BIAS`, `VDD_VCO`, `VDD_DIV`, `VDD_LD` | six ideal sources: 0 V until 250 ns, then linear to 3.3 V, all together |
| `IREF` | ideal 10 µA from `VDD_BIAS` into the pin, scaled by min(1, (`VDD_BIAS` − `IREF`) / 0.3 V). It delivers nothing without a supply and cannot lift the pin above it |
| `REF` | 9.375 MHz, 100 ps edges, 50 % duty: a 0-to-1 generator multiplied by the instantaneous `VDD_PFD` |
| `T1`, `T0` (trim code 3) | equal to `VDD_BIAS` at every instant |
| `T2`, `B0`, `B1`, `P0`..`P5`, `VSS`, `GND_VCO`, substrate | 0 V throughout |
| `CLK`, `LOCK` | no load beyond the schematic |

## Definitions

| Term | Meaning here |
|---|---|
| fast ramp | 0 to 3.3 V in 50 ns (66 V/µs), from 0.25 to 0.30 µs |
| slow ramp | 0 to 3.3 V in 2 µs (1.65 V/µs), from 0.25 to 2.25 µs |
| early reference | the `REF` generator runs from time zero, so `REF` rises with the supply |
| late reference | first `REF` edge 250 ns after the end of the ramp (0.55 µs fast, 2.5 µs slow) |
| nominal | `mos_tt`, `res_typ`, `cap_typ`, 27 °C, 3.3 V |
| slow-cold | `mos_ss`, `res_wcs`, `cap_typ`, −40 °C, 3.3 V, slow ramp, late reference |
| fast-hot | `mos_ff`, `res_bcs`, `cap_typ`, 125 °C, 3.3 V, fast ramp, early reference |
| supplies-up comparison (`_up`) | the same corner and reference timing with the six supplies at 3.3 V from time zero, and RECORD-002's presets (below) |
| ready | the later of the end of the ramp and the first `REF` edge. Lock is graded from here |

Both ramps are far faster than a bench supply, which takes tens of microseconds
to milliseconds. The fleet's only profile for this PDK stops a job at 3600 s
([klayout-tools#12107](https://github.com/2AMLogic/klayout-tools/issues/12107)).
That holds the window to 10 to 13 µs, and so the slow ramp to 2 µs. The supply
endpoint is 3.3 V everywhere: 2.97 V and 3.63 V are proposed in PR #10, not on
`main`, and are not in this bench.

## Verdicts

Bias, clock and lock are reported separately. A unit's row is its last
attempt. Every attempt is listed under [Fleet attempts](#fleet-attempts).

| Unit | Case | Attempt | Lock | Clock | VCO bias reference (drop, last 2 µs) | `IREF` delivered | `start` | Ready (µs) | Inside both limits from (µs) | Lock time from ready (µs) |
|---|---|---|---|---|---|---|---|---|---|---|
| `tt_fast_early` | nominal, fast ramp, reference first | `tt_fast_early` | **locked** | oscillating | conducting (1.33 V) | 10.000 µA | started | 0.300 | 5.547 | 5.247 |
| `tt_fast_late` | nominal, fast ramp, reference late | `tt_fast_late-attempt2` | **locked** | oscillating | conducting (1.33 V) | 10.000 µA | started | 0.550 | 5.563 | 5.013 |
| `tt_slow_early` | nominal, slow ramp, reference first | `tt_slow_early` | **locked** | oscillating | conducting (1.33 V) | 10.000 µA | started | 2.250 | 5.653 | 3.403 |
| `tt_slow_late` | nominal, slow ramp, reference late | `tt_slow_late-attempt2` | **locked** | oscillating | conducting (1.33 V) | 10.000 µA | started | 2.500 | 4.313 | 1.813 |
| `ss_slow_late` | slow-cold, slow ramp, reference late | `ss_slow_late-attempt2` | **locked** | oscillating | conducting (1.37 V) | 10.000 µA | started | 2.500 | 4.527 | 2.027 |
| `ff_fast_early` | fast-hot, fast ramp, reference first | `ff_fast_early-attempt2` | **locked** | oscillating | conducting (1.25 V) | 10.000 µA | started | 0.300 | 5.547 | 5.247 |
| `xrstart_open_fast_early` | control: `XRSTART` removed | `xrstart_open-attempt2` | **not locked** | oscillating | off (under 3 µV) | 10.000 µA | started | 0.300 | never | never |
| `ring_open_fast_early` | control: ring opened | `ring_open-attempt3` | **not locked** | no repeated `CLK` | off (1.1 to 1.2 µV) | 10.000 µA | failed to start | 0.300 | never | never |

- **Lock** is `testbench/lock.py` applied to the `REF` and `FB` edges from
  ready onward. The criterion is repeated under [Re-grade](#re-grade).
- **Clock** is `CLK` after the ramp: `oscillating`, `clk_stopped` (no rise in
  the last reference period) or `no_repeated_clk` (fewer than two rises).
- **VCO bias reference** is the drop across the reference resistor of the VCO's
  bias cell (`n2s`) over the last 2 µs.
- **`IREF` delivered** is the current into the `IREF` pin. It feeds `bias_trim`,
  which makes the pump's four bias pins. Their voltages are in the tables below.
- **`start`** is the grader's combined flag, defined in the
  [bench README](../README.md#record-and-verdict).

**All six unmodified cases are `locked`, so the matrix of issue #32 is
covered.** No unmodified case failed to lock. There is therefore no non-lock
to file against the design, none to compare with a supplies-up run, and no
sub-block fault to report to `sg13g2-pll`. The two units that are not locked
are the controls. Each carries an injected fault in a build copy of the VCO
netlist.

Attempts without a verdict. None counts as coverage.

| Unit | Attempt | Why there is no verdict |
|---|---|---|
| `tt_fast_early_up` (supplies up, no preset) | `tt_fast_early` | simulator error: no DC operating point |
| `ss_slow_late_up`, `ff_fast_early_up` (supplies up, presets) | same names | launch refused. Not resubmitted: a comparison is for a unit that fails to lock |
| `tt_fast_late`, `ss_slow_late`, `ff_fast_early`, `xrstart_open_fast_early` | `tt_fast_late`, `ss_slow_late`, `ff_fast_early`, `xrstart_open` | launch refused; the unit's next attempt has the verdict |
| `ring_open_fast_early` | `ring_open`, `ring_open-attempt2` | launch call timed out, then launch refused; the third attempt has the verdict |
| `tt_slow_early`, `tt_slow_late` | `tt_slow` | launch refused; each unit then ran as a request of its own |
| `tt_slow_late` | `tt_slow_late` | launch refused five times, 600 s capacity wait used up; the second attempt has the verdict |

### Slow ramp (2 µs)

| Quantity | `tt_slow_early` | `tt_slow_late` | `ss_slow_late` |
|---|---|---|---|
| Ramp; first `REF` rise through 1.65 V | 0.25 to 2.25 µs; 1.280 µs | 0.25 to 2.25 µs; 2.500 µs | 0.25 to 2.25 µs; 2.500 µs |
| `REF` rises through 1.65 V before ready | 10 | 0 | 0 |
| Ready | 2.250 µs | 2.500 µs | 2.500 µs |
| First `CLK` crossing of 1.65 V; supply then | 1.213 µs; 1.59 V | 1.215 µs; 1.60 V | 1.207 µs; 1.58 V |
| Longest gap between `CLK` rises from there to the end | 2.6 ns | 2.6 ns | 2.9 ns |
| `CLK` rises before the end of the ramp | 591 | 502 | 498 |
| `IREF` delivers 99 % of 10 µA from; `VDD_BIAS` then | 0.599 µs; 0.58 V | 0.599 µs; 0.58 V | 0.619 µs; 0.61 V |
| First graded cycle: Δf / f_ref, phase / T_ref | 2.45 µs: +0.2 %, +7.2 % | 2.71 µs: −15.8 %, −35.2 % | 2.61 µs: −17.5 %, +35.8 % |
| Inside both limits from | 5.653 µs | 4.313 µs | 4.527 µs |
| Time from ready | 3.403 µs | 1.813 µs | 2.027 µs |
| Time from the start of the ramp | 5.403 µs | 4.063 µs | 4.277 µs |
| Cycles inside the limits to the end, of all graded | 60 of 90 | 73 of 88 | 80 of 98 |
| Earlier runs inside the limits | 2.88 to 4.59 µs, 17 cycles; 5.01 to 5.12 µs, 2 cycles | none | none |
| Largest phase error between those runs and the last | −5.4 % at 4.80 µs | none | none |
| Largest Δf between those runs and the last | −1.29 % at 5.44 µs | none | none |
| Last 20 cycles: max \|Δf\| / f_ref | 0.076 % | 0.074 % | 0.086 % |
| Last 20 cycles: max \|phase\|, mean phase (of T_ref) | 1.90 %, +1.85 % | 1.86 %, +1.84 % | 1.13 %, +1.07 % |
| `CLK`, last 2 µs | 600.00 MHz | 600.02 MHz | 600.01 MHz |
| `FB`, last 2 µs | 9.3752 MHz | 9.3753 MHz | 9.3752 MHz |
| `VCTRL`, last 2 µs | 1.170 to 1.296 V | 1.171 to 1.298 V | 1.301 to 1.404 V |
| VCO bias at the end: `vb1`, `vb2`, `n2s` | 0.69, 2.88, 1.329 V | 0.69, 2.88, 1.329 V | 0.59, 2.94, 1.369 V |
| `VBP`, `VBN` at the end | 1.81, 1.33 V | 1.82, 1.31 V | 1.81, 1.30 V |
| `IREF` delivered, last 2 µs; pin | 10.000 µA; 0.899 V | 10.000 µA; 0.899 V | 10.000 µA; 1.018 V |
| `IBP`, `ICP`, `IBN`, `ICN` at the end | 2.512, 2.045, 0.768, 1.157 V | 2.512, 2.045, 0.768, 1.157 V | 2.402, 1.987, 0.852, 1.208 V |
| `IBN`, `ICN` at their lowest after the ramp | 0.468 V at 4.01 µs, 0.525 V at 4.05 µs | 0.469 V at 4.00 µs, 0.527 V at 4.10 µs | 0.572 V at 4.73 µs, 0.613 V at 4.74 µs |
| `IBN`, `ICN` within 100 mV of the end value from | 5.15, 6.27 µs | 5.15, 6.27 µs | 5.49, 6.47 µs |
| `LOCK` (listed, not graded) | rises 1.25 µs, falls 5.14 µs | rises 1.25 µs, falls 6.31 µs | rises 1.25 µs, falls 8.31 µs |
| Simulator time; job time; instance | 1816 s; 1835 s; c7i.4xlarge | 1852 s; 1867 s; c7i.4xlarge | 2713 s; 2729 s; c7i.4xlarge |

Times are from the start of the run. "Graded" cycles are the reference cycles
from ready onward.

- **The ring oscillates from a supply of 0.8 to 0.9 V.** In the archived
  waveform `CLK` swings between the rails from 0.75 µs at nominal, with the
  supply at 0.82 V, and from 0.82 µs slow-cold, at 0.94 V. Those samples are up
  to 2 ns apart, so the times are good to about 10 ns. The edge series counts
  crossings of 1.65 V, which `CLK` first reaches at 1.21 µs, and no gap between
  rises is longer than 2.9 ns after that. `LOCK` crosses 1.65 V at 1.25 µs
  because it sits at its supply, which passes 1.65 V then.
- **With the reference running first, the loop has nearly acquired by the end
  of the ramp.** `REF` has 10 edges above 1.65 V before ready. The first graded
  cycle of `tt_slow_early` is 0.2 % off in frequency and 7.2 % in phase, and
  the loop is inside both limits from 2.88 µs for 17 cycles. It then leaves
  them by a little: the phase reaches −5.4 % at 4.80 µs and the frequency
  −1.29 % at 5.44 µs. It is inside to the end from 5.65 µs.
- **With the reference late, the loop acquires once and stays.** At nominal the
  phase falls steadily from +32 % at 3.25 µs to +4.5 % at 4.31 µs, where it
  enters the limits, and on to +1.3 % at 5.9 µs. It does not leave them. The
  slow-cold run does the same and enters at 4.53 µs.
- **`bias_trim`'s NMOS-side pins sag after the ramp in all three runs**, to
  0.47 V and 0.53 V near 4.0 µs at nominal, and come within 100 mV of their end
  values at 5.15 µs and 6.27 µs (slow-cold: 5.49 µs and 6.47 µs). The two
  late-reference runs are inside the lock limits before that. So lock by this
  criterion does not wait for these pins to settle.
- The nominal end state is that of the fast-ramp runs and of RECORD-002:
  `VCTRL` 1.19 V, 600.0 MHz, phase offset +1.84 % to +1.85 % of T_ref.

The first version of this record left open why `ss_slow_late` locks 2.0 µs
after its reference arrives, when the fast-ramp runs take 5 µs. `tt_slow_late`
shows it is not the corner: at nominal, the same ramp and reference timing
take 1.8 µs.

The phase excursion before the final entry differs a great deal between runs
whose pins sag to within 40 mV of the same depth: −14.9 % and −10.3 % of T_ref
after the fast ramp at nominal, −5.4 % in `tt_slow_early`, and none in
`tt_slow_late`. What sets its size was not examined.

### Fast ramp (50 ns)

The three fast-ramp locked runs, measured:

| Quantity | `tt_fast_early` | `tt_fast_late` | `ff_fast_early` |
|---|---|---|---|
| Second `CLK` rise (the first crossing of 1.65 V, at 0.275 µs, is the output following the supply) | 0.278 µs | 0.278 µs | 0.276 µs |
| Longest gap between `CLK` rises from there to the end | 2.0 ns | 2.0 ns | 1.8 ns |
| Ready | 0.300 µs | 0.550 µs | 0.300 µs |
| Inside both limits from | 5.547 µs | 5.563 µs | 5.547 µs |
| Cycles inside the limits to the end | 42 | 42 | 42 |
| Time from ready | 5.247 µs | 5.013 µs | 5.247 µs |
| An earlier run inside the limits (20 cycles are needed) | 2.347 to 3.733 µs, 14 cycles | 2.363 to 4.070 µs, 17 cycles | none |
| Last 20 cycles: max \|Δf\| / f_ref | 0.040 % | 0.079 % | 0.048 % |
| Last 20 cycles: max \|phase\|, mean phase (of T_ref) | 1.85 %, +1.82 % | 1.87 %, +1.82 % | 2.38 %, +2.34 % |
| `CLK`, 8 to 10 µs | 599.99 MHz | 599.98 MHz | 599.98 MHz |
| `FB`, 8 to 10 µs | 9.3748 MHz | 9.3749 MHz | 9.3747 MHz |
| `VCTRL`, 8 to 10 µs | 1.170 to 1.297 V | 1.170 to 1.298 V | 0.811 to 0.964 V |
| VCO bias at the end: `vb1`, `vb2`, `n2s` | 0.69, 2.88, 1.329 V | 0.69, 2.88, 1.329 V | 0.82, 2.79, 1.253 V |
| `VBP`, `VBN` at the end | 1.81, 1.32 V | 1.81, 1.33 V | 1.85, 1.28 V |
| `IREF` delivered, 8 to 10 µs; pin | 10.000 µA; 0.899 V | 10.000 µA; 0.899 V | 10.000 µA; 0.747 V |
| `IBP`, `ICP`, `IBN`, `ICN` at the end | 2.512, 2.044, 0.768, 1.156 V | 2.512, 2.045, 0.768, 1.156 V | 2.667, 2.115, 0.654, 1.113 V |
| `IBN`, `ICN` within 100 mV of the end value from | 4.97, 6.06 µs | 4.97, 6.06 µs | 4.54, 5.85 µs |
| `LOCK` (listed, not graded) | rises 0.276 µs, falls 5.37 µs | rises 0.276 µs, falls 5.10 µs | rises 0.277 µs, falls 2.99 µs |

The two fast-ramp runs with the reference first enter the limits at the same
reference edge, 5.547 µs. That is a coincidence at one-cycle resolution
(107 ns). Nominal enters when its frequency error, −2.9 % two cycles earlier,
comes inside 1 %. Fast-hot enters when its phase offset, +6 % two cycles
earlier, comes inside 5 %.

The nominal end state is RECORD-002's at this point: `VCTRL` 1.190 V, offset
1.85 %, pins 0.899 / 2.512 / 2.044 / 0.768 / 1.158 V. None of the three has fully settled
at 10 µs: over the last 2 µs `IBN` still rises by 4 to 5 mV and `ICN` by 12 to
14 mV, and the fast-hot phase offset by 0.1 % of T_ref. The fast-hot `LOCK` pin
is low from 2.99 µs, while the loop is still 2.5 to 3.1 % fast.

## The start-up sequence of `tt_fast_early`

Times are from the start of the run. The ramp is 0.25 to 0.30 µs. `CLK`
frequency is the mean over a 250 ns step, as listed in `verdicts.json`.

| When (µs) | What |
|---|---|
| 0.256 | `IREF` delivers 99 % of 10 µA, with `VDD_BIAS` at about 0.4 V |
| 0.278 | the clock toggles from here on. The supply is at about 1.9 V |
| 0.294, 0.299 | VCO bias `vb1` and `vb2` are within 100 mV of their final values |
| 0.305 | `VCTRL` peaks at 3.27 V, carried up with the supply. `CLK` averages 720 MHz over 0.25 to 0.5 µs |
| 0.5 to 1.5 | `VCTRL` falls to 0.56 V and `CLK` runs at 506 to 512 MHz. `bias_trim` is coming up: the `IREF` pin is at 0.34 V at 0.5 µs and 0.80 V at 1.5 µs, against a final 0.899 V |
| 1.5 to 2.5 | first acquisition: `VCTRL` 1.72 V at 1.75 µs, `CLK` 687 MHz over 1.75 to 2.0 µs, 603 MHz over 2.25 to 2.5 µs |
| 2.35 to 3.73 | inside both limits for 14 cycles |
| 3.4 to 5.1 | the phase drifts to −14.9 % of T_ref at 4.69 µs (`FB` early) and `CLK` rises to 610 MHz, then dips to 582 MHz. `IBN` and `ICN`, the pump's NMOS-side bias pins, have sagged to 0.44 V and 0.49 V at 3.5 to 4.0 µs, against a final 0.77 V and 1.16 V. They start to rise between 4.0 and 4.5 µs |
| 5.37 | `LOCK` falls |
| 5.55 | inside both limits to the end |
| 6.06 | `ICN` is within 100 mV of its final value, the last bias node to get there (`IBN` 4.97 µs, `ICP` 2.06 µs, `IBP` 1.53 µs) |

The oscillator and its bias are up before the ramp ends. What sets the lock
time in this run is the pump bias from `bias_trim`: its PMOS-side pins settle in
about 2 µs and its NMOS-side pins in 5 to 6 µs. The
[ring-open control](#control-ring-opened-ring_open_fast_early) shows the same
sag with the ring dead and the pump not switching, so it is `bias_trim`'s own.
Why it sags and then recovers was not examined: of `bias_trim`'s internal
nodes only `vg` was saved. The bias-trim start-up record
([DR-001 "Startup"](../../../spec/decision-records/DR-001-charge-pump-bias-source.md),
`sim/sg13cmos5l-bias-trim`) reads the currents 50 µs and later after its ramp,
so it does not resolve this. Its limit is every pin current within 5 % at
60 µs and at 100 µs after a 10 µs ramp. This record saves the pin voltages, not
the currents, and does not test that limit.

## The other two fast-ramp runs

The same sequence, with different numbers. Frequencies are the 250 ns means in
`verdicts.json`. The phase excursion is the largest error of any reference
cycle after the loop first came near 600 MHz.

| | `tt_fast_late` | `ff_fast_early` |
|---|---|---|
| `CLK` over 0.5 to 1.25 µs | 506 to 508 MHz | 564 to 570 MHz |
| First time near 600 MHz | 605 MHz over 2.25 to 2.5 µs, inside the limits 2.36 to 4.07 µs | 599 MHz over 1.25 to 1.5 µs and 646 MHz over the next 250 ns, then 613 to 619 MHz from 2.0 to 3.5 µs, with `VCTRL` at 0.90 to 0.91 V until 3.25 µs |
| Phase excursion | −10.3 % of T_ref at 4.71 µs | −41.1 % at 3.84 µs |
| `IBN`, `ICN` at their lowest after 1 µs | 0.433 V, 0.485 V, both at 3.75 µs | 0.332 V at 2.55 µs, 0.405 V at 2.76 µs |
| Inside the limits to the end from | 5.563 µs | 5.547 µs |

After the fast ramp, a reference that arrives 250 ns after the supply changes
nothing: the loop is still waiting for the pump bias. In fast-hot the loop sits 2.5 to 3.1 % fast
from 2.0 to 3.6 µs with `VCTRL` nearly unchanged while the phase slides, which
is what a pump with too little sink current would do. That reading is not
tested here.

## Control: `XRSTART` removed (`xrstart_open_fast_early`)

The build copy of the pinned VCO netlist has the `XRSTART` card deleted; the
attempt keeps it as `vco.spice`. Same corner, ramp and reference as
`tt_fast_early`.

**Not locked, and the VCO's bias reference never starts.** The oscillator still
runs, so by this bench's `start` flag the unit is `started`.

| Quantity | `tt_fast_early` | `xrstart_open_fast_early` |
|---|---|---|
| Verdict | locked | **not locked**: no reference cycle inside the limits |
| Drop across the reference resistor (`n2s`) at the end | 1.329 V | 1.1 µV |
| `vb1`, `vb2` at the end | 0.69 V, 2.88 V | 2.996 V, 0.295 V (`vb2` still falling: 0.49 V at 0.3 µs) |
| `VBP`, `VBN` at the end | 1.81 V, 1.32 V | 1.83 V, 1.29 V |
| `VCTRL`, 8 to 10 µs | 1.170 to 1.297 V | 3.212 to 3.316 V: at the supply |
| `CLK`, 8 to 10 µs | 599.99 MHz | 568.19 MHz |
| `FB`, 8 to 10 µs | 9.3748 MHz | 8.8784 MHz |
| Last 20 cycles: max \|Δf\| / f_ref | 0.040 % | 5.50 % |
| `CLK` over 0.5 to 1.25 µs | 506 to 512 MHz | 8.6 MHz, 6.5 MHz, then fewer than two rises in 250 ns. Longest gap 158 ns |
| `LOCK` (listed, not graded) | falls at 5.37 µs | stays high |
| `bias_trim` pins at the end | 0.899 / 2.512 / 2.044 / 0.768 / 1.156 V | 0.899 / 2.512 / 2.044 / 0.768 / 1.156 V |

Without `XRSTART` the self-biased pair stays at its zero-current point: nothing
flows in its resistor at any time in the run. The ring is then fed only by the
branch that `VCTRL` drives. It nearly stops while `VCTRL` is low (0.64 V at
0.75 to 1.0 µs), and with `VCTRL` at the supply it reaches 568 MHz, 5.3 % short
of 600 MHz. The loop holds `VCTRL` at the rail from 2.75 µs to the end.

What this control shows, and what it does not:

- The bench separates this fault from the healthy run: the verdict is not
  locked, and the waveforms show a dead reference.
- **It did not show that the bench reports a failure to start, for two
  reasons.** First, the PLL did start a clock: the ring has a second bias path,
  through `VCTRL`, and it runs on that one. Second, the `start` flag's bias
  test missed the dead reference. It calls the VCO bias off only when `vb1` is
  within 50 mV of the supply and `vb2` within 50 mV of ground, and here they
  sit 0.30 V from the rails.
- The `start` flag is as committed before this result, so the run stays
  `started`. The grader now also reads the reference on its own, from the drop
  across its resistor over the last 2 µs (`vco_reference`: `off` below 1 mV
  throughout, `conducting` above 0.1 V throughout). Re-graded, this run is
  `oscillating`, reference `off`, `not_locked`; every locked run is
  `conducting`. The thresholds were chosen after this result. The two groups
  are six orders of magnitude apart, so the choice is not delicate.
- The control that cannot oscillate, `ring_open`, is [below](#control-ring-opened-ring_open_fast_early).

No supplies-up comparison was run for this unit. It is a deliberately injected
fault, not a start-up failure of the design.

## Control: ring opened (`ring_open_fast_early`)

The build copy of the pinned VCO netlist has `XRSTART` deleted and the input
of the first ring stage tied to `GND_VCO` instead of `ring5`. The attempt keeps
it as `vco.spice`; the pinned cell is not edited. The ring cannot oscillate.
Same corner, ramp and reference as `tt_fast_early`.

**Failed to start and not locked. The complete 10 µs trace has one `CLK` rise,
during the ramp, and none after it.**

| Quantity | `tt_fast_early` | `ring_open_fast_early` |
|---|---|---|
| Lock | locked | **not locked** (`no_repeated_clk`) |
| Clock | oscillating | **no repeated clock** |
| VCO bias reference | conducting | **off** |
| `start` | started | **failed to start** |
| `CLK` rising crossings of 1.65 V in the run | 5802 | 1, at 0.275 µs with the supply at 1.67 V: the output following the supply |
| `CLK` rises after the ramp (from 0.30 µs) | 5782 | 0 |
| `CLK` from 0.30 µs to the end | toggling | 3.2997 to 3.300 V |
| `FB` rises after ready | 90 | 0 |
| `REF` rises after ready | 91 | 91 |
| Drop across the reference resistor (`n2s`), 8 to 10 µs | 1.329 V | 1.06 to 1.18 µV |
| `vb1`, `vb2` at the end | 0.69 V, 2.88 V | 2.996 V, 0.295 V |
| `VBP`, `VBN` at the end | 1.81 V, 1.32 V | 1.84 V, 1.29 V |
| `VCTRL`, 8 to 10 µs | 1.170 to 1.297 V | 3.2996 to 3.3004 V: at the supply, within 100 mV of it from 1.91 µs |
| `UP`, `DN` from 0.30 µs to the end | both pulse | `UP` above 3.18 V, `DN` below 1 mV: the pump never switches |
| `LOCK` (listed, not graded) | falls at 5.37 µs | stays high |
| `IREF` delivered, 8 to 10 µs; pin | 10.000 µA; 0.899 V | 10.000 µA; 0.899 V |
| `IBP`, `ICP`, `IBN`, `ICN` at the end | 2.512, 2.044, 0.768, 1.156 V | the same to 1 mV |
| `IBN`, `ICN` at their lowest after 1 µs | 0.433 V at 3.73 µs, 0.485 V at 3.84 µs | 0.437 V at 3.78 µs, 0.487 V at 3.79 µs |
| `IBN`, `ICN` within 100 mV of the end value from | 4.97, 6.06 µs | 4.97, 6.06 µs |
| Simulator time, instance | 2967 s on one thread, c7i.4xlarge | 350 s on four threads, m6i.4xlarge |

What this control shows:

- **The bench reports a failure to start from a fleet run.** The verdict rests
  on the clock: fewer than two `CLK` rises after the ramp. It does not rest on
  a missing trace. The waveform covers 0 to 10 µs in 5162 archived points, all
  six rails go from 0 V to 3.3 V, and `REF` has 91 edges after ready.
- The `start` flag's bias test did not contribute. `vco_bias_at_off_point_tail`
  is false here too, for the reason given for the `XRSTART` control.
  `vco_reference` reads `off`.
- **The pump's NMOS-side bias pins sag and recover on the same curve with the
  ring dead.** `UP` is high and `DN` low for the whole run, so the pump does
  not switch, and `VCTRL` sits at the supply. `IBN` and `ICN` still fall to
  0.44 V and 0.49 V near 3.8 µs and come within 100 mV of their end values at
  4.97 µs and 6.06 µs, the times of the healthy run. So that sag belongs to
  `bias_trim`'s own start after a fast ramp. It does not come from the
  oscillator or from the pump's switching.

No supplies-up comparison was run for this unit: it is an injected fault.

## A shortened trace gets no verdict

The grader was given copies of the archived `ring_open_fast_early` attempt,
each with part of the evidence removed. The archive itself is unchanged.

| Copy | Verdict | Reason given |
|---|---|---|
| unchanged | not locked, failed to start | `no_repeated_clk` |
| last archived point dropped (ends 1.9 ns early) | **no verdict** | waveform does not cover the acquisition window |
| second half dropped (ends near 5 µs) | **no verdict** | waveform does not cover the acquisition window |
| first 1000 points dropped | **no verdict** | waveform does not cover the acquisition window |
| every other point dropped, both ends kept | **no verdict** | invalid time sequence or gap in the archived waveform |
| `REF` edge series in the report cut to its first 40 edges | **no verdict** | insufficient or irregular reference after supplies and REF are up |

None of the cut copies is graded `failed_to_start` or `not_locked`, although
none of them holds a repeated clock either. `sim/tests/test_pll_startup.py`
runs these cuts on the ring-open, `XRSTART` and nominal traces.

The fleet's own incomplete attempts are graded the same way. A refusal or a
launch timeout has a report with an error and no rows. `tt_fast_early_up` has a
row with status `error`. All are `no_verdict` and none counts as coverage.

## The `LOCK` pin

Listed, not graded. As drawn the flag is active-low and its thresholds are not
settled ([sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296)).

| Unit | `LOCK` rises through 1.65 V (µs) | `LOCK` falls through 1.65 V (µs) | `LOCK` at the end | Graded | Inside both limits from (µs) |
|---|---|---|---|---|---|
| `tt_fast_early` | 0.276 | 5.37 | low (under 15 µV) | locked | 5.55 |
| `tt_fast_late` | 0.276 | 5.10 | low (under 15 µV) | locked | 5.56 |
| `tt_slow_early` | 1.251 | 5.14 | low (under 15 µV) | locked | 5.65 |
| `tt_slow_late` | 1.251 | 6.31 | low (under 15 µV) | locked | 4.31 |
| `ss_slow_late` | 1.251 | 8.31 | low (under 15 µV) | locked | 4.53 |
| `ff_fast_early` | 0.276 | 2.99 | low (under 15 µV) | locked | 5.55 |
| `xrstart_open_fast_early` | 0.276 | never | high (3.3 V) | not locked | never |
| `ring_open_fast_early` | 0.276 | never | high (3.3 V) | not locked | never |

Read as active-low, the pin ends in the state the grader found in all eight
units: low in the six locked runs, high in the two controls. Its timing does
not follow the criterion. It falls 0.2 to 0.5 µs before the loop is inside the
limits to the end in three runs, 2.6 µs before in fast-hot (while the loop is
still 2.5 to 3.1 % fast), and 2.0 µs and 3.8 µs after in the two late-reference
slow-ramp runs. The rise at 0.276 µs or 1.251 µs is the pin following the
supply through 1.65 V.

In RECORD-002, with the supplies up from time zero, `LOCK` never crossed 1.65 V
in any run, including two that did not lock. So a low `LOCK` is not evidence of
lock on its own, here or there.

## Supplies-up comparisons

No supplies-up comparison was needed to interpret a result: a comparison is
for an unmodified case that fails to lock, and all six locked.

`tt_fast_early_up` was the ramped deck with the six supplies at 3.3 V from time
zero and no preset. ngspice stopped after 18 s: `Dynamic gmin stepping failed`,
then `Transient op failed, timestep too small`. There is no operating point, so
no waveform and no verdict. This is the simulator failing to find the balanced
state of the ring and the divider flops, not an observation of the circuit.

A supplies-up comparison is therefore a separate deck with RECORD-002's
presets: `VCTRL` and the filter node at 1.23 V, ring node `ring1` at 0.5 V,
divider flops at 0 V. Those presets are for the comparison only. The ramped
decks have none, and `sim/tests/test_pll_startup.py` checks both. The two
comparison requests (`ss_slow_late_up`, `ff_fast_early_up`) were refused by the
fleet on 2027-01-01 and not submitted again.

At the nominal corner the comparison already exists: RECORD-002, repeated in
RECORD-005, is this operating point with the supplies up and those presets. It
locks 0.32 µs after the start from the operating point, 1.60 µs from `VCTRL` at
ground and 1.39 µs from `VCTRL` at the supply.

## Fleet attempts

One row per attempt directory, in the order submitted. Times are UTC, on
2027-01-01 unless a date is given. "Commit" is this repo's commit in the
attempt's `case.json`.

| Attempt | Commit | Units | Threads | Job | Outcome |
|---|---|---|---|---|---|
| `tt_fast_early` | `5d0a731` | 2 | 1 | `klt-sim-aa06fa428d1136afa8ed43ba3219` | submitted 21:01 UTC, refused three times for capacity, launched 21:11 on a c7i.4xlarge, job time 3016 s. Unit runtimes 2967 s (pass) and 18 s (error) |
| `tt_fast_late` | `cd3b16c` | 1 | 4 | `klt-sim-0776cdb7e85ed32515eea7dc3d13` | refused twice (`batch_no_capacity`), withdrawn |
| `tt_slow` | `cd3b16c` | 2 | 4 | `klt-sim-1ac987bb9bf2e0cd716e26e1e047` | refused twice, withdrawn |
| `ss_slow_late` | `cd3b16c` | 1 | 4 | `klt-sim-a4c0ebb99e10a58a2a8db1b3b8ad` | refused once, withdrawn during the second launch |
| `ff_fast_early` | `cd3b16c` | 1 | 4 | `klt-sim-2566b99fe5813f7bd22a9ecebb49` | refused twice, withdrawn |
| `xrstart_open` | `cd3b16c` | 1 | 4 | `klt-sim-56395dbbe9b823b239b290ae25c1` | refused twice, 600 s capacity wait exhausted, then withdrawn |
| `ring_open` | `cd3b16c` | 1 | 4 | `klt-sim-9e93e42f6423727308c4702967b0` | launch call timed out after 900 s (`batch_launch_unknown`), withdrawn |
| `ss_slow_late_up` | `cd3b16c` | 1 | 4 | `klt-sim-4adaa199c5e6f964a1b7bf747002` | refused twice, withdrawn |
| `ff_fast_early_up` | `cd3b16c` | 1 | 4 | `klt-sim-52e7e35d188d967473b69e65a4a0` | refused twice, withdrawn |
| `xrstart_open-attempt2` | `cd3b16c` | 1 | 4 | `klt-sim-56395dbbe9b823b2e00a2ab49519` | launched 22:30 with no refusal, c7i.4xlarge. Unit 1436 s, job 1450 s |
| `ff_fast_early-attempt2` | `bb2d61e` | 1 | 4 | `klt-sim-2566b99fe5813f7b336eb57917ae` | launched 22:33 with no refusal, c6i.4xlarge. Unit 1680 s, job 1697 s |
| `tt_fast_late-attempt2` | `bb2d61e` | 1 | 4 | `klt-sim-0776cdb7e85ed325ae022cd3db62` | launched 22:37 with no refusal, c6i.4xlarge. Unit 1809 s, job 1834 s |
| `ss_slow_late-attempt2` | `bb2d61e` | 1 | 4 | `klt-sim-a4c0ebb99e10a58a0d0b2b408284` | launched 22:38 with no refusal, c7i.4xlarge. Unit 2713 s, job 2729 s |
| `ring_open-attempt2` | `bb2d61e` | 1 | 4 | `klt-sim-9e93e42f64237273e709ad47ffb5` | submitted 22:39, refused four times, withdrawn at 22:48: a later launch could not have finished inside the session |
| `ring_open-attempt3` | `cd50d17` | 1 | 4 | `klt-sim-9e93e42f6423727379f591a97c96` | submitted 01:33 on 2027-01-02, refused four times, launched 01:46 on an m6i.4xlarge. Unit 350 s, job 363 s |
| `tt_slow_early` | `ba48195` | 1 | 4 | `klt-sim-634d0ca6719d17fa05afb8be1666` | submitted 01:46 on 2027-01-02, launched 01:51 with no refusal, c7i.4xlarge. Unit 1816 s, job 1835 s |
| `tt_slow_late` | `ba48195` | 1 | 4 | `klt-sim-9cdcf72159e84184c346ef937cc7` | submitted 01:52 on 2027-01-02, refused five times, 600 s capacity wait used up at 02:03. The job was left pending by klt and withdrawn with `klt sim --cancel` |
| `tt_slow_late-attempt2` | `24147b0` | 1 | 4 | `klt-sim-9cdcf72159e8418475b5c422f975` | submitted 02:04 on 2027-01-02, refused once, launched 02:08 on a c7i.4xlarge. Unit 1852 s, job 1867 s |

The eight first attempts after `tt_fast_early` were submitted together at 22:05
and 22:07 UTC and all were cancelled by 22:27. None launched. Each refusal
reads like this one:

> 288 vCPU already running + 704 vCPU in flight (launches admitted but not yet
> in the inventory, 2am#9936) + 64 vCPU of it under 2 durable request(s) of
> finished job(s) + 160 vCPU held by 5 other launch(es) with unconfirmed
> admission + 1 instance(s) of up to 32 vCPU exceeds BATCH_MAX_VCPU=1024

The "in flight" figure stayed between 544 and 704 vCPU from 21:03 to 22:48.
The "5 other launch(es)" were this bench's own: eight launches at once held
admission against each other. The `-attempt2` requests went one at a time, a
few minutes apart, and four of five launched at once. **Submit these requests
one at a time.** The tool's side of this is already reported
([klayout-tools#12540](https://github.com/2AMLogic/klayout-tools/issues/12540),
[#12243](https://github.com/2AMLogic/klayout-tools/issues/12243)).

The four attempts of 2027-01-02 went one at a time, each after the one before
it had launched or been withdrawn. The fleet was at its limit again: ten
launches were refused, reporting 192 to 240 vCPU running and 672 to 832 vCPU in
flight against 1024. Three of the four attempts launched within their 600 s
wait. A job whose wait runs out stays pending until it is cancelled
([klayout-tools#12540](https://github.com/2AMLogic/klayout-tools/issues/12540)).

**No unit of the grid ran on a local host.** Every report above names the
fleet as its backend, and the grader gives no verdict to one that does not.
The 2027-01-01 session reported one local run, in its status comment on issue
#32: a 450 ns probe of one deck, to check the deck and its saved vectors before
the first submission. It is not archived and no result here rests on it. The
2027-01-02 session ran no simulator locally.

Three settings changed after the first attempt:

- **Four threads per unit.** One thread took 2967 s of the 3600 s ceiling for
  10 µs. Four threads took 1436 s on a c7i.4xlarge and 1680 and 1809 s on a
  c6i.4xlarge for 10 µs, and 2713 s on a c7i.4xlarge for the 13 µs slow-cold
  unit.
- **One unit per job** (from `299621a`). `tt_slow` was one request of two
  12 µs units sharing a job, a runtime nobody had measured, and it was refused
  before it could be. Three 10 µs starts sharing a job had taken 1.5 times as
  long as one alone (RECORD-002), and a job stopped at the ceiling loses every
  unit in it. So the two units became the requests `tt_slow_early` and
  `tt_slow_late`. The early deck is byte-identical to the refused attempt's.
  The late deck differs in one line, the default of a parameter that the
  refused request set per unit to the same value.
- **Longer windows for the slow ramp**: 12 µs at nominal and 13 µs slow-cold.
  With 5.25 µs to lock after a fast ramp, a 2 µs ramp and a late reference
  leave too little of 10 µs to show 20 cycles in lock.

## Re-grade

Every verdict above comes from the archived report and waveform of an attempt.
Re-grading needs Python only: no PDK, no simulator, no fleet.

```sh
export PYTHONPATH=sim
tb=sim/sg13cmos5l-pll-lock/testbench
records=sim/sg13cmos5l-pll-lock/corners/20270101-210116-5d0a731
python3 "$tb/startup_result.py" --table "$records"               # one row per unit and attempt
python3 "$tb/startup_result.py" "$records/ring_open-attempt3"    # one attempt, every field
python3 -m unittest sim.tests.test_pll_startup                   # archived verdicts against a re-grade
```

The second command exits 1 when a unit of the attempt has no verdict. An
attempt's `verdicts.json` is what the grader wrote when the attempt was
collected. The test checks that a re-grade gives every recorded field its
recorded value. Attempts collected before `ba48195` lack `vco_reference` in
that file and get it when re-graded.

The lock criterion is `testbench/lock.py`, unchanged since RECORD-001: for each
reference cycle \|Δf\| / f_ref < 1 % and \|phase error\| / T_ref < 5 %;
locked needs 20 consecutive cycles inside both and all of the last 20. It is
applied to the `REF` and `FB` edges from ready onward.

## Changes to this record

The first version was `RECORD-005-start-from-zero-supply.md` at `f77fdb9`, on
the issue branch. It did not reach `main`. Its attempts are kept as they were.

- **Number.** `main` took RECORD-005 for the lock bench on the default fleet
  profile (#57), so this is RECORD-006.
- **Three units added**: `ring_open_fast_early`, `tt_slow_early` and
  `tt_slow_late`. The first version covered five of eight.
- **Commit of `xrstart_open-attempt2`.** The first version said every
  `-attempt2` run was generated at `bb2d61e`. That attempt's `case.json` says
  `cd3b16c`: it was submitted at 22:28, three minutes before `bb2d61e` was
  committed. The other four are at `bb2d61e`. The deck and request are the
  same at both commits.
- **Refusals of the ring-open control.** The first version said twice that it
  "was refused for capacity twice". Its first attempt timed out in the launch
  call and was never refused; its second was refused four times.
- **`vco_reference`** is new in the grader, and `tt_slow` became two requests.
  Both are described above.

## Not done

- **Ramps of realistic length.** A bench supply takes tens of microseconds to
  milliseconds. The 3600 s job ceiling holds the window to 10 to 13 µs, so the
  slowest ramp here is 2 µs.
- **The preset supplies-up comparisons** at the two corners (`ss_slow_late_up`,
  `ff_fast_early_up`). Not needed for a non-lock, since there is none.
- **Why `bias_trim`'s NMOS-side pins sag and recover**, and what sets the size
  of the phase excursion that goes with it. The ring-open control places the
  sag inside `bias_trim`. Of that block's internal nodes only `vg` is saved, so
  the mechanism is not shown. It matters for any lock time counted from a cold
  supply (issue #7).
- **The `start` flag's bias test** still needs `vb1` and `vb2` within 50 mV of
  the rails, which a dead reference does not reach. `vco_reference` reads the
  reference correctly and is reported beside it; the flag was not changed.
- Corners beyond the three here, mismatch, layout parasitics, the supply
  endpoints, other bands, divider ratios and trim codes.
- A loop-filter capacitor spread. Every run uses `cap_typ`, and the PDK's MoM
  capacitors are nominal in every corner section.
- Sequenced supplies. All six rise together here.
