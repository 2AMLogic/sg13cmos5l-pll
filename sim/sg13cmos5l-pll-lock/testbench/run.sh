#!/usr/bin/env bash
# Whole-PLL lock bench (issue #3): generate, submit to the batch fleet, grade.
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
klt sim --batch-set "$W/lock.request.json" "$W/swapped/swapped.request.json" -o "$W/out" \
    --wait-for-capacity "${CAPACITY_WAIT:-3000}" --format json > "$W/batch-set.json" || echo "batch-set exit $?"
python3 "$HERE/lock.py" lock="$W/out/lock/report.json" swapped="$W/out/swapped/report.json"
