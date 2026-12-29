#!/usr/bin/env python3
"""Print the record's per-operating-point table from a study_ext.py result dir.

    table_ext.py <result dir>
"""

import csv
import sys
from pathlib import Path


def main(dest):
    dest = Path(dest)
    with open(dest / "coverage.csv") as fh:
        cov = {(r["band"], r["interval"], float(r["fref_mhz"])): r for r in csv.DictReader(fh)}
    print("| band | interval | f_ref MHz | N | points /45 | code µA | min PM, set by (mos/res/°C) "
          "| max f_c / limit kHz, set by | tolerated spread, PM (set by) "
          "| tolerated spread, f_c (set by) | at zero spread | verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    with open(dest / "operating_points.csv") as fh:
        for r in csv.DictReader(fh):
            fref = float(r["fref_mhz"])
            c = cov[r["band"], r["interval"], fref]
            at0 = [name for name, bad in (("PM", float(r["pm_nom_min_deg"]) < 45),
                                          ("f_c", float(r["fc_nom_max_khz"]) >= fref * 100)) if bad]
            spread = lambda n: (r[f"tolerated_spread_{n}"] if r[f"tolerated_spread_{n}"] == "fails at 0"
                                else f"{r[f'tolerated_spread_{n}']} ({r[f'spread_{n}_set_by']})")
            print(f"| {r['band']} | {r['interval']} | {fref:g} | {c['n_min']}-{c['n_max']} "
                  f"| {r['points_run']} | {float(r['code_ua']):g} "
                  f"| {float(r['pm_min_deg']):.1f} ({r['pm_min_at']}) "
                  f"| {float(r['fc_max_khz']):.0f} / {fref * 100:.0f} ({r['fc_max_at']}) "
                  f"| {spread('pm')} | {spread('fc')} "
                  f"| {'fails ' + ' and '.join(at0) if at0 else 'meets both'} "
                  f"| {'pass' if r['passes'] == 'True' else '**FAIL**'} |")


if __name__ == "__main__":
    main(sys.argv[1])
