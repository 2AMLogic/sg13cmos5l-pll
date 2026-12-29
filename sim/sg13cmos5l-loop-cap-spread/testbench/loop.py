"""Read the collected `klt sim` units and evaluate the small-signal loop.

The loop is linear, so it is composed exactly from separately simulated parts:
the extracted filter (resistor 2-port and the two capacitors from ngspice,
wiring R and C from the extraction), the pump's output admittance and current,
and the VCO's secant gain. `check_composition()` compares the composed filter
impedance with a full-circuit ngspice AC, unperturbed and perturbed.

    T(f) = Icp * Kvco * Z(f) / (j 2 pi f N)        (Kvco in Hz/V)
"""

import bisect
import cmath
import math
import re

import grid as g

TWO_PI = 2 * math.pi


def tname(temp):
    return f"m{-temp}" if temp < 0 else str(temp)


class Table:
    """Complex columns on an ascending frequency grid, interpolated in log f."""

    def __init__(self, freqs, columns):
        self.lf = [math.log(f) for f in freqs]
        self.columns = columns

    def at(self, f):
        x = math.log(f)
        i = min(max(bisect.bisect_right(self.lf, x), 1), len(self.lf) - 1)
        t = (x - self.lf[i - 1]) / (self.lf[i] - self.lf[i - 1])
        return [c[i - 1] + t * (c[i] - c[i - 1]) for c in self.columns]


def complex_table(rows):
    cols = [[complex(r[k], r[k + 1]) for r in rows] for k in range(1, len(rows[0]), 2)]
    return Table([r[0] for r in rows], cols)


def parasitics():
    """Wiring R and C of the extracted filter, by the names klt pex writes."""
    out = {}
    for line in g.EXTRACTED.read_text().splitlines():
        m = re.match(r"^([RC]\S+) \S+ \S+ ([0-9.e+-]+)$", line)
        if m:
            out[m.group(1)] = float(m.group(2))
    return out


class Data:
    def __init__(self, out):
        self.out = out
        self.par = parasitics()
        self.fvco, self.icp, self.ycp, self.lf, self.mc = {}, {}, {}, {}, {}
        for temp in g.TEMPS:
            t = tname(temp)
            for mos in g.MOS:
                for res in g.RES:
                    for r in self.echo(f"vco_{mos}_{res}_{t}", "RESULT"):
                        self.fvco[mos, res, temp, r[0], float(r[1])] = (
                            1.0 / float(r[2]) if len(r) > 2 else None)
                for r in self.echo(f"cp_{mos}_{t}", "ICP"):
                    self.icp[mos, temp, float(r[0]), float(r[1]), r[2]] = abs(float(r[3]))
                self._ycp(mos, temp, t)
                for kind in ("CAP", "LEAK"):
                    for r in self.echo(f"mc_{mos}_{t}", kind):
                        self.mc[kind, mos, temp, r[0], float(r[1])] = float(r[2])
            for res in g.RES:
                unit = out / f"lf_{res}_{t}"
                yr = complex_table(g.read_cols(unit / "yr.dat"))
                yc = complex_table(g.read_cols(unit / "yc.dat"))
                self.lf[res, temp] = (yr, yc)

    def echo(self, unit, tag):
        text = (self.out / unit / "stdout.bin").read_text(errors="replace")
        rows = [line.split()[1:] for line in text.splitlines() if line.startswith(tag + " ")]
        if not rows:
            raise SystemExit(f"{unit}: no {tag} lines -- unit did not run")
        return rows

    def _ycp(self, mos, temp, t):
        rows = g.read_cols(self.out / f"cp_{mos}_{t}" / "ycp.dat")
        keys = [(code, iv) for code in g.TRIMS_UA for iv in g.INTERVALS]
        n = len(rows) // len(keys)
        if n * len(keys) != len(rows):
            raise SystemExit(f"cp_{mos}_{t}: {len(rows)} admittance rows")
        for i, (code, iv) in enumerate(keys):
            block = rows[i * n:(i + 1) * n]
            # ngspice i(Vout) flows out of the DUT node, hence the sign.
            self.ycp[mos, temp, code, iv] = Table(
                [r[0] for r in block], [[-complex(r[1], r[2]) for r in block]])

    def kvco(self, mos, res, temp, band, interval):
        """(Kvco Hz/V, mid-interval fvco Hz), or None if the ring did not run."""
        v0, v1 = g.INTERVALS[interval]
        f0 = self.fvco.get((mos, res, temp, band, v0))
        f1 = self.fvco.get((mos, res, temp, band, v1))
        if f0 is None or f1 is None:
            return None
        return (f1 - f0) / (v1 - v0), 0.5 * (f0 + f1)

    def filter_z(self, res, temp, f, k1=1.0, k2=1.0, kp=1.0, ycp=0j, c1=None):
        """Impedance seen by the pump. k1/k2 scale the two capacitors, kp the
        wiring capacitance; c1 replaces the large capacitor by an ideal value."""
        p = self.par
        yr, yc = self.lf[res, temp]
        y11, y12, y21, y22 = yr.at(f)
        yc1, yc2 = yc.at(f)
        jw = 1j * TWO_PI * f
        if c1 is not None:
            yc1 = jw * c1
        det = y11 * y22 - y12 * y21
        z11 = y22 / det + p["RVCTRL_t1"]
        z22 = y11 / det + p["RNZ_t1"]
        z12, z21 = -y12 / det, -y21 / det
        det = z11 * z22 - z12 * z21
        a, b, c, d = z22 / det, -z12 / det, -z21 / det, z11 / det
        b1 = 1.0 / (p["RNZ_t0"] + p["RVSS_t0"] + 1.0 / (k1 * yc1))
        b2 = 1.0 / (p["RVCTRL_t0"] + p["RVSS_t1"] + 1.0 / (k2 * yc2))
        a += b2 + jw * kp * (p["CVCTRL"] + p["Ccc_VCTRL_VSS"]) + ycp
        d += b1 + jw * kp * p["CNZ"]
        return d / (a * d - b * c)

    def check_composition(self):
        """Worst relative |Z| error against full ngspice, over all lf units."""
        worst = 0.0
        for (res, temp) in self.lf:
            rows = g.read_cols(self.out / f"lf_{res}_{tname(temp)}" / "z.dat")
            for r in rows:
                for col, k in ((1, (1.0, 1.0)), (3, (0.8, 1.2))):
                    ref = complex(r[col], r[col + 1])
                    got = self.filter_z(res, temp, r[0], *k)
                    worst = max(worst, abs(got - ref) / abs(ref))
        return worst


class Loop:
    """One PVT point and setting; capacitor scaling is chosen per call."""

    def __init__(self, data, mos, res, temp, interval, code, icp, kvco, n):
        self.data, self.res, self.temp = data, res, temp
        self.ycp = data.ycp[mos, temp, code, interval]
        self.gain = icp * kvco / n

    def t(self, f, k=(1.0, 1.0, 1.0), c1=None):
        z = self.data.filter_z(self.res, self.temp, f, *k,
                               ycp=self.ycp.at(f)[0], c1=c1)
        return self.gain * z / (1j * TWO_PI * f)

    def margins(self, k=(1.0, 1.0, 1.0), c1=None):
        """(unity-gain frequency Hz, phase margin deg), continuous time."""
        lo, hi = math.log(2e3), math.log(8e7)
        if not (abs(self.t(2e3, k, c1)) > 1.0 > abs(self.t(8e7, k, c1))):
            raise ValueError("no unity-gain crossing between 2 kHz and 80 MHz")
        for _ in range(22):
            mid = 0.5 * (lo + hi)
            if abs(self.t(math.exp(mid), k, c1)) > 1.0:
                lo = mid
            else:
                hi = mid
        fc = math.exp(0.5 * (lo + hi))
        return fc, 180.0 + math.degrees(cmath.phase(self.t(fc, k, c1)))

    def sampled(self, f, fref, k=(1.0, 1.0, 1.0), c1=None):
        """Impulse-invariant open loop: aliases of T summed (narrow pump pulses)."""
        total = self.t(f, k, c1)
        m = 1
        while m <= 12 and m * fref + f < 9e7:
            total += self.t(m * fref + f, k, c1) + self.t(m * fref - f, k, c1).conjugate()
            m += 1
        return total

    def sampled_margins(self, fref, k=(1.0, 1.0, 1.0), c1=None):
        lo, hi = math.log(2e3), math.log(0.499 * fref)
        if abs(self.sampled(math.exp(hi), fref, k, c1)) > 1.0:
            return None, None
        for _ in range(16):
            mid = 0.5 * (lo + hi)
            if abs(self.sampled(math.exp(mid), fref, k, c1)) > 1.0:
                lo = mid
            else:
                hi = mid
        fc = math.exp(0.5 * (lo + hi))
        return fc, 180.0 + math.degrees(cmath.phase(self.sampled(fc, fref, k, c1)))
