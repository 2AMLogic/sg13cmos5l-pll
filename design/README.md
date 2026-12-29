# design

Schematics (xschem).

## Whole PLL

| File | What it is |
|---|---|
| `pll_top.sch` | The whole PLL: the six `sg13g2-pll` sub-blocks and `bias_trim`, joined by label. None is drawn here. |
| `netlist/pll_top.spice` | Generated `pll_top` subcircuit. Do not edit. |
| `netlist.py` | Generates the netlist; `--check` fails if it differs from the schematic. |

Symbols, sub-block schematics and sub-block netlists are read from the commit in
`../reuse.lock.json`; `bias_trim` is this repo's (below). A deck includes
`netlist/bias_trim.spice` beside the six sub-block netlists.

```sh
python3 sim/tools/fetch-reuse.py
export PDK_ROOT=<parent of ihp-sg13cmos5l/>
python3 design/netlist.py            # regenerate
python3 design/netlist.py --check    # exit 3 on drift, 1 on error
```

### Pins of `pll_top`

| Pins | Meaning |
|---|---|
| `REF` | reference clock in |
| `CLK` | VCO clock out (also clocks the divider) |
| `LOCK` | lock flag, active-low as drawn; thresholds not settled ([sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296)) |
| `P0`..`P5` | divider programming; all low gives N = 64 |
| `B0`, `B1` | VCO band |
| `IREF` | external 10 uA reference current, into the pin ([DR-001](../spec/decision-records/DR-001-charge-pump-bias-source.md)) |
| `T2`, `T1`, `T0` | bias trim code (`bias_trim` `B2`..`B0`); renamed because `B0`/`B1` are the VCO band |
| `VDD_PFD`, `VDD_CP`, `VDD_BIAS`, `VDD_VCO`, `VDD_DIV`, `VDD_LD` | supplies, one per block (the loop filter has none) |
| `VSS`, `GND_VCO` | grounds |

The loop filter's poly resistor also uses the global substrate node `sub!`,
which a testbench has to tie to ground.

## Charge-pump bias

| File | What |
|---|---|
| `bias_trim.sch` | charge-pump bias source and 3-bit trim ([DR-001](../spec/decision-records/DR-001-charge-pump-bias-source.md)) |
| `bt_inv.sch`, `bt_nand2.sch`, `bt_nor2.sch` | its 3.3 V decoder gates |
| `netlist/bias_trim.spice` | exported with `klt netlist`; do not edit |
| `gen_bias_trim.py` | writes the schematics and symbols; sizes live here |

### bias_trim pins

`IREF B2 B1 B0 IBP ICP IBN ICN VDD VSS`. 10 µA into `IREF`; `IBP`/`ICP` sink and
`IBN`/`ICN` push the trimmed current into the `cp` pins of the same name. Code
0 to 7 = 2.5, 3.75, 5, 10, 11, 20, 40, 80 µA. See
[`spec/trim-rule.md`](../spec/trim-rule.md) for which code to set.

### Regenerate

```sh
python3 design/gen_bias_trim.py
PDK_ROOT=... klt netlist design/bias_trim.sch --block --rcfile design/xschemrc \
    --pdk ihp-sg13cmos5l --relative-paths -o design/netlist/bias_trim.spice
```

Add `--check` to the `klt netlist` call to verify the committed netlist. The
PDK checkout also needs `ihp-sg13{g2,cmos5l}/libs.tech/xschem`.
