# RECORD-001: supply pushing arithmetic for the proposed targets

- **Issue**: #8. **Netlist level**: schematic VCO, `sg13g2-pll`
  `design/sg13cmos5l` as of `c62d98c9` (before the first-output-buffer change).
- **Input**: `sg13g2-pll` `sim/sg13cmos5l-supply-range/corners/vco.csv` at
  `ed38c284`, sha256 `6f3f46dbbc2fab5a8565cd9dfda8add0d8e529d7d626e49c3acb1bdd0dbd20e8`.
  Its simulator (ngspice-46) and PDK revisions are in that bench's RECORD-001;
  the CMOS5L tree revision there is not established.
- **No new simulation.** Reproduce with `../testbench/arithmetic.py vco.csv`.

```
points: 60; max pushing 0.1619 /V at ('fast', '00', '2.1')
ripple ceiling (sine, pk-pk) for 0.50% rms: 87.4 mV
rms/T at 50 mV pk-pk: 0.286%
points: 36; max control travel over 0.66 V: 0.387 V at ('fast', '00', '2.1')
```
