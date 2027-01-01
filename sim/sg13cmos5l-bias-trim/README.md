# sg13cmos5l-bias-trim

`design/netlist/bias_trim.spice` driving the locked `cp` (`sg13g2-pll`, see
`reuse.lock.json`), schematic level. Limits:
[DR-001](../../spec/decision-records/DR-001-charge-pump-bias-source.md).

| Request | What | Units |
|---|---|---|
| `testbench/dc.request.json` | 8 codes, up and down, `VOUT` swept | 135 PVT points |
| `testbench/mc.request.json` | one bias instance swept through all codes under device mismatch (bias only: the locked `cp` netlist leaves its own mismatch off) | 3 temperatures x 100 |
| `testbench/startup.request.json` | transient from 0 V (pump output included), two `IREF` turn-on orders, codes 0 and 7 | 135 PVT points |

Current PVT evidence, all schematic: DC from
[record `20261228-231800-ce4b8a0`](records/20261228-231800-ce4b8a0.md), startup
and Monte Carlo from [record `20261229-140923-c2f7f02`](records/20261229-140923-c2f7f02.md).
The older startup and Monte Carlo data predate two bench changes and are
withdrawn in [record `20261229-034000-96a61c2`](records/20261229-034000-96a61c2.md).

Extracted netlist of the drawn cell, one nominal point, against schematic:
[record `20261229-195955-150b21b`](records/20261229-195955-150b21b.md), run with
`testbench/extracted.py` (local, not the fleet).

This bench runs through `klt sim` on the batch fleet, not `sim/harness/` (the
harness runs a grid as local ngspice processes).

```sh
export PDK_ROOT=...            # pinned tree with OSDI, see sim/README.md
python3 sim/tools/fetch-reuse.py
python3 sim/sg13cmos5l-bias-trim/testbench/gen_requests.py
for n in dc mc startup; do
  klt sim sim/sg13cmos5l-bias-trim/testbench/$n.request.json \
      --wait-for-capacity 600 --format json -o /tmp/$n --report-out $n.json.gz
done
python3 -I sim/sg13cmos5l-bias-trim/testbench/analyze.py dc.json.gz mc.json.gz startup.json.gz out/
```

`analyze.py` rejects a run whose units are not exactly those of the three requests.

Results are in `records/`, with reports and CSVs under `corners/<record-id>/`.
