# Work Plan

Backlog snapshot from current GitHub label state, maintained by the Guide role.

The snapshot may lag live labels. The generation timestamp dates the snapshot.

<!-- Maintained automatically by the Guide triage agent. -->

<!-- guide:plan-body:start -->
_Generated: 2026-12-31T19:45:04Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#1**: Take the draft target spec through EE and market review
- **#14**: Settle the upper supply endpoint: 3.63 V exceeds the PDK's stated 3.3 V HV maximum *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#1**: Take the draft target spec through EE and market review

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

_None._

## Proposed

Issues carrying `loom:curated`.

- **#1**: Take the draft target spec through EE and market review *(curated)*
- **#7**: Measure lock time, reference spur, power and duty cycle of the extracted whole PLL over PVT *(curated)* *(held)*
- **#11**: Verify closed-loop lock over the supported reference and N combinations on the extracted PLL *(curated)* *(held)*
- **#12**: Measure lock-detector assertion margin against static phase offset under paired mismatch *(curated)* *(held)*
- **#14**: Settle the upper supply endpoint: 3.63 V exceeds the PDK's stated 3.3 V HV maximum *(curated)* *(held)*
- **#18**: Record the divider FB capture edge over PVT on the extracted netlist (DR-001 B11) *(curated)* *(held)*
- **#31**: Find why every locked run settles with about 1.9% static phase offset *(curated)* *(held)*
- **#32**: Test the whole PLL starting from zero supply *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#41**: Remove three unused imports from bias trim verification and simulation scripts *(hermit)*
- **#44**: Retire the unused extra_subckts callback from the PLL simulation harness *(hermit)*
- **#47**: Parse the extracted VCO study PVT CSV once per arm *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 0 |
| Important | 2 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 1 |
| Held, no other bucket | 3 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 0 |
| Curated | 8 |
| Architect / Hermit proposals | 3 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
