# Work Log

Merged pull requests and closed issues, grouped by UTC date.

<!-- Maintained automatically by the Guide triage agent. -->

## Archives

_None._

## Entries

### 2026-12-31

- **PR #50**: Parse the extracted VCO study PVT CSV once per arm
- **PR #49**: Remove three unused imports from bias trim verification and simulation scripts
- **Issue #47** (closed): Parse the extracted VCO study PVT CSV once per arm
- **Issue #41** (closed): Remove three unused imports from bias trim verification and simulation scripts

### 2026-12-30

- **Issue #35** (closed): Use one variant lookup loop for PDK_ROOT and fallback search roots
- **PR #42**: refactor: share PDK variant lookup across search roots
- **Issue #21** (closed): Reuse PVT point keys and diagnostic samples in matrix coverage
- **PR #40**: Reuse PVT point keys and diagnostic samples in matrix coverage
- **Issue #15** (closed): Use one ordered result collection in the simulation grid
- **PR #43**: refactor: collect simulation grid results in input order
- **PR #37**: sim: decks and analysis for the static phase offset attribution (#31)

### 2026-12-29

- **Issue #29** (closed): Connect the bias trim to the PLL and show closed-loop lock
- **PR #36**: design,sim: join bias_trim into pll_top and show closed-loop lock (#29)
- **Issue #30** (closed): Lay out the bias trim circuit and check it
- **PR #34**: layout: draw and check the bias_trim cell
- **Issue #5** (closed): Design the bias currents and charge-pump trim that the PLL now takes from ideal sources
- **PR #28**: sim: run the bias-trim startup and mismatch-ordering grids (#5)
- **Issue #9** (closed): Draw the first assembled floorplan and set the PLL area bound
- **PR #27**: layout,spec: first pll_top floorplan and proposed area bound of 1.20 mm² (#9)
- **Issue #23** (closed): sim: repeat the loop capacitor-spread study with the extracted VCO
- **PR #26**: sim: repeat the loop capacitor-spread study with the extracted VCO
- **PR #20**: design: charge-pump bias source and 3-bit trim, with PVT, Monte Carlo and startup evidence (#5)
- **Issue #24** (closed): Loop filter and trim ladder miss the stability criteria at some operating points (file on sg13g2-pll)
- **Issue #3** (closed): Assemble the first whole-PLL netlist and show it lock at one point
- **PR #25**: design,sim: assemble pll_top and show it locks at one point
- **Issue #6** (closed): Show the loop stays stable with a realistic loop-filter capacitor spread
- **PR #22**: sim: loop stability over an assumed loop-filter capacitor spread
- **Issue #8** (closed): Choose and prove a method for period jitter and supply sensitivity of the locked PLL
- **PR #16**: DR-003: period jitter and supply sensitivity method, known-case proof, proposed targets
- **Issue #17** (closed): File the pll_vco re-floorplan request on sg13g2-pll (from #4, DR-002)
- **Issue #4** (closed): Measure the extracted VCO range and settle what frequencies the PLL can offer
- **PR #19**: sim,spec: extracted VCO range over PVT, slowdown attribution and DR-002

### 2026-12-28

- **Issue #2** (closed): Get the harness running with one smoke simulation of the pinned VCO
- **PR #13**: Bootstrap the SG13CMOS5L sim harness with a pinned-VCO smoke and DRC check
