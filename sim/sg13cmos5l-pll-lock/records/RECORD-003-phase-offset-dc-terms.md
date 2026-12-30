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
export PDK_ROOT=<pinned tree>
W=$PWD/sim/build/pll-offset
python3 sim/tools/fetch-reuse.py
python3 sim/sg13cmos5l-pll-lock/testbench/offset_gen.py $W
klt sim --batch-set $W/offset-grid100.request.json $W/offset-step50.request.json \
    $W/offset-step25.request.json -o $W/out --max-workers 10 \
    --wait-for-capacity 600 --capacity-retries 5
python3 sim/sg13cmos5l-pll-lock/testbench/offset.py $W/out/offset-*/report.json -o $W/offset.json
```

The only kept smoke run is `base100` for 30 ns. No variant has run its full
5 µs, so lock, run time and the analysis on real reports are unproven.
