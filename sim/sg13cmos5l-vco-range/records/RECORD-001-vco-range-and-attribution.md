# RECORD-001: VCO range over PVT, schematic and extracted, and the slowdown attribution

Issue #4, 2026-12-28. Grid and pass rules: [../README.md](../README.md).
Every number is from [../corners/](../corners/) (`analyze.py`) or
[../reports/](../reports/).

## Identity

| Item | Value |
|---|---|
| `sg13g2-pll` commit | `ed38c2847a5e5288d55516b733421a5e5ed4a6c4`; files and SHA-256 in `reuse.lock.json` |
| Current layout | `20261225-163316-cc8284e2`, `pll_vco.gds` `72577aed7432919c03b374bedae6c1b6e1a1a5ca90ced00cbec7244d2395dd30` |
| Previous compact layout (RECORD-002) | `20260921-155747-c44fa68`, `pll_vco.gds` `f7a7ded5752ea89872fdba0625fce986f01430b08844a9fa04075bd4ad371e0f` |
| PDK | IHP-Open-PDK `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14` (artifact-store install) |
| Extraction and LVS | klt 0.10.14 (`06e558f0`, the `layout/toolchain.json` pin); attribution also klt `729ee531` |
| Simulation | ngspice 47; fleet runner klt 0.10.0, client klt `0.10.15.dev615+ga14b44f11295`; the four convergence points ran locally |

Fleet jobs: main `klt-sim-beb7f3d2e9e3` (sch), `69af219a4602` (ext),
`116f732d289c` (asis); remaining resistor pairs `dfee5f8a74ad`, `5b4823133839`,
`f1c09e6ceade`; attribution `2fde2d863969`. Each report carries its netlist,
model-library and OSDI hashes.

## LVS

`match`: 45/45 devices, 33/33 nets, body verification `verified`
([../reports/lvs.vco.json](../reports/lvs.vco.json)). This reproduces the
sibling's verdict at this repo's pin.

## Coverage

5 MOS × 3 resistor corners × 3 temperatures × 3 supplies = 135 PVT points, 4
band codes, three arms. 5508 grid units, all `ok`: none failed, stalled, lacked
full swing or was excluded. 7 of the 15 MOS × resistor pairs have 5 `VCTRL`
points and 8 have the two endpoints. All curves with 5 points are monotonic.

## Range common to all 135 points (MHz)

| Arm | 2.97 / 3.3 / 3.63 V | 3.3 V only |
|---|---|---|
| schematic | 630.8 to 1077.7 | 623.7 to 1126.5 |
| `ext` (decap instance removed) | 273.5 to 429.8 | 271.7 to 455.4 |
| `asis` (extracted as written) | 239.6 to 399.3 | 239.6 to 421.3 |
| **holds under both extracted readings** | **273.5 to 399.3** | 271.7 to 421.3 |

Band code `11` alone covers each window at all 135 points, so re-choosing the
code per die or per condition does not widen it. Codes `00`, `01`, `10` cover
less. 3.63 V does not move either edge (#14). The top is set by `ss`/`res_wcs`,
125 °C, 2.97 V; the bottom by fast resistors at −40 °C.

This is not the envelope: over single corners at 3.3 V the VCO reaches 179 to
608 MHz (`asis`), 194 to 688 (`ext`) and 433 to 1612 (schematic). Extracted over
schematic at matched points is 0.363 to 0.422 (`asis`) and 0.396 to 0.462
(`ext`). Both readings, all supplies: [side-by-side.md](../corners/side-by-side.md)
(3.3 V) and [results.csv](../corners/results.csv).

## Reference range for N = 64 to 127 (window 273.5 to 399.3 MHz)

| Guarantee | `f_ref` (MHz) |
|---|---|
| with a given N | 273.5/N to 399.3/N: N = 64, 4.27 to 6.24; N = 96, 2.85 to 4.16; N = 127, 2.15 to 3.14 |
| with *some* N in 64 to 127 | 2.15 to 6.24 |
| with *every* N in 64 to 127 | **empty** (needs a top at least 1.98 × the bottom; the window is 1.46 ×) |

## Attribution of the two sibling results

Period in ns, `tt`, 27 °C, 3.3 V, band 00, `VCTRL` 1.65 V (other `VCTRL` points
in [summary.md](../corners/summary.md)).

| Netlist | Full | No C | No R | No rail R | Devices only |
|---|---:|---:|---:|---:|---:|
| previous layout | 1.8701 | 1.4780 | 1.8592 | 1.8632 | 1.4706 |
| current layout | 3.6097 | 1.6059 | 3.1747 | 3.1876 | 1.4301 |
| current, decap removed | 3.2170 | 1.4464 | 3.1747 | 3.1876 | 1.4301 |

Schematic: 1.4196 (current), 1.4603 (RECORD-002's snapshot). klt 729ee531 gives
1.8703 (previous) and 3.6060 (current).

Both sibling results are reproduced: 1.4603 / 1.8703 = 0.781 (RECORD-002 reports
0.74 to 0.79) and 1.4196 / 3.6097 = 0.393 (RECORD-014, to its five digits). The
extracted-over-schematic period ratio goes from 1.281 to 2.543, a factor 1.985:

| Factor, applied in this order | Period ratio × | How measured |
|---|---:|---|
| Extraction version and coefficients | 1.000 | 1.8703 → 1.8701, previous layout, both klt |
| Layout routing, with the netlist resize drawn in it | 1.720 | 1.8701 → 3.2170 |
| Series R charged to the decap's finger metal | 1.122 | 3.2170 → 3.6097 |
| Netlist change in the schematic leg | 1.029 | 1.4603 → 1.4196 |
| Operating point | 1.00 | current layout ratio 0.386 to 0.399 across `VCTRL` |
| Unexplained | none | the product is 1.985; both ends are measured netlists |

- The netlist change (XBUF1 sizing, resistor bodies) speeds the devices-only
  netlist by the same 2.8 % (1.4706 → 1.4301), so its net effect on the ratio is
  1.000 and routing alone is 1.77.
- The split between factors depends on the order they are applied in.
- Routing is capacitance: on the decap-removed netlist, removing C gives 1.446
  and removing R gives 3.175, against 3.217 full.
- The routed wire grew from 3913 to 13021 µm when `vco_XCDECAP` joined the single
  placement row (channel 7.4 → 72 µm; sibling `compose.vco.json`).
- With rail R removed, the current layout is the same with or without the decap
  (3.1876), so the decap's own effect is that R. It comes from summing parallel
  finger metal in series (about 10 kΩ per rail;
  [klayout-tools#11794](https://github.com/2AMLogic/klayout-tools/issues/11794))
  and is probably not physical. `asis` and `ext` bracket it.

## Runs that did not produce a result

- First attribution job `klt-sim-a7203d92004f`
  ([report](../reports/attr-run1.report.json.gz)): the six points of the current
  layout extracted by klt 729ee531 aborted, because that version writes the MoM
  capacitor size without a unit
  ([klayout-tools#2355](https://github.com/2AMLogic/klayout-tools/issues/2355)).
  `gen.py` respells the card; all 114 points were rerun and pass.
- Fleet submissions refused or left unlaunched by `batch_no_capacity` simulated
  nothing and were resubmitted.

## Limits

- Parasitic coefficients are first-order and uncalibrated; no silicon.
- The ring's `XMP`/`XMN` are L = 0.28 µm, below the HV model's stated valid
  range (NMOS ≥ 0.45 µm, PMOS ≥ 0.40 µm). Every frequency here extrapolates the
  model (#14).
- **The top frequency is not checked against the divider.** No current extracted
  divider exists (sg13g2-pll#735), and the `FB` capture edge was not recorded
  (#18).
- `VCTRL` 0.3 to 2.7 V is assumed; the charge pump's compliance over it is not
  checked. No `CLK` load; output levels and duty cycle are not graded.
- MoM capacitors are nominal in every section; no spread applied.
- Timestep 20 ps against 5 ps at the fastest corner: 0.1 % (`ext`), 0.7 %
  (schematic).
