"""Axes and file locations shared by the deck generator and the analysis."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
REPO = EXP.parent.parent
EXTRACTED = EXP / "pex" / "out" / "pll_loop_filter_pex.spice"
BUILD = EXP / "_build"

PDK = "ihp-sg13cmos5l"
MOS = ("tt", "ff", "ss", "fs", "sf")
RES = ("typ", "bcs", "wcs")
TEMPS = (-40, 27, 125)
VDD = 3.3
BANDS = ("00", "11")
VCO_VCTRL = (0.3, 0.9, 1.5, 2.1, 2.7)
# Control-voltage intervals (secant Kvco); "upper" is not in the sibling table.
INTERVALS = {"low": (0.3, 0.9), "mid": (0.9, 1.5), "upper": (1.5, 2.1), "top": (2.1, 2.7)}
# The six-code ladder plus DR-007 (3.75 uA) and DR-008 (11 uA).
TRIMS_UA = (2.5, 3.75, 5.0, 10.0, 11.0, 20.0, 40.0, 80.0)
# sg13g2-pll loop-bandwidth-pm testbench/run.sh, FREFS_HZ_AMENDED.
FREFS_MHZ = (3.6, 4.5, 5.5, 6.5, 7.5, 9.0, 11.0, 13.0, 16.0, 19.0, 22.0, 24.4)
N_RANGE = (64, 127)


def midpoint(interval):
    lo, hi = INTERVALS[interval]
    return round(0.5 * (lo + hi), 3)


def read_cols(path):
    with open(path) as fh:
        return [[float(x) for x in line.split()] for line in fh if line.strip()]
