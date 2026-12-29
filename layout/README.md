# layout

Physical verification (DRC/LVS) and its tooling. Where the artifacts land is decided by the flow this repo adopts.

## Floorplan (issue #9)

`floorplan/floorplan.py` places the pinned sub-block layouts, `bias_trim` and
placeholder rectangles for what is not drawn, and measures the outline. Nothing is routed,
and it has had no DRC or LVS. See
[DR-004](../spec/decision-records/DR-004-area-bound.md) for the numbers, the
assumptions and the command.

## Bias trim cell (issue #30)

[`bias_trim/`](bias_trim/README.md) is the one cell drawn in this repo: its
generator, GDS, DRC and LVS reports, negative controls and extracted netlist.

## DRC smoke (toolchain check, issue #2)

`toolchain.json` pins klayout-tools. The pin was verified on 2026-12-28 by one
DRC run on the device cell `vco_pfet_w3_l1`, read from `2AMLogic/sg13g2-pll`
at `ed38c2847a5e5288d55516b733421a5e5ed4a6c4` and not copied into this repo:

```sh
git -C <sg13g2-pll> show ed38c2847a5e5288d55516b733421a5e5ed4a6c4:layout/sg13cmos5l-pll/reports/20261225-163316-cc8284e2/vco_pfet_w3_l1.gds > vco_pfet_w3_l1.gds
# SHA-256 cdf443f94c68c2c73ba18b4fd7c504c2f85d71ad8b6cd493390e0a85d07eb6f1
uvx --from git+https://github.com/2AMLogic/klayout-tools@06e558f074904665748c3c4c62f544a0a5dba083 \
    klt drc vco_pfet_w3_l1.gds --deck sg13cmos5l --format json
```

Result: exit 0, `status: clean`, 0 violations, klt 0.10.14, klayout
0.30.14. Full report: [reports/drc-smoke-vco_pfet_w3_l1/drc.json](reports/drc-smoke-vco_pfet_w3_l1/drc.json).

This checks that the tool runs, not that the cell is signed off. The curated
deck evaluated 21 rules, skipped 24 and leaves foundry rules unmodeled (see
`coverage` in the report).

## VCO extraction and LVS (issue #4)

`klt extract --parasitics` and `klt lvs` are run at the same pin by
`sim/sg13cmos5l-vco-range/testbench/extract.sh`. The LVS report for the pinned
`pll_vco` layout is
[`../sim/sg13cmos5l-vco-range/reports/lvs.vco.json`](../sim/sg13cmos5l-vco-range/reports/lvs.vco.json):
`match`, 45/45 devices, 33/33 nets, body verification `verified`.
