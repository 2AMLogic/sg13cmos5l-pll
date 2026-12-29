# sg13cmos5l-vco-range

Open-loop VCO frequency against control voltage, schematic and extracted, over
PVT, and the attribution of the post-layout slowdown (issue #4). Results are in
[records/](records/); the decision taken from them is
[DR-002](../../spec/decision-records/DR-002-vco-output-range.md).

This bench does not use `sim/harness/`: the harness runs locally, and these
grids go to the batch fleet through `klt sim`.

## Run

```sh
export PDK_ROOT=<pinned combined PDK tree>          # see ../README.md
testbench/extract.sh    # klt extract + lvs; no simulation
testbench/run.sh        # gen.py, then the fleet (and four one-unit local checks)
testbench/collect.py    # reports into reports/
testbench/analyze.py    # corners/results.csv, summary.md, side-by-side.md
```

`collect.py` and `analyze.py` overwrite `reports/` and `corners/`. For a new
run, start a new bench directory or record; committed evidence is not replaced.

## Declared grid

| Item | Value |
|---|---|
| MOS corners | `mos_tt`, `ss`, `ff`, `sf`, `fs` |
| Resistor corners | `res_typ`, `bcs`, `wcs`, all 15 MOS × resistor pairs |
| Capacitor section | main grid: follows the paired resistor section; MoM capacitors have no spread in the PDK |
| Temperature | −40, 27, 125 °C |
| Supply | 2.97, 3.30, 3.63 V on `VDD_VCO` and the band bits (3.63 V exceeds the PDK's stated HV maximum, #14) |
| Band code `B1 B0` | 00, 01, 10, 11 |
| `VCTRL` | 0.3, 0.9, 1.5, 2.1, 2.7 V for the pairs tt/typ, ss/wcs, ff/bcs, sf/typ, fs/typ, ss/bcs, ff/wcs; 0.3 and 2.7 V for the other eight |
| Analysis | `tran 20p 300n`; period from rises 3–7 and 7–11 after 15 ns at 1.5 V |
| A point counts when | swing reaches 10 % and 90 % of supply and the two periods agree within 0.5 % |
| Load on `CLK` | none (the ring is two buffers away; output levels under 50 fF are not checked here) |

## Arms

| Arm | Netlist |
|---|---|
| `sch` | `design/sg13cmos5l/netlist/vco.spice` (pinned) |
| `asis` | `klt extract --parasitics` of the pinned `pll_vco.gds`, as written |
| `ext` | the same after deleting the `vco_XCDECAP` cell instance from a scratch copy of the GDS. A diagnostic, not a layout: it removes the decoupling capacitor's finger metal from the supply-net parasitics (klayout-tools#11794) |

`netlist-snapshots/` holds the extractor's output unmodified. `gen.py` respells
cards only for the old extractor (klt 729ee531) used in the attribution.
