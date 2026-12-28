#!/usr/bin/env python3
"""Run the known cases through `klt sim` and grade them. One command:

    python3 sim/jitter-method-known-case/testbench/run.py OUTDIR

OUTDIR must be new or empty. The backend is klt's default ($KLT_SIM_BACKEND,
or local); extra arguments are passed to `klt sim` (e.g. --backend local).
`--grade OUTDIR` re-grades an existing run. Exit 0 only if every check passes.
"""
import array
import json
import math
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cases as k  # noqa: E402


def read_raw(path):
    """Binary ngspice rawfile with real data -> (time, value) lists."""
    blob = path.read_bytes()
    head, _, body = blob.partition(b"Binary:\n")
    fields = dict(line.split(":", 1) for line in head.decode().splitlines()
                  if ":" in line and not line.startswith("\t"))
    nvar, npt = int(fields["No. Variables"]), int(fields["No. Points"])
    data = array.array("d")
    data.frombytes(body[: 8 * nvar * npt])
    return data[0::nvar], data[1::nvar]


def rising_crossings(t, v, level):
    out = []
    for i in range(1, len(v)):
        if v[i - 1] < level <= v[i]:
            out.append(t[i - 1] + (t[i] - t[i - 1]) * (level - v[i - 1]) / (v[i] - v[i - 1]))
    return out


def phase_crossings(t, ph):
    """Times at which the unwrapped phase passes each integer cycle."""
    out, level = [], 1.0
    for i in range(1, len(ph)):
        while ph[i - 1] < level <= ph[i]:
            out.append(t[i - 1] + (t[i] - t[i - 1]) * (level - ph[i - 1]) / (ph[i] - ph[i - 1]))
            level += 1.0
    return out


def period_stats(edges):
    p = [b - a for a, b in zip(edges, edges[1:])][k.SKIP: k.SKIP + k.NPER]
    if len(p) < k.NPER:
        raise ValueError(f"only {len(p)} periods, need {k.NPER}")
    mean = sum(p) / len(p)
    return mean, math.sqrt(sum((x - mean) ** 2 for x in p) / (len(p) - 1))


def measure(outdir):
    m = {}
    log = (outdir / "k0-noise" / "stdout.bin").read_text(errors="replace")
    m["k0_noise_vrms"] = float(log.split("onoise_total =")[1].split()[0])
    t, v = read_raw(outdir / "k0-tran" / "out.raw")
    # time-weighted second moment after 20 time constants
    acc = span = 0.0
    for i in range(1, len(t)):
        if t[i - 1] >= 20 * k.R0 * k.C0:
            dt = t[i] - t[i - 1]
            a, b = v[i - 1], v[i]
            acc += dt * (a * a + a * b + b * b) / 3
            span += dt
    m["k0_tran_vrms"] = math.sqrt(acc / span)
    for name in ("k1-white", "k2-cyclo", "k3-ripple", "k4-off", "k6-both"):
        mean, sigma = period_stats(rising_crossings(*read_raw(outdir / name / "out.raw"), 0.5))
        m[name] = {"mean_period_s": mean, "sigma_s": sigma}
    for name in ("k5-free", "k5-locked"):
        mean, sigma = period_stats(phase_crossings(*read_raw(outdir / name / "out.raw")))
        m[name] = {"mean_period_s": mean, "sigma_s": sigma}
    return m


def grade(m):
    """(check, measured, expected, relative limit or None, passed)."""
    rows = []

    def near(name, got, want, lim):
        rows.append((name, got, want, lim, abs(got / want - 1) <= lim))

    near("K0 .noise integral vs kT/C [V]", m["k0_noise_vrms"], k.VRMS_KTC, 0.01)
    near("K0 injected transient vs kT/C [V]", m["k0_tran_vrms"], k.VRMS_KTC, 0.06)
    s = {n: m[n]["sigma_s"] for n in m if n.startswith("k") and isinstance(m[n], dict)}
    t = m["k4-off"]["mean_period_s"]
    near("noise-off period vs nominal [s]", t, k.T0, 0.03)
    near("K1 white sigma_T [s]", s["k1-white"], k.sigma_white(t), 0.06)
    near("K2 cyclostationary sigma_T [s]", s["k2-cyclo"], k.sigma_cyclo(t), 0.06)
    rows.append(("K2 stationary-at-max (K1) bounds cyclostationary (K2) [s]",
                 s["k1-white"], s["k2-cyclo"], None, s["k1-white"] >= s["k2-cyclo"]))
    near("K3 ripple sigma_T [s]", s["k3-ripple"], k.sigma_ripple(t), 0.01)
    rows.append(("K4 noise-off sigma_T below 5 % of K1 [s]", s["k4-off"],
                 0.05 * s["k1-white"], None, s["k4-off"] < 0.05 * s["k1-white"]))
    near("K5 locked/free sigma_T ratio", s["k5-locked"] / s["k5-free"], k.RATIO_LOCKED, 0.06)
    near("K5 free sigma_T [s]", s["k5-free"], k.SIGMA_PHASE, 0.06)
    near("K6 white+ripple sigma_T [s]", s["k6-both"],
         math.hypot(k.sigma_white(t), k.sigma_ripple(t)), 0.05)
    # A run with no injected noise is a failure, never a low-jitter result.
    for n in ("k1-white", "k2-cyclo", "k6-both"):
        rows.append((f"{n}: noise was injected (> 10x noise-off) [s]", s[n],
                     10 * s["k4-off"], None, s[n] > 10 * s["k4-off"]))
    return rows


def simulate(outdir, extra):
    outdir.mkdir(parents=True, exist_ok=True)
    if any(outdir.iterdir()):
        sys.exit(f"{outdir} is not empty")
    decks = outdir / "decks"
    decks.mkdir()
    for name, text in k.DECKS.items():
        (decks / f"{name}.spice").write_text(text)
    request = {"decks": [{"id": n, "deck": f"decks/{n}.spice", "timeout_s": 600,
                          "outputs": [] if n == "k0-noise" else ["out.raw"]}
                         for n in k.DECKS],
               "options": {"max_workers": 2}}
    (outdir / "request.json").write_text(json.dumps(request, indent=1))
    cmd = ["klt", "sim", str(outdir / "request.json"), "-o", str(outdir / "units"),
           "--format", "json", *extra]
    run = subprocess.run(cmd, capture_output=True, text=True)
    (outdir / "report.json").write_text(run.stdout)
    if run.returncode != 0:
        sys.exit(f"klt sim exit {run.returncode}\n{run.stdout[-3000:]}\n{run.stderr[-3000:]}")


def main(argv):
    regrade = argv[:1] == ["--grade"]
    if regrade:
        argv = argv[1:]
    if not argv:
        sys.exit(__doc__)
    outdir = pathlib.Path(argv[0]).resolve()
    if not regrade:
        simulate(outdir, argv[1:])
    units = outdir / "units"
    m = measure(units)
    rows = grade(m)
    for name, got, want, lim, ok in rows:
        rel = f"{got / want - 1:+.2%} (limit {lim:.0%})" if lim else ""
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {got:.5g} vs {want:.5g} {rel}")
    (outdir / "results.json").write_text(json.dumps(
        {"measured": m, "checks": [dict(zip(("check", "measured", "expected", "rel_limit", "pass"), r))
                                   for r in rows]}, indent=1))
    return 0 if all(r[-1] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
