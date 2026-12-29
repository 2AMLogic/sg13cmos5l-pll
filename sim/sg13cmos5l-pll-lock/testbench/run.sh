#!/usr/bin/env bash
# Whole-PLL lock bench (issues #3, #29): generate, submit to the batch fleet, grade.
#   PDK_ROOT=<pinned combined PDK tree> testbench/run.sh
# Nothing here runs ngspice on the calling host.
set -euo pipefail
: "${PDK_ROOT:?set PDK_ROOT to the parent of ihp-sg13cmos5l/}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
# A new directory per invocation: a report found in it is from this invocation.
mkdir -p "$ROOT/sim/build/pll-lock"
W="$(mktemp -d "$ROOT/sim/build/pll-lock/$(date +%Y%m%d-%H%M%S)-XXXXXX")"
echo "work directory: $W" >&2
python3 "$ROOT/sim/tools/fetch-reuse.py" >/dev/null
python3 "$ROOT/design/netlist.py" --check
python3 "$HERE/gen.py" "$W"
RUNS=(trim-code3 trim-code7-wrong rule-code2 rule-code7-wrong)
REQUESTS=() REPORTS=()
for r in "${RUNS[@]}"; do
  REQUESTS+=("$W/$r/$r.request.json")
  REPORTS+=("$r=$W/out/$r/report.json")
done
STATUS=0
klt sim --batch-set "${REQUESTS[@]}" -o "$W/out" \
    --wait-for-capacity "${CAPACITY_WAIT:-3000}" --format json > "$W/batch-set.json" || STATUS=$?
[ "$STATUS" -eq 0 ] || echo "klt sim --batch-set failed: exit $STATUS" >&2
# Grade what this pass produced; a missing report is no_verdict and fails.
GRADED=0
python3 "$HERE/lock.py" "${REPORTS[@]}" || GRADED=$?
exit "$((STATUS ? STATUS : GRADED))"
