# design

Schematics (xschem).

| File | What it is |
|---|---|
| `pll_top.sch` | The whole PLL: the six `sg13g2-pll` sub-blocks, joined by label. No sub-block is drawn here. |
| `netlist/pll_top.spice` | Generated `pll_top` subcircuit. Do not edit. |
| `netlist.py` | Generates the netlist; `--check` fails if it differs from the schematic. |

Symbols, sub-block schematics and sub-block netlists are read from the commit in
`../reuse.lock.json`.

```sh
python3 sim/tools/fetch-reuse.py
export PDK_ROOT=<parent of ihp-sg13cmos5l/>
python3 design/netlist.py            # regenerate
python3 design/netlist.py --check    # exit 3 on drift, 1 on error
```

## Pins of `pll_top`

| Pins | Meaning |
|---|---|
| `REF` | reference clock in |
| `CLK` | VCO clock out (also clocks the divider) |
| `LOCK` | lock flag, active-low as drawn; thresholds not settled ([sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296)) |
| `P0`..`P5` | divider programming; all low gives N = 64 |
| `B0`, `B1` | VCO band |
| `IBP`, `ICP`, `IBN`, `ICN` | charge-pump bias: 10 uA out of `IBP`/`ICP`, into `IBN`/`ICN` |
| `VDD_PFD`, `VDD_CP`, `VDD_VCO`, `VDD_DIV`, `VDD_LD` | supplies, one per block (the loop filter has none) |
| `VSS`, `GND_VCO` | grounds |

The loop filter's poly resistor also uses the global substrate node `sub!`,
which a testbench has to tie to ground.
