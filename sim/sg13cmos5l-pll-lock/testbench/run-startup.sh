#!/usr/bin/env bash
# Run one case into a fresh append-only record. See ../README.md.
set -euo pipefail
if [[ $# -lt 2 || $# -gt 3 ]]; then
    echo "usage: $0 CASE NEW-RECORD-DIR [--supplies-up]" >&2
    exit 2
fi
: "${PDK_ROOT:?set PDK_ROOT to the pinned combined tree}"
tb="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$tb/../../.." && pwd)"
case_name=$1
record=$2
shift 2
if [[ -e "$record" ]]; then
    echo "record already exists: $record" >&2
    exit 1
fi
python3 "$root/design/netlist.py" --check
mkdir -p "$root/sim/build/pll-startup"
attempt="$(mktemp -d "$root/sim/build/pll-startup/attempt.XXXXXXXX")"
work="$attempt/$case_name"
python3 "$tb/startup.py" "$work" "$case_name" "$@"
echo "Startup work directory: $work" >&2
status=0
klt sim "$work/request.json" --backend batch --wait-for-capacity "${CAPACITY_WAIT:-3000}" \
    -o "$work/out" --format json > "$work/stdout.json" 2> >(tee "$work/klt.log" >&2) || status=$?
echo "$status" > "$work/klt.exit"
python3 "$tb/startup_result.py" "$record" --collect "$work"
exit "$status"
