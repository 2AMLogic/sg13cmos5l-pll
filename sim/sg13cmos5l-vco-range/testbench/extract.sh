#!/usr/bin/env bash
# Extraction and LVS of the pinned VCO layouts (issue #4). Single-process klt
# runs, no simulation. Writes netlist-snapshots/ and reports/ work files into
# sim/build/pex/ ; compare against the committed copies.
#   PDK_ROOT=<pinned combined PDK tree> testbench/extract.sh
set -euo pipefail
: "${PDK_ROOT:?set PDK_ROOT to the parent of ihp-sg13cmos5l/}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
R="$ROOT/sim/build/reuse/ed38c2847a5e5288d55516b733421a5e5ed4a6c4/layout/sg13cmos5l-pll/reports"
W="$ROOT/sim/build/pex"
python3 "$ROOT/sim/tools/fetch-reuse.py"
mkdir -p "$W"/{new,old,nodecap,lvs}
cp "$R"/objects/72577aed* "$W/new/pll_vco.gds"
cp "$R/20260921-155747-c44fa68/pll_vco.gds" "$W/old/pll_vco.gds"
uvx --from klayout==0.30.14 python -I "$HERE/remove-decap.py" "$W/new/pll_vco.gds" "$W/nodecap/pll_vco.gds"
klt_at() { local c="$1"; shift; uvx --from "git+https://github.com/2AMLogic/klayout-tools@$c" klt "$@"; }
PIN=06e558f074904665748c3c4c62f544a0a5dba083   # layout/toolchain.json
R2=729ee531e1762453c9153c08b1b517e412f8ebc1    # the sibling RECORD-002 extractor
ex() { # <gds dir> <commit> <output stem>
  (cd "$W/$1" && klt_at "$2" extract pll_vco.gds --deck sg13cmos5l --parasitics \
     --pdk ihp-sg13cmos5l --pdk-root "$PDK_ROOT" --top pll_vco --format json \
     -o "$W/$3.spice" > "$W/$3.json"); }
ex new "$PIN" new-pin; ex old "$PIN" old-pin; ex nodecap "$PIN" nodecap-pin
ex new "$R2" new-r2;   ex old "$R2" old-r2
cp "$W/new/pll_vco.gds" "$R/20261225-163316-cc8284e2/vco.reference.spice" \
   "$R/20261225-163316-cc8284e2/lvs.vco.request.json" "$W/lvs/"
(cd "$W/lvs" && klt_at "$PIN" lvs lvs.vco.request.json --format json > lvs.json)
echo "work files in $W"
