# sg13cmos5l-pll — agent instructions

Open-source canary block: a phase-locked loop on the IHP SG13CMOS5L PDK,
designed and verified by AI agents — a **mixed-signal** block.

- **PDK**: IHP SG13CMOS5L (open PDK).
  Schematics in xschem, simulation in ngspice. The divider is full custom;
  cocotb, Yosys and OpenROAD apply only if RTL is added.
  Layout, DRC, and LVS go through klayout-tools (`klt`).
- **Friction protocol (the canary's job)**: every time klayout-tools is
  awkward, missing a capability, or wrong for what you need, file an issue at
  `2AMLogic/klayout-tools` describing the tool gap generically — that tracker is
  scoped to the tool, so keep design-specific detail (spec values, this repo's
  content) out of it and describe the gap, not the design.
- **Verification is the product**: no claim without a testbench. Recorded
  results are append-only evidence; a result is not superseded by deletion, it
  is superseded by a later record that says why.
- Spec changes go through `spec/` with a decision record. Agents do not relax
  the ratified spec to make a result pass.
- **Ratification is a merged PR, and the status line merges with it.**
  Open the record's PR with `Status: proposed`. When ready, set
  `Status: RATIFIED` or mark only the ratified rows for a partial ratification.
  Push the status change in the ratifying PR before requesting any review.
  A change to a spec row or bound needs an EE review and a market review; a
  process record (no spec row or bound) needs only the EE review, and a record
  whose classification is unclear gets both. The reviewers must be distinct,
  and neither may have authored the PR or the design. They follow
  centrally pinned instructions and record their reviews against that head.
  Once the operator ratifies and `2am/ratification` turns green, merge that
  head. If you push again, repeat the reviews that apply on the new head
  before the operator ratifies it. Keep reviewer files out of this repo.
- **Assemble; do not redesign.** The six sub-blocks belong to
  `2AMLogic/sg13g2-pll` (`design/sg13cmos5l/`, `layout/sg13cmos5l-pll/`). Use
  them at a pinned commit. A fault inside one is reported and fixed there, and
  this repo moves its pin with a decision record. Do not copy a cell here and
  edit it.
- **Quote VCO, divider and loop numbers with their netlist.** The mistake most
  likely here is to carry a schematic frequency into the spec or the top level.
  Say schematic or extracted, and name the commit: many of the sibling's
  closed-loop records were taken on earlier versions of the divider and VCO.
- **Loop-filter capacitors have no spread model.** The PDK's MoM capacitors are
  nominal in every corner section. A stability sweep over capacitor corners
  proves nothing until an assumed spread is applied and stated.

## Harness bootstrap

`sim/harness/` already holds the generic core. Do not fork a sibling's harness
over it. Three siblings supply what it lacks; see issue #2.

- [sg13g2-pll](https://github.com/2AMLogic/sg13g2-pll) supplies the circuit half: the pinned sub-blocks, and the
  `sim/sg13cmos5l-*` benches for VCO tuning, loop stability and closed-loop lock.
- [sg13cmos5l-bandgap](https://github.com/2AMLogic/sg13cmos5l-bandgap) supplies the process half: the PDK pin
  (`sim/pdk.json`), the environment check (`sim/env.sh`) and the model-section
  check (`sim/tools/check-model-sections.py`).
- [sg13g2-sar-adc](https://github.com/2AMLogic/sg13g2-sar-adc) has already extended this same harness core for SG13
  models (OSDI preload, corner section names, dropped-device check).

<!-- BEGIN LOOM ORCHESTRATION -->
This repository uses [Loom](https://github.com/2AMLogic/loom) for AI-powered development orchestration — see the Loom repository for the full guide (roles, labels, worktrees, configuration). When installed, Loom also writes a locally-substituted copy of that guide to `.loom/CLAUDE.md`.

Work is coordinated through `loom:` labels on issues and pull requests, and the same roles run either under `loom-daemon` or by hand in an attended session — daemon mode is optional. Create the labels once with `.loom/scripts/sync-labels.sh` (an install ships `.github/labels.yml` but does not create the labels on the forge). A pull request ready for review carries `loom:review-requested`; Judge reviews it and applies `loom:pr` (approved) or `loom:changes-requested`; Doctor fixes a `loom:changes-requested` pull request and returns it to `loom:review-requested`. Only a `loom:pr` pull request gets merged, and always via this repo's merge script (`.loom/scripts/merge-pr.sh`) — never a raw forge merge command such as `gh pr merge`. Full state machine: `.loom/docs/label-state-machine.md`.
<!-- END LOOM ORCHESTRATION -->

<!-- BEGIN REPO-SKILLS -->
This repository has [Repo Skills](https://github.com/2AMLogic/repo) v0.31.17 installed —
general repository hygiene and environment commands invoked as `/repo:<command>`. Run
`/repo:help` for the command list, or see `.claude/skills/repo/SKILL.md` for the full
guide. Hygiene commands apply safe, reversible fixes by default and report each
change; run with `--ask` to review first, and `--prune` to allow irreversible
removals. Managed by `install.sh` — edit outside the markers only.
<!-- END REPO-SKILLS -->
