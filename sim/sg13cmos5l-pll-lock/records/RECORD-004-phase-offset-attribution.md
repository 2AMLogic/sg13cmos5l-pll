# RECORD-004: where the static phase offset comes from (issue #31)

**The offset is the charge pump's switching behaviour.** With the transistor
pump replaced by an ideal switched current, and the detector, filter, VCO and
divider unchanged, the loop settles at −11 ps instead of 1982 ps. DC up/down
mismatch and leakage are below the resolution of the measurement.

Two checks did not come out as the issue asked:

- **The hand calculation does not agree.** A 20 % DN current increase moved the
  offset by 291 ps; current mismatch times pulse width predicts 165 ps
  (ratio 1.76, tolerance 25 %).
- **The time-step error is not converged.** The 100 ps and 50 ps baselines agree
  to 0.7 ps, but the 25 ps baseline is 72 ps higher.

This record continues RECORD-003, which holds the DC terms and the definitions.
RECORD-003's "Not done" list is answered here, except as stated under "Open".

## What was simulated

| Item | Value |
|---|---|
| Netlist level | **schematic**. Sub-blocks from `sg13g2-pll` `ed38c2847a5e5288d55516b733421a5e5ed4a6c4` (hashes in `reuse.lock.json`) |
| Circuit | that of RECORD-001: `netlist-snapshots/lock.tb.spice` and `lock.pll_top.spice` (this repo at `150b21b`), **not** the current `pll_top` with `bias_trim` |
| Bias | **ideal** 10 µA sources on `IBP`, `ICP`, `IBN`, `ICN`; not `bias_trim` (#29) |
| Generator | `testbench/offset_gen.py` at the commit that adds this record (`f483d20` plus the batch options below). Decks as run: `netlist-snapshots/offset.tb.spice`, `offset.variants.spice`, `offset.variants.lib`. The generator now appends the `ipump_inject` control to the last two and changes nothing else in them |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l`, models staged with each request |
| Point | `mos_tt`, `res_typ`, `cap_typ`, 27 °C, 3.3 V, `REF` 9.375 MHz, N = 64, `B0` = `B1` = 0, `VCTRL` starting at 1.19 V |
| Window | transient 0 to 5 µs; phase over the 18 reference cycles from 3 µs. T_ref = 106.67 ns, so the 5 % limit is 5333 ps |
| Simulator | ngspice 47 on the batch fleet, one thread per run (runner klt 0.10.0, client klt 0.10.19.dev149+g8c1e680d937c) |

Phase is `t(FB rise) − t(REF rise)` at 1.65 V; positive means `FB` is late.

## Fleet runs

| Request | Runs | Max step | Job | Instance | Job time |
|---|---|---|---|---|---|
| `offset-step50` | `base50` | 50 ps | `klt-sim-a3b80fbe4b0fc17fb6aa76b0d517` | c7i.4xlarge | 1047 s |
| `offset-grid100` | `base100`, `mm`, `leak`, `reset_ref`, `reset`, `filter` | 100 ps | `klt-sim-40aba2022a5df23463d49783b399` | m6i.4xlarge | 1445 s |
| `offset-grid100` | `all4`, `inject`, `skew`, `ipump`, `allideal` | 100 ps | `klt-sim-40aba2022a5df23404d05e6e5258` | m6i.4xlarge | 1455 s |
| `offset-step25` | `base25` | 25 ps | `klt-sim-8f9f5f6d7ecdf112e2dc05399816` | m6i.4xlarge | 1782 s |

All 13 runs returned `pass` from the simulator. Each carries the informational
diagnostic `dc_homotopy_recovery`. Requests, reports and the batch-set result are
in `reports/offset-*`; `reports/offset.json` is the analysis.

`base50` ran first, alone. The other twelve were submitted after it came back
locked and settled.

Two things differ from the commands in #38:

- The first submission was refused before any launch
  (`reports/offset-step50-refused.err`): klt no longer accepts
  `image_profile: simlong` for this PDK. The requests now use the default
  profile, which kills a job at 3600 s, and split the eleven 100 ps runs into
  two jobs. The decks did not change. This PDK has no longer profile
  ([klayout-tools#12107](https://github.com/2AMLogic/klayout-tools/issues/12107)).
- One launch was refused once for capacity (`batch_no_capacity`, limit
  `shared_vcpu_budget`) and started after a 26 s wait.

**A fourteenth run has no result here.** `ipump_inject`, the control of
the hand calculation described below, was submitted at 18:55 UTC on 2027-01-01
as `klt-sim-02660c90e50b3b9354e56597ba5f`. The fleet refused the launch five
times in the 600 s wait (`batch_no_capacity`, shared vCPU budget exceeded). The
queued job was then cancelled. It was not run locally. The request and the
refusals are `reports/offset-control100-refused.*`.

The same request was submitted again at 19:21 UTC as
`klt-sim-751603bd7fac3ef03cc1b41ab280` (`reports/offset-control100.request.json`).
It launched at 19:25 UTC on an m6i.4xlarge after one refusal, and was still
running when this record was written. Its report can be collected with
`klt sim <request> --backend batch --attach <job>`.

## Results

| Run | Verdict | Settled | Phase (ps) | % of T_ref | Std dev (ps) | Block span (ps) | `UP` width (ps) | `DN` width (ps) | `VCTRL` avg / min / max (V) |
|---|---|---|---|---|---|---|---|---|---|
| `base100` | locked | yes | 1982.0 | 1.858 | 28.9 | 3.6 | 2833.3 | 826.1 | 1.190 / 1.169 / 1.301 |
| `base50` | locked | yes | 1982.7 | 1.859 | 11.1 | 9.3 | 2833.6 | 826.4 | 1.187 / 1.167 / 1.297 |
| `base25` | locked | yes | 2054.5 | 1.926 | 2.1 | 0.8 | 2902.8 | 822.7 | 1.180 / 1.160 / 1.294 |
| `mm` | locked | yes | 1975.9 | 1.852 | 39.0 | 39.2 | 2827.5 | 826.3 | 1.190 / 1.169 / 1.302 |
| `leak` | locked | yes | 1975.0 | 1.852 | 29.1 | 35.9 | 2826.4 | 826.2 | 1.189 / 1.169 / 1.301 |
| `reset_ref` | locked | yes | 2116.3 | 1.984 | 37.7 | 17.3 | 2893.3 | 744.6 | 1.190 / 1.170 / 1.308 |
| `reset` | locked | yes | 37.2 | 0.035 | 130.7 | 20.4 | 839.5 | 774.9 | 1.190 / 1.153 / 1.235 |
| `filter` | locked | yes | 2045.7 | 1.918 | 30.6 | 21.2 | 2897.4 | 826.3 | 1.190 / 1.164 / 1.339 |
| `all4` | **not locked** | | | | | | | | 1.191 / 1.088 / 1.311 |
| `inject` | locked | yes | 2273.4 | 2.131 | 39.6 | 33.1 | 3125.4 | 826.2 | 1.190 / 1.170 / 1.318 |
| `skew` | locked | **no** | 822.5 | 0.771 | 84.9 | 91.7 | 1598.8 | 743.7 | 1.189 / 1.168 / 1.287 |
| `ipump` | locked | yes | −11.0 | −0.010 | 21.8 | 6.8 | 910.6 | 911.1 | 1.190 / 1.186 / 1.193 |
| `allideal` | locked | yes | −31.8 | −0.030 | 22.3 | 29.0 | 782.4 | 789.7 | 1.190 / 1.187 / 1.193 |

"Settled" means locked with the mean phase of each third of the window within
40 ps of the others (the block span). In every locked run all 18 cycles had both
detector pulses, and the pulse identity of `offset.py` reproduces the phase.

- **`all4` did not lock**, so it has no offset. Its longest run inside the limits
  was 9 of 27 cycles, and the last 20 cycles reached |Δf|/f_ref = 1.38 %
  against the 1 % limit. Its half-microsecond block means from 2 µs ranged from
  76 to 390 ps.
- **`skew` is locked but not settled.** Its half-microsecond block means from
  2 µs are 861, 829, 780, 769, 866 and 878 ps. It gets no share below.

### Baseline against RECORD-001

| | Mean of last 20 cycles | Maximum of last 20 |
|---|---|---|
| RECORD-001, three starts, 10 µs | 1.852, 1.855, 1.858 % | 1.89, 1.91, 1.92 % |
| `base100`, 5 µs | 1.857 % | 1.91 % |

The unmodified baseline reproduces RECORD-001.

## Time-step error

| Baseline | Phase (ps) | Against `base100` (ps) |
|---|---|---|
| 100 ps | 1982.0 | |
| 50 ps | 1982.7 | +0.7 |
| 25 ps | 2054.5 | +72.4 |

**The time-step error is 72 ps, 3.7 % of the offset, and is not shown to have
converged.** A 12.5 ps run would need about twice the 1766 s of `base25`, which
does not fit the 3600 s job limit.

The 100 ps and 50 ps runs agree because the simulator's own step is already
near 50 ps in this deck: 607 points in 30 ns at the 100 ps setting
(`reports/offset-smoke.log`). They are not two independent step sizes.

The variants were all run at 100 ps. A share smaller than 72 ps is not
resolved. The offset itself is better stated as 1.98 to 2.05 ns, 1.86 to 1.93 %
of T_ref.

These three fleet baselines are the only evidence for the time-step error. A
local step sweep of the pump alone exists and is not used (see "Excluded: the
local step sweep").

## How much each cause explains

The share is the phase removed when the cause is made ideal. `reset` is compared
with `reset_ref`, which has the same buffering of `UP` and `DN`; the others with
`base100`.

| Cause made ideal | Run | Phase left (ps) | Share (ps) | Of 1982 ps |
|---|---|---|---|---|
| DC up/down mismatch | `mm` | 1975.9 | +6.1 | 0.3 % |
| Leakage | `leak` | 1975.0 | +7.0 | 0.4 % |
| Detector reset delay | `reset` | 37.2 (from 2116.3) | +2079.1 | 104.9 % |
| Loop-filter AC response | `filter` | 2045.7 | −63.7 | −3.2 % |
| **Sum of the four** | | | **2028.5** | 102.3 % |
| **Measured** | `base100` | | **1982.0** | |
| **Residual, measured minus sum** | | | **−46.5** | −2.3 % |
| All four together | `all4` | not locked | none | |
| Pump ideal, nothing else changed | `ipump` | −11.0 | +1993.1 | 100.6 % |
| Pump, leakage, reset and filter ideal | `allideal` | −31.8 (from 2116.3) | +2148.1 | |

The residual is inside the time-step error, so it was not pursued. The mismatch,
leakage and filter shares are also inside it and are not resolved.

**The sum is not a decomposition.** `reset` and `ipump` each remove the whole
offset, so the causes are not independent:

- The reset delay is not an error by itself. `ipump` keeps the detector circuit
  and its reset path, `UP` and `DN` still overlap in every cycle, and the offset
  is gone. The pulses are not the same ones: their widths change as the loop
  relocks (table below), and the overlap is longer with the ideal pump, not
  shorter.
- The reset delay is what exposes the pump. It holds `UP` and `DN` high together
  for 0.82 ns in every `base100` cycle, and the transistor pump does not return
  zero net charge for that pair of pulses.
- In `reset` the pump receives almost no pulses, so its error is not exercised.
  The price is a dead zone: the phase wanders (standard deviation 131 ps against
  29 ps), and `all4` fails the lock criterion.

| Mean over 18 cycles, 1.65 V crossings | `base100` | `ipump` |
|---|---|---|
| `UP` width (ps) | 2833.3 | 910.6 |
| `DN` width (ps) | 826.1 | 911.1 |
| Both high, `overlap_s` (ps) | 817.7 | 891.1 |

In `base100` the `UP` pulse is 2007 ps longer than the `DN` pulse. At 10 µA that is
20 fC per cycle that the pump fails to deliver.

`reset_ref` sits 134 ps above `base100`. With buffering the detector no longer
drives the pump's gates, and its pulses narrow from 826 to 745 ps.

## What each substitution is, and the check that it did it

| Run | Substitution | Check |
|---|---|---|
| `mm` | `IBN` and `ICN` scaled by 0.999107 | DC: DN current 10.0006 µA, equal to UP (RECORD-003) |
| `leak` | 1.449 pA added into `VCTRL` | DC: clamp current at 1.19 V falls from −1.449 pA to +0.0006 pA (RECORD-003) |
| `reset_ref` | pump driven from unity-gain copies of `UP` and `DN` | drive pulses equal the detector's: 18 and 18, 2893.3 and 744.6 ps |
| `reset` | each drive suppressed while the other detector output is high | the pump's drive crossed 1.65 V for `UP` in 11 of 18 cycles (mean 120 ps) and for `DN` in 3 (mean 59 ps); the detector's pulses stayed 840 and 775 ps |
| `filter` | ideal 347.64 kΩ, 1.6912 pF, 100.15 fF, with the drawn filter's 2.38 pA drain kept | AC: the drawn filter has more susceptance, 8.46 against 5.98 µS at 9.375 MHz (RECORD-003) |
| `inject` | `IBN` and `ICN` scaled by 1.2 | DC: DN current 12.0104 µA (RECORD-003) |
| `skew` | the pump's two input inverters replaced by zero-delay inversion | by construction; same buffering as `reset_ref` |
| `ipump` | ideal current 10.0006 µA × (`UP` − `DN`) into the filter; the transistor pump still loads the detector but drives a 1.19 V source | `VCTRL` ripple falls from 131 mV to 7 mV peak to peak |

Leakage and loop-filter loss are kept separate, as RECORD-003 defines them:
leakage is the DC current at `VCTRL`, and the filter share is its AC response
alone. Pump-off droop from the 1.45 pA is about 0.09 µV per cycle on 1.79 pF.

## Hand calculation

Sign: positive phase means `FB` is late. More DN current removes more charge in
the `DN` pulse, so `UP` must lengthen and `FB` moves later.

`shift = (change in DN current) / (UP current) × (DN pulse width)`, accepted
within 25 %.

| Case | Inputs | Predicted (ps) | Simulated (ps) | Ratio | Agrees |
|---|---|---|---|---|---|
| `mm` | 8.865 nA of 10.0006 µA, 826.1 ps | 0.7 | 6.1 (`base100` − `mm`) | | cannot be tested: below the time-step error |
| `inject` | 2.0009 µA of 10.0006 µA, 826.2 ps | 165.3 | 291.4 (`inject` − `base100`) | 1.76 | **no** |

**The calculation fails for the injected mismatch.** The issue's item "one hand
calculation agrees with the matching run" is not met.

The open-loop probe (next section) gives two measured reasons, both in the pump:

| Quantity | Hand calculation assumes | Measured open loop |
|---|---|---|
| Charge removed by the extra 2.0009 µA | 1.47 fC (current × 733 ps pulse) | 2.12 fC |
| UP current for a small lengthening of `UP` near lock | 10.0 µA | 7.6 µA |

Open loop, the zero-charge delay moves from 2.151 ns to 2.423 ns with the extra
bias: 272 ps, against 291 ps in the closed loop (ratio 1.07). This was worked
out after the comparison failed. It explains the failure and is not the
calculation the issue asked for.

The extra bias also moves the pump's idle dump node: it sits 2 mV above `VCTRL`
at nominal bias and 12 mV below it with 12 µA.

**A control that could pass has no result yet.** `ipump_inject` is the ideal pump with
its DN current alone raised by 20 %. The same calculation should hold there,
which would show that the bench and the formula are sound and that the failure
belongs to the transistor pump. Its report is not in this record (above), so
that is not shown. `offset.py` reports it as `hand_ideal_pump` once the run
exists.

## Open-loop probes of the pump

Three single ngspice 47 runs on the dispatch host, not fleet runs: the pinned
`pfd`, `cp` and `loop_filter` only, with ideal `REF` and `FB` edges a set delay
apart. Each is one transient at a maximum step of 10 ps, with four or six copies
of the circuit side by side, and measures the charge the pump puts into the
filter in the second reference cycle. Decks and logs are
`reports/offset-openloop{,2,3}.sp` and `.log`.

They differ from the closed loop: no VCO, divider or lock detector, so the
detector's pulses are narrower (733 against 826 ps) and `FB` has an ideal edge.

| `FB` after `REF` (ns) | 0 | 1 | 1.75 | 2 | 2.25 | 3 |
|---|---|---|---|---|---|---|
| Charge per cycle (fC) | −10.90 | −7.32 | −2.88 | −1.15 | +0.75 | +6.96 |

- Equal pulses leave **−10.9 fC** per cycle. An ideal pump would leave −0.1 fC.
- The charge crosses zero at **2.15 ns**. The closed loop settles at 1.98 to
  2.05 ns. The offset therefore needs only the detector, pump and filter.
- The first nanosecond of extra `UP` adds 3.6 fC, not 10 fC.
- Repeats at 2 ns in the first and third decks read −1.18 and −1.15 fC.

Equal pulses, one change per arm (`offset-openloop2`):

| Arm | Charge per cycle (fC) |
|---|---|
| Pump as drawn, `VCTRL` 1.19 V (first probe) | −10.90 |
| Zero-delay inversion in place of the pump's input inverters (pulses 700 and 714 ps) | −5.20 |
| Bias pins held by ideal voltage sources | −10.84 |
| Ideal unity buffer on the dump node | −8.84 |
| As drawn, `VCTRL` 0.80 V | −12.53 |
| As drawn, `VCTRL` 1.65 V | −6.01 |
| As drawn, `VCTRL` 2.10 V | −3.54 |

Before the pulse the UP leg's switch node is above the dump node by 0.47 V at
0.80 V, 0.11 V at 1.19 V, 0.02 V at 1.65 V and 0.01 V at 2.10 V.

### Excluded: the local step sweep

A fourth local deck, `reports/offset-openloop4.sp`, ran five transients in one
process: two delays at each of five maximum steps. That is a grid, and issue #31
allows grids on the fleet only. **Its results support nothing in this record.**
The deck and log stay in `reports/` because evidence is not deleted. A step
sweep of the pump alone would have to be rerun as a `klt sim` request.

## Largest cause, and what to do about it

The largest cause is the pump's net charge for the overlapping `UP` and `DN`
pulses: −10.9 fC for equal pulses, and 20 fC short at the lock point.

What the runs say about where it arises in `cp`:

- **The input inverters, about half.** `UP` and `DN` reach one switch of each
  pair directly and the other through an inverter. Zero-delay inversion, which
  removes the inverter's delay and its edge shape, halves the equal-pulse charge. The closed-loop `skew` run reads 822 ps against 2116 ps,
  but is not settled.
- **The UP leg at low `VCTRL`.** The error grows as `VCTRL` falls, and the UP
  leg's switch node no longer follows the dump node. This was not isolated by a
  substitution; it is a reading of the `VCTRL` sweep.
- **Not the bias lines**, and the dump buffer accounts for about 2 fC.

**Proposed fix, for `sg13g2-pll`, not made here**
([sg13g2-pll#846](https://github.com/2AMLogic/sg13g2-pll/issues/846)): in `cp`,
match the arrival of the true and complement switch drives, and give the UP
leg's output switch enough drive at the low end of `VCTRL`. Neither change has
been designed or simulated. The acceptance test would be the equal-pulse charge
over the `VCTRL` range, then this bench.

**Why it is left as it is in this repo:** the sub-blocks are pinned, and the
offset is 1.98 to 2.05 ns of a 5.33 ns limit at this point. Removing the reset
delay is not a fix, because it opens a dead zone.

**For #12:** the pump's error depends on `VCTRL` (−12.5 fC at 0.80 V against
−3.5 fC at 2.10 V, open loop), so the offset will differ at other corners,
bands and frequencies. No corner was run here.

## Open

- The hand calculation fails, as above, and no run agrees with it yet. Issue #31
  stays open for this. Its control, `ipump_inject`, was launched but its report
  is not collected.
- The time-step error is not converged, and a finer closed-loop run does not fit
  the fleet's job limit for this PDK.
- `skew` needs a longer window before it can be given a share.
- One point, schematic, ideal bias. Nothing here was run with `bias_trim`, on
  an extracted netlist, or at a corner.
- The fix is a proposal, reported as
  [sg13g2-pll#846](https://github.com/2AMLogic/sg13g2-pll/issues/846). It is not
  designed or tested.

## Reproduce

```sh
export PDK_ROOT=/path/to/pinned/IHP-Open-PDK
sim/sg13cmos5l-pll-lock/testbench/run-offset.sh          # all four requests
python3 sim/sg13cmos5l-pll-lock/testbench/offset.py \
    sim/sg13cmos5l-pll-lock/reports/offset-{step50,grid100,step25}.sim.json.gz
```

The second command re-grades the committed reports and reproduces
`reports/offset.json`. An open-loop probe is run from a directory written by
`offset_gen.py`, with `$PDK_ROOT` substituted in the deck.

## Addendum, 2027-01-01: continued in RECORD-005

Nothing above is changed. The control's report was collected afterwards and is
graded in RECORD-005: the hand calculation agrees for the ideal pump, and the
failure for the transistor pump recorded here stands.

`reports/offset.json` now also holds that run. The command above still gives
the thirteen-run analysis of this record, which the file contains unchanged;
RECORD-005 has the command that reproduces the file.
