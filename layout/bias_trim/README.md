# bias_trim layout (issue #30)

Drawn by [`bias_trim_layout.py`](bias_trim_layout.py) from
[`design/netlist/bias_trim.spice`](../../design/netlist/bias_trim.spice)
(schematic export; sizes unchanged). The cell `bias_trim` holds all 2896 devices
(2894 MOS units and 2 resistors) and labels the ten ports, including the trim logic (`bt_inv`, `bt_nand2`,
`bt_nor2`, flattened) and both `rppd` resistors.

```sh
python3 layout/bias_trim/bias_trim_layout.py            # write bias_trim.gds, report.json
python3 layout/bias_trim/bias_trim_layout.py --check    # fail if either is stale
python3 layout/bias_trim/verify.py                      # DRC, LVS, controls, extraction (needs uvx and the PDK)
```

`sim/tests/test_bias_trim_layout.py` runs the check without klt, so a netlist or
generator change that is not redrawn fails the tests.

## Size

| | |
|---|---|
| Bounding box | 397.1 µm × 252.6 µm |
| Area | 100307.5 µm² |
| Device footprint (`footprint_um2` in `floorplan.py`) | 60686.8 µm² |
| Box / footprint | **1.65** (the sibling's `cp`: 11.5) |

## Construction

Rows of isolated unit devices (no shared diffusion). Each row has its own Metal3
tracks over the devices, Metal2 stubs from each terminal to a track, and Metal4
trunks join rows. From the bottom: the resistors (outside the thick oxide and the
well), the NMOS source and cascode arrays, NMOS switches and logic, then the
n-well with PMOS logic and switches and the PMOS cascode and source arrays. Tap
rows keep every device within 20 µm of a tie. All ports are labelled on Metal4
and reach the top and bottom edges.

## Unit assignment

Four arrays, one per mirror family (same unit size and, when the segment is on,
same gate bias):

| Array | rows × columns | units | reference |
|---|---|---|---|
| NMOS source (2/8 µm) | 18 × 44 | 720 | `XMNRS` |
| NMOS cascode (4/1 µm) | 4 × 180 | 720 | `XMNRC` |
| PMOS source (4/8 µm) | 16 × 44 | 680 | `XMPRS` |
| PMOS cascode (8/1 µm) | 4 × 180 | 680 | `XMPRC` |

Positions are taken in pairs, a position and its 180-degree image, from the
middle rows outward, in the order seg4, seg1, seg2, reference, seg0, seg3, PBS
or PBC, seg5, seg6, seg7. The two outputs of a segment (`IBP`/`ICP`, or
`IBN`/`ICN`) take alternate pairs. A segment with 5 units per output is completed
by one pair split between the two. Array rows that mirror each other have equal
pitch, so symmetry in row and column index is symmetry in µm.

## Centroid offsets from the reference

(dx, dy) in µm, first for the segment (both outputs together), then the largest
magnitude of either output alone. No limit is set.

| Segment | units per output | NMOS source (2/8 µm) | NMOS cascode (4/1 µm) | PMOS source (4/8 µm) | PMOS cascode (8/1 µm) |
|---|---|---|---|---|---|
| 0 | 10 | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) |
| 1 | 5 | (0, 0); ±(4.5, 0.37) | (0, 0); ±(1, 0.92) | (0, 0); ±(4.5, 0.495) | (0, 0); ±(1, 1.03) |
| 2 | 5 | (0, 0); ±(8.1, 0.37) | (0, 0); ±(1.8, 0.92) | (0, 0); ±(8.1, 0.495) | (0, 0); ±(1.8, 1.03) |
| 3 | 20 | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) |
| 4 | 4 | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) |
| 5 | 36 | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) |
| 6 | 80 | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) |
| 7 | 160 | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) | (0, 0); ±(0, 0) |

Segment 0, the always-on one, is included; 1 to 7 are the thermometer segments.
The other reference-branch copies: `XMPBS` (0, 0) µm, `XMPBC` (0, 0) µm.

## DRC

`klt drc --deck sg13cmos5l`, pin in [`../toolchain.json`](../toolchain.json):
**clean**, 0 violations ([report](reports/drc.json)). This is a curated subset,
not the foundry deck.

* Checked (39 rules): width and space of Activ, GatPoly, Metal1 to Metal4 and
  Via1 to Via3; metal enclosure of those vias; NWell width, space, enclosure and
  separation rules (including the thick-oxide ones). The list is
  `coverage.rules_checked` in the report.
* Not applicable, no such geometry (6 rules): TopVia1 and TopMetal1 rules.
* Not modelled by the deck: `Act.c`, `Cnt.f`, `Cnt.j`, `Gat.c`, `Gat.f`,
  `M1.c1`, `M1.d`, `pSD.i`, `pSD.i1`, `pSD.j`, `pSD.j1`, and the thick-oxide
  gate-length rules. There are no contact, implant, ThickGateOx, SalBlock,
  antenna, density, latch-up or metal minimum-area rules in what was checked.
  Spacings for those were chosen by hand and are unverified.

## LVS

`klt lvs` with [`lvs.request.json`](lvs.request.json): **match**
([report](reports/lvs.json)): 2896/2896 devices, 95/95 nets, 10/10 pins. MOS W
and L are compared, thick-oxide and thin-oxide devices are distinct classes
(`compare_mos_flavour`), and multiplicity is checked as the device count (units
are not merged). Resistors compare R, L and W; their area and perimeter are not
compared, because the netlist does not state them. MOS source/drain areas and
perimeters are not compared. `mm_ok` and `b` are dropped from the reference.

## Negative controls

`verify.py` plants each error and requires it to be reported
([results](reports/controls.json)).

| Planted | Result |
|---|---|
| two Metal1 squares 0.10 µm apart, beside the cell | `metal1.space.1` violation |
| switch `XMSN1` drawn with W = 2.5 µm instead of 2 µm | LVS mismatch |
| resistor `XRN` drawn 70 µm long instead of 72 µm | LVS mismatch |

## Extraction

`klt extract --parasitics` writes
[`bias_trim.extracted.spice.gz`](bias_trim.extracted.spice.gz)
([summary](reports/extract.json)). It **includes wire resistance** only as a
lumped first-order model: one star per net, a leg to each terminal. Unmodelled:

* resistance shared by several terminals along a wire, so common-impedance drop
  in `VSS`, `VDD` and the output pins is not reproduced;
* contact and via resistance;
* lateral coupling capacitance, and any distributed RC.

The currents compared with the schematic are in the
[sim records](../../sim/sg13cmos5l-bias-trim/records/).

## Not done

* No dummy devices at array edges; edge units see a different neighbourhood.
* No guard ring around the cell, no density fill, no antenna check.
* IR drop and electromigration on the routed power and output wires are not analysed.
* Not joined into `pll_top` (#29).
