"""Heat capture on the air side: contained aisles and CRAH coils.

Boundary: room air loop between server outlets and the CRAH chilled-water
coil. Ports: IT heat [W] in; CRAH fan electricity [W] in; coil duty [W]
out to chilled water; coil water flow and temperatures.

Options
  AS0  ideal capture: all IT heat plus CRAH fan heat reaches the chilled
       water; fan power is a fixed fraction of IT power (capture_fixed_fan)
  AS1  v6 reference: aisle mixing with recirculation/bypass, cubic CRAH fan,
       counterflow epsilon-NTU dry coil with valve control and saturation
       (aisle, air_side; moved unchanged from dc_plant.py)
"""
from __future__ import annotations

import math

from rod.core.numerics import Infeasible, _finite_search, _root
from rod.core.properties import CA, CW
from rod.components.it_load import it_map


def capture_fixed_fan(q_it, fan_fraction):
    """AS0: CRAH fan power = fan_fraction * IT heat; coil duty = IT heat + fan heat."""
    if not (q_it >= 0 and 0 <= fan_fraction < 1):
        raise ValueError("invalid IT heat or fan fraction")
    p_fan = fan_fraction * q_it
    return dict(p_fan=p_fan, q_coil=q_it + p_fan)


# ------------------------------------------------------------- v6 reference (AS1)
def aisle(p0, tsa, ratio, t_solid, P):
    """Ideal contained aisle; recirculation (ratio < 1) solved with IT feedback."""
    if ratio >= 1.0:
        tin = tsa
    else:
        k = (1.0 - ratio) / ratio

        def gap(t):
            pit, mit = it_map(p0, t, P)
            return t - tsa - k * pit / (mit * CA)

        tin = _root(gap, max(tsa,P.t_in_min), P.t_in_max, "aisle recirculation inlet")
    if not P.t_in_min<=tin<=P.t_in_max:
        raise Infeasible("IT inlet outside synthetic curve domain")
    pit, mit = it_map(p0, tin, P)
    ma = ratio * mit
    rec, byp = max(mit - ma, 0.0), max(ma - mit, 0.0)
    tex = tin + pit / (mit * CA)
    tra = ((mit - rec) * tex + byp * tsa) / ma
    q_solid = 0.0
    if t_solid is not None and P.g_solid > 0.0:
        q_solid = -math.expm1(-P.g_solid / (ma * CA)) * ma * CA * (tra - t_solid)
    pfa = P.p_fan_ref * (ma / P.m_a_ref) ** 3
    tci = tra + (pfa - q_solid) / (ma * CA)
    return dict(tsa=tsa, tin=tin, pit=pit, mit=mit, ma=ma, rec=rec, byp=byp, tex=tex,
                tra=tra, q_solid=q_solid, pfa=pfa, tci=tci)


def eps_counterflow(ua, c1, c2):
    cmin, cmax = (c1, c2) if c1 <= c2 else (c2, c1)
    ntu, cr = ua / cmin, cmin / cmax
    if abs(1.0 - cr) < 1e-9:
        return ntu / (1.0 + ntu)
    x = ntu * (1.0 - cr)
    return -math.expm1(-x) / (1.0 - cr * math.exp(-x))


def coil_ua(ma, mw, P):
    return P.ua_coil / (P.ua_air_share * (ma / P.m_a_ref) ** (-P.n_air)
                        + (1.0 - P.ua_air_share) * (mw / P.m_w_ref) ** (-P.n_water))


def coil_duty(ma, mw, tci, tw_in, P):
    if mw <= 0.0 or tci <= tw_in:
        return 0.0
    ca, cw = ma * CA, mw * CW
    return eps_counterflow(coil_ua(ma, mw, P), ca, cw) * min(ca, cw) * (tci - tw_in)


def air_side(p0, tsa_set, ratio, tw_in, t_solid, P):
    """Aisles + CRAH valve holding supply air; saturates at full valve opening."""
    def duty_max(a):
        return coil_duty(a["ma"], P.m_coil_max, a["tci"], tw_in, P)

    a = aisle(p0, tsa_set, ratio, t_solid, P)
    q_req = a["ma"] * CA * (a["tci"] - tsa_set)
    if q_req <= 0.0:
        raise Infeasible("air side: off/heating branch not modeled")
    if duty_max(a) >= q_req:
        mw = _root(lambda m: coil_duty(a["ma"], m, a["tci"], tw_in, P) - q_req,
                   P.m_coil_min, P.m_coil_max, "CRAH valve")
        return dict(a, mw=mw, qcoil=q_req, air_saturated=False)

    def gap(t):
        b = aisle(p0, t, ratio, t_solid, P)
        return t - (b["tci"] - duty_max(b) / (b["ma"] * CA))

    t = _finite_search(gap, tsa_set, P.t_in_max, "CRAH valve fully open", residual_tol=1e-8)
    b = aisle(p0, t, ratio, t_solid, P)
    return dict(b, mw=P.m_coil_max, qcoil=duty_max(b), air_saturated=True)
