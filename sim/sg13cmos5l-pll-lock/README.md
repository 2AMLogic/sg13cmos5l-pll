# sg13cmos5l-pll-lock

Closed-loop lock of `design/pll_top` (schematic), one PVT point. `pll_top`
contains `bias_trim`, fed by an ideal 10 µA into `IREF`.

| Path | What it is |
|---|---|
| `testbench/gen.py` | writes the four `klt sim` requests and decks (two operating points, each with a wrong-trim-code control) |
| `testbench/lock.py` | the lock criterion; verdict `locked`, `not_locked` or `no_verdict` |
| `testbench/run.sh` | check the netlist, generate, submit to the batch fleet, grade |
| `testbench/collect.py` | verify and archive one pass under `records/run-<workdir name>/` |
| `testbench/offset_gen.py`, `testbench/offset.py` | static phase offset attribution (issue #31): decks, requests, analysis |
| `testbench/run-offset.sh` | submit and grade a fresh phase-offset batch attempt |
| `testbench/startup.py`, `testbench/startup_result.py` | start from zero supply (issue #32): decks, requests, grading and archiving |
| `testbench/run-startup.sh` | submit one startup request and archive its attempt |
| `corners/` | startup attempts, one directory per request and attempt (RECORD-006) |
| `records/` | append-only records and collected runs |
| `reports/`, `netlist-snapshots/` | requests, simulator reports, decks and verdicts for RECORD-001 and RECORD-002 |
| `reports/offset*`, `netlist-snapshots/offset.*` | the same for the phase-offset runs (RECORD-003, RECORD-004), with the open-loop pump probes |
| `records/run-20270101-201121-dxKqR4/`, `reports/lock-fleet-*` | the collected pass of RECORD-005, with its preflight and fleet logs |

```sh
PDK_ROOT=<pinned tree> sim/sg13cmos5l-pll-lock/testbench/run.sh
# re-grade the committed reports of RECORD-001 (ideal bias pins; its decks are in
# netlist-snapshots/, its generator is gen.py at 150b21b)
python3 sim/sg13cmos5l-pll-lock/testbench/lock.py \
    lock=sim/sg13cmos5l-pll-lock/reports/lock.sim.json.gz \
    swapped=sim/sg13cmos5l-pll-lock/reports/swapped.sim.json.gz \
    swapped-local-3us=sim/sg13cmos5l-pll-lock/reports/swapped-local-3us.sim.json.gz \
    --window swapped-local-3us=3e-6
```

Each `run.sh` pass works in a new directory under `sim/build/pll-lock/`, which
it prints; that is the `<workdir>` to give `collect.py`. A failed batch leaves
the script with a non-zero status.

The four requests make six fleet jobs, one per start. The fleet's SG13CMOS5L
image has only the default profile, which kills a job at 3600 s, and klt
refuses `image_profile: simlong` for this PDK. So the requests name no profile,
and each start runs alone with a 3400 s simulator timeout inside a 3600 s job
bound (RECORD-005). A longer route is
[klayout-tools#12107](https://github.com/2AMLogic/klayout-tools/issues/12107).

To archive a pass, give the collector all its reports together. Each path may
point to the batch output or to the report of a separately attached job.

```sh
python3 sim/sg13cmos5l-pll-lock/testbench/collect.py "$workdir" \
    "trim-code3=$workdir/out/trim-code3/report.json" \
    "trim-code7-wrong=$workdir/out/trim-code7-wrong/report.json" \
    "rule-code2=$workdir/out/rule-code2/report.json" \
    "rule-code7-wrong=$workdir/out/rule-code7-wrong/report.json"
```

The collector checks each report against the deck, the two local netlists and
the six sibling netlists pinned in `reuse.lock.json`. It also requires one
report row for each requested process label, temperature and parameter value
(including each start voltage), counting repeats. Reports do not name the model
sections behind a process label, so those are not compared. The published directory
contains `reports/` (including `verdicts.json`) and `netlist-snapshots/`. A
failed collection can be retried with the same work directory. Each work
directory name identifies one complete record and can be published once.

Reports of RECORD-002 are named after the runs in `gen.py`; its verdicts are in
`reports/verdicts-20261229.json`.

```sh
python3 sim/sg13cmos5l-pll-lock/testbench/lock.py \
    $(for r in trim-code3 trim-code7-wrong rule-code2 rule-code7-wrong rule-code2-local-3us; do
        echo "$r=sim/sg13cmos5l-pll-lock/reports/$r.sim.json.gz"; done) \
    --window rule-code2-local-3us=3e-6
```

## Starting from zero supply (issue #32)

The circuit is `pll_top` with its own `bias_trim` (schematic), at RECORD-002's
comparison point: `REF` 9.375 MHz, N = 64, band 00, trim code 3. Results are in
[RECORD-006](records/RECORD-006-start-from-zero-supply.md).

Each run begins with a DC operating-point solve. No node is preset in a ramped
deck: it has no `.ic`, `.nodeset` or `uic`, no symmetry kick and no noise
source.

| Source | Law |
|---|---|
| `VDD_PFD`, `VDD_CP`, `VDD_BIAS`, `VDD_VCO`, `VDD_DIV`, `VDD_LD` | six ideal sources, 0 V until 250 ns, then linear to 3.3 V together. Fast: 50 ns. Slow: 2 µs |
| `IREF` | ideal 10 µA from `VDD_BIAS` into the pin, rolled off linearly to zero below 300 mV of headroom (the law of `sim/sg13cmos5l-bias-trim`) |
| `REF` | 9.375 MHz generator, 100 ps edges, 0-to-1, multiplied by the instantaneous `VDD_PFD`. Early: starts at time zero. Late: starts 250 ns after the end of the ramp |
| `T1`, `T0` (code 3) | follow `VDD_BIAS` |
| `T2`, `B0`, `B1`, `P0`..`P5`, ground, substrate | 0 V throughout |

`CLK` and `LOCK` carry only the schematic loads.

| Request | Units | MOS | Resistors | Temperature | Window |
|---|---|---|---|---:|---:|
| `tt_fast_early` | `tt_fast_early` | mos_tt | res_typ | 27 °C | 10 µs |
| `tt_fast_late` | `tt_fast_late` | mos_tt | res_typ | 27 °C | 10 µs |
| `tt_slow_early` | `tt_slow_early` | mos_tt | res_typ | 27 °C | 12 µs |
| `tt_slow_late` | `tt_slow_late` | mos_tt | res_typ | 27 °C | 12 µs |
| `ss_slow_late` ("slow-cold") | `ss_slow_late` | mos_ss | res_wcs | −40 °C | 13 µs |
| `ff_fast_early` ("fast-hot") | `ff_fast_early` | mos_ff | res_bcs | 125 °C | 10 µs |
| `xrstart_open` (control) | `xrstart_open_fast_early` | mos_tt | res_typ | 27 °C | 10 µs |
| `ring_open` (control) | `ring_open_fast_early` | mos_tt | res_typ | 27 °C | 10 µs |
| `ss_slow_late_up` (comparison) | `ss_slow_late_up` | mos_ss | res_wcs | −40 °C | 10 µs |
| `ff_fast_early_up` (comparison) | `ff_fast_early_up` | mos_ff | res_bcs | 125 °C | 10 µs |

All use cap_typ and a 3.3 V endpoint. A unit is named corner (or control),
ramp, reference order. The slow-ramp windows are longer because the loop needs
about 5 µs after the supply before it is inside the limits (RECORD-006), and
then 20 reference cycles to be graded.

`_up` is a supplies-up comparison: the six supplies at 3.3 V from time zero,
the same corner and reference timing, graded from the same instant. It is a
separate deck, because it needs presets: ngspice finds no DC operating point of
the powered PLL without them (RECORD-006). They are RECORD-002's: `VCTRL` and
the filter node at 1.23 V, ring node `ring1` at 0.5 V, divider flops at 0 V.
No ramped deck has a preset.

`xrstart_open` removes `XRSTART` in the build copy of the pinned VCO netlist.
`ring_open` also ties the first ring stage's input to ground, so the ring
cannot oscillate while the VCO bias stays observable. The pinned cell is not
edited; a record of a control keeps its `vco.spice`.

### Run

A request is one unit and one fleet job, with four solver threads. The fleet's
only profile for this PDK stops a job at 3600 s, which is what limits the
window to 10 to 13 µs and the slow ramp to 2 µs. No unit shares a job: three
10 µs starts in one job took 1.5 times as long as one alone (RECORD-002), and
a job stopped at the ceiling loses every unit in it. The first `tt_slow`
attempt, one request of two units, was refused before this was changed; its
directory is kept.

```sh
# From the repo root with PDK_ROOT exported, on a worker that can submit
tb=sim/sg13cmos5l-pll-lock/testbench
records=sim/sg13cmos5l-pll-lock/corners/$(date -u +%Y%m%d-%H%M%S)-$(git rev-parse --short HEAD)
"$tb/run-startup.sh" tt_fast_early "$records/tt_fast_early"     # the probe
for r in tt_fast_late tt_slow_early tt_slow_late ss_slow_late ff_fast_early xrstart_open; do
    "$tb/run-startup.sh" "$r" "$records/$r"
done
# if the PLL still starts without XRSTART
"$tb/run-startup.sh" ring_open "$records/ring_open"
# for a unit that did not lock
"$tb/run-startup.sh" ss_slow_late_up "$records/ss_slow_late_up"
# re-grade an archived attempt, or tabulate a set
PYTHONPATH=sim python3 "$tb/startup_result.py" "$records/tt_fast_early"
PYTHONPATH=sim python3 "$tb/startup_result.py" --table "$records"
```

Every attempt goes to a new directory, including a retry and a refusal. Submit
one request at a time, the next once the one before has launched: each waiting
launch is counted against the fleet's vCPU budget, so a burst of them holds
admission against itself. When a capacity wait runs out, klt leaves the job
pending. Withdraw it before the next attempt:

```sh
# $work is the "Startup work directory" that run-startup.sh printed;
# the job id is in the attempt's klt.log
klt sim "$work/request.json" --backend batch --cancel <job id>
```

### Record and verdict

An attempt holds `case.json` (settings, units, this repo's commit, the
sub-block and PDK pins, netlist hashes), the deck, the request, the klt log and
exit status, the report, one `<unit>.waveform.json.gz` per unit and
`verdicts.json`. Paths into this host's build directory are made relative in
the log and the report; nothing else in them is changed.

The waveform uses klt's `variables` and `points` (time in seconds). It holds
the six supplies, the reference generator and `REF`, the `IREF` pin and its
delivered current, the four pump bias pins, `bias_trim`'s `vg`, the VCO bias
nodes `vb1`, `vb2`, `n2s`, `VBP` and `VBN`, a ring node, `VCTRL`, `UP`, `DN`,
`CLK`, `FB` and `LOCK`. The transient has a 100 ps maximum step. Every
twentieth solved point is archived (at most 2 ns apart), rounded to five
significant digits. Timing is not read from it: the report holds every rising
crossing of `REF`, `FB`, `CLK` and `LOCK` at 1.65 V at full resolution, and the
verdict lists the `CLK` frequency and `VCTRL` in 250 ns steps.

- **locked / not_locked**: the RECORD-001 criterion (`lock.py`) on the `REF`
  and `FB` edges after the supplies have reached 3.3 V and the reference is
  running. `LOCK` is listed, not graded.
- **start**: `failed_to_start` if `CLK` has fewer than two rises after the
  ramp (`no_repeated_clk`), has no rise in the last reference period
  (`clk_stopped`), or the VCO bias is still at its off point over the last
  2 µs (`vb1` within 50 mV of the supply, `vb2` within 50 mV of ground, under
  1 mV across the `n2s` resistor). Otherwise `started`.
- **clock**: `oscillating`, `clk_stopped` or `no_repeated_clk`, as above.
- **vco_reference**: the VCO's self-biased reference on its own, from the drop
  across its resistor (`n2s`) over the last 2 µs. `off` below 1 mV throughout,
  `conducting` above 0.1 V throughout, else `indeterminate`. It is not part of
  `start`: a ring fed through the `VCTRL` branch runs with this reference off,
  and is then `started`, `oscillating` and `off` (the `XRSTART` control,
  RECORD-006). The field was added after that result; an attempt archived
  before it has the field only when re-graded.
- **no_verdict**: error, a missing unit, vector or edge series, a truncated
  series, a shortened or gapped window, supplies that did not cover their
  endpoints, or a report that is not from the fleet.

A non-lock is compared with its `_up` request before it is called a start-up
failure. A fault inside a sub-block goes to
[sg13g2-pll](https://github.com/2AMLogic/sg13g2-pll/issues).
