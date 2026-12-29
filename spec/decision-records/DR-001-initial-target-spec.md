# DR-001: first target specification for the whole PLL

- **Status**: ratified for the rows marked RATIFIED in `../target-spec.md`; proposed for the rest
- **Date**: 2026-12-28
- **Decided by**: Builder agent, issue #1

## Context

The README table was a draft copied from `sg13g2-pll`, whose spec was never
ratified and whose frequency numbers come from the schematic. This repo's
nominal schematic VCO smoke test measured a 1.41962 ns period at 3.30 V and
27 °C. DR-002 adds extracted VCO characterization. Whole-PLL verification is
still pending.
[Smoke record](../../sim/sg13cmos5l-vco-smoke/records/20261228-205139-e88dda1.md)

Sibling record numbers below, such as DR-014, belong to `sg13g2-pll`.

## Decision

[`../target-spec.md`](../target-spec.md) is the specification. Only rows
marked RATIFIED bind on merge. The extracted VCO window in DR-002 (#4) is
available for planning. The frequency rows stay OPEN pending the supported
supply and model limits (#14), extracted feedback capture edge (#18), and
closed-loop acceptance of reference/N combinations (#11). See B11 and B12.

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

This row is not ratified: what the PDK states for these devices does not cover
3.63 V, and does not cover 3.30 V for every device used. The
[process specification](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l/libs.doc/doc/SG13CMOS5L_os_process_spec.pdf)
(rev. 0.2, sections 2.1.4 to 2.1.6) gives "VGS ≤ 3.3V (Maximum) @ 27°C" with a
10-year HCI footnote, for gate lengths of at least 0.6 µm (HV NMOS and iNMOS)
and 0.5 µm (HV PMOS). It bounds VGS at 27 °C; no allowance for another
temperature or a shorter gate was found. The pinned netlists at `ed38c284` use
shorter gates: 0.5 µm NMOS in the divider, phase detector, lock detector,
[VCO ring and `CLK` buffer](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/vco.spice#L60-L83),
0.3 µm devices in the charge pump and the VCO band switches, and 0.28 µm NMOS
and PMOS in the five ring stages.

The pinned HV model specifies NMOS L = 0.45–10 µm, PMOS L = 0.40–10 µm,
and W = 0.30–10 µm for both. The 0.28 and 0.3 µm gates fall below the length
minima. The lock detector's `XMPD` falls outside two bounds at once (W = 0.25 µm,
L = 16 µm). The charge pump's single-finger `XMN3` and `XMN4` in `cp_dumpbuf`
each exceed the width maximum at 96 µm. Eight more single-finger charge-pump
devices also exceed it: `XMBP`, `XMBPC`, `XM1` and `XM2` at 24 µm, `XMTN` at
12 µm, `XMTP` at 36 µm, and `XMP3` and `XMP4` at 64 µm. In all, 19 device
instance lines in the pinned netlists (counted once per subcircuit definition)
fall outside the range, so #14's extrapolation evidence has to cover each of
them that a graded netlist retains. [Model header](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerMOShv.lib#L63-L69) · [Lock detector](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/lock_detector.spice#L13-L17) · [Charge pump](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/cp.spice#L86-L95)

A whole-PLL or stand-alone block bench checks the dimensions in the netlist it
grades. For example, if the extracted detector retains those `XMPD` dimensions,
using its threshold for the lock-flag row requires disclosure and independent
support for both extrapolations.

The model header also gives a maximum drain-source voltage of 3.3 V. An off
device in static CMOS holds the full rail. The `sg13cmos5l_io` liberty views
are characterized up to 3.6 V, below the proposed 3.63 V endpoint. Those
characterization points do not establish a device rating. The ±10 % tolerance
in `gf180-pll` applies to a different PDK. To establish the supported supply
envelope, #14 must cover voltage and temperature for the devices used, including
independent evidence for every width or length extrapolation in the netlist
being graded. The 2.97, 3.30 and 3.63 V points remain design targets to run and
report.

**B2, temperature.** −40 to 125 °C is the ambient range of
[AEC-Q100](http://www.aecouncil.com/AECDocuments.html) Grade 1. Here it is the
simulated device temperature, so it does not include self-heating: it is not an
AEC-Q100 qualification claim.
The range is sampled at three points. No monotonicity in temperature is
established: a resistor-degenerated ring bias could put a frequency extremum,
or another worst case, between them, and these three points would miss it.

**B3, corners.** The MOS and resistor section names are those of
`ihp-sg13cmos5l/libs.tech/ngspice/models/cornerMOShv.lib` and `cornerRES.lib`. At the pinned commit
both are symbolic links to the SG13G2 files
([`cornerMOShv.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerMOShv.lib),
[`cornerRES.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerRES.lib)).
3 × 3 × 5 × 3 = 135 points. MOS, resistor and temperature are independent,
unlike the sibling's three coupled bundles.
[`cornerCAP.lib`](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13cmos5l/libs.tech/ngspice/models/cornerCAP.lib)
is SG13CMOS5L's own file and gives no spread (#6).
The linked MOS file has a consequence like the capacitor caveat: its HV header
reads "Device: SG13G2" (10.03.2020), so the ratified MOS spread is the SG13G2
model's. This record has not checked it against the HV limits in the SG13CMOS5L
process specification. A pass over these corners is a pass over those model
sections, not proof that they bracket SG13CMOS5L silicon.

**B4, reference input.** The waveform contract is `gf180-pll`'s
[reference input](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#reference-input).
The proposed driver levels are at most 0.3 × the PFD supply for low and at
least 0.7 × for high, measured from PFD ground. At 3.30 V this is 0.99 V
maximum low and 2.31 V minimum high.
[Sibling PFD threshold RECORD-001](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-pfd-input-threshold/records/RECORD-001-pfd-ref-input-thresholds.md)
reports worst last-passing levels of 0.435 × the rail (low) and 0.565 ×
the rail (high) in its older schematic sweep. The proposed levels leave
0.135 × the rail between each drive limit and its recorded boundary. #7
checks dynamic edge registration at these levels, the 30 % and 70 % duty
limits, and across the resulting frequency range in extraction. The allowable
edge rate remains open and is recorded by #7.

**B5, N.** The pinned `divider_chain` is six ÷2/3 cells in series
([netlist at `ed38c284`](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/divider_chain.spice)).
For such a chain N = 2⁶ + Σ pᵢ·2ⁱ, i = 0 to 5 (Vaucher et al., "A family of
low-power truly modular programmable dividers in standard 0.35-µm CMOS
technology", [IEEE JSSC 35(7), 2000](https://doi.org/10.1109/4.848214)), so N is
every integer from 64 to 127. This is structure, not proof that the extracted
divider works at speed, so the row is PROPOSED. It needs an extracted timing
sweep of all 64 codes against the permitted `FB` edge (B11, #18) and the
closed-loop acceptance of #11.

**B6, loop stability.** A charge-pump PLL is a sampled loop with a stability
limit on bandwidth against reference frequency (F. Gardner, "Charge-Pump
Phase-Lock Loops", [IEEE Trans. Commun. 28(11), 1980](https://doi.org/10.1109/TCOM.1980.1094619)).
f_c < f_ref / 10 is the customary margin inside that limit, and 45° the
customary minimum phase margin; `gf180-pll` states
[the same pair](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#loop-bandwidth).
f_c is the unity-gain frequency of the open-loop gain, and phase margin is read
there. Both rows are PROPOSED: no crossover or phase has been computed for the
pinned filter at any trim. They need a reproducible extracted-loop sweep over
the supported settings and the #6 capacitor spread, recording the minimum margin
and its setting (#6).

**B7, duty cycle.** `gf180-pll`
[output duty cycle](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#output-duty-cycle).
[Sibling duty-cycle RECORD-001](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-vco-duty-cycle/records/RECORD-001-duty-cycle-and-vco-current.md)
reports 30 of 300 points below 45 %, all at −40 °C, with a 43.74 % minimum
on its frozen open-loop schematic VCO (`db5ec6af`). The 45 % to 55 % target
still applies over the whole supported extracted band with the divider
connected and the 50 fF external load. #7 verifies both duty and drive at
that load. A package-pin comparison uses a different load and interface.

**B8, output levels.** `gf180-pll`
[output levels and drive](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#output-levels-and-drive).
The limits are 2.673 / 0.297 V at 2.97 V, 2.97 / 0.33 V at 3.30 V and
3.267 / 0.363 V at 3.63 V.
`CLK` is driven by the VCO block's buffer, so its rail is `VDD_VCO` /
`GND_VCO`. The row is PROPOSED: whether `CLK` reaches these levels depends on
the charge delivered to the load in each half period, which is unmeasured. It
needs high and low levels over the supported band and corners, with the divider
connected and 50 fF external load (#7).

For B5, B6 and B8, `gf180-pll` `spec/pll.md` is the sibling precedent. The record
that closes each row cites the corresponding `gf180-pll` measurement records.

**B9, not specified.** No integrated-jitter or phase-noise row, because the
flow has no direct phase-noise analysis of a free-running oscillator
([`gf180-pll` DR-020](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/decision-records/DR-020-random-period-jitter-is-not-obtainable-on-this-toolchain.md)).
No power-down mode in the first version, a scope choice the README already
states. Use the period-jitter and spur targets to compare on-chip clocking
options where the timing budget is expressed in those terms. Applications
with an integration-band jitter limit or phase-noise mask need measurements
against their own band and mask. The period-jitter budget assumes an ideal
reference and covers only the stated supply disturbance.

**B10, cold-start time and lock criterion (PROPOSED).** Use < 100 µs as the
acquisition target at every supported setting, from
[`gf180-pll`'s cold-start budget](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#lock-time).
Cold-start acquisition for this PLL remains unverified.
#7 grades from the start of the documented supply ramp with the loop filter
discharged. It states the ramp and when the valid reference starts, and runs
past the deadline by at least 20 reference cycles. For #7 and #11, a reference
cycle is in bounds when both `abs(Δf / f_ref) < 0.01` and
`abs(Δt_phase) < 0.05 × T_ref`.
Δf is the difference between the feedback and reference frequencies for that
cycle. Δt_phase is the time of the nearest rising feedback edge minus the time of
the rising reference edge. Both limits are strict. [Sibling scorer criterion](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-closed-loop-real-divider/records/RECORD-005-row7-completed-amendment1-dr018-pvt-600mhz.md#L132-L135)

A run passes when it ends with at least 20 consecutive in-bounds reference
cycles. For example, at equal frequencies a constant phase offset of either
−0.10 or +0.10 reference periods over the final 20 cycles fails. An offset of
−0.04 or +0.04 periods over those same cycles passes. If lock is lost and
reacquired, report the loss and record the start of the final qualifying run
as the acquisition time. Acquisition at or after 100 µs fails the proposed
deadline even if the run eventually ends locked.

**B11, feedback capture edge (OPEN).** A divider can count exactly while its
retimed `FB` is captured one VCO cycle late. In
[RECORD-007, findings 1 and 3](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-divider-max-frequency/records/RECORD-007-divider-all-code-nine-corner-brackets.md)
(schematic, 1562 MHz) all 576 code and corner units counted exactly, yet both
`FB` polarities were captured at k+2 rather than k+1 at `mos_ss`, 27 °C. No
permitted edge is chosen here: the sibling leaves it unruled and there is no
extracted evidence. #4 characterized the VCO. #18 measures the edges and
records the permitted edge before any upper frequency is declared supported.

**B12, supported ranges while the supply is open.** A supported range is the
intersection over every point of the supply envelope, and that envelope waits on
#14. #4 and #11 run and report all 135 points, and neither declares a range or a
reference/N combination supported until #14 has set the endpoints. The same
intersection rule then applies over the envelope #14 sets. Use the
[DR-002](DR-002-vco-output-range.md) candidate in the meantime. It is the
common VCO window of two extraction readings at all 135 design points on the
`ed38c284` layout record `20261225-163316-cc8284e2`. The reference bounds
follow by dividing both edges by N. The endpoint intervals for N = 64
(about 4.27 to 6.24 MHz) and N = 127 (about 2.15 to 3.14 MHz) are disjoint,
so there is no reference interval shared by all codes. #11 grades each
claimed reference/N pair with the declared band and trim and the extracted
divider. Repeat the VCO characterization if #17 changes the layout pin.

**B13, sub-block ownership.** The sources and layouts of the six SG13CMOS5L
sub-blocks stay with `sg13g2-pll`, and this repo takes them by pinned commit.
This repo owns the top level, bias and trim circuits, whole-PLL benches and
layout, and this specification. The reasons are these:

- The netlists and a layout of all six blocks already exist there at
  `ed38c284` ([netlists](https://github.com/2AMLogic/sg13g2-pll/tree/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist),
  [layout](https://github.com/2AMLogic/sg13g2-pll/tree/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/layout/sg13cmos5l-pll)),
  and this repo already pins those netlists by hash (`reuse.lock.json`).
- The block-level evidence is there too, and so is the open work on it, such as
  the divider layout redraw
  ([sg13g2-pll#735](https://github.com/2AMLogic/sg13g2-pll/issues/735), open).
- The EE review findings on divider retiming (B11) and device geometry (B1) are
  internal to the sub-blocks. A second copy here would split their fixes and
  evidence between two sets of sources.

Each sub-block has exactly one owner, and the other repo takes it by a pinned
reference. That would hold had the choice gone the other way. The operator ruled
on 2026-12-28
([PR #10 comment](https://github.com/2AMLogic/sg13cmos5l-pll/pull/10#issuecomment-8165525763))
that the EE and market reviews of this specification settle the choice on the
evidence, without waiting for the operator, who may overrule it later. The
reviews posted before this basis was written did not address ownership.

**B14, band and trim (PROPOSED).** For each reference/N pair, #5 publishes
candidate band/trim settings in order. Rank by ascending band code among
bands that reach `N × f_ref` inside the usable control-voltage window across
corners. Within a band, rank trim settings by increasing current, checking
charge-pump compliance and both stability limits with the #6 spread. #11
verifies the settings in that order and reports the first that passes
closed-loop checks with the same codes held across the required corners.
If every setting fails, report the reference/N pair as unsupported. The
ordering follows the
[`gf180-pll` band-selection precedent](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#band-selection-rule)
for band choice and uses the smallest stable charge-pump current as the
starting point for trim. The current DR-002 planning points use `B1 = B0 = 1`.
Trim-code verification is pending.

**B15, clock error budgets (PROPOSED).** Adopt the 1.0 % RMS period-jitter
budget and AC/DC supply-sensitivity targets in
[DR-003](DR-003-period-jitter-supply-sensitivity-method.md). At 320 MHz,
1.0 % corresponds to 31.25 ps RMS of single-period error. The known-case
checks validate parts of the method. The extracted PLL budget still needs
the noise, ripple and fixed-code control-window checks in DR-003, which #7
owns (#8 closed with the method only). For the
ripple check, sweep a 50 mV peak-to-peak sine on the common supply from
100 kHz to 100 MHz and report the worst jitter. For the DC check, hold the
band and trim while recording lock and the required `VCTRL` travel.

Use ≤ −55 dBc as the reference spur target from
[`gf180-pll`'s reference-spur budget](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#reference-spur).
#7 records both first sidebands of the loaded `CLK`, referred to its carrier
in a settled interval spanning a whole number of reference periods. The
larger sideband decides the verdict with an ideal reference and quiet supply.

The spur row is statistical in charge-pump mismatch, which the 135 corner
points leave out. At each point, sample the charge-pump devices with the
matching `_mismatch` MOS section for at least 200 draws with a recorded seed,
and grade |mean| + 3σ of the sideband amplitude against the −55 dBc line. The
sideband may be measured closed-loop, or derived from the pump's residual
charge per reference cycle if that conversion is checked against closed-loop
runs. Failed or missing draws are not passes. The statistic follows
[`gf180-pll`'s reference-spur row](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#reference-spur),
which prices pump mismatch at 3σ; the draw count is a choice made here. #7 owns
the draw and the deterministic sweep.

**B16, lock flag (PROPOSED).** Adopt the active-low polarity and provisional
trip windows from
[sibling DR-015, Decisions 3 and 4](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/spec/decision-records/DR-015-lock-detector-fref-50mhz-and-lock-polarity.md).
These are interface targets across this PLL's eventual reference range.
Measure settled transitions for each signed phase error. Sweep the magnitude
inward from unlocked for assertion and outward from locked for release.
Keep the sibling's 2.5 ns minimum for both the bare and loaded rising
comparator delays. For each sign, release minus assertion is at least
25 % of each of those delays and at least 2.75 % of `T_ref`. The flag must
hold its expected level near the trips after settling.

The source block still has misses against the proposed trip bands.
[sg13g2-pll#296](https://github.com/2AMLogic/sg13g2-pll/issues/296) tracks
source rework. Grade the proposed thresholds with the extracted PFD and
detector at the supported operating points. On each paired mismatch draw
(#12), each sign's assertion trip must cover twice the worst absolute
locked-loop static phase offset of that draw. A low flag can also occur
while idle. Ready at the consumer requires valid one-to-one clocks and
fresh acquisition independently of the flag.

**B17, power and footprint (PROPOSED).** Budget ≤ 12 mW at 5 MHz reference,
N = 64 and 320 MHz output, a point inside the current VCO candidate window.
The older 600 MHz warm-start schematic recorded up to about 10.97 mW
across four domains on the runs that locked (3.30 V × 3.323 mA at
`mos_ff`/−40 °C). The 12 mW budget rounds up that scale for planning.
This PLL has a different divider, VCO, load and layout, plus the added
bias and flag circuits. Its total at 320 MHz remains unverified. #7
averages input power across all supply domains with 50 fF external load after lock at
the named point. Record failure to lock or an unavailable point explicitly.
[`sg13g2-pll` schematic RECORD-005](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-closed-loop-real-divider/records/RECORD-005-row7-completed-amendment1-dr018-pvt-600mhz.md#the-17-unit-table) · [GF180 comparison, < 5 mW at 100 MHz](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#power)

For area, the six pinned layout composition reports give about 0.464 mm²
in total when each block is treated as a rectangle from the placement
origin to its furthest placement or routing trunk in each axis. The
estimated contributions in mm² are 0.011 (PFD), 0.013 (pump), 0.038
(filter), 0.050 (VCO), 0.294 (divider), and 0.059 (detector), rounded
individually. Planning with 25 % overhead (the GF180 floorplan precedent)
gives 0.580 mm², rounded up to a 0.60 mm² budget. The divider layout is
stale and the rectangles omit geometry beyond the placement and trunk
coordinates. The overhead is an estimate for the assembly, including
bias and trim, power routing, spacing and guard rings. #9 reports the assembled
`pll_top` outline, counting the on-chip macro boundary. Package and pad area
are outside that boundary.
[Pinned composition reports](https://github.com/2AMLogic/sg13g2-pll/tree/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/layout/sg13cmos5l-pll/reports/20261225-163316-cc8284e2) · [GF180 floorplan and 0.30 mm² target](https://github.com/2AMLogic/gf180-pll/blob/a6bd6856353cab0d61e55ab2cd14808ca9846d32/spec/pll.md#area)

## Alternatives considered

- **Move the sub-blocks into this repo**, with `sg13g2-pll` pinning them from
  here: rejected, see B13.
- **Adopt the sibling table as written**: rejected. Its bounds are schematic,
  and several rest on records still marked proposed.
- **Adopt an extracted VCO window as a supported PLL range**: rejected. DR-002
  gives a planning window. Supply, divider and loop evidence remain open (B12).
- **Ratify nothing until #4 reports**: rejected. Temperature and corners do not
  depend on it, and later benches need them.
- **Ratify N, loop bandwidth, phase margin and output levels as requirements
  ahead of evidence**: rejected on EE review. Nothing shows the extracted circuit
  can meet them; their targets stand as PROPOSED.
- **Ratify the supply row at 2.97 to 3.63 V**: rejected, see B1.
- **Lower the upper endpoint now**: rejected. No source found gives the
  permitted excursion, so any lower number would be a new design choice (#14).

## Consequences

- Later benches must run 135 points, more than the sibling's three bundles,
  and on the extracted circuit. Sibling pass results do not carry over.
- Only temperature and process corners bind. The candidate points and
  proposed budgets can be compared during integration planning.
- The period-jitter budget remains unverified. Integrated jitter and phase
  noise remain unspecified.
- Without power-down, the block draws power whenever supplied.
- The supply row closes through #14.
- Frequency acceptance waits on #14, #18 and #11. The remaining work for each
  target is listed in the specification. The paired lock-detector mismatch
  margin is #12.
