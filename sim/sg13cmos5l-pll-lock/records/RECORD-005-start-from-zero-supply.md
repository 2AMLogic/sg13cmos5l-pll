# RECORD-005: the whole PLL started from zero supply — one unit so far (issue #32)

**Incomplete.** One of the eight ramped units has a result. The batch fleet
refused the launch of every other request for capacity, so issue #32's matrix
is not covered and the issue stays open.

- **Nominal corner, 50 ns ramp, reference running first: the PLL starts and
  locks with no preset.** The clock toggles from 0.278 µs, with the supply at
  about 1.9 V and still rising. The loop is inside the lock limits from
  5.55 µs, 5.25 µs after the supply reaches 3.3 V.
- **The 5.25 µs is `bias_trim` settling, not the oscillator.** The loop first
  reaches 600 MHz at 2.3 µs and then loses phase while the pump's NMOS-side
  bias pins are still low. With the bias already up, RECORD-002's cold starts
  took 1.39 and 1.60 µs.
- **The bench has not been shown to detect a failure to start.** Neither
  control ran.
- **No corner, no slow ramp and no late reference has a result.**
- **A supplies-up run without presets cannot be simulated this way.** ngspice
  found no DC operating point of the powered PLL. The comparison decks now
  carry RECORD-002's presets; none has run.

Exploratory. No spec row is claimed, ratified or changed.

## What was simulated

| Item | Value |
|---|---|
| Netlist level | **schematic** throughout; no layout parasitics |
| Top netlist | `design/netlist/pll_top.spice`, SHA-256 `c1ff8d4a11c448684bffe86a9693c93c27bb5f3bd03d09a928d76a8b5de7d691` |
| Bias | **`bias_trim`** inside `pll_top` (`design/netlist/bias_trim.spice`, SHA-256 `620765c63c8b24f4f69ce2e8f88b886c09dffaa832f3161c64d85bac31423a51`), fed by an ideal reference current into `IREF`. The bench does not drive the pump's four bias pins |
| Sub-blocks | `sg13g2-pll` commit `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`, hashes in `reuse.lock.json` |
| This repo | the completed unit was generated at `5d0a731`; the refused requests at `cd3b16c`. Each attempt's `case.json` names its commit |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l`, models staged with the request |
| Simulator | ngspice 47 on the batch fleet, one thread per unit (runner klt 0.10.0, client klt 0.10.19.dev196+g24795d255fd2) |
| Operating point | `REF` 9.375 MHz, N = 64 (`P0`..`P5` = 0), band 00 (`B0` = `B1` = 0), trim code 3: RECORD-002's comparison point, 600 MHz out |
| Window | DC operating point, then transient 0 to 10 µs, maximum step 100 ps |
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
| `tt_fast_early_up` (no presets) | `tt_fast_early` | **no verdict** | simulator error: no DC operating point |
| `tt_fast_late` | `tt_fast_late` | **no verdict** | not run: launch refused |
| `tt_slow_early`, `tt_slow_late` | `tt_slow` | **no verdict** | not run: launch refused |
| `ss_slow_late` (slow-cold) | `ss_slow_late` | **no verdict** | not run: launch refused |
| `ff_fast_early` (fast-hot) | `ff_fast_early` | **no verdict** | not run: launch refused |
| `xrstart_open_fast_early` (control) | `xrstart_open` | **no verdict** | not run: launch refused |
| `ring_open_fast_early` (control) | `ring_open` | **no verdict** | not run: launch timed out |
| `ss_slow_late_up`, `ff_fast_early_up` (presets) | same names | **no verdict** | not run: launch refused |

No unit is recorded as not locked, so there is no non-lock to file.

`tt_fast_early`, measured:

| Quantity | Value |
|---|---|
| First `CLK` crossing of 1.65 V | 0.275 µs: the output following the supply through 1.65 V |
| Second `CLK` rise | 0.278 µs. No gap between rises is longer than 2.0 ns from there to the end |
| Inside both limits from | 5.547 µs, for the remaining 42 reference cycles |
| Time from ready (0.300 µs) | 5.247 µs |
| An earlier run inside the limits | 2.347 to 3.733 µs, 14 cycles (20 are needed) |
| Last 20 cycles | max \|Δf\| / f_ref 0.040 %, max \|phase\| 1.85 % of T_ref, mean phase +1.82 % |
| `CLK`, 8 to 10 µs | 599.99 MHz (`FB` 9.3748 MHz) |
| `VCTRL`, 8 to 10 µs | 1.170 to 1.297 V |
| VCO bias at the end | `vb1` 0.69 V, `vb2` 2.88 V, `VBP` 1.81 V, `VBN` 1.32 V |
| `IREF` delivered, 8 to 10 µs | 10.000 µA, pin at 0.899 V |
| Pump bias pins at the end | `IBP` 2.512 V, `ICP` 2.044 V, `IBN` 0.768 V, `ICN` 1.156 V |
| `LOCK` (listed, not graded) | rises with the supply at 0.276 µs, falls at 5.37 µs and stays low |

The end state is RECORD-002's at this point: `VCTRL` 1.190 V, offset 1.85 %,
pins 0.899 / 2.512 / 2.044 / 0.768 / 1.158 V.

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

The eight later requests were submitted at 22:05 and 22:07 UTC at `cd3b16c`
(client klt 0.10.19.dev207+gfda47551b0b9) and all were cancelled by 22:27. None
launched and none ran locally. Each refusal reads like this one:

> 288 vCPU already running + 704 vCPU in flight (launches admitted but not yet
> in the inventory, 2am#9936) + 64 vCPU of it under 2 durable request(s) of
> finished job(s) + 160 vCPU held by 5 other launch(es) with unconfirmed
> admission + 1 instance(s) of up to 32 vCPU exceeds BATCH_MAX_VCPU=1024

The "in flight" figure stayed between 576 and 704 vCPU from 21:03 to 22:26.
The "5 other launch(es)" were this bench's own: eight launches at once held
admission against each other. Submit these requests one or two at a time.

Two settings changed after the first attempt, in requests that did not run:

- **Four threads per unit, at most two units per job.** One thread took 2967 s
  of the 3600 s ceiling for 10 µs. RECORD-002 ran four threads (1700 to 1950 s
  for a unit alone).
- **Longer windows for the slow ramp**: 12 µs at nominal and 13 µs slow-cold.
  With 5.25 µs to lock after a fast ramp, a 2 µs ramp and a late reference
  leave too little of 10 µs to show 20 cycles in lock. Neither runtime has
  been measured.

## Not done

- Nominal: fast ramp with late reference, slow ramp with either order.
- Slow-cold and fast-hot.
- The `XRSTART` control, and the ring-open control that is needed if the PLL
  still starts without `XRSTART`.
- Any supplies-up comparison. None is needed yet: no unit is a non-lock.
- Ramps of realistic length, mismatch, layout parasitics, the supply
  endpoints, other bands, divider ratios and trim codes.
- One set of sequenced supplies. All six rise together here.
