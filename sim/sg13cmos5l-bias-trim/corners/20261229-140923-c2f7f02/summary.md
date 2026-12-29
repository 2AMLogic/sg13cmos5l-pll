## PVT grid

135 of 135 PVT points finished.

### Pin currents (mid control voltage, `VOUT` = 0.3 V + half the range)

| code | nominal uA | IBP err % (min / max) | ICP | IBN | ICN |
|---|---|---|---|---|---|
| 0 | 2.5 | +0.07 / +1.45 | +0.05 / +1.06 | +0.05 / +3.91 | +0.05 / +3.55 |
| 1 | 3.75 | +0.06 / +1.13 | +0.05 / +0.75 | +0.05 / +2.64 | +0.04 / +2.37 |
| 2 | 5 | +0.06 / +0.96 | +0.04 / +0.59 | +0.04 / +2.01 | +0.04 / +1.79 |
| 3 | 10 | +0.06 / +0.67 | +0.04 / +0.33 | +0.04 / +1.08 | +0.04 / +0.95 |
| 4 | 11 | +0.06 / +0.64 | +0.04 / +0.30 | +0.04 / +1.00 | +0.04 / +0.88 |
| 5 | 20 | +0.05 / +0.47 | +0.03 / +0.19 | +0.04 / +0.63 | +0.04 / +0.56 |
| 6 | 40 | +0.05 / +0.33 | +0.01 / +0.11 | +0.04 / +0.41 | +0.04 / +0.37 |
| 7 | 80 | +0.04 / +0.22 | -0.52 / +0.04 | +0.04 / +0.30 | +0.04 / +0.29 |

- Worst pin error: +3.91 % (limit ±5.0 %) at ff_rbcs, 125 C, 3.6 V, code 0, ibn.
- Worst supply sensitivity: 1.50 %/V (limit 2.0) at code 0, ibn, ff_rbcs, 125 C.
- Non-increasing steps: 0. Smallest step ratio 1.0991 (code 3 to 4).

### Pin voltages over the grid (mid control voltage)

| pin | min V | max V |
|---|---|---|
| IBP | 1.810 | 3.098 |
| ICP | 0.260 | 2.779 |
| IBN | 0.534 | 1.119 |
| ICN | 0.780 | 2.540 |

### Charge pump output with this bias (recorded, no limit)

Control voltage 0.3 V to `VDD` − 0.4 V, 21 points. Errors are against the code's
nominal. Mismatch is (up − down) / mean; the value with the largest magnitude.

| code | up err % mid (min/max over grid) | down err % mid | worst mismatch % full range | worst mismatch % from 0.9 V | ±10 % window held at every point, V |
|---|---|---|---|---|---|
| 0 | +0.07 / +1.48 | +0.30 / +4.30 | -3.8 | -3.8 | 0.30 to VDD − 0.40 |
| 1 | +0.07 / +1.15 | +0.25 / +2.95 | -2.7 | -2.7 | 0.30 to VDD − 0.40 |
| 2 | +0.07 / +0.98 | +0.22 / +2.28 | -2.1 | -2.1 | 0.30 to VDD − 0.40 |
| 3 | +0.06 / +0.68 | +0.17 / +1.29 | +3.4 | -1.3 | 0.30 to VDD − 0.40 |
| 4 | +0.06 / +0.65 | +0.17 / +1.20 | +3.8 | -1.3 | 0.30 to VDD − 0.40 |
| 5 | +0.06 / +0.49 | +0.14 / +0.85 | +7.3 | -1.6 | 0.30 to VDD − 0.40 |
| 6 | +0.05 / +0.44 | +0.11 / +0.90 | +14.4 | -4.4 | 0.45 to VDD − 0.40 |
| 7 | +0.05 / +0.53 | +0.11 / +1.50 | +27.8 | -17.3 | 0.59 to VDD − 0.55 |

## Monte Carlo (device mismatch)

`mos_tt_mismatch` / `res_typ_mismatch`, 3.3 V, 300 of 300 units (100 samples at each of −40, 27, 125 C).
One bias instance per unit is swept through codes 0 to 7, so each step compares
the same devices under one mismatch draw.
Both cascode-bias resistors (`XRN` and `XRP`) use `rppd` with `mm_ok=1`,
which enables local resistor mismatch in `res_typ_mismatch`.

| code | pin error %: mean / sigma / worst (all pins and temperatures) | up-down mismatch at mid: sigma % / worst % |
|---|---|---|
| 0 | +0.46 / 0.83 / +2.83 | 0.90 / -2.75 |
| 1 | +0.36 / 0.67 / +2.19 | 0.73 / -2.34 |
| 2 | +0.30 / 0.60 / +1.98 | 0.64 / -2.02 |
| 3 | +0.21 / 0.50 / +2.07 | 0.52 / -1.47 |
| 4 | +0.20 / 0.50 / +2.12 | 0.51 / -1.41 |
| 5 | +0.16 / 0.47 / +1.76 | 0.44 / -1.34 |
| 6 | +0.13 / 0.45 / +1.64 | 0.41 / -1.40 |
| 7 | +0.12 / 0.45 / +1.59 | 0.48 / -1.76 |

- Non-increasing steps: 0 of 8400. Smallest step ratio 1.0972 (code 3 to 4, -40 C).

## Startup from 0 V

135 of 135 PVT points finished. Case `a`: `IREF` follows the supply (10 us ramp). Case `b`: `IREF` switched on at 30 us.

- Initial condition: the pump output follows the supply from 0 V; largest value at the first time step (20 ns) 7.2 mV (limit 50 mV).
- Samples outside ±5.0 % at 60 us or 100 us: 0 of 4320.
- Worst: +3.91 % (a0, ibn, t60, ff_rbcs, 125 C, 3.6 V).

## Verdict against DR-001 limits

All limits met.
