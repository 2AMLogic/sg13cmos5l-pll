#!/usr/bin/env python3
"""Arithmetic behind the proposed supply targets (issue #8, DR-002). No simulation.

    python3 arithmetic.py VCO_CSV

VCO_CSV is sg13g2-pll sim/sg13cmos5l-supply-range/corners/vco.csv (SCHEMATIC
VCO, pre-#354 first output buffer) at commit ed38c2847a5e5288d55516b733421a5e5ed4a6c4:

    git -C <sg13g2-pll> show ed38c284:sim/sg13cmos5l-supply-range/corners/vco.csv > vco.csv
"""
import csv
import hashlib
import math
import sys

SHA256 = "6f3f46dbbc2fab5a8565cd9dfda8add0d8e529d7d626e49c3acb1bdd0dbd20e8"
RIPPLE_SHARE = 0.005          # period-jitter share for supply ripple, rms/T
RAIL = 3.63 - 2.97            # ratified supply range, V

blob = open(sys.argv[1], "rb").read()
if hashlib.sha256(blob).hexdigest() != SHA256:
    sys.exit("VCO_CSV is not the pinned file")
rows = csv.DictReader(blob.decode().splitlines())
f = {(r["bundle"], r["band_code"], r["vctrl_v"], r["vdd_v"]): float(r["freq_hz"]) for r in rows}

# static pushing |df/dVDD|/f at fixed VCTRL, 3.0 -> 3.6 V
push = {p[:3]: abs(f[p[:3] + ("3.6",)] - f[p[:3] + ("3.0",)]) / 0.6 / f[p]
        for p in f if p[3] == "3.3"}
worst = max(push, key=push.get)
s = push[worst]
ceiling = RIPPLE_SHARE * 2 * math.sqrt(2) / s
print(f"points: {len(push)}; max pushing {s:.4f} /V at {worst}")
print(f"ripple ceiling (sine, pk-pk) for {RIPPLE_SHARE:.2%} rms: {ceiling * 1e3:.1f} mV")
print(f"rms/T at 50 mV pk-pk: {s * 0.050 / (2 * math.sqrt(2)):.3%}")

# control travel to hold frequency over the rail: interior VCTRL points only,
# Kvco by central difference over 1.2 V, pushing scaled linearly to 0.66 V
v = ["0.3", "0.9", "1.5", "2.1", "2.7"]
travel = {}
for (bundle, code, vc), _ in push.items():
    i = v.index(vc)
    if i in (0, 4):
        continue
    key = (bundle, code, vc)
    kvco = (f[(bundle, code, v[i + 1], "3.3")] - f[(bundle, code, v[i - 1], "3.3")]) / 1.2
    travel[key] = push[key] * f[key + ("3.3",)] * RAIL / kvco
worst = max(travel, key=travel.get)
print(f"points: {len(travel)}; max control travel over {RAIL:.2f} V: "
      f"{travel[worst]:.3f} V at {worst}")
