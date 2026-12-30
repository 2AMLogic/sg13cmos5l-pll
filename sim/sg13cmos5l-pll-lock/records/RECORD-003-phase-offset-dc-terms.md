# RECORD-003: DC terms of the static phase offset (issue #31), partial

**This does not explain the offset.** The transient attribution runs have not
run: the batch fleet refused every launch for capacity from 21:17 to 23:32 UTC
on 2026-12-29, and nothing was run as a local grid instead.

## What was simulated

| Item | Value |
|---|---|
| Netlist level | **schematic**, `sg13g2-pll` pin `ed38c2847a5e5288d55516b733421a5e5ed4a6c4` (`cp`, `loop_filter`, `vco`) |
| Bias | ideal 10 µA sources, not `bias_trim` |
| Circuit | that of RECORD-001: `netlist-snapshots/lock.tb.spice` and `lock.pll_top.spice`, this repo at `150b21b`. Not the current `pll_top` with `bias_trim` |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l` |
| Point | `mos_tt`, `res_typ`, `cap_typ`, 27 °C, 3.3 V, `VCTRL` forced to 1.19 V |
| Run | one local ngspice 47 operating point and AC (DC terms); one local 30 ns transient of `base100` (pulse widths) |
| Deck, output | `reports/offset-dc.sp`, `reports/offset-dc.log`; `reports/offset-smoke.sp`, `reports/offset-smoke.log` |

## Measured

| Quantity | Value |
|---|---|
| Pump UP current (into `VCTRL`) | 10.0006 µA |
| Pump DN current (out of `VCTRL`) | 10.0095 µA, 0.089 % above UP |
| DN with `IBN`/`ICN` scaled by 0.999107 | 10.0006 µA |
| DN with `IBN`/`ICN` scaled by 1.2 | 12.0104 µA |
| Pump output, UP and DN both off | 0.93 pA into the node |
| Loop filter DC current | 2.38 pA out of the node |
| VCO control input DC current | below the printed resolution (0) |
| Loop filter against ideal R 347.64 kΩ, C1 1.6912 pF, C2 100.15 fF: susceptance at 1 / 9.375 / 100 MHz | 1.60 / 8.46 / 89.4 µS drawn, 1.35 / 5.98 / 62.9 µS ideal |

The filter as drawn has more susceptance than the ideal R and C at high
frequency. A likely source is the `rppd` resistor's capacitance to substrate;
that was not isolated.

### Leakage in the generated controls

The `filter` run draws 2.380 pA from VCTRL alongside the ideal R and C, the
drawn filter's DC drain at 1.19 V, so its net current is that of `base100` and
its share is the AC response alone. That AC effect includes the drawn filter's
extra susceptance in the table above, a change in reactive loading as well as
in loss. Leakage is counted only by `leak`.

The `leak` run adds 1.449 pA into VCTRL to cancel the net DC drain. In
`all4`, the ideal filter removes the 2.38 pA drain, so the correction instead
draws 0.931 pA to cancel the pump's off current with matched bias. In
`allideal`, the transistor pump drives its own clamp, the ideal pump gives
zero current with both inputs low, and the ideal filter has zero DC current.
That control needs no leakage source.

An ngspice 47 operating point with the same clamp, later, read −1.449 pA in
both `base100` and `filter`.

An ngspice 47 operating point of the generated circuits checked these signs
and magnitudes. VCTRL was clamped to 1.19 V, UP and DN were held at 0 V with the
PFD, divider and lock detector disconnected, and the VCO kept its nominal
band and supply. The clamp read −1.449 pA in `base100`, +0.00064 pA in `leak`,
−0.000028 pA in `all4`, and 0 pA in `allideal`. The correction is for the
DC operating point at 1.19 V.

## Hand estimates, not yet checked by a transient run

Sign: positive phase means `FB` is late. Estimate
`(I_DN - I_UP) / I_UP * t_on` for mismatch, `I_leak * T_ref / I_UP` for leakage.
`t_on` = 0.825 ns is the `DN` pulse of the first detector cycle in the 30 ns run
(`reports/offset-smoke.log`, `VCTRL` starting at 1.19 V). The loop has not
settled by then, so it is indicative only.

| Cause | Estimate | Measured offset (RECORD-001) |
|---|---|---|
| DC up/down mismatch | about 0.7 ps | about 2 ns |
| Leakage (1.45 pA net) | about 0.015 ps | about 2 ns |

These suggest neither is the cause. It says nothing about the pump's switching
charge, `UP`/`DN` timing, detector reset delay or the detector's input delays.

## Not done

Every "done when" item of issue #31: the runs with each cause ideal, the table,
the residual, the simulated match of the hand calculation, the time-step error
and the proposed fix.

## To finish

```sh
export PDK_ROOT=/path/to/pinned/IHP-Open-PDK
sim/sg13cmos5l-pll-lock/testbench/run-offset.sh
```

Each invocation creates a fresh directory under `sim/build/pll-offset/`.
It retains the fleet result in `batch-set.json` and grades the reports from
that attempt into `offset.json`. The command exits nonzero on fleet failure
or missing reports or process rows and records report errors alongside any
partial analysis.

Phase statistics use all REF–FB pairs in the analysis window. The pulse
coverage count is `pulse_cycles`. Pulse widths, delays and `pulse_phase_s`
use the subset with both detector pulses and require at least ten such cycles.

The reset share is `reset_ref` minus `reset`. Both decks drive the pump from
ideal unity-gain buffers with the same detector loading. The `reset` deck
suppresses each output while the opposite detector output is high. Either
buffer passes the analog edge through when the opposite output is low. The
summary reports the shift from direct drive to buffered drive separately.

The skew share is also `reset_ref` minus `skew`. Both decks buffer `UP`/`DN`,
so the detector sees the same load; they differ only in the pump cell. It
measures replacing the pump's two input inverters with zero-delay inversion,
which removes their edge shape as well as their delay skew.

A run is `settled` when it is locked and the mean REF–FB phase of each third of
the window is within 40 ps of the others (`phase_block_span_s`). Only settled
runs enter the baseline, time-step, share and hand-calculation results; the
others are listed in `unsettled` with their raw statistics. The 40 ps limit is
a choice made to sit inside the hand calculation's pass band, and a share
smaller than that is not resolved. It is strict: the same statistic on the
reports behind RECORD-001 and RECORD-002 (other decks) often exceeds it, so
some runs may need a longer transient.

The combined `all4` shift also uses `reset_ref` for comparison, and
`residual_after_all4_s` is the phase still measured in the `all4` run.

The only kept smoke run is `base100` for 30 ns. No variant has run its full
5 µs, so lock, run time and the analysis on real reports are unproven.
