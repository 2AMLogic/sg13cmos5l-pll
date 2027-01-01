# RECORD-005: the whole PLL started from zero supply — five of eight ramped units (issue #32)

**Incomplete.** Five of the eight ramped units have a result. The nominal
slow ramp and the ring-open control did not run, so issue #32's matrix is
not covered and the issue stays open.

- **Nominal corner, 50 ns ramp: the PLL starts and locks with no preset, with
  the reference running first or arriving after the supply.** The clock toggles
  from 0.278 µs, with the supply at about 1.9 V and still rising. The loop is
  inside the lock limits from 5.55 µs (reference first) and 5.56 µs (reference
  late).
- **Fast-hot, 50 ns ramp, reference first: it starts and locks**, inside the
  limits from 5.55 µs.
- **Slow-cold, 2 µs ramp, reference late: it starts and locks**, inside the
  limits from 4.527 µs, 2.027 µs after the first reference edge.
- **About 5 µs to lock after a fast ramp is `bias_trim` settling, not the
  oscillator.** In the three fast-ramp runs the pump's NMOS-side bias pins
  sag and recover over 2.5 to 6 µs, and the loop loses phase until they do.
  With the bias already up, RECORD-002's cold starts took 1.39 and 1.60 µs.
- **With `XRSTART` removed the PLL does not lock.** The VCO's bias reference
  never starts. The ring still oscillates, fed through the `VCTRL` branch, and
  stops at 568 MHz with `VCTRL` at the supply.
- **The bench has not been shown to report a failure to start.** The `XRSTART`
  control came out not locked but `started`. The ring-open control, which must
  come out `failed_to_start`, was refused for capacity twice and has not run.
- **A supplies-up run without presets cannot be simulated this way.** ngspice
  found no DC operating point of the powered PLL. The comparison decks carry
  RECORD-002's presets; none has run.

Exploratory. No spec row is claimed, ratified or changed.

## What was simulated

| Item | Value |
|---|---|
| Netlist level | **schematic** throughout; no layout parasitics |
| Top netlist | `design/netlist/pll_top.spice`, SHA-256 `c1ff8d4a11c448684bffe86a9693c93c27bb5f3bd03d09a928d76a8b5de7d691` |
| Bias | **`bias_trim`** inside `pll_top` (`design/netlist/bias_trim.spice`, SHA-256 `620765c63c8b24f4f69ce2e8f88b886c09dffaa832f3161c64d85bac31423a51`), fed by an ideal reference current into `IREF`. The bench does not drive the pump's four bias pins |
| Sub-blocks | `sg13g2-pll` commit `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`, hashes in `reuse.lock.json` |
| This repo | `tt_fast_early` was generated at `5d0a731`, the `-attempt2` runs at `bb2d61e`, the refused first attempts at `cd3b16c`. Each attempt's `case.json` names its commit |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l`, models staged with the request |
| Simulator | ngspice 47 on the batch fleet (runner klt 0.10.0). One thread for `tt_fast_early` (client klt 0.10.19.dev196+g24795d255fd2), four for the `-attempt2` runs (client 0.10.19.dev207+gfda47551b0b9) |
| Operating point | `REF` 9.375 MHz, N = 64 (`P0`..`P5` = 0), band 00 (`B0` = `B1` = 0), trim code 3: RECORD-002's comparison point, 600 MHz out |
| Window | DC operating point, then transient 0 to 10 µs (13 µs slow-cold), maximum step 100 ps |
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
That holds the window to about 10 µs, and so the slow ramp to 2 µs. The supply
endpoint is 3.3 V everywhere: 2.97 V and 3.63 V are proposed in PR #10, not on
`main`, and are not in this bench.

## Verdicts

Criterion and vocabulary are in the [bench README](../README.md#record-and-verdict).
Re-grade with `testbench/startup_result.py --table` on the attempts directory
[`corners/20270101-210116-5d0a731`](../corners/20270101-210116-5d0a731).

| Unit | Attempt | Verdict | Start |
|---|---|---|---|
| `tt_fast_early` | `tt_fast_early` | **locked** | started |
| `tt_fast_late` | `tt_fast_late-attempt2` | **locked** | started |
| `ff_fast_early` (fast-hot) | `ff_fast_early-attempt2` | **locked** | started |
| `ss_slow_late` (slow-cold) | `ss_slow_late-attempt2` | **locked** | started |
| `xrstart_open_fast_early` (control) | `xrstart_open-attempt2` | **not locked** | started: oscillating without lock |
| `ring_open_fast_early` (control) | `ring_open`, `ring_open-attempt2` | **no verdict** | not run: launch timed out, then refused |
| `tt_slow_early`, `tt_slow_late` | `tt_slow` | **no verdict** | not run: launch refused |
| `tt_fast_early_up` (no presets) | `tt_fast_early` | **no verdict** | simulator error: no DC operating point |
| `ss_slow_late_up`, `ff_fast_early_up` (presets) | same names | **no verdict** | not run: launch refused |

The first attempts of `tt_fast_late`, `ff_fast_early`, `ss_slow_late` and
`xrstart_open` were refused and are kept beside the later ones.

The only unit recorded as not locked is the `XRSTART` control, a deliberately
injected fault. There is no non-lock of the design to file.

Slow-cold (`ss_slow_late`, window 13 µs), measured:

| Quantity | Value |
|---|---|
| Ready (2 µs ramp ends 2.25 µs, first `REF` edge 2.5 µs) | 2.500 µs |
| First `CLK` crossing of 1.65 V | 1.207 µs |
| Inside both limits from | 4.527 µs |
| Time from ready | 2.027 µs |
| Longest run inside the limits | 80 cycles of 98 |
| Last 20 cycles: max \|Δf\| / f_ref | 0.086 % |
| Last 20 cycles: max \|phase\|, mean phase (of T_ref) | 1.13 %, +1.07 % |
| `CLK`, last 2 µs | 600.01 MHz |
| `FB`, last 2 µs | 9.3752 MHz |
| `VCTRL`, last 2 µs | 1.301 to 1.404 V |
| VCO bias at the end: `vb1`, `vb2`, `n2s` | 0.59, 2.94, 1.369 V |
| `VBP`, `VBN` at the end | 1.81, 1.30 V |
| `IREF` delivered, last 2 µs; pin | 10.000 µA; 1.018 V |
| `IBP`, `ICP`, `IBN`, `ICN` at the end | 2.402, 1.987, 0.852, 1.208 V |
| `IBN`, `ICN` within 100 mV of the end value from | 5.493 µs, 6.472 µs |

The supply is at about 1.6 V at the first `CLK` crossing, and no gap between
rises is longer than 2.9 ns after it. `LOCK` rises at 1.25 µs and falls at
8.31 µs. This unit came back at the end of the session: the table is the
grader's, from `verdicts.json`, and its waveform was not examined further. In
particular, why it locks 2.0 µs after the reference arrives, when the fast-ramp
runs need 5 µs, is not explained here. Its ramp alone gives `bias_trim` 2 µs
more before the loop is graded.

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
time from zero is the pump bias from `bias_trim`: its PMOS-side pins settle in
about 2 µs and its NMOS-side pins in 5 to 6 µs. Why the NMOS side sags and then
recovers was not examined: of `bias_trim`'s internal nodes only `vg` was saved.
The bias-trim start-up record
([DR-001 "Startup"](../../../spec/decision-records/DR-001-charge-pump-bias-source.md),
`sim/sg13cmos5l-bias-trim`) reads the currents 50 µs and later after its ramp,
so it does not resolve this.

## The other two fast-ramp runs

The same sequence, with different numbers. Phase and frequency error are read
every fifth reference cycle.

| | `tt_fast_late` | `ff_fast_early` |
|---|---|---|
| `CLK` over 0.5 to 1.25 µs | 506 to 508 MHz | 564 to 570 MHz |
| First time near 600 MHz | 605 MHz over 2.25 to 2.5 µs, inside the limits 2.36 to 4.07 µs | 599 MHz over 1.25 to 1.5 µs and 646 MHz over the next 250 ns, then 613 to 619 MHz from 2.0 to 3.5 µs, with `VCTRL` at 0.90 to 0.91 V until 3.25 µs |
| Phase excursion | −9.4 % of T_ref at 4.50 µs | −38.8 % at 3.63 µs |
| `IBN`, `ICN` at their lowest after 1 µs | 0.433 V, 0.485 V, both at 3.75 µs | 0.332 V at 2.55 µs, 0.405 V at 2.76 µs |
| Inside the limits to the end from | 5.563 µs | 5.547 µs |

A reference that arrives 250 ns after the supply changes nothing: the loop is
still waiting for the pump bias. In fast-hot the loop sits 2.5 to 3.1 % fast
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
- **It did not show that the bench reports a failure to start.** The `start`
  flag calls the VCO bias off only when `vb1` is within 50 mV of the supply and
  `vb2` within 50 mV of ground. Here they sit 0.30 V from the rails, so the flag
  did not trip, and the clock was running. The resistor drop alone separates
  the two runs by six orders of magnitude. The flag was left as committed
  before this result; changing it is open.
- The second control, `ring_open`, cannot oscillate by construction and is the
  one that must come out `failed_to_start`. It was refused for capacity twice
  and has not run.

No supplies-up comparison was run for this unit. It is a deliberately injected
fault, not a start-up failure of the design.

## Supplies-up comparison without presets: no verdict

`tt_fast_early_up` was the same deck with the six supplies at 3.3 V from time
zero and no preset. ngspice stopped after 18 s: `Dynamic gmin stepping failed`,
then `Transient op failed, timestep too small`. There is no operating point, so
no waveform and no verdict. This is the simulator failing to find the balanced
state of the ring and the divider flops, not an observation of the circuit.

The comparison is therefore a separate deck with RECORD-002's presets:
`VCTRL` and the filter node at 1.23 V, ring node `ring1` at 0.5 V, divider
flops at 0 V. The ramped decks still have none (`sim/tests/test_pll_startup.py`
checks both).

## Fleet attempts

| Attempt | Units | Threads | Job | Outcome |
|---|---|---|---|---|
| `tt_fast_early` | 2 | 1 | `klt-sim-aa06fa428d1136afa8ed43ba3219` | submitted 21:01 UTC, refused three times for capacity, launched 21:11 on a c7i.4xlarge, job time 3016 s. Unit runtimes 2967 s (pass) and 18 s (error) |
| `tt_fast_late` | 1 | 4 | `klt-sim-0776cdb7e85ed32515eea7dc3d13` | refused twice (`batch_no_capacity`), withdrawn |
| `tt_slow` | 2 | 4 | `klt-sim-1ac987bb9bf2e0cd716e26e1e047` | refused twice, withdrawn |
| `ss_slow_late` | 1 | 4 | `klt-sim-a4c0ebb99e10a58a2a8db1b3b8ad` | refused once, withdrawn during the second launch |
| `ff_fast_early` | 1 | 4 | `klt-sim-2566b99fe5813f7bd22a9ecebb49` | refused twice, withdrawn |
| `xrstart_open` | 1 | 4 | `klt-sim-56395dbbe9b823b239b290ae25c1` | refused twice, 600 s capacity wait exhausted, then withdrawn |
| `ring_open` | 1 | 4 | `klt-sim-9e93e42f6423727308c4702967b0` | launch call timed out after 900 s (`batch_launch_unknown`), withdrawn |
| `ss_slow_late_up` | 1 | 4 | `klt-sim-4adaa199c5e6f964a1b7bf747002` | refused twice, withdrawn |
| `ff_fast_early_up` | 1 | 4 | `klt-sim-52e7e35d188d967473b69e65a4a0` | refused twice, withdrawn |
| `xrstart_open-attempt2` | 1 | 4 | `klt-sim-56395dbbe9b823b2e00a2ab49519` | launched 22:30 with no refusal, c7i.4xlarge. Unit 1436 s, job 1450 s |
| `ff_fast_early-attempt2` | 1 | 4 | `klt-sim-2566b99fe5813f7b336eb57917ae` | launched 22:33 with no refusal, c6i.4xlarge. Unit 1680 s, job 1697 s |
| `tt_fast_late-attempt2` | 1 | 4 | `klt-sim-0776cdb7e85ed325ae022cd3db62` | launched 22:37 with no refusal, c6i.4xlarge. Unit 1809 s, job 1834 s |
| `ss_slow_late-attempt2` | 1 | 4 | `klt-sim-a4c0ebb99e10a58a0d0b2b408284` | launched 22:38 with no refusal, c7i.4xlarge. Unit 2713 s, job 2729 s |
| `ring_open-attempt2` | 1 | 4 | `klt-sim-9e93e42f64237273e709ad47ffb5` | submitted 22:39, refused four times, withdrawn at 22:48: a later launch could not have finished inside the session |

The eight first attempts after `tt_fast_early` were submitted together at 22:05
and 22:07 UTC and all were cancelled by 22:27. None launched. Nothing ran
locally. Each refusal reads like this one:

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

Two settings changed after the first attempt:

- **Four threads per unit, at most two units per job.** One thread took 2967 s
  of the 3600 s ceiling for 10 µs. Four threads took 1436 s on a c7i.4xlarge
  and 1680 and 1809 s on a c6i.4xlarge for 10 µs, and 2713 s on a c7i.4xlarge for the 13 µs slow-cold unit. Two units in one job
  share the instance; that runtime has not been measured.
- **Longer windows for the slow ramp**: 12 µs at nominal and 13 µs slow-cold.
  With 5.25 µs to lock after a fast ramp, a 2 µs ramp and a late reference
  leave too little of 10 µs to show 20 cycles in lock.

## Not done

- **Nominal slow ramp**, with the reference first and late (`tt_slow`).
- **The ring-open control** (`ring_open`). Until it runs, nothing shows that
  this bench reports `failed_to_start`.
- **The preset supplies-up comparisons** (`ss_slow_late_up`,
  `ff_fast_early_up`). None is needed yet: no unit of the design is a non-lock.
- **The `start` flag's bias test.** It missed a VCO bias reference that was
  plainly off. A test on the resistor drop `n2s` would have caught it. Not
  changed here, so that the control's result stands as graded.
- Why the pump's NMOS-side bias pins sag and recover. Of `bias_trim`'s internal
  nodes only `vg` is saved.
- Ramps of realistic length, mismatch, layout parasitics, the supply
  endpoints, other bands, divider ratios and trim codes.
- One set of sequenced supplies. All six rise together here.
