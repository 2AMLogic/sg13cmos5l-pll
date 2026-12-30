# RECORD-002: closed-loop lock with the bias trim in `pll_top`, schematic, nominal corner (issue #29)

Exploratory. No spec row is claimed, ratified or changed. RECORD-001 (ideal
bias pins) stands; this record is the same loop with `bias_trim` supplying them.

## What was simulated

| Item | Value |
|---|---|
| Top netlist | `design/netlist/pll_top.spice` (**schematic**), SHA-256 `c1ff8d4a11c448684bffe86a9693c93c27bb5f3bd03d09a928d76a8b5de7d691` |
| Bias | `design/netlist/bias_trim.spice` (**schematic**, this repo), SHA-256 `620765c63c8b24f4f69ce2e8f88b886c09dffaa832f3161c64d85bac31423a51` |
| Sub-blocks | `sg13g2-pll` commit `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`, hashes in `reuse.lock.json` (unchanged from RECORD-001) |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l` |
| Simulator | ngspice 47 on the batch fleet (runner klt 0.10.9, client klt 0.10.16.dev285+gf591fef18ab6) |
| Corner | `mos_tt`, `res_typ`, `cap_typ`, 27 °C, all supplies 3.3 V |
| Bias | ideal 10 µA into `IREF` from `VDD_BIAS`; the pump's four pins are driven only by `bias_trim` |
| Window | transient 0 to 10 µs, max step 100 ps |
| Criterion | `testbench/lock.py`, limits unchanged from RECORD-001 (now takes the run's `f_ref`) |

## Operating points and trim codes

| Point | `REF`, N, band, output | Code | Against [`spec/trim-rule.md`](../../../spec/trim-rule.md) |
|---|---|---|---|
| comparison | 9.375 MHz, 64, 00, 600 MHz | 3 (10 µA) | **not listed**, so "unsupported: no simulation" there. Code 3 was chosen because it is nominally the 10 µA of RECORD-001's ideal sources |
| rule | 9 MHz, 66, 00, 594 MHz | 2 (5 µA) | listed: code 2 (also passing: 0), PM from the sibling's `typ` bundle only |
| controls | both of the above | 7 (80 µA) | deliberately wrong |

## Results

Lock time is the start of the run of in-limit reference cycles that lasts to the
end of the window. Frequency error is the largest cycle-to-cycle
|Δf| / f_ref of the last 20 cycles. Static phase offset is the mean phase of the
last 20 cycles (positive: feedback edge after reference edge).

| Run | Start | Verdict | Longest run / cycles | Lock time (µs) | Last 20: max \|Δf\|/f_ref | Static phase offset (% of T_ref; ns) | Last 20: max \|phase\| / T_ref | f_CLK (MHz) | f_fb (MHz) | `vctrl` avg (min to max), 8 to 10 µs (V) |
|---|---|---|---|---|---|---|---|---|---|---|
| `trim-code3` | operating point | **locked** | 91 / 93 | 0.32 | 0.060 % | 1.85; 1.97 | 1.89 % | 600.01 | 9.375 | 1.190 (1.169 to 1.299) |
| `trim-code3` | cold, ground | **locked** | 79 / 93 | 1.60 | 0.059 % | 1.84; 1.96 | 1.88 % | 600.01 | 9.375 | 1.190 (1.170 to 1.300) |
| `trim-code3` | cold, supply | **locked** | 81 / 93 | 1.39 | 0.069 % | 1.84; 1.96 | 1.90 % | 599.99 | 9.375 | 1.190 (1.169 to 1.301) |
| `rule-code2` | operating point | **locked** | 87 / 89 | 0.33 | 0.068 % | 3.63; 4.03 | 3.68 % | 594.00 | 9.000 | 1.161 (1.141 to 1.269) |
| `trim-code7-wrong` | operating point | **not locked** | 0 / 93 | none | 41.8 % | not locked | 20.4 % | 609.41 | 9.375 | 1.073 (-0.003 to 3.261) |
| `rule-code7-wrong` | operating point | **not locked** | 0 / 89 | none | 40.8 % | not locked | 21.3 % | 594.05 | 9.077 | 0.981 (-0.004 to 3.215) |
| `rule-code2-local-3us` | operating point, 3 µs window | **locked** | 24 / 26 | 0.33 | 0.64 % | 2.99; 3.32 (still settling) | 3.89 % | 594.14 | 9.003 | 1.162 (1.139 to 1.274), 2 to 3 µs |

The static phase offset at the rule point is about twice that at the comparison
point, leaving 1.3 % of T_ref to the 5 % limit. Code 2 gives half the current of
code 3, which would fit a fixed charge error at the pump, but that was not
tested. Verdicts are in `reports/verdicts-20261229.json`.

## Compared with the ideal-bias run at the same point

`trim-code3` against RECORD-001's `lock` (re-read from `reports/verdicts.json`):

| Start | Lock time, ideal → trim (µs) | Frequency error (%) | Static phase offset (% of T_ref) | f_CLK (MHz) | `vctrl` avg (V) |
|---|---|---|---|---|---|
| operating point | 0.32 → 0.32 | 0.056 → 0.060 | 1.85 → 1.85 | 600.03 → 600.01 | 1.189 → 1.190 |
| cold, ground | 1.60 → 1.60 | 0.074 → 0.059 | 1.86 → 1.84 | 599.99 → 600.01 | 1.190 → 1.190 |
| cold, supply | 1.39 → 1.39 | 0.076 → 0.069 | 1.86 → 1.84 | 599.99 → 599.99 | 1.190 → 1.190 |

No difference of consequence at this resolution. The static offset of about
2 ns seen in RECORD-001 is still there, so it does not come from the bias
source; it remains unexplained. The frequency errors differ by less than
0.02 % of `f_ref` in either direction, which is not read as a trend. The
simulator host, klt runner (0.10.0 then, 0.10.9 now) and netlist differ between
the two runs.

## Control: wrong trim code

With code 7 the loop does not lock at either point: no reference cycle is
inside the limits and `vctrl` swings over nearly the whole supply. The
*average* feedback frequency can still sit near the reference (9.3749 MHz at
the comparison point), so a mean frequency alone would not show the fault. The
bias pin voltages move with the code (table below), which shows that the code
reaches the pump through `bias_trim`. Pin currents were not measured in this
bench; they are in the
[bias-trim DC record](../../sg13cmos5l-bias-trim/records/20261228-231800-ce4b8a0.md).

| Pin voltage, 8 to 10 µs average (V) | `IREF` | `IBP` | `ICP` | `IBN` | `ICN` |
|---|---|---|---|---|---|
| code 2 | 0.899 | 2.572 | 2.224 | 0.712 | 0.995 |
| code 3 | 0.899 | 2.512 | 2.044 | 0.768 | 1.158 |
| code 7 | 0.899 | 2.185 | 0.875 | 1.061 | 2.130 |

## Lock flag, as observed (not graded)

`LOCK` never crossed 1.65 V in any run of this record, **including the two
wrong-code runs that did not lock**. So the flag did not report that fault
here. Its thresholds are not settled
([sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296)).

## Initial conditions and bench substitutions

Forced for the DC solution and released, as in RECORD-001: `xpll.vctrl` and
`xpll.xlf.nz` at the start value, `xpll.xvco.ring1` at 0.5 V, divider flops at
0 V. The bias circuit takes its DC solution. `REF`, `P0`..`P5`, `B0`, `B1`,
`T2`..`T0`, the 10 µA `IREF`, supplies and grounds are ideal and present from
time zero; `sub!` is tied to 0 V; no load beyond `pll_top`; no layout
parasitics. Power-up is not tested.

## Run history

The four fleet requests were submitted together (`testbench/run.sh`). The fleet was
full: both 9 MHz requests waited out their capacity wait without launching and
were submitted again. The batch set also marked `trim-code7-wrong` as
`not_launched` and exited although that job had launched late and was running;
it was collected with `klt sim --attach`
([klayout-tools#9993](https://github.com/2AMLogic/klayout-tools/issues/9993)).
`rule-code2-local-3us` is an extra run, started as a hedge while `rule-code2`
waited for fleet capacity: one unit on the dispatch host (`--backend local`),
two ngspice threads, 3 µs. It is kept because recorded results are not dropped.

## Limits

Nominal corner, one band, two N, schematic only, ideal reference current. It
says nothing about other corners, mismatch in the loop, the extracted VCO,
loop stability margin, jitter or power-up. Only one wrong code was tried, on
the high side.
