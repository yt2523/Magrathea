import math

R = 8.31446261815324
T0 = 1000.0
WH = -599.08
WS = -16.08
WV1 = -26.12
WV2 = 981.78
L1 = 2.62
L2 = -0.68

T_MIN = 750.0
T_MAX = 6000.0
P_MIN = 0.25
P_MAX = 2000.0

M_H2 = 2.01588
M_H2O = 18.01528


def parameters(T):
    """Return (WV, Lambda) for given temperature.

    WV uses the equation as printed in Table 1:
        WV = WV1 + WV2 / (T/T0)**2
    The unit-label inconsistency is documented: the coefficient WV2
    multiplies the normalized inverse temperature squared, not T**2.
    """
    if not math.isfinite(T):
        raise ValueError("T must be finite")
    if T < T_MIN or T > T_MAX:
        raise ValueError("T outside fitted domain [750, 6000] K")
    Tr = T / T0
    WV = WV1 + WV2 / (Tr * Tr)
    Lambda = L1 + L2 / Tr
    return (WV, Lambda)


def critical_pressure(T):
    """Return critical pressure for given T.

    Formula: (2*R*T - (WH - T*WS)) / WV.
    No pressure-domain clamp is applied; the returned value may lie
    outside the fitted pressure domain.
    """
    WV, _ = parameters(T)
    return (2.0 * R * T - (WH - T * WS)) / WV


def binary_x_from_Z(Z, Y=0.275):
    """Convert total water mass fraction Z to binary H2 mole fraction x.

    Helium is removed as a proxy; no ternary conclusion is implied.
    """
    if not math.isfinite(Z) or not math.isfinite(Y):
        raise ValueError("Z and Y must be finite")
    if Z < 0.0 or Z > 1.0 or Y < 0.0 or Y > 1.0:
        raise ValueError("Z and Y must be in [0, 1]")
    H2mass = (1.0 - Z) * (1.0 - Y)
    watermass = Z
    denom = H2mass / M_H2 + watermass / M_H2O
    if denom == 0.0:
        raise ValueError("zero denominator in mole fraction conversion")
    return (H2mass / M_H2) / denom


def _u_solver(a):
    """Solve u/tanh(u/2) = a for u > 0, given a > 2.

    Uses bisection on [0, a] with 120 iterations.
    Near zero the function is approximated by 2 + u^2/6 - u^4/360.
    """
    def f(u):
        if u < 1e-8:
            return 2.0 + u * u / 6.0 - u ** 4 / 360.0
        return u / math.tanh(u / 2.0)

    lo = 0.0
    hi = a
    for _ in range(120):
        mid = 0.5 * (lo + hi)
        if f(mid) < a:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def binodal(P, T):
    """Return (xlow, xhigh) for binary H2-H2O binodal, or None if no gap.

    Validates finite P, T within fitted domain.
    No clamps, no extrapolation, no temperature shortcuts, no spinodal claims.
    """
    if not math.isfinite(P) or not math.isfinite(T):
        raise ValueError("P and T must be finite")
    if T < T_MIN or T > T_MAX:
        raise ValueError("T outside fitted domain [750, 6000] K")
    if P < P_MIN or P > P_MAX:
        raise ValueError("P outside fitted domain [0.25, 2000] GPa")

    WV, Lambda = parameters(T)
    W = WH - T * WS + P * WV
    a = W / (R * T)
    if a <= 2.0:
        return None

    u = _u_solver(a)
    ylow = math.exp(-u) / (1.0 + math.exp(-u))
    yhigh = 1.0 - ylow

    def transform(y):
        return Lambda * y / (1.0 + (Lambda - 1.0) * y)

    xlow = transform(ylow)
    xhigh = transform(yhigh)
    return (xlow, xhigh)


def classify(P, T, x):
    """Classify binary H2-H2O phase state at given P, T, x.

    Returns dict with status, x, x_low, x_high, ternary_status.
    Exact endpoints are permitted, not strictly inside the gap.
    Does not judge interface equilibrium.
    """
    if not math.isfinite(x):
        raise ValueError("x must be finite")
    if x < 0.0 or x > 1.0:
        raise ValueError("x must be in [0, 1]")

    if not math.isfinite(P) or not math.isfinite(T):
        raise ValueError("P and T must be finite")
    if P <= 0.0 or T <= 0.0:
        raise ValueError("P and T must be positive")
    if T < T_MIN or T > T_MAX or P < P_MIN or P > P_MAX:
        return {
            "status": "UNKNOWN_OUTSIDE_PAPER_DOMAIN",
            "x": x,
            "x_low": None,
            "x_high": None,
            "ternary_status": "UNKNOWN_HELIUM",
        }

    gap = binodal(P, T)
    if gap is None:
        return {
            "status": "BINARY_NO_GAP",
            "x": x,
            "x_low": None,
            "x_high": None,
            "ternary_status": "UNKNOWN_HELIUM",
        }

    xlow, xhigh = gap
    if xlow < x < xhigh:
        status = "BINARY_TWO_PHASE_FAVORED"
    else:
        status = "BINARY_SINGLE_PHASE_PERMITTED"

    return {
        "status": status,
        "x": x,
        "x_low": xlow,
        "x_high": xhigh,
        "ternary_status": "UNKNOWN_HELIUM",
    }
