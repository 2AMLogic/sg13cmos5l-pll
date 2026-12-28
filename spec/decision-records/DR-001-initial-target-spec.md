# DR-001: first target specification for the whole PLL

- **Status**: ratified for the rows marked RATIFIED in `../target-spec.md`; proposed for the rest
- **Date**: 2026-12-28
- **Decided by**: Builder agent, issue #1

## Context

The README table was a draft copied from `sg13g2-pll`, whose spec was never
ratified and whose frequency numbers come from the schematic. Nothing has been
simulated in this repo. `sg13g2-pll` record numbers below (for example its
DR-014) are not numbers in this directory.

## Decision

[`../target-spec.md`](../target-spec.md) is the specification. Frequency rows
are what every declared point supports on the extracted circuit and stay OPEN
until issue #4 reports. Rows are ratified in parts; only rows marked RATIFIED
there bind. The bases are:

**PDK pin.** SG13CMOS5L from IHP-Open-PDK at
[`f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l),
the commit `sg13cmos5l-bandgap` pins. PDK paths below are at that commit.

**B1, supply (PROPOSED).** The devices are the PDK's 3.3 V thick-oxide
`sg13_hv` pair.
±10 % is the tolerance in [`gf180-pll` `spec/pll.md`](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#supply-range).
3.3 × 0.9 = 2.97 V and 3.3 × 1.1 = 3.63 V. The sibling draft prints "3.0 to
3.6 V" for ±10 %, which is ±9.1 %, so its benches run at 3.0 and 3.6 V do not
cover these endpoints. Some did run at 2.97 and 3.63 V, for example the
schematic divider bench
([RECORD-007, finding 1](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-divider-max-frequency/records/RECORD-007-divider-all-code-nine-corner-brackets.md)).

This row is not ratified, because the upper endpoint exceeds what the PDK
states for these devices. The
[process specification](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l/libs.doc/doc/SG13CMOS5L_os_process_spec.pdf)
(rev. 0.2, sections 2.1.4 to 2.1.6) gives "VGS ≤ 3.3V (Maximum) @ 27°C" with a
10-year HCI footnote, and
[`cornerMOShv.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerMOShv.lib)
gives "Maximum drain-source voltage: 3.3". An off device in static CMOS holds
the full rail. The `sg13cmos5l_io` liberty views are characterized up to 3.6 V,
which is not a rating and is below 3.63 V. `gf180-pll`'s ±10 % is for another
PDK's device and does not settle this. The target is kept and no lower number is
chosen here; #14 closes it. Until then ratified rows bind at 2.97 and 3.30 V,
and the 3.63 V points are still run and reported.

**B2, temperature.** −40 to 125 °C is the ambient range of
[AEC-Q100](http://www.aecouncil.com/AECDocuments.html) Grade 1. Here it is the
simulated device temperature, so it does not include self-heating: it is not an
AEC-Q100 qualification claim.

**B3, corners.** The MOS and resistor section names are those of
`ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOShv.lib` and `cornerRES.lib`. At the pinned commit
both are symbolic links to the SG13G2 files
([`cornerMOShv.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerMOShv.lib),
[`cornerRES.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib)).
3 × 3 × 5 × 3 = 135 points. MOS, resistor and temperature are independent,
unlike the sibling's three coupled bundles.
[`cornerCAP.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerCAP.lib)
is SG13CMOS5L's own file and gives no spread (#6).

**B4, reference input.** The waveform contract is `gf180-pll`'s
[reference input](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#reference-input).

**B5, N.** The pinned `divider_chain` is six ÷2/3 cells in series
([netlist at `ed38c284`](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/divider_chain.spice)).
For such a chain N = 2⁶ + Σ pᵢ·2ⁱ, i = 0 to 5 (Vaucher et al., "A family of
low-power truly modular programmable dividers in standard 0.35-µm CMOS
technology", [IEEE JSSC 35(7), 2000](https://doi.org/10.1109/4.848214)), so N is
every integer from 64 to 127. This is structure, not proof that the extracted
divider works at speed.

**B6, loop stability.** A charge-pump PLL is a sampled loop with a stability
limit on bandwidth against reference frequency (F. Gardner, "Charge-Pump
Phase-Lock Loops", [IEEE Trans. Commun. 28(11), 1980](https://doi.org/10.1109/TCOM.1980.1094619)).
f_c < f_ref / 10 is the customary margin inside that limit, and 45° the
customary minimum phase margin; `gf180-pll` states
[the same pair](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#loop-bandwidth).
f_c is the unity-gain frequency of the open-loop gain, and phase margin is read
there.

**B7, duty cycle.** `gf180-pll`
[output duty cycle](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#output-duty-cycle).
Not ready to ratify: the sibling's schematic records miss it on the VCO as
measured, with a fix only proposed, and the extracted range is unknown.

**B8, output levels.** `gf180-pll`
[output levels and drive](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#output-levels-and-drive).
The limits are 2.673 / 0.297 V at 2.97 V, 2.97 / 0.33 V at 3.30 V and
3.267 / 0.363 V at 3.63 V (the last pair binds only once B1 is ratified, #14).
`CLK` is driven by the VCO block's buffer, so its rail is `VDD_VCO` /
`GND_VCO`.

**B9, not specified.** No integrated-jitter or phase-noise row, because the
flow has no direct phase-noise analysis of a free-running oscillator
([`gf180-pll` DR-020](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/decision-records/DR-020-random-period-jitter-is-not-obtainable-on-this-toolchain.md)).
No power-down mode in the first version, a scope choice the README already
states.

**B10, lock criterion (proposed; the row is OPEN).** The error bounds, the
20-cycle hold and the final-20-cycle condition are the sibling scorer's, as
stated in
[RECORD-005](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-closed-loop-real-divider/records/RECORD-005-row7-completed-amendment1-dr018-pvt-600mhz.md#the-17-unit-table).
For #7: a run passes only if both bounds hold on every one of its final 20
reference cycles. A trace that meets them for 20 cycles and is outside them
anywhere in the final 20 is not locked. A trace that loses lock and re-acquires
is timed from the start of its last unbroken in-bounds run, which must last to
the end of the record and be at least 20 cycles long; the loss is reported.

**B11, feedback capture edge (OPEN).** A divider can count exactly while its
retimed `FB` is captured one VCO cycle late. In
[RECORD-007, findings 1 and 3](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-divider-max-frequency/records/RECORD-007-divider-all-code-nine-corner-brackets.md)
(schematic, 1562 MHz) all 576 code and corner units counted exactly, yet both
`FB` polarities were captured at k+2 rather than k+1 at `mos_ss`, 27 °C. No
permitted edge is chosen here: the sibling leaves it unruled and there is no
extracted evidence. #4 records the edges, and a later decision record states
the permitted edge before any upper frequency is declared supported.

## Alternatives considered

- **Adopt the sibling table as written**: rejected. Its bounds are schematic,
  and several rest on records still marked proposed.
- **Quote a provisional extracted frequency range**: rejected. The sibling's
  extracted results come from different layouts and disagree (#4).
- **Ratify nothing until #4 reports**: rejected. Temperature, corners, N and
  the stability criteria do not depend on it, and later benches need them.
- **Ratify the supply row at 2.97 to 3.63 V**: rejected, see B1.
- **Lower the upper endpoint now**: rejected. No source found gives the
  permitted excursion, so any lower number would be a new design choice (#14).

## Consequences

- Later benches must run 135 points, more than the sibling's three bundles,
  and on the extracted circuit. Sibling pass results do not carry over.
- A band or N claim can still fail: N and the loop criteria are requirements
  on circuits not yet shown to meet them.
- Without a phase-noise row, an integrator gets no noise figure beyond period
  jitter, and that row is OPEN.
- Without power-down, the block draws power whenever supplied.
- The supply row closes through #14.
- Open rows close through #4, #5, #7, #8, #9, #11 and sg13g2-pll#296, each with
  a new decision record. The paired lock-detector mismatch margin is #12.
