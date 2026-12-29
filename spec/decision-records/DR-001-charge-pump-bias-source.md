# DR-001: charge-pump bias from an external reference current, with on-chip mirrors and trim

- **Status**: proposed
- **Date**: 2026-12-28
- **Issue**: #5
- **Netlists**: `design/netlist/bias_trim.spice` (this repo); `cp` from `sg13g2-pll` `ed38c2847a5e5288d55516b733421a5e5ed4a6c4` (schematic)
- **Classification**: states numeric limits, so it needs both the EE and the market review.

## Question

The charge pump takes four currents on its pins (`IBP`, `ICP`, `IBN`, `ICN`)
and the loop needs that current set by a trim code. Where do they come from?

## Decision

**An external 10 µA reference current, mirrored and trimmed on chip.** No
on-chip current reference in the first version.

| Item | Value |
|---|---|
| `IREF` value | 10 µA |
| `IREF` tolerance assumed in the error budget | ±1 % over temperature and supply (user's source) |
| `IREF` polarity | flows **into** the `IREF` pin (source to `VDD`, sink on chip) |
| `IREF` pin voltage | sits about 0.75 to 1.05 V above `VSS` (design probes at four corners); the source must comply up to 1.3 V |
| `IBP`, `ICP` | the block **sinks** the trimmed current |
| `IBN`, `ICN` | the block **pushes** the trimmed current |
| Trim | `B2:B0`, binary; code 0 to 7 = 2.5, 3.75, 5, 10, 11, 20, 40, 80 µA |

### Why external

- An on-chip reference on this CMOS-only PDK would set its current with a
  resistor, so it would carry the full `rppd` corner spread on every code, plus
  its own temperature drift, on top of a trim ladder whose closest codes are
  10 % apart. It would also have a zero-current state to escape.
- `sg13cmos5l-bandgap` is a voltage reference. It would still need a
  voltage-to-current stage and a resistor, so it does not remove either problem.
- The issue accepts an external reference for a first version. Replacing it
  later changes only what drives `IREF`.

### Circuit

- Unit source and cascode carry 0.25 µA. Every output is a sum of units, all at
  the same current density.
- The trim is thermometer coded on chip: a code enables all segments of the
  code below it, plus one more. Adding a segment adds a positive current, so
  codes stay ordered under device mismatch **by construction**, to the extent
  that the pin voltage shift between codes changes the other segments by less
  than the step. Under mismatch this is not yet checked (see Evidence still open).
- An unused segment has its cascode gate tied to its rail.
- Each polarity uses a wide-swing cascode: one `rppd` (`w=1u l=72u`) carries
  `IREF` between the cascode gate and the source gate. The resistor sets
  cascode headroom only, not the output current.
- `IBP`/`ICP` are one mirror from `IREF`; `IBN`/`ICN` are two.

### Startup

No bias voltage is derived from the circuit it biases: `IREF` drives the NMOS
bias directly, and the NMOS copy drives the PMOS bias. There is no feedback
loop, so there is no second, zero-current operating point and no startup
circuit. This relies on the external source delivering its current when the
supply is up. With `IREF` absent every output is off.

## Limits (declared before the PVT grid was run)

Single-corner design probes at three PVT points had been seen when these were
written; the grid results had not.

| Quantity | Limit |
|---|---|
| PVT set | MOS `tt`, `ff`, `ss`, `sf`, `fs` x `res_typ`, `res_bcs`, `res_wcs` x −40, 27, 125 °C x `VDD` 3.0, 3.3, 3.6 V |
| Pin current error against the code's nominal, ideal `IREF`, no mismatch | within ±5 % |
| Total with the `IREF` tolerance | within ±6 % |
| Supply sensitivity of a pin current | at most 2 %/V |
| Ordering | strictly increasing with code on each pin at every PVT point |
| Control-voltage range for `cp` checks | 0.3 V to `VDD` − 0.4 V |
| Startup | from all nodes at 0 V, the `cp` output included (it follows `VDD` up to 1.5 V), `VDD` ramp 0 to nominal in 10 µs: every pin within 5 % of its nominal at 60 µs and at 100 µs; also with `IREF` switched on at 30 µs |

Up/down mismatch and pump-current flatness over the control-voltage range are
**recorded, without a limit here**. They are properties of `cp`, which belongs
to `sg13g2-pll`.

Loop-filter capacitor spread does not enter: the bias block has no capacitors,
and no stability claim is made here.

## Evidence still open

Record `20261228-231800-ce4b8a0` does not establish two things this record
states. Its startup runs held the `cp` output at 1.5 V throughout the supply
ramp, so the startup limit is **not yet shown**. Its Monte Carlo runs put each
code on a different bias instance, so ordering under mismatch is **untested**.
The benches are corrected; neither grid has been rerun. Issue #5 stays open to
track the rerun. See
[the superseding record](../../sim/sg13cmos5l-bias-trim/records/20261229-034000-96a61c2.md).

## Sizing history

The first sizing missed the supply-sensitivity limit at one code and corner
(2.53 %/V; record `20261228-224900-5679548`). The NMOS unit source and cascode
were widened (1 to 2 um, 2 to 4 um) and the bias resistor shortened (96 to
72 um). The limits above are unchanged.

## Trim and band rule

[`spec/trim-rule.md`](../trim-rule.md) lists the code for each simulated
(`f_ref`, `N`, band). The output range is open (#4), so the rule covers the
**schematic** range and is marked so.

## Consequences

- The PLL gains pins: `IREF` and `B2:B0`.
- Results are schematic level. Layout matching of 0.25 µA units is untested.
- Current draw from `VDD`: the 10 µA `IREF`, one internal 10 µA branch for the
  PMOS bias, and the four pin currents.
