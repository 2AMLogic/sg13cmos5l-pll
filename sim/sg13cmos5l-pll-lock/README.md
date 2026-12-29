# sg13cmos5l-pll-lock

Closed-loop lock of the schematic `design/pll_top`. RECORD-001 covers one PVT point with the supplies already up.

| Path | What it is |
|---|---|
| `testbench/gen.py` | writes the two `klt sim` requests and decks |
| `testbench/lock.py` | the lock criterion; verdict `locked`, `not_locked` or `no_verdict` |
| `testbench/run.sh` | check the netlist, generate, submit to the batch fleet, grade |
| `testbench/collect.py` | copy one pass into `reports/` and `netlist-snapshots/` |
| `records/` | results (append-only) |
| `reports/`, `netlist-snapshots/` | requests, `klt sim` reports, decks, verdicts |

```sh
PDK_ROOT=<pinned tree> sim/sg13cmos5l-pll-lock/testbench/run.sh
# re-grade the committed reports
python3 sim/sg13cmos5l-pll-lock/testbench/lock.py \
    lock=sim/sg13cmos5l-pll-lock/reports/lock.sim.json.gz \
    swapped=sim/sg13cmos5l-pll-lock/reports/swapped.sim.json.gz \
    swapped-local-3us=sim/sg13cmos5l-pll-lock/reports/swapped-local-3us.sim.json.gz \
    --window swapped-local-3us=3e-6
```

## Starting from zero supply (issue #32)

Each run begins with a DC operating-point solve, with no node presets, symmetry
kick or noise source. Five independent ideal supplies sit at 0 V until 250 ns,
then rise linearly together to 3.3 V. Fast takes 50 ns and slow takes 2 µs.
Ground, substrate, B0/B1 and P0 through P5 are held at 0 V throughout
(band 0, divide by 64). The 9.375 MHz reference generator has 100 ps edges.
It starts at time zero for early REF, or 250 ns after the end of the ramp for
late REF. Its 0-to-1 waveform is multiplied by the instantaneous PFD supply
at the REF pin. CLK and LOCK carry only the schematic loads.

The charge-pump bias is ideal on this top-level schematic. Each of IBP and ICP
sinks current to ground. Each of IBN and ICN sources current from VDD_CP.
The commanded magnitude scales from zero to 10 µA with VDD_CP and rolls off
linearly to zero below 300 mV of headroom to the respective rail. All four
pin voltages and delivered currents are saved.

| Cases | MOS | Resistors | Temperature | Ramp and REF |
|---|---|---|---:|---|
| `tt_fast_early`, `tt_fast_late`, `tt_slow_early`, `tt_slow_late` | mos_tt | res_typ | 27 °C | All four combinations |
| `ss_slow_late` | mos_ss | res_wcs | −40 °C | Slow ramp, late REF |
| `ff_fast_early` | mos_ff | res_bcs | 125 °C | Fast ramp, early REF |
| `xrstart_open`, `ring_open` | mos_tt | res_typ | 27 °C | Fast ramp, early REF |

All cases use cap_typ. The supply endpoint is held at 3.3 V across corners.
The first control removes only XRSTART in the build copy of the pinned VCO.
If CLK still oscillates, record that outcome and run `ring_open`. This second
control also opens the ring feedback and holds the first stage input low.
The PMOS and NMOS current-starving gates remain connected so the VCO bias
can still be observed.

### Run and read the evidence

Use a batch-capable worker, the pinned PDK with OSDI objects, and the verified
sub-block inputs. Run the nominal probe first and inspect its runtime and
waveforms before launching the remaining points. Give each attempt a fresh
record directory, including retries.

```sh
# From the repo root with PDK_ROOT exported
python3 sim/tools/fetch-reuse.py
tb=sim/sg13cmos5l-pll-lock/testbench
records=sim/sg13cmos5l-pll-lock/corners/$(date -u +%Y%m%d-%H%M%S)-$(git rev-parse --short HEAD)
"$tb/run-startup.sh" tt_fast_early "$records/tt_fast_early"
for c in tt_fast_late tt_slow_early tt_slow_late ss_slow_late ff_fast_early xrstart_open; do
    "$tb/run-startup.sh" "$c" "$records/$c"
done
# If XRSTART removal still gives repeated clock edges
"$tb/run-startup.sh" ring_open "$records/ring_open"
# For each completed non-lock, use its own case name, including controls
"$tb/run-startup.sh" ss_slow_late "$records/ss_slow_late_up" --supplies-up
python3 "$tb/startup_result.py" "$records/tt_fast_early"
```

`--supplies-up` changes only the five supply sources to DC. Process,
temperature, bias law, REF timing, injected fault and grading window match
the ramped case. Inspect both traces before attributing a non-lock to startup.
File each observed non-lock with links to its waveforms and comparison. File
a localized sub-block fault in [sg13g2-pll](https://github.com/2AMLogic/sg13g2-pll/issues).

Each record holds the bench, request, design and sub-block commits, PDK pin,
top and VCO netlist hashes, the klt report and a re-gradable verdict. The
compressed waveform uses klt's `variables` and `points` arrays (time in
seconds). It covers all five supplies, the reference generator and pin, four
bias pins and currents, VCO vb1/vb2/n2s and VBP/VBN, VCTRL, CLK and FB.
The 10 µs transient uses a 50 ps maximum step and a 50 ps output grid.
One in four samples (200 ps spacing) is archived for analog inspection. For timing, use the
full-resolution rising crossings of REF, CLK and FB at 1.65 V in the report.
The reciprocal interval between successive CLK crossings gives the output
frequency over time.

After the rails and reference are up, the RECORD-001 criterion applies to REF
and FB. The last 20 reference cycles must satisfy both frequency and phase
limits. LOCK is outside the criterion. A completed silent run is `not_locked`
with `clock=no_repeated_clk` (fewer than two CLK rises after the nominal
ramp end). Both records of a pair use the same ramp-end time for grading. A clock that rose
repeatedly and then emitted no rising edge for the entire final reference
period is reported as `clk_stopped`. The bias flag reports whether vb1 was
within 50 mV of VDD, vb2 within 50 mV of ground and the n2s resistor drop
within 1 mV of zero throughout the final 2 µs. These are waveform observations
at this operating point. Error, missing data, truncated edges or a shortened
window yield `no_verdict`. The wrapper returns nonzero for an ungraded attempt
and keeps its available evidence.
