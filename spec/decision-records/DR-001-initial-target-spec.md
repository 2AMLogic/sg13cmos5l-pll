# DR-001: first target specification for the whole PLL

- **Status**: ratified for the rows marked RATIFIED in `../target-spec.md`; proposed for the rest
- **Date**: 2026-12-28
- **Decided by**: Builder agent, issue #1

## Context

The README table was a draft copied from `sg13g2-pll`, whose spec was never
ratified and whose frequency numbers come from the schematic. This repo's
nominal schematic VCO smoke test measured a 1.41962 ns period at 3.30 V and
27 °C. Extracted verification of the specification is still pending.
[Smoke record](../../sim/sg13cmos5l-vco-smoke/records/20261228-205139-e88dda1.md)

Sibling record numbers below, such as DR-014, belong to `sg13g2-pll`.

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
each exceed the width maximum at 96 µm. [Model header](https://github.com/IHP-GmbH/IHP-Open-PDK/blob/f7bca32694fe3d58be0cc7d9df4b9f5db7161a14/ihp-sg13g2/libs.tech/ngspice/models/cornerMOShv.lib#L63-L69) · [Lock detector](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/lock_detector.spice#L13-L17) · [Charge pump](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/design/sg13cmos5l/netlist/cp.spice#L86-L95)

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
divider works at speed, so the row is PROPOSED. It needs an extracted timing
sweep of all 64 codes against the permitted `FB` edge (B11; #4) and the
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
Not ready to ratify: the sibling's schematic records miss it on the VCO as
measured, with a fix only proposed, and the extracted range is unknown.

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
states.

**B10, lock criterion (proposed, row OPEN).** For #7 and #11, a reference cycle
is in bounds when both `abs(Δf / f_ref) < 0.01` and `abs(Δt_phase) < 0.05 × T_ref`.
Δf is the difference between the feedback and reference frequencies for that
cycle. Δt_phase is the time of the nearest rising feedback edge minus the time of
the rising reference edge. Both limits are strict. [Sibling scorer criterion](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-closed-loop-real-divider/records/RECORD-005-row7-completed-amendment1-dr018-pvt-600mhz.md#L132-L135)

A run passes when it ends with at least 20 consecutive in-bounds reference
cycles. For example, at equal frequencies a constant phase offset of either
−0.10 or +0.10 reference periods over the final 20 cycles fails. An offset of
−0.04 or +0.04 periods over those same cycles passes. If lock is lost and
reacquired, report the loss and record the start of the final qualifying run
as the acquisition time.

**B11, feedback capture edge (OPEN).** A divider can count exactly while its
retimed `FB` is captured one VCO cycle late. In
[RECORD-007, findings 1 and 3](https://github.com/2AMLogic/sg13g2-pll/blob/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/sim/sg13cmos5l-divider-max-frequency/records/RECORD-007-divider-all-code-nine-corner-brackets.md)
(schematic, 1562 MHz) all 576 code and corner units counted exactly, yet both
`FB` polarities were captured at k+2 rather than k+1 at `mos_ss`, 27 °C. No
permitted edge is chosen here: the sibling leaves it unruled and there is no
extracted evidence. #4 records the edges, and a later decision record states
the permitted edge before any upper frequency is declared supported.

**B12, supported ranges while the supply is open.** A supported range is the
intersection over every point of the supply envelope, and that envelope waits on
#14. #4 and #11 run and report all 135 points, and neither declares a range or a
reference/N combination supported until #14 has set the endpoints. The same
intersection rule then applies over the envelope #14 sets. An interim range over
the 2.97 and 3.30 V points was not used: 3.30 V is not established either (B1),
and a range that could shrink later would be taken as a promise.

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

## Alternatives considered

- **Move the sub-blocks into this repo**, with `sg13g2-pll` pinning them from
  here: rejected, see B13.
- **Adopt the sibling table as written**: rejected. Its bounds are schematic,
  and several rest on records still marked proposed.
- **Quote a provisional extracted frequency range**: rejected. The sibling's
  extracted results come from different layouts and disagree (#4).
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
- Only temperature and process corners bind. N, loop bandwidth, phase margin and
  output levels are design targets until their measurements exist (#4, #6, #7,
  #11).
- Without a phase-noise row, an integrator gets no noise figure beyond period
  jitter, and that row is OPEN.
- Without power-down, the block draws power whenever supplied.
- The supply row closes through #14.
- Open rows close through #4, #5, #7, #8, #9, #11 and sg13g2-pll#296, each with
  a new decision record. The paired lock-detector mismatch margin is #12.
