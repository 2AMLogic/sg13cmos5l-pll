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
