# RECORD-005: the hand calculation holds for an ideal pump (issue #31)

**The hand calculation agrees with its ideal-pump control.** With the ideal
pump's DN current alone raised by 20 %, the offset moves by +158.8 ps. Current
mismatch times pulse width predicts +169.3 ps (ratio 0.94, tolerance 25 %).

This validates the formula and the bench for that control only:

- **The transistor pump still fails the same calculation.** RECORD-004's
  comparison stands: 291.4 ps simulated against 165.3 ps predicted (ratio 1.76).
- **The time-step error is still not shown to have converged.** Both runs
  compared here used the 100 ps maximum step.

This record continues RECORD-004 and adds one run to its thirteen. It answers
the first item of RECORD-004's "Open" list and changes none of its results.

## What was simulated

The point of RECORD-004, unchanged.

| Item | Value |
|---|---|
| Netlist level | **schematic**. Sub-blocks from `sg13g2-pll` `ed38c2847a5e5288d55516b733421a5e5ed4a6c4` (hashes in `reuse.lock.json`) |
| Circuit | that of RECORD-001: `netlist-snapshots/lock.tb.spice` and `lock.pll_top.spice` (this repo at `150b21b`), **not** the current `pll_top` with `bias_trim` |
| Bias | **ideal** 10 µA sources on `IBP`, `ICP`, `IBN`, `ICN`; not `bias_trim` (#29) |
| Generator | `testbench/offset_gen.py`; at `b226986` it writes the decks the job ran, byte for byte. Decks as run: `netlist-snapshots/offset.tb.spice`, `offset-control100.variants.spice`, `offset-control100.variants.lib` |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, `ihp-sg13cmos5l`, models staged with the request |
| Point | `mos_tt`, `res_typ`, `cap_typ`, 27 °C, 3.3 V, `REF` 9.375 MHz, N = 64, `B0` = `B1` = 0, `VCTRL` starting at 1.19 V |
| Window | transient 0 to 5 µs, maximum step 100 ps; phase over the 18 reference cycles from 3 µs. T_ref = 106.67 ns |
| Simulator | ngspice 47 on the batch fleet, one thread (runner klt 0.10.0) |

Phase is `t(FB rise) − t(REF rise)` at 1.65 V; positive means `FB` is late.

## Fleet run

| Request | Run | Max step | Job | Instance | Job time |
|---|---|---|---|---|---|
| `offset-control100` | `ipump_inject` | 100 ps | `klt-sim-751603bd7fac3ef03cc1b41ab280` | m6i.4xlarge | 1385 s |

The simulator returned `pass`, with the informational diagnostic
`dc_homotopy_recovery` that the other thirteen runs also carry. The request is
`reports/offset-control100.request.json` (archived with RECORD-004) and the
report is `reports/offset-control100.sim.json.gz`.

This is the job RECORD-004 left running. It started at 19:25 UTC on 2027-01-01
and finished at 19:48. Its report was collected at 20:24 UTC from another
worker with `klt sim <request> --backend batch --attach <job>` (client klt
0.10.19.dev181+g1ee51eeb47b0). Nothing was submitted again and nothing was run
locally.

**The attach did not use the archived request file itself.** That file names
`variants.lib` by a path inside the submitting worker's worktree, and klt
refuses a request whose section library is missing. The attach used the request
`offset_gen.py` writes on the collecting worker. It differs from the archived
one only in that path, and the file at the path is the same (SHA-256
`1faf66a1…`). klt does not compare an attach request with the job when the
collecting directory has no receipt, and `--find-completed` did not list the
job from this worker
([klayout-tools#12558](https://github.com/2AMLogic/klayout-tools/issues/12558)).
The match was therefore checked against the job's own files in the fleet
bucket:

- The request stored with the job equals the archived request once paths are
  reduced to file names. Beyond that, klt's staging renames the deck, replaces
  the client's `backend` and `batch` settings with the worker's and adds two
  artifact options.
- The decks stored with the job are the snapshot files named above and the six
  pinned cells, byte for byte. Its bench deck is `offset.tb.spice` with the
  include names quoted.
- The measurement rows of the collected report equal those of the worker's own
  report.

The archived report also carries the worker's hashes of what it read. Those
are checked against the snapshots by `sim/tests/test_pll_offset.py`.

Like the other three reports, this one warns that runner klt 0.10.0 does not
report which model sections it applied or confirm the `ngspice_init` lines.

## The control is `ipump` with one change

| Compared | Result |
|---|---|
| Request | that of `offset-grid100`, in which `ipump` ran, except for the variant section, the directory of `variants.lib` and the job split (1 run per job against 6) |
| Circuit | `pll_top_ipump_inject` differs from `pll_top_ipump` in one card, below |
| Bias | the `.lib ipump_inject` section is that of `ipump`: 10 µA on all four bias pins. The transistor pump, which still loads the detector, is not changed |
| Decks | `offset-control100.variants.*` are `offset.variants.*` with that one subcircuit and that one section appended. The bench deck is the same file |
| Worker inputs | the same staged bench, six pinned cells, model files, OSDI files, ngspice binary and runner as the job that ran `ipump` |

```
ipump:         Bip 0 vctrl I=1.000063e-05*(s(up) - s(dn))
ipump_inject:  Bip 0 vctrl I=1.000063e-05*(s(up) - 1.2*s(dn))
```

`s(x)` is `0.5*(1+tanh((v(x)-1.65)/0.1))`, a 0 to 1 step at 1.65 V. The UP
current is 10.0006 µA in both runs. The DN current is 10.0006 µA in `ipump` and
12.0008 µA in `ipump_inject`.

## Results

| Run | Verdict | Settled | Phase (ps) | % of T_ref | Std dev (ps) | Block span (ps) | `UP` width (ps) | `DN` width (ps) | `VCTRL` avg / min / max (V) |
|---|---|---|---|---|---|---|---|---|---|
| `ipump` (RECORD-004) | locked | yes | −11.0 | −0.010 | 21.8 | 6.8 | 910.6 | 911.1 | 1.190 / 1.186 / 1.193 |
| `ipump_inject` | locked | yes | +147.8 | +0.139 | 30.4 | 27.4 | 1014.1 | 846.6 | 1.190 / 1.186 / 1.205 |

"Settled" is RECORD-004's test: locked, with the mean phase of each third of
the window within 40 ps of the others. In both runs all 18 cycles had both
detector pulses, no edge series was truncated, and the pulse identity of
`offset.py` reproduces the phase. The last 20 cycles stayed within
|Δf|/f_ref = 0.053 % and 0.078 % against the 1 % lock limit.

## Hand calculation

Sign: positive phase means `FB` is late. More DN current removes more charge in
the `DN` pulse, so `UP` must lengthen and `FB` moves later.

`shift = (change in DN current) / (UP current) × (DN pulse width)`, accepted
when `|simulated / predicted − 1| ≤ 0.25`. The criterion is RECORD-004's and is
not changed (`HAND_TOL` in `offset.py`).

| Quantity | Value | From |
|---|---|---|
| UP current | 10.0006 µA | the `Bip` card, both runs |
| Change in DN current | +2.0001 µA | factor 1.2 on the DN term, `ipump_inject` only |
| Change in DN current / UP current | 0.20 | |
| `DN` pulse width, `ipump_inject` | 846.6 ps | mean of 18 cycles, 1.65 V crossings |
| **Predicted shift** | 0.20 × 846.6 ps = **+169.3 ps** | |
| Phase, `ipump` | −11.0 ps | `offset-grid100` report |
| Phase, `ipump_inject` | +147.8 ps | `offset-control100` report |
| **Simulated shift** | 147.8 − (−11.0) = **+158.8 ps** | |
| **Ratio, simulated / predicted** | **0.938** | |
| Accepted range of the shift | 127.0 to 211.6 ps | ratio 0.75 to 1.25 |
| `summary.hand_ideal_pump.agrees` | **true** | `reports/offset.json` |

The simulated shift is 10.5 ps below the prediction and 31.8 ps inside the
lower edge of the accepted range. The block span of `ipump_inject` is 27.4 ps.

With the `DN` width of `ipump` (911.1 ps) instead, the prediction is 182.2 ps
and the ratio 0.87, also accepted. That is not the criterion; it shows the
verdict does not turn on which run's width is used.

### Where the 6 % goes

`offset.py`'s identity splits the phase into pulse widths and detector timing:
`phase = (w_UP − w_DN) − (d_DN − d_UP) + (fall_DN − fall_UP)`, where `d` is the
delay from `REF` or `FB` to the detector output.

| Term (ps) | `ipump` | `ipump_inject` | Change |
|---|---|---|---|
| `w_UP − w_DN` | −0.60 | +167.54 | +168.14 |
| `d_DN − d_UP` | 26.85 | 32.00 | +5.15 |
| `fall_DN − fall_UP` | 16.40 | 12.24 | −4.16 |
| Phase | −11.05 | +147.78 | +158.83 |

- **The pulse widths do what the formula says.** `UP` outlasts `DN` by 167.5 ps
  against 169.3 ps predicted, and `w_UP / w_DN` is 1.198 for a current ratio
  of 1.2. In `ipump` it is 0.999 for a ratio of 1.
- The other 9.3 ps is detector timing, which the formula leaves out. Both
  terms are smaller than the block span and are not resolved separately.

## What this does and does not show

It shows that the bench measures a known current mismatch correctly when the
pump delivers a fixed current for the width of each pulse. RECORD-004's failed
comparison is therefore a property of the transistor pump and not of the
measurement or the formula.

| Case | Predicted (ps) | Simulated (ps) | Ratio | Agrees |
|---|---|---|---|---|
| `inject`, transistor pump (RECORD-004) | 165.3 | 291.4 (`inject` − `base100`) | 1.76 | **no** |
| `ipump_inject`, ideal pump | 169.3 | 158.8 (`ipump_inject` − `ipump`) | 0.94 | **yes** |

Limits:

- **Ideal pump only.** The formula still does not predict the transistor pump.
  RECORD-004's open-loop probe gives the measured reasons.
- **One time step.** Both runs used the 100 ps maximum step. RECORD-004's
  baselines moved 72.4 ps between 100 ps and 25 ps, on the transistor pump. No
  ideal-pump run exists at another step. The shift is a difference of two runs
  at the same step, and nothing here shows how much of the step error cancels
  in it. An error of 32 ps in the difference, towards a smaller shift, would
  take the ratio out of the accepted range.
- **One point**, schematic, ideal bias. Nothing here was run with `bias_trim`,
  on an extracted netlist, or at a corner.

## Open

Carried from RECORD-004, unchanged by this record:

- The hand calculation has no agreeing run on the transistor pump.
- The time-step error is not converged, and a finer closed-loop run does not
  fit the fleet's job limit for this PDK.
- `skew` needs a longer window before it can be given a share.
- The pump fix is a proposal
  ([sg13g2-pll#846](https://github.com/2AMLogic/sg13g2-pll/issues/846)), not
  designed or tested.

The 5 % limit is not changed.

## Reproduce

```sh
cd sim/sg13cmos5l-pll-lock
python3 testbench/offset.py \
    reports/offset-{step50,grid100,step25,control100}.sim.json.gz | cmp - reports/offset.json
(cd ../.. && python3 -m unittest sim.tests.test_pll_offset)
```

The first command re-grades the four committed reports and compares the result
with `reports/offset.json` byte for byte; it prints nothing when they agree.

`reports/offset.json` now holds 14 runs. The thirteen of RECORD-004 and its
summary are in it unchanged, with `ipump_inject` and `summary.hand_ideal_pump`
added. RECORD-004's three-report command still gives its analysis, which no
longer equals the file byte for byte; the tests check that the file contains it.

To collect the report again while the fleet keeps the job, write a work
directory with `offset_gen.py` and attach from it:

```sh
klt sim "$W/offset-control100.request.json" --backend batch \
    --attach klt-sim-751603bd7fac3ef03cc1b41ab280 -o "$W/out/offset-control100"
```
