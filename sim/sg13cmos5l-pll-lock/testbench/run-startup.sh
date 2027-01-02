#!/usr/bin/env bash
# Run one startup request on the batch fleet into a fresh append-only record.
# See ../README.md. Nothing here runs ngspice on the calling host.
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: $0 REQUEST NEW-RECORD-DIR" >&2
    exit 2
fi
: "${PDK_ROOT:?set PDK_ROOT to the pinned combined tree}"
tb="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$tb/../../.." && pwd)"
name=$1
record=$2
if [[ -e "$record" ]]; then
    echo "record already exists: $record" >&2
    exit 1
fi
export PYTHONPATH="$root/sim${PYTHONPATH:+:$PYTHONPATH}"
python3 "$root/sim/tools/fetch-reuse.py" >/dev/null
python3 "$root/design/netlist.py" --check
mkdir -p "$root/sim/build/pll-startup"
attempt="$(mktemp -d "$root/sim/build/pll-startup/attempt.XXXXXXXX")"
work="$attempt/$name"
python3 "$tb/startup.py" "$work" "$name"
echo "Startup work directory: $work" >&2
status=0
klt sim "$work/request.json" --backend batch --wait-for-capacity "${CAPACITY_WAIT:-600}" \
    -o "$work/out" --format json > "$work/stdout.json" 2> >(tee "$work/klt.log" >&2) || status=$?
echo "$status" > "$work/klt.exit"
python3 "$tb/startup_result.py" "$record" --collect "$work"
exit "$status"
