#!/usr/bin/env bash
# Submit every request of the VCO range bench (issue #4) to the batch fleet.
#   PDK_ROOT=<pinned combined PDK tree> testbench/run.sh [outdir]
# Nothing here runs ngspice on the calling host.
set -euo pipefail
: "${PDK_ROOT:?set PDK_ROOT to the parent of ihp-sg13cmos5l/}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
W="$ROOT/sim/build/vco-range"
OUT="${1:-$W/out}"
python3 "$ROOT/sim/tools/fetch-reuse.py" >/dev/null
python3 "$HERE/gen.py" "$W"
klt sim --batch-set "$W"/main_*.request.json "$W"/fill_*.request.json "$W"/attr.request.json -o "$OUT" \
    --max-in-flight 4 --wait-for-capacity "${CAPACITY_WAIT:-3600}" --format json > "$W/batch-set.json" || echo "batch-set exit $?"
# One unit each: run locally.
for r in "$W"/conv_*.request.json; do
    n="$(basename "$r" .request.json)"
    klt sim "$r" --backend local -o "$OUT/$n" --format json > "$W/$n.report.json" || echo "$n exit $?"
done
