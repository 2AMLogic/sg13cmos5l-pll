# RECORD-001: known cases for the period-jitter method

- **Issue**: #8, DR-002. **Netlist level**: behavioural, no PDK, no design
  circuit. Nothing here is a PLL figure.
- **Commit of the decks**: `2b0a95f` (branch `feature/issue-8`).
- **Run**: 2026-12-28, `klt sim` deck list, batch job `klt-sim-ff7a489e3a9d`,
  ngspice-47 (runner klt 0.10.0, client klt 0.10.15.dev615+ga14b44f11295).
  9/9 units ran. Seed 8101, 2000 periods.
- **Reproduce**: `python3 sim/jitter-method-known-case/testbench/run.py OUTDIR`
- **Data**: `../corners/20261228-224713-2b0a95f/`. `report-summary.json` holds
  the sha256 of each deck and of the ngspice binary; the seed is above.
  **The rawfiles are neither committed nor hashed**: the eight `out.raw` entries
  there are `null`, so a rerun cannot be checked against the original outputs.
  Reproduce from the decks and compare the measured values. The likely cause is
  that the fleet runner (klt 0.10.0) predates per-output hashing in deck reports
  (2AMLogic/klayout-tools#10397).

## Result: 14 of 14 checks pass

| Case | Measured | Expected | Difference | Limit |
|---|---|---|---|---|
| K0 `.noise` integral vs kT/C | 64.373 µV | 64.374 µV | −0.00 % | 1 % |
| K0 injected transient vs kT/C | 65.005 µV | 64.374 µV | +0.98 % | 6 % |
| Noise-off period vs nominal | 9.795 ns | 10 ns | −2.05 % | 3 % |
| K1 white | 48.44 ps | 49.48 ps | −2.12 % | 6 % |
| K2 cyclostationary | 37.27 ps | 39.12 ps | −4.73 % | 6 % |
| K2 bound: K1 ≥ K2 | 48.44 ps | ≥ 37.27 ps | holds | — |
| K3 ripple | 68.21 ps | 68.83 ps | −0.91 % | 1 % |
| **K4 noise-off** | **0.296 ps** | < 2.42 ps | 0.6 % of K1 | < 5 % of K1 |
| K5 locked / free | 0.8056 | 0.7951 | +1.32 % | 6 % |
| K5 free | 50.34 ps | 50.00 ps | +0.67 % | 6 % |
| K6 white + ripple | 84.43 ps | 84.78 ps | −0.40 % | 5 % |
| Noise injected (K1, K2, K6 > 10 × K4) | 37 to 84 ps | > 2.96 ps | holds | — |

## What to read with it

- **K2** is about three statistical standard errors low (one standard error of
  an RMS from 2000 periods is about 1.6 %). It is inside the limit; the cause
  is not diagnosed. It is one seed.
- **K3** passes with little margin (0.91 % of 1 %). It is deterministic.
- A single local replay of K1 (ngspice-47p1, same deck) gave 49.37 ps against
  48.44 ps here, 1.9 % apart. The seed does not make the figure bit-identical
  across builds.
- **History before this run.** The first bench used an event switch. A local
  probe showed a 4.2 ps noise-off floor, over the K4 limit, so the switch was
  replaced by a continuous latch and the closed forms were changed to use the
  measured period (commit `2b0a95f`, before this run). No limit was changed.
  Two earlier batch submissions were cancelled before launch and produced no
  data. After the run, only the grader's log file name was fixed.
