# sg13cmos5l-pll-lock

Closed-loop lock of `design/pll_top` (schematic), one PVT point. `pll_top`
contains `bias_trim`, fed by an ideal 10 µA into `IREF`.

| Path | What it is |
|---|---|
| `testbench/gen.py` | writes the four `klt sim` requests and decks (two operating points, each with a wrong-trim-code control) |
| `testbench/lock.py` | the lock criterion; verdict `locked`, `not_locked` or `no_verdict` |
| `testbench/run.sh` | check the netlist, generate, submit to the batch fleet, grade |
| `testbench/collect.py` | copy one pass into `reports/` and `netlist-snapshots/` |
| `records/` | results (append-only) |
| `reports/`, `netlist-snapshots/` | requests, `klt sim` reports, decks, verdicts |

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

Reports of RECORD-002 are named after the runs in `gen.py`; its verdicts are in
`reports/verdicts-20261229.json`.

```sh
python3 sim/sg13cmos5l-pll-lock/testbench/lock.py \
    $(for r in trim-code3 trim-code7-wrong rule-code2 rule-code7-wrong rule-code2-local-3us; do
        echo "$r=sim/sg13cmos5l-pll-lock/reports/$r.sim.json.gz"; done) \
    --window rule-code2-local-3us=3e-6
```
