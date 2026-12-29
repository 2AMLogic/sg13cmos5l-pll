# sg13cmos5l-pll-lock

Closed-loop lock of `design/pll_top` (schematic), one PVT point.

| Path | What it is |
|---|---|
| `testbench/gen.py` | writes the two `klt sim` requests and decks |
| `testbench/lock.py` | the lock criterion; verdict `locked`, `not_locked` or `no_verdict` |
| `testbench/run.sh` | check the netlist, generate, submit to the batch fleet, grade |
| `testbench/collect.py` | copy one pass into `reports/` and `netlist-snapshots/` |
| `testbench/offset_gen.py`, `testbench/offset.py` | static phase offset attribution (issue #31): decks, requests, analysis |
| `records/` | results (append-only) |
| `reports/`, `netlist-snapshots/` | requests, `klt sim` reports, decks, verdicts |

```sh
PDK_ROOT=<pinned tree> sim/sg13cmos5l-pll-lock/testbench/run.sh
# re-grade the committed reports
python3 sim/sg13cmos5l-pll-lock/testbench/lock.py \
    lock=sim/sg13cmos5l-pll-lock/reports/lock.sim.json.gz \
    swapped=sim/sg13cmos5l-pll-lock/reports/swapped.sim.json.gz \
    swapped-local-3us=sim/sg13cmos5l-pll-lock/reports/swapped-local-3us.sim.json.gz \
    --window swapped-local-3us=3e-6
```
