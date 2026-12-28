# design

Schematics (xschem).

| File | What |
|---|---|
| `bias_trim.sch` | charge-pump bias source and 3-bit trim ([DR-001](../spec/decision-records/DR-001-charge-pump-bias-source.md)) |
| `bt_inv.sch`, `bt_nand2.sch`, `bt_nor2.sch` | its 3.3 V decoder gates |
| `netlist/bias_trim.spice` | exported with `klt netlist`; do not edit |
| `gen_bias_trim.py` | writes the schematics and symbols; sizes live here |

## bias_trim pins

`IREF B2 B1 B0 IBP ICP IBN ICN VDD VSS`. 10 µA into `IREF`; `IBP`/`ICP` sink and
`IBN`/`ICN` push the trimmed current into the `cp` pins of the same name. Code
0 to 7 = 2.5, 3.75, 5, 10, 11, 20, 40, 80 µA. See
[`spec/trim-rule.md`](../spec/trim-rule.md) for which code to set.

## Regenerate

```sh
python3 design/gen_bias_trim.py
PDK_ROOT=... klt netlist design/bias_trim.sch --block --rcfile design/xschemrc \
    --pdk ihp-sg13cmos5l --relative-paths -o design/netlist/bias_trim.spice
```

Add `--check` to the `klt netlist` call to verify the committed netlist. The
PDK checkout also needs `ihp-sg13{g2,cmos5l}/libs.tech/xschem`.
