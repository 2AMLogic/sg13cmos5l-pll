"""Known cases for the period-jitter method (issue #8, DR-003). No PDK.

Every expected value and agreement limit is defined here, from closed forms,
and was committed before the first recorded run.

Noise source convention: ngspice ``trnoise(NA NT 0 0)`` draws one Gaussian of
rms NA every NT and joins the draws linearly. Its one-sided density well below
1/NT is S = 2 NA^2 NT, so for a wanted density S: NA = sqrt(S / (2 NT)).
"""
import math

NT = 0.1e-9          # noise sample interval, s
T0 = 10e-9           # nominal oscillator period, s
C = 1e-12            # oscillator capacitor, F
SWING = 1.0          # triangle swing, V
I0 = 2 * C * SWING / T0          # 200 uA
NPER = 2000          # periods analysed
SKIP = 5             # start-up periods dropped
TSTOP = (NPER + SKIP + 3) * T0

# K1: white current noise sized for a period jitter of 0.5 % rms.
S_I = 2 * (0.005 * T0 * I0) ** 2 / T0        # from sigma^2 = S T / (2 I0^2)
# K3: 1 % sinusoidal current ripple at f0/16 (stands for supply pushing).
RIPPLE_A = 0.01
FM = 1 / (16 * T0)


# The latch flips slightly inside the nominal thresholds, so the oscillator
# cases take T, the measured noise-off (K4) period, in their closed forms.
def sigma_white(t):                     # K1
    return math.sqrt(S_I * t / 2) / I0


def sigma_cyclo(t):                     # K2: S_I charging, S_I/4 discharging
    return sigma_white(t) * math.sqrt((1 + 0.25) / 2)


def sigma_ripple(t):                    # K3
    x = math.pi * FM * t
    return RIPPLE_A * t * (math.sin(x) / x) / math.sqrt(2)


SIGMA_PHASE = 0.005 * T0                # K5 free running (integrator, exact T0)
# K5: first-order locked loop, unity-gain at wc with wc*T0 = 1.
WCT = 1.0
RATIO_LOCKED = math.sqrt((1 - math.exp(-WCT)) / WCT)
# K0: calibration chain on an RC, noise variance kT/C.
KB, TEMP_K, R0, C0 = 1.380649e-23, 300.15, 10e3, 1e-12
VRMS_KTC = math.sqrt(KB * TEMP_K / C0)

SEED = 8101


def _na(density):
    return math.sqrt(density / (2 * NT))


def _tran(node, tstop=TSTOP):
    return (f".control\nsetseed {SEED}\nset filetype=binary\n"
            f"save v({node})\ntran {NT:g} {tstop:g} 0 {NT:g} uic\n"
            f"write out.raw v({node})\nquit\n.endc\n.end\n")


def relaxation(title, noise=0.0, noise_low=1.0, ripple=0.0):
    """Hysteretic triangle oscillator. noise: A^2/Hz while charging.

    The state st is a continuous regenerative latch, not an SW element: the
    event switch left a 4 ps noise-off floor, above the K4 limit (DR-003)."""
    gain = f"(v(st) > 0.5 ? 1 : {noise_low:g})"
    return f"""* {title}
Cs st 0 1p ic=1
Bs 0 st i = 1p/20p * (0.5+0.5*tanh(200*(v(st) - v(x))) - v(st))
Cx x 0 {C:g} ic=0.5
Bosc 0 x i = {I0:.9g} * (1 + {ripple:g}*sin(2*pi*{FM:.9g}*time)) * tanh(20*(v(st)-0.5))
Vn n 0 dc 0 trnoise({_na(noise):.9g} {NT:g} 0 0)
Bn 0 x i = v(n) * {gain}
.options reltol=1e-6
""" + _tran("x")


def phase_loop(title, wct):
    """Phase integrator in cycles; wct = 0 is free running."""
    f0 = 1 / T0
    # white noise on the frequency, density S_f: sigma_T = sqrt(S_f T0/2)/f0
    s_f = 2 * (SIGMA_PHASE * f0) ** 2 / T0
    return f"""* {title}
Cp ph 0 1 ic=0.5
Bf 0 ph i = {f0:.9g} - {wct / T0:.9g} * (v(ph) - 0.5 - {f0:.9g}*time)
Vn n 0 dc 0 trnoise({_na(s_f):.9g} {NT:g} 0 0)
Bn 0 ph i = v(n)
.options reltol=1e-6
""" + _tran("ph")


def rc(title):
    s_i = 4 * KB * TEMP_K / R0
    return f"""* {title}
R1 out 0 {R0:g} noisy=0
C1 out 0 {C0:g} ic=0
In 0 out dc 0 trnoise({_na(s_i):.9g} {NT:g} 0 0)
""" + _tran("out", 40e-6)


def rc_noise():
    return f"""* K0 small-signal reference: same RC, resistor noise from .noise
R1 out 0 {R0:g}
C1 out 0 {C0:g}
I1 0 out dc 0 ac 1
.temp 27
.control
noise v(out) I1 dec 100 1 1e12
setplot noise2
print onoise_total
quit
.endc
.end
"""


DECKS = {
    "k0-noise": rc_noise(),
    "k0-tran": rc("K0 injected density 4kT/R on a noiseless RC"),
    "k1-white": relaxation("K1 stationary white", noise=S_I),
    "k2-cyclo": relaxation("K2 cyclostationary truth", noise=S_I, noise_low=0.5),
    "k3-ripple": relaxation("K3 ripple only", ripple=RIPPLE_A),
    "k4-off": relaxation("K4 noise-off control"),
    "k5-free": phase_loop("K5 free running", 0.0),
    "k5-locked": phase_loop("K5 first-order lock", WCT),
    "k6-both": relaxation("K6 white plus ripple", noise=S_I, ripple=RIPPLE_A),
}
