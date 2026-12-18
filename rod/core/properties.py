"""Water and moist-air properties shared by every component.

One property basis for all model options, so that comparisons between
options are not differences in property formulas:
  saturation pressure  Magnus form (Alduchov-Eskridge coefficients), Pa
  moist-air enthalpy   h = 1006 t + w (2501e3 + 1860 t), J/kg dry air
  liquid water         h = 4180 t, J/kg (0 C liquid reference), rho = 1000 kg/m3
The first block is moved unchanged from dc_plant.py (spec v6).
"""
from __future__ import annotations

import math

import numpy as np

CA, CW, RHO = 1006.0, 4180.0, 1000.0   # J/(kg K), J/(kg K), kg/m3
CPV, HFG0 = 1860.0, 2501000.0          # vapour cp J/(kg K); latent heat at 0 C, J/kg
EPS = 0.62198                          # molar mass ratio water/dry air


# ---------------------------------------------------------------- unchanged (v6)
def p_sat(t):
    return 610.94 * math.exp(17.625 * t / (t + 243.04))


def w_sat(t, p):
    ps = p_sat(t)
    return 0.62198 * ps / (p - ps)


def h_ma(t, w):
    return 1006.0 * t + w * (2501000.0 + 1860.0 * t)


def h_sat(t, p):
    return h_ma(t, w_sat(t, p))


def h_liq(t):
    return CW * t


def _h_sat_vec(t, p):
    ps = 610.94 * np.exp(17.625 * t / (t + 243.04))
    w = 0.62198 * ps / (p - ps)
    return 1006.0 * t + w * (2501000.0 + 1860.0 * t)


def inlet_air(tdb, twb, p):
    """Humidity ratio and enthalpy of entering air from dry/wet bulb."""
    ws = w_sat(twb, p)
    w = (h_ma(twb, ws) - ws * h_liq(twb) - CA * tdb) / (2501000.0 + 1860.0 * tdb - h_liq(twb))
    return w, h_ma(tdb, w)


# ---------------------------------------------------------------- added
def h_fg(t):
    """Latent heat of vaporization of water [J/kg], linear fit 0-60 C."""
    return 2501.0e3 - 2370.0 * t


def p_sat_vec(t):
    return 610.94 * np.exp(17.625 * t / (t + 243.04))


def w_sat_vec(t, p):
    ps = p_sat_vec(t)
    return EPS * ps / (p - ps)


def t_from_hw(h, w):
    """Dry-bulb temperature of moist air with enthalpy h and humidity ratio w."""
    return (h - w * HFG0) / (CA + w * CPV)


def t_sat_from_h(h, p, lo=-40.0, hi=95.0):
    """Temperature of saturated air whose enthalpy is h (scalar bisection).

    The upper bracket is kept where p_sat < p/2 (far above any air state here;
    near boiling at the site pressure w_sat diverges and changes sign)."""
    while p_sat(hi) > 0.5 * p:
        hi -= 1.0
    if not h_sat(lo, p) <= h <= h_sat(hi, p):
        raise ValueError("enthalpy outside saturation table range")
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if h_sat(mid, p) < h:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def twb_from_w(tdb, w, p):
    """Thermodynamic wet bulb consistent with inlet_air for humidity ratio w."""
    if not 0.0 <= w <= w_sat(tdb, p) + 1e-12:
        raise ValueError("humidity ratio outside [0, saturation]")
    lo, hi = -40.0, tdb
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if inlet_air(tdb, mid, p)[0] > w:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def w_from_rh(tdb, rh, p):
    ps = p_sat(tdb)
    return EPS * rh * ps / (p - rh * ps)


def twb_from_rh(tdb, rh, p):
    """Wet bulb consistent with inlet_air for relative humidity rh in [0, 1]."""
    return twb_from_w(tdb, w_from_rh(tdb, rh, p), p)


def twb_from_dewpoint(tdb, tdp, p):
    return twb_from_w(tdb, w_sat(min(tdp, tdb), p), p)


def pressure_at_altitude(z_m):
    """ICAO standard-atmosphere pressure [Pa] at altitude z [m]."""
    return 101325.0 * (1 - 2.25577e-5 * z_m) ** 5.25588
