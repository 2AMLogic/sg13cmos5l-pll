#!/usr/bin/env bash
# Submit the phase-offset variants to the batch fleet and grade this attempt.
set -euo pipefail
: "${PDK_ROOT:?set PDK_ROOT to the parent of ihp-sg13cmos5l/}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
mkdir -p "$ROOT/sim/build/pll-offset"
W="$(mktemp -d "$ROOT/sim/build/pll-offset/$(date +%Y%m%d-%H%M%S)-XXXXXX")"
echo "work directory: $W" >&2
python3 "$ROOT/sim/tools/fetch-reuse.py" >/dev/null
python3 "$HERE/offset_gen.py" "$W"

STATUS=0
klt sim --batch-set "$W"/offset-*.request.json -o "$W/out" --max-workers 10 \
    --wait-for-capacity 600 --capacity-retries 5 --format json > "$W/batch-set.json" || STATUS=$?
if [ "$STATUS" -ne 0 ]; then
    echo "klt sim --batch-set failed: exit $STATUS (see $W/batch-set.json)" >&2
fi

GRADED=0
python3 "$HERE/offset.py" --batch-dir "$W/out" -o "$W/offset.json" || GRADED=$?
exit "$((STATUS ? STATUS : GRADED))"
