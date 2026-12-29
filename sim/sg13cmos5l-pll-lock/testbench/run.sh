#!/usr/bin/env bash
# Whole-PLL lock bench (issues #3, #29): generate, submit to the batch fleet, grade.
#   PDK_ROOT=<pinned combined PDK tree> testbench/run.sh
# Nothing here runs ngspice on the calling host.
set -euo pipefail
: "${PDK_ROOT:?set PDK_ROOT to the parent of ihp-sg13cmos5l/}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
W="$ROOT/sim/build/pll-lock"
python3 "$ROOT/sim/tools/fetch-reuse.py" >/dev/null
python3 "$ROOT/design/netlist.py" --check
python3 "$HERE/gen.py" "$W"
RUNS=(trim-code3 trim-code7-wrong rule-code2 rule-code7-wrong)
REQUESTS=() REPORTS=()
for r in "${RUNS[@]}"; do
  REQUESTS+=("$W/$r/$r.request.json")
  REPORTS+=("$r=$W/out/$r/report.json")
done
klt sim --batch-set "${REQUESTS[@]}" -o "$W/out" \
    --wait-for-capacity "${CAPACITY_WAIT:-3000}" --format json > "$W/batch-set.json" || echo "batch-set exit $?"
python3 "$HERE/lock.py" "${REPORTS[@]}" --fref rule-code2=9e6 --fref rule-code7-wrong=9e6
