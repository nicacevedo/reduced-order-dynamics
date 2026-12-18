"""Wet cooling tower: heat rejection and evaporation.

Boundary: counterflow wet tower (fill + spray + rain zones lumped).
Ports: water in (T_in, m_w) and out (T_out); air in (tdb, w_in or twb, p) and
out (saturated or not); evaporation, drift and other liquid losses; fan
electricity. Duty Q = m_w cw (T_in - T_out) on the circulating flow.

All options share one property basis (rod.core.properties) and one
transfer-conductance law (merkel_conductance) so that a comparison between
options isolates the thermal and moisture closures:

  KaA = ka_ref (m_da/m_da_ref)^a (m_w/m_w_ref)^b      [kg/s]
  Merkel number Me = KaA/m_w;  air-side NTU = KaA/m_da (Braun)

Options
  WT0        prescribed thermal state (approach) and a fixed effective latent
             fraction f_L: E = f_L Q / (rho h_fg)  (wt0_*)
  WT1-sat    Merkel integral with saturated exit air; the moist-air energy
             balance fixes evaporation (v6 reference: _tower_eval,
             tower_control, tower_fixed_fan; sat_exit_evaporation)
  WT1-braun  Braun et al. (1989) effectiveness-NTU with linearized saturation
             enthalpy, Lewis number 1 and the effective-saturation-state
             moisture closure (exit air may be unsaturated) (braun_*)
  WT2-poppe  Poppe heat and mass transfer (Kloppers and Kroger 2005): Lewis
             factor (Bosnjakovic), water-flow loss by evaporation,
             supersaturated air branch (poppe_*; vectorized over points)

Plant interface (all closures): TowerRating + rate() calibrate the
conductance to one design rating; required_conductance, outlet_state,
outlet_at_airflow and tower_setpoint solve any closure the same way;
wt0_setpoint is the WT0 counterpart.

Validity: positive duty branch only (T_in > T_out > twb); no fan-off,
free-convection, freezing or plume models.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar

from rod.core.numerics import (_GL32, _GL64, RTOL, XTOL, Infeasible, NumericalFailure,
                               _finite_search)
from rod.core.properties import (CA, CPV, CW, EPS, HFG0, RHO, _h_sat_vec, h_fg, h_liq,
                                 h_sat, inlet_air, p_sat_vec, t_sat_from_h, w_sat)


def merkel_conductance(m_da, m_w, ka_ref, a, b, m_da_ref, m_w_ref):
    """Transfer conductance KaA [kg/s] (Merkel number times water flow)."""
    return ka_ref * (np.asarray(m_da) / m_da_ref) ** a * (np.asarray(m_w) / m_w_ref) ** b


# ------------------------------------------------------------------------- WT0
def wt0_outlet(twb, approach):
    """Prescribed approach: T_out = twb + approach."""
    return twb + approach


def wt0_evaporation(q, t_water, f_latent):
    """Evaporation [m3/s] for duty q [W] with effective latent fraction f_latent."""
    return f_latent * q / (RHO * h_fg(t_water))


# ------------------------------------------------- WT1-sat conditional evaporation
def sat_exit_evaporation(q, m_da, w_in, h_in, p, *, f_liq=0.0, t_makeup=20.0, t_loss=None):
    """Evaporation [m3/s] for duty q at dry-air flow m_da with saturated exit air.

    Closes m_da (h_sat(T_a) - h_in) = q + rho [(e + f) h_l(T_makeup) - f h_l(T_loss)],
    the same balance as _tower_eval; independent of the conductance law.
    """
    hl_m = h_liq(t_makeup)
    hl_loss = h_liq(t_makeup if t_loss is None else t_loss)

    def balance(t):
        e = m_da * (w_sat(t, p) - w_in) / RHO
        return m_da * (h_sat(t, p) - h_in) - q - RHO * ((e + f_liq) * hl_m - f_liq * hl_loss)

    t = brentq(balance, -10.0, 60.0, xtol=1e-12)
    e = m_da * (w_sat(t, p) - w_in) / RHO
    return dict(e=e, t_air_out=t, w_out=w_sat(t, p), f_latent=e * RHO * h_fg(t) / q if q > 0 else math.nan)


def sat_exit_required_ka(t_in, t_out, m_w, m_da, w_in, h_in, p, *, f_liq=0.0, t_makeup=20.0):
    """Merkel conductance KaA [kg/s] required for (t_in -> t_out) at dry-air flow m_da.

    Same equations as _tower_eval without its plant-domain limits: the
    saturated-exit air balance fixes the air enthalpy rise, then the Merkel
    integral over a linear air-enthalpy path. Raises Infeasible at a pinch.
    """
    q = m_w * CW * (t_in - t_out)
    r = sat_exit_evaporation(q, m_da, w_in, h_in, p, f_liq=f_liq, t_makeup=t_makeup, t_loss=t_out)
    dh = (h_sat(r["t_air_out"], p) - h_in)

    def drive(x):
        return h_sat(t_out + x * (t_in - t_out), p) - (h_in + x * dh)
    if _pinch(drive) <= 0.0:
        raise Infeasible("saturated-exit Merkel: driving potential reaches zero")
    x, w = _GL64
    d = _h_sat_vec(t_out + x * (t_in - t_out), p) - (h_in + x * dh)
    return m_da * dh * float(w @ (1.0 / d)), r


# ------------------------------------------------------------- WT1-braun
def _braun_eps(ntu, m_star):
    if abs(1.0 - m_star) < 1e-9:
        return ntu / (1.0 + ntu)
    x = math.exp(-ntu * (1.0 - m_star))
    return (1.0 - x) / (1.0 - m_star * x)


def braun_capacity(t_in, t_out, m_w, m_da, ntu, h_in, p):
    """Braun duty [W] at water temperatures (t_in, t_out) and air-side NTU."""
    cs = (h_sat(t_in, p) - h_sat(t_out, p)) / (t_in - t_out)
    m_star = m_da * cs / (m_w * CW)
    eps = _braun_eps(ntu, m_star)
    return eps * m_da * (h_sat(t_in, p) - h_in), dict(cs=cs, m_star=m_star, eps=eps)


def braun_outlet(t_in, m_w, m_da, ntu, h_in, p, t_floor):
    """Inlet-driven forward: water outlet temperature for given T_in, flows, NTU."""
    def g(t):
        return braun_capacity(t_in, t, m_w, m_da, ntu, h_in, p)[0] - m_w * CW * (t_in - t)
    lo, hi = t_floor, t_in - 1e-9
    if g(lo) > 0 or g(hi) < 0:
        raise Infeasible("Braun: no outlet root between floor and inlet")
    return brentq(g, lo, hi, xtol=1e-12)


def braun_outlet_given_duty(q, m_w, m_da, ntu, h_in, p, t_floor, t_max=70.0):
    """Load-driven forward: outlet T at duty q with T_in = T_out + q/(m_w cw)."""
    rng = q / (m_w * CW)

    def g(t):
        return braun_capacity(t + rng, t, m_w, m_da, ntu, h_in, p)[0] - q
    if g(t_floor) > 0 or g(t_max) < 0:
        raise Infeasible("Braun: duty outside capacity range")
    return brentq(g, t_floor, t_max, xtol=1e-12)


def braun_ntu_from_duty(t_in, t_out, m_w, m_da, h_in, p):
    """Air-side NTU implied by a measured duty (closed-form counterflow inversion)."""
    q = m_w * CW * (t_in - t_out)
    cs = (h_sat(t_in, p) - h_sat(t_out, p)) / (t_in - t_out)
    m_star = m_da * cs / (m_w * CW)
    eps = q / (m_da * (h_sat(t_in, p) - h_in))
    if not 0 < eps < 1 or eps * m_star >= 1:
        raise Infeasible("Braun: measured duty outside effectiveness range")
    if abs(1 - m_star) < 1e-9:
        return eps / (1 - eps)
    return math.log((1 - eps * m_star) / (1 - eps)) / (1 - m_star)


def braun_moisture(q, m_da, ntu, w_in, h_in, p):
    """Braun effective-saturation-state moisture closure for duty q [W].

    h_out = h_in + q/m_da; h_se = h_in + (h_out - h_in)/(1 - exp(-NTU));
    w_out = w_se + (w_in - w_se) exp(-NTU), capped at saturation for h_out.
    """
    h_out = h_in + q / m_da
    x = math.exp(-ntu)
    h_se = h_in + (h_out - h_in) / (1.0 - x)
    w_se = w_sat(t_sat_from_h(h_se, p), p)
    w_out = w_se + (w_in - w_se) * x
    w_cap = w_sat(t_sat_from_h(h_out, p), p)
    capped = w_out > w_cap
    w_out = min(w_out, w_cap)
    e = m_da * (w_out - w_in) / RHO
    t_a = (h_out - w_out * HFG0) / (CA + w_out * CPV)
    return dict(e=e, w_out=w_out, t_air_out=t_a, capped=capped,
                f_latent=e * RHO * h_fg(t_a) / q if q > 0 else math.nan)


# ------------------------------------------------------------- WT2-poppe
_LE0 = 0.865 ** (2.0 / 3.0)


def _lewis(ws, w):
    """Bosnjakovic Lewis factor; limit 0.865^(2/3) as ws -> w."""
    x = (ws + EPS) / (w + EPS)
    small = np.abs(x - 1.0) < 1e-9
    xs = np.where(small, 1.5, x)
    with np.errstate(invalid="ignore", divide="ignore"):   # NaN states are flagged invalid downstream
        return np.where(small, _LE0, _LE0 * (xs - 1.0) / np.log(xs))


def _air_temperature(i, w, p):
    """Air temperature and saturation humidity for (i, w); supersaturated air
    (w above saturation at the unsaturated-formula temperature) carries liquid
    mist: i = ca T + ws(T)(hfg0 + cpv T) + (w - ws(T)) cw T."""
    t = (i - w * HFG0) / (CA + w * CPV)
    ws = 0.62198 * p_sat_vec(t) / (p - p_sat_vec(t))
    sup = w > ws
    if np.any(sup):
        ts = t[sup].copy()
        ii, ww, pp = i[sup], w[sup], (p[sup] if np.ndim(p) else p)
        for _ in range(30):
            ps = p_sat_vec(ts)
            wsat = 0.62198 * ps / (pp - ps)
            dps = ps * 17.625 * 243.04 / (ts + 243.04) ** 2
            dws = 0.62198 * pp * dps / (pp - ps) ** 2
            g = CA * ts + wsat * (HFG0 + CPV * ts) + (ww - wsat) * CW * ts - ii
            dg = CA + dws * (HFG0 + CPV * ts - CW * ts) + wsat * CPV + (ww - wsat) * CW
            step = g / dg
            ts = ts - step
            if np.max(np.abs(step)) < 1e-12:
                break
        t = t.copy()
        t[sup] = ts
        ws = ws.copy()
        ps = p_sat_vec(ts)
        ws[sup] = 0.62198 * ps / (pp - ps)
    return t, ws, sup


def _poppe_rhs(tw, w, i, mw, m_da, p):
    """Derivatives d(w, i, KaA)/dT_w; returns also D (enthalpy driving potential)."""
    ps = p_sat_vec(tw)
    wsw = 0.62198 * ps / (p - ps)
    iv = HFG0 + CPV * tw
    imasw = CA * tw + wsw * iv
    t_a, wsa, sup = _air_temperature(i, w, p)
    wref = np.where(sup, wsa, w)          # vapour content driving diffusion
    le = _lewis(wsw, wref)
    d_unsat = imasw - i + (le - 1.0) * (imasw - i - (wsw - w) * iv) - (wsw - w) * CW * tw
    d_sup = (imasw - i + (le - 1.0) * (imasw - i - (wsw - wsa) * iv + (w - wsa) * CW * tw)
             + (w - wsw) * CW * tw)
    d = np.where(sup, d_sup, d_unsat)
    dw = CW * (mw / m_da) * (wsw - wref) / d
    di = CW * (mw / m_da) + CW * tw * dw          # exact energy balance of the element
    dka = mw * CW / d                              # d(KaA)/dT_w, local water flow
    return dw, di, dka, d, sup


def poppe_integrate(t_in, t_out, m_w_in, m_da, w_in, h_in, p, *, n_steps=40, iterations=4):
    """Integrate the Poppe equations from the water outlet (air inlet) to the water inlet.

    Arrays broadcast over points (scalars become length-1 arrays). Returns
    required conductance KaA [kg/s],
    outlet air state, evaporation [m3/s] and diagnostics. Water flow at the
    bottom is found by fixed point so that m_w(top) = m_w_in.
    """
    t_in, t_out, m_w_in, m_da, w_in, h_in, p = np.broadcast_arrays(
        *(np.atleast_1d(np.asarray(v, float)) for v in (t_in, t_out, m_w_in, m_da, w_in, h_in, p)))
    h = (t_in - t_out) / n_steps
    m_w_out = m_w_in.copy()
    for _ in range(iterations):
        w, i, ka = w_in.copy(), h_in.copy(), np.zeros_like(t_in)
        dmin = np.full_like(t_in, np.inf)
        any_sup = np.zeros(t_in.shape, bool)
        tw = t_out.copy()
        for _ in range(n_steps):
            def f(tw_, w_, i_):
                mw = m_w_out + m_da * (w_ - w_in)
                dw, di, dk, d, sup = _poppe_rhs(tw_, w_, i_, mw, m_da, p)
                return dw, di, dk, d, sup
            k1 = f(tw, w, i)
            k2 = f(tw + h / 2, w + h / 2 * k1[0], i + h / 2 * k1[1])
            k3 = f(tw + h / 2, w + h / 2 * k2[0], i + h / 2 * k2[1])
            k4 = f(tw + h, w + h * k3[0], i + h * k3[1])
            w = w + h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
            i = i + h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
            ka = ka + h / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2])
            for k in (k1, k2, k3, k4):
                dmin = np.minimum(dmin, k[3])
                any_sup |= k[4]
            tw = tw + h
        m_w_new = m_w_in - m_da * (w - w_in)
        change = np.max(np.abs(m_w_new - m_w_out) / m_w_in)
        m_w_out = m_w_new
        if change < 1e-12:
            break
    t_a, _, sup_out = _air_temperature(i, w, p)
    e = m_da * (w - w_in) / RHO
    q = m_w_in * CW * (t_in - t_out)
    energy_residual = m_da * (i - h_in) - (m_w_in * CW * t_in - m_w_out * CW * t_out)
    valid = np.isfinite(ka) & (dmin > 0)
    return dict(ka_required=np.where(valid, ka, np.nan), me=ka / m_w_in, w_out=w, h_out=i,
                t_air_out=t_a, e=e, m_w_out=m_w_out, q=q, f_latent=e * RHO * h_fg(t_a) / q,
                supersaturated_out=sup_out, supersaturated_any=any_sup, d_min=dmin,
                energy_residual=energy_residual, valid=valid)


def poppe_outlet(t_in, m_w_in, m_da, ka_available, w_in, h_in, p, t_floor, *,
                 n_steps=40, bisections=48):
    """Inlet-driven forward: outlet T with KaA_required(T_out) = KaA_available.

    Vectorized bisection; points without a bracket return NaN.
    """
    t_in, m_w_in, m_da, ka_available, w_in, h_in, p, t_floor = np.broadcast_arrays(
        *(np.asarray(v, float) for v in (t_in, m_w_in, m_da, ka_available, w_in, h_in, p, t_floor)))
    lo, hi = t_floor.copy(), t_in - 1e-6

    def need(t):
        r = poppe_integrate(t_in, t, m_w_in, m_da, w_in, h_in, p, n_steps=n_steps)
        return np.where(r["valid"], r["ka_required"], np.inf)

    ok = (need(lo) >= ka_available) & (need(hi) <= ka_available)
    for _ in range(bisections):
        mid = 0.5 * (lo + hi)
        big = need(mid) > ka_available       # needs more transfer than available: too cold
        lo = np.where(big, mid, lo)
        hi = np.where(big, hi, mid)
    t = np.where(ok, 0.5 * (lo + hi), np.nan)
    return t


# ------------------------------------------------- v6 reference (WT1-sat), unchanged
def _pinch(f):
    """Check endpoints and interior minimum of this synthetic smooth driving curve."""
    opt=minimize_scalar(f,bounds=(0.,1.),method="bounded",options={"xatol":1e-10})
    if not opt.success:
        raise NumericalFailure("tower pinch search failed")
    return min(f(0.),f(1.),opt.fun)


def _tower_eval(s, m_t, t_win, t_wout, t_loss, f_liq, inp, w_in, h_in, P):
    """Required minus available Merkel-type conductance [kg dry air/s].

    One dry-air flow closes the thermal map, the air energy balance (including
    makeup/discharge liquid enthalpy) and the saturated-exit moisture balance.
    Returns (None, None) for unsupported trial points.
    """
    q_w = m_t * CW * (t_win - t_wout)
    m_da = P.m_da_ref * s
    if q_w<=0 or m_da<=0 or not (P.tower_m_min<=m_t<=P.tower_m_max and P.s_min<=s<=1 and inp.twb<t_wout<t_win<50):
        return None,None
    p = inp.p_atm
    hl_m, hl_loss = h_liq(inp.t_makeup), h_liq(t_loss)

    def balance(t):
        e = m_da * (w_sat(t, p) - w_in) / RHO
        return m_da * (h_sat(t, p) - h_in) - q_w - RHO * ((e + f_liq) * hl_m - f_liq * hl_loss)

    if balance(0.001) > 0.0 or balance(49.999) < 0.0:
        return None, None
    t_out = brentq(balance, 0.001, 49.999, xtol=XTOL, rtol=RTOL)
    e = m_da * (w_sat(t_out, p) - w_in) / RHO
    q_a = m_da * (h_sat(t_out, p) - h_in)
    if q_a<=0 or e<0 or not inp.twb<=t_out<=t_win:
        return None,None
    dh = q_a / m_da

    def drive(x):
        return h_sat(t_wout + x * (t_win - t_wout), p) - (h_in + x * dh)

    pinch = _pinch(drive)
    if pinch <= 0.0:
        return None, None
    def gl(rule):
        x,w=rule
        d=_h_sat_vec(t_wout+x*(t_win-t_wout),p)-(h_in+x*dh)
        return float(w @ (1/d))
    z32,z64=gl(_GL32),gl(_GL64)
    # Retain adaptive quadrature near a pinch or if fixed-order rules disagree.
    z=quad(lambda x:1/drive(x),0,1,epsabs=1e-12,epsrel=1e-10)[0] if abs(z32-z64)>1e-9*abs(z64) else z64
    required=q_a*z
    available = P.ka_ref * s ** P.ka_speed_exp * (m_t / P.m_cw_ref) ** P.ka_flow_exp
    return required - available, dict(s=s, m_da=m_da, m_t=m_t, t_out_air=t_out, e=e, q_a=q_a,
                                      q_w=q_w, pinch=pinch, required=required,
                                      available=available)


def tower_control(t_win, m_cw, t_set, blowdown, inp, P):
    """Positive-duty fan control; optional installed bypass.

    No invented off/free-convection, cycling or zero-duty wet chemistry map.
    Actual outlet solves the same thermal/moisture equations at saturation.
    """
    w_in,h_in=inlet_air(inp.tdb,inp.twb,inp.p_atm)
    def ev(s,m_t,t_wout,t_loss):
        f=blowdown+P.drift_frac*m_t/RHO
        r,info=_tower_eval(s,m_t,t_win,t_wout,t_loss,f,inp,w_in,h_in,P)
        return r,info,f
    def pack(branch,s,m_t,t_wout,t_mix):
        r,info,f=ev(s,m_t,t_wout,t_mix)
        if info is None or r is None or abs(r)>1e-5:
            raise NumericalFailure(f"tower residual/domain check failed on {branch}")
        # Independent adaptive quadrature at the final root.
        dh=info["q_a"]/info["m_da"]
        exact=info["q_a"]*quad(lambda x:1/(h_sat(t_wout+x*(t_win-t_wout),inp.p_atm)-h_in-x*dh),
                              0,1,epsabs=1e-12,epsrel=1e-10)[0]
        if abs(exact-info["available"])>1e-5:
            raise NumericalFailure("tower final adaptive integral residual")
        return dict(info,branch=branch,bypass=1-m_t/m_cw,t_tower_out=t_wout,t_mix=t_mix,
                    f_liq=f,drift=P.drift_frac*m_t/RHO,ptf=P.p_tower_fan_ref*s**3,
                    residual=exact-info["available"],w_in=w_in,h_in=h_in)
    if not inp.twb<t_win<50:
        raise Infeasible("tower inlet outside positive sensible/evaporative duty branch")
    def r_nom(s): return ev(s,m_cw,t_set,t_set)[0]
    if inp.twb<t_set<t_win:
        try:
            speed=_finite_search(r_nom,P.s_min,1.,"tower target fan",residual_tol=1e-7)
        except Infeasible:
            speed=None
        if speed is not None: return pack("nominal",speed,m_cw,t_set,t_set)
    # Determine saturation from feasible *fixed-speed* outlet roots, not from
    # an artificial residual assigned to unsupported target temperatures.
    def outlet(speed,y):
        mt=(1-y)*m_cw
        def mix(t): return (1-y)*t+y*t_win
        def gap(t): return ev(speed,mt,t,mix(t))[0]
        t=_finite_search(gap,inp.twb+1e-5,t_win-1e-5,
                         "tower fixed-speed outlet",residual_tol=1e-7)
        return mt,t,mix(t)
    mt,tw,mix=outlet(1.,0.)
    if mix>t_set+1e-7:
        return pack("max_fan",1.,mt,tw,mix)
    # At minimum fan, excess cooling can be reduced by a physical bypass.
    mt,tw,mix=outlet(P.s_min,0.)
    if mix>t_set+1e-7:
        raise Infeasible("tower: no supported target bracket between fan limits")
    if P.tower_bypass_max>0:
        q=m_cw*CW*(t_win-t_set)
        if q>0:
            def rb(y):
                mt=(1-y)*m_cw
                t=t_win-q/(mt*CW)
                return ev(P.s_min,mt,t,t_set)[0]
            try:
                y=_finite_search(rb,0.,P.tower_bypass_max,"tower bypass",residual_tol=1e-7)
            except Infeasible:
                y=None
            if y is not None:
                mt=(1-y)*m_cw
                return pack("min_fan_bypass",P.s_min,mt,t_win-q/(mt*CW),t_set)
        mt,tw,mix=outlet(P.s_min,P.tower_bypass_max)
        if mix>t_set+1e-7:
            raise Infeasible("tower: no supported bypass root")
    return pack("min_fan_overcool",P.s_min,mt,tw,mix)


def tower_fixed_fan(t_win, m_t, s, f_liq, inp, P):
    """Prescribed airflow ratio s and tower water flow m_t: solve the actual outlet.

    Same thermal/moisture equations as tower_control (saturated exit air,
    Merkel-type conductance); used to replay measured actuator positions.
    f_liq is the non-evaporative liquid loss (blowdown + drift) [m3/s];
    the liquid-loss temperature is the outlet (basin) temperature.
    """
    if not inp.twb<t_win<50:
        raise Infeasible("tower inlet outside positive sensible/evaporative duty branch")
    w_in,h_in=inlet_air(inp.tdb,inp.twb,inp.p_atm)
    def gap(t): return _tower_eval(s,m_t,t_win,t,t,f_liq,inp,w_in,h_in,P)[0]
    t=_finite_search(gap,inp.twb+1e-5,t_win-1e-5,"tower fixed-fan outlet",residual_tol=1e-7)
    r,info=_tower_eval(s,m_t,t_win,t,t,f_liq,inp,w_in,h_in,P)
    if info is None or abs(r)>1e-7:
        raise NumericalFailure("tower fixed-fan residual/domain check failed")
    return dict(info,t_out=t,f_liq=f_liq,w_in=w_in,h_in=h_in,residual=r)


# ============================================ common closure interface (plants)
CLOSURES = ("WT1-sat", "WT1-braun", "WT2-poppe")
_BIG = 1.0e12


def required_conductance(option, t_in, t_out, m_w, m_da, w_in, h_in, p):
    """KaA [kg/s] the closure needs to cool m_w from t_in to t_out at airflow m_da.

    Returns inf where the closure cannot reach t_out (pinch, effectiveness >= 1,
    nonpositive driving potential). Evaporated water leaves at the basin
    temperature in the sat-exit balance (the same convention as Poppe).
    """
    try:
        if option == "WT1-sat":
            return sat_exit_required_ka(t_in, t_out, m_w, m_da, w_in, h_in, p, t_makeup=t_out)[0]
        if option == "WT1-braun":
            return m_da * braun_ntu_from_duty(t_in, t_out, m_w, m_da, h_in, p)
        if option == "WT2-poppe":
            r = poppe_integrate(t_in, t_out, m_w, m_da, w_in, h_in, p)
            return r["ka_required"].item() if r["valid"].item() else math.inf
    except (Infeasible, NumericalFailure, ValueError):
        return math.inf
    raise ValueError(f"unknown tower closure {option!r}")


def outlet_state(option, t_in, t_out, m_w, m_da, w_in, h_in, p):
    """Evaporation e [m3/s], outlet air T, air enthalpy rise q_air [W] at a solved point.

    q_air - Q = enthalpy carried by the evaporated water (0 in Braun's
    Merkel-type balance, e rho cw T_out in sat-exit and Poppe).
    """
    q = m_w * CW * (t_in - t_out)
    if option == "WT1-sat":
        r = sat_exit_evaporation(q, m_da, w_in, h_in, p, t_makeup=t_out, t_loss=t_out)
        e, t_a = r["e"], r["t_air_out"]
        return dict(e=e, t_air_out=t_a, w_out=r["w_out"], q_air=q + e * RHO * CW * t_out,
                    supersaturated=False, capped=False)
    if option == "WT1-braun":
        ntu = braun_ntu_from_duty(t_in, t_out, m_w, m_da, h_in, p)
        r = braun_moisture(q, m_da, ntu, w_in, h_in, p)
        return dict(e=r["e"], t_air_out=r["t_air_out"], w_out=r["w_out"], q_air=q,
                    supersaturated=False, capped=bool(r["capped"]))
    if option == "WT2-poppe":
        r = poppe_integrate(t_in, t_out, m_w, m_da, w_in, h_in, p)
        return dict(e=r["e"].item(), t_air_out=r["t_air_out"].item(), w_out=r["w_out"].item(),
                    q_air=m_da * (r["h_out"].item() - h_in),
                    supersaturated=bool(r["supersaturated_out"].item()), capped=False)
    raise ValueError(f"unknown tower closure {option!r}")


@dataclass(frozen=True)
class TowerRating:
    """Design rating that calibrates any closure: at (tdb, twb, p), duty q,
    range and L/G at full fan, the closure leaves water at twb + approach.
    Conductance law KaA = k m_da^a m_w^b (a = 0.6, b = 0.4 is Braun's
    NTU = c (m_w/m_a)^0.4 with c = k). Fan power is cubic in airflow."""
    q: float = 1.6e6
    range_k: float = 5.0
    approach: float = 4.0
    tdb: float = 35.0
    twb: float = 24.0
    l_over_g: float = 1.25
    p: float = 101325.0
    a: float = 0.6
    b: float = 0.4
    fan_power: float = 0.0
    s_min: float = 0.15

    @property
    def m_w(self):
        return self.q / (CW * self.range_k)

    @property
    def m_da(self):
        return self.m_w / self.l_over_g

    def conductance(self, k, m_da, m_w):
        return k * m_da ** self.a * m_w ** self.b


def rate(option, R: TowerRating):
    """Conductance coefficient k that makes the closure meet the rating exactly."""
    w_in, h_in = inlet_air(R.tdb, R.twb, R.p)
    t_out = R.twb + R.approach
    req = required_conductance(option, t_out + R.range_k, t_out, R.m_w, R.m_da, w_in, h_in, R.p)
    if not math.isfinite(req):
        raise Infeasible(f"{option}: rating not reachable")
    return req / (R.m_da ** R.a * R.m_w ** R.b)


def outlet_at_airflow(option, k, R: TowerRating, q, m_w, m_da, twb, w_in, h_in, p):
    """Load-driven outlet T at fixed airflow: inlet = outlet + q/(m_w cw)."""
    rng = q / (m_w * CW)
    avail = R.conductance(k, m_da, m_w)

    def g(t):
        return min(required_conductance(option, t + rng, t, m_w, m_da, w_in, h_in, p), _BIG) - avail
    lo, hi = twb + 1e-3, 60.0
    if g(hi) > 0:
        raise Infeasible(f"{option}: duty not rejected below 60 C water outlet")
    t = brentq(g, lo, hi, xtol=1e-10)
    if abs(g(t)) > 1e-6 * avail:
        raise NumericalFailure(f"{option}: outlet residual at fixed airflow")
    return t


def tower_setpoint(option, k, R: TowerRating, q, m_w, t_set, tdb, twb, p):
    """Fan holds T_out = t_set within [s_min, 1] x design airflow; otherwise the
    outlet at the fan limit (status 'limited'). Load-driven: T_in = T_out + range."""
    w_in, h_in = inlet_air(tdb, twb, p)
    rng = q / (m_w * CW)
    lo, hi = R.s_min * R.m_da, R.m_da

    def g(m):
        return min(required_conductance(option, t_set + rng, t_set, m_w, m, w_in, h_in, p), _BIG) \
            - R.conductance(k, m, m_w)
    status, note = "ok", ""
    tol = 1e-9 * R.conductance(k, hi, m_w)         # rating point sits exactly on the full-fan bound
    g_hi = g(hi) if t_set > twb else math.inf
    if g_hi > tol:
        m_da, status, note = hi, "limited", "fan at 100%: setpoint not reached"
        t_out = outlet_at_airflow(option, k, R, q, m_w, m_da, twb, w_in, h_in, p)
    elif g_hi >= -tol:
        m_da, t_out = hi, t_set
    elif g(lo) < 0:
        m_da, status, note = lo, "limited", "fan at minimum: water colder than setpoint"
        t_out = outlet_at_airflow(option, k, R, q, m_w, m_da, twb, w_in, h_in, p)
    else:
        m_da = brentq(g, lo, hi, xtol=1e-10)
        t_out = t_set
    st = outlet_state(option, t_out + rng, t_out, m_w, m_da, w_in, h_in, p)
    s = m_da / R.m_da
    return dict(st, option=option, m_da=m_da, s=s, t_out=t_out, t_in=t_out + rng, q=q, m_w=m_w,
                p_fan=R.fan_power * s ** 3, status=status, note=note, w_in=w_in, h_in=h_in,
                ka=R.conductance(k, m_da, m_w))


def wt0_setpoint(R: TowerRating, q, m_w, t_set, twb, *, approach=None, f_latent=1.0):
    """WT0: outlet = max(t_set, twb + approach); E = f_L Q/(rho h_fg(T_out));
    fan power proportional to duty (no airflow state)."""
    app = R.approach if approach is None else approach
    t_out = max(t_set, twb + app)
    status = "ok" if t_out <= t_set + 1e-12 else "limited"
    return dict(option="WT0", t_out=t_out, t_in=t_out + q / (m_w * CW), q=q, m_w=m_w,
                e=float(wt0_evaporation(q, t_out, f_latent)), p_fan=R.fan_power * min(1.0, q / R.q),
                status=status, note="" if status == "ok" else "approach floor above setpoint",
                s=math.nan, m_da=math.nan, t_air_out=math.nan, q_air=q, ka=math.nan)
