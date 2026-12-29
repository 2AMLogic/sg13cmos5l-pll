# RECORD-001: first whole-PLL lock, schematic, one PVT point (issue #3)

## What was simulated

| Item | Value |
|---|---|
| Top netlist | `design/netlist/pll_top.spice` (**schematic**), SHA-256 `5abab9bd5c465065109d10f7574b14baaa2159af1594b2c403763b9e68420032` |
| Sub-blocks | `sg13g2-pll` commit `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`, hashes in `reuse.lock.json` |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l` |
| Simulator | ngspice 47 on the batch fleet (runner klt 0.10.0, client klt 0.10.15.dev615+ga14b44f11295) |
| Point | `mos_tt`, `res_typ`, `cap_typ`, 27 °C, all supplies 3.3 V |
| Operating point | `REF` 9.375 MHz, N = 64 (`P0`..`P5` = 0), 600 MHz out, `B0` = `B1` = 0 |
| Window | transient 0 to 10 µs, max step 100 ps |
| Decks | `netlist-snapshots/*.tb.spice`; requests and reports in `reports/` |

## Lock criterion

Applied by `testbench/lock.py`, committed before any whole-PLL result existed.
Per reference cycle |Δf| / f_ref < 1 % and |phase error| < 5 % of T_ref; locked
needs such a run of at least 20 cycles and all of the last 20 inside.

## Results

| Run | Start | Verdict | Longest run (cycles of 93) | Inside limits from | Last 20: max \|Δf\|/f_ref | Last 20: max \|phase\| / T_ref | f_fb (MHz) | f_CLK (MHz) | `vctrl` avg (V) | `vc_start` (V) |
|---|---|---|---|---|---|---|---|---|---|---|
| `lock` | operating point | **locked** | 91 | 0.32 µs | 0.056 % | 1.89 % | 9.376 | 600.03 | 1.189 | 1.230 |
| `lock` | cold, ground | **locked** | 79 | 1.60 µs | 0.074 % | 1.91 % | 9.375 | 599.99 | 1.190 | 0.000 |
| `lock` | cold, supply | **locked** | 81 | 1.39 µs | 0.076 % | 1.92 % | 9.375 | 599.99 | 1.190 | 3.300 |

### Negative control: UP and DN swapped at the charge pump

| Run | Window | Verdict | Longest run (cycles) | Last 20: max \|Δf\|/f_ref | f_fb (MHz), tail | f_CLK (MHz), tail | `vctrl` avg (V) |
|---|---|---|---|---|---|---|---|
| `swapped` | 10 µs | **not locked** | 0 of 93 | 15.8 % | 7.896 | 505.37 | 0.018 |
| `swapped-local-3us` | 3 µs | **not locked** | 0 of 28 | 15.8 % | 7.898 | 505.46 | 0.030 |

Both start at the operating point (1.23 V); the control voltage falls to ground.
`swapped` is the control: same window, point and script as the `lock` runs, on
the fleet. Its netlist is `netlist-snapshots/swapped.pll_top.spice`, which differs
from the committed one only in `XCP dn up`.

`swapped-local-3us` is an extra run, started as a hedge while `swapped` waited for
fleet capacity: one unit on the dispatch host (`--backend local`), one ngspice
thread, 3 µs (`--window swapped-local-3us=3e-6`). It agrees, and is kept because
recorded results are not dropped.

Frequencies are taken over 8 to 10 µs. In every locked run the feedback
edge sits a steady 1.9 % of T_ref (about 2 ns) after the reference edge: inside
the 5 % limit, and not explained here.

## Lock flag, as observed (not graded)

The lock flag is active-low as drawn and its thresholds are not settled
([sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296)).

- In the three locked runs `LOCK` never crossed 1.65 V in 0 to 10 µs, and stayed
  within 10 µV of 0 V over 8 to 10 µs. That includes the 1.4 to 1.6 µs in which
  the two cold starts were not yet locked.
- In the swapped run `LOCK` rose through 1.65 V once, at 2.17 µs, and stayed at
  3.3 V over 8 to 10 µs.

So a low `LOCK` in the first 2 µs says nothing about lock here.

## Initial conditions (all of them)

The DC operating point is solved with these forced, then released (no `uic`):

| Node | Value | Why |
|---|---|---|
| `xpll.vctrl`, `xpll.xlf.nz` (loop filter internal node) | the start value: 1.23, 0 or 3.3 V | the start under test |
| `xpll.xvco.ring1` | 0.5 V | breaks the ring's symmetry |
| `m` and `s` of `xpll.xdiv.xd0`..`xd5` `.xdffq` / `.xdffm`, and of `xpll.xdiv.xfrt` | 0 V | the divider has no reset |

1.23 V is the sibling's starting value (`row7/pll_3v3.cir`). No other node is
initialised; the PFD latches and the lock detector take the DC solution. The
report measures `vctrl` at 100 ps (`vc_start`) to show each start took effect.
"Cold" here means the control voltage only: **the supplies, bias currents and
reference are present from time zero and are not ramped**. Power-up is not
tested.

## Bench substitutions

- `REF` is an ideal pulse source with 100 ps edges; `P0`..`P5`, `B0`, `B1` are
  ideal DC sources.
- The four charge-pump bias pins are driven by ideal 10 µA sources. This repo's
  bias source is not in `pll_top`.
- Supplies and grounds are ideal; `sub!` is tied to 0 V.
- No load on `CLK` or `LOCK` beyond `pll_top` itself; no layout parasitics.
- Nothing inside `pll_top` is substituted or removed. Unlike the sibling's deck,
  the loop-filter MoM capacitors and the VCO decoupling capacitor are simulated
  as drawn (`cap_cmomi`, nominal in every section), and `lock_detector` is
  attached.

## Netlist check

`python3 design/netlist.py --check` passes on the committed netlist. It exits 3
on a copy with `XCP up dn` changed to `XCP dn up`
(`sim/tests/test_pll_lock.py`). It also netlists the pinned schematics and found
every sub-block definition equal to its pinned netlist, apart from an `mm_ok=1`
token that the installed PDK symbols add.

## Run history

The first two submissions were withdrawn before any job launched (the fleet's
instance cap; then this session's own cleanup removed the output directory), so
they produced no result. In the third, `lock` ran as `klt-sim-ccfc30fb7c08` and
the swapped request was refused for Spot capacity until its wait ran out; it was
resubmitted alone and ran as `klt-sim-fc165ad5a039`.

## Limits

One PVT point, one band, one N, schematic only. It says nothing about other
corners, the extracted VCO, loop stability margin, jitter or power-up. The
sibling's RECORD-005 failure was at `mos_tt`, 27 °C, **3.6 V**, which is not
covered here.
