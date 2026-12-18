"""Synthetic plant maps and instantaneous operating point for forward simulation.

Synthetic 10 MW reference plant of docs/reference_case.md, generalized with
attained-vs-commanded local-control branches and optional thermal states.
SI units; temperatures in deg C. Coefficients are synthetic, not vendor data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq, minimize_scalar
from scipy.integrate import quad

CA, CW, RHO = 1006.0, 4180.0, 1000.0   # J/(kg K), J/(kg K), kg/m3
XTOL, RTOL = 1e-12, 1e-13
def _gl(n):
    x,w=np.polynomial.legendre.leggauss(n)
    return (x+1)*.5,w*.5

_GL32, _GL64 = _gl(32), _gl(64)


class Infeasible(ValueError):
    """No admissible solution on the modeled branches (not a global certificate)."""


class NumericalFailure(RuntimeError):
    """Root search, integration or conservation-audit failure."""


def _root(f, lo, hi, name):
    """A finite bracket is a numerical requirement, not proof of uniqueness."""
    if not lo <= hi:
        raise Infeasible(f"{name}: empty search interval")
    flo,fhi=f(lo),f(hi)
    if not (math.isfinite(flo) and math.isfinite(fhi)):
        raise Infeasible(f"{name}: unsupported bracket endpoints")
    if flo==0: return lo
    if fhi==0: return hi
    if np.signbit(flo)==np.signbit(fhi):
        raise Infeasible(f"{name}: no sign change on [{lo:.6g}, {hi:.6g}]")
    try:
        return brentq(f,lo,hi,xtol=XTOL,rtol=RTOL,maxiter=100)
    except Infeasible:
        raise
    except (ValueError,RuntimeError) as exc:
        raise NumericalFailure(f"{name}: {exc}") from exc


def _finite_search(f, lo, hi, name, *, residual_tol=1e-5, samples=25):
    """Search finite supported points; no artificial penalty across invalid states.

    Fast path: endpoints. Fallback: local scan plus finite-side boundary
    refinement. Finds a supported root or reports no bracket found; not a
    global root-count, monotonicity or infeasibility proof.
    """
    if not lo <= hi:
        raise Infeasible(f"{name}: empty search interval")
    cache={}
    def probe(x):
        x=float(x)
        if x not in cache:
            try:
                y=f(x)
                cache[x]=float(y) if y is not None and math.isfinite(y) else None
            except Infeasible:
                cache[x]=None
        return cache[x]
    def finite(x):
        y=probe(x)
        if y is None:
            raise Infeasible(f"{name}: unsupported point inside bracket")
        return y
    def try_pair(a,b):
        fa,fb=probe(a),probe(b)
        if fa is not None and abs(fa)<=residual_tol: return a
        if fb is not None and abs(fb)<=residual_tol: return b
        if fa is None or fb is None or np.signbit(fa)==np.signbit(fb): return None
        try:
            x=_root(finite,a,b,name)
        except Infeasible:
            return None
        return x if abs(finite(x))<=residual_tol else None
    root=try_pair(lo,hi)
    if root is not None: return root
    # Refine a domain boundary only from its finite side. This helps with
    # tower pinches; do not feed NaN/inf or a finite sentinel to Brent.
    for bad,good in ((lo,hi),(hi,lo)):
        if probe(bad) is None and probe(good) is not None:
            original=good
            for _ in range(18):
                mid=(bad+good)*.5
                if probe(mid) is None: bad=mid
                else:
                    good=mid
                    root=try_pair(min(good,original),max(good,original))
                    if root is not None: return root
            root=try_pair(min(good,original),max(good,original))
            if root is not None: return root
    for x in np.linspace(lo,hi,samples):
        probe(x)
    xs=sorted(cache)
    for a,b in zip(xs,xs[1:]):
        root=try_pair(a,b)
        if root is not None: return root
    raise Infeasible(f"{name}: no supported root found in [{lo:.6g}, {hi:.6g}]")


@dataclass(frozen=True)
class Params:
    # IT and aisles
    p_it_ref: float = 1.0e7
    m_it_ref: float = 830.0
    t_in_ref: float = 24.0
    fan_share: float = 0.04
    leak_slope: float = 0.001
    flow_slope: float = 0.03
    t_in_min: float = 20.0
    t_in_max: float = 27.0
    # CRAH
    p_fan_ref: float = 5.0e5
    m_a_ref: float = 871.5
    m_a_min: float = 400.0
    m_a_max: float = 1100.0
    p_fan_max: float = 1.0e6
    ua_coil: float = 7.0e5
    ua_air_share: float = 0.75
    n_air: float = 0.65
    n_water: float = 0.8
    m_w_ref: float = 420.0
    m_coil_min: float = 100.0
    m_coil_max: float = 600.0
    dew_margin: float = 1.0
    # CHW distribution
    dp0_chw: float = 2.5e5
    kh_chw: float = 1.1e6
    eta_chw: float = 0.8
    heat_frac_chw: float = 0.8
    dp_max_chw: float = 7.0e5
    p_max_chw: float = 6.0e5
    chw_min_flow_bypass: bool = False  # only if explicitly installed
    # chillers (identical units)
    n_units: int = 3
    q_unit: float = 4.0e6
    cop_ref: float = 6.5
    lift_ref: float = 28.0
    plr_coef: float = 0.3
    plr_opt: float = 0.9
    approach_evap: float = 3.0
    approach_cond: float = 3.0
    plr_min: float = 0.25
    lift_min: float = 10.0
    lift_max: float = 40.0
    t_cond_out_min: float = 20.0
    t_cond_out_max: float = 42.0
    t_cond_in_min: float = 20.0
    m_evap_min_unit: float = 100.0
    m_evap_max_unit: float = 220.0
    min_on_s: float = 1800.0  # illustrative commitment assumptions
    min_off_s: float = 900.0
    # CW loop and tower
    dp_cw: float = 2.0e5
    eta_cw: float = 0.8
    heat_frac_cw: float = 0.8
    p_max_cw: float = 2.0e5
    m_cw_unit_min: float = 150.0
    m_cw_unit_max: float = 250.0
    ka_ref: float = 1800.0
    ka_speed_exp: float = 0.8
    ka_flow_exp: float = 0.2
    m_cw_ref: float = 600.0
    tower_m_min: float = 150.0   # supported tower water flow [kg/s]
    tower_m_max: float = 600.0
    m_da_ref: float = 800.0
    p_tower_fan_ref: float = 1.5e5
    s_min: float = 0.2
    tower_bypass_max: float = 0.0  # positive only if explicitly installed
    drift_frac: float = 1.0e-5
    # open water circuit
    volume: float = 150.0
    c_max: float = 0.5
    b_max: float = 10.0 / 3600.0
    m_max: float = 40.0 / 3600.0
    # electrical
    a0: float = 1.0e5
    a1: float = 0.02
    a2: float = 3.0e-9
    p_aux: float = 1.0e5
    p_service_max: float = 16.0e6
    # optional retained thermal inventories (zero => algebraic)
    v_chw_supply: float = 0.0   # m3
    v_chw_return: float = 0.0
    v_cw_supply: float = 0.0    # basin + supply piping
    v_cw_return: float = 0.0
    c_solid: float = 0.0        # J/K effective room/rack solid mass
    g_solid: float = 0.0        # W/K hot-aisle air to solid conductance

    def __post_init__(self):
        for name,value in vars(self).items():
            if not isinstance(value,bool) and not math.isfinite(value):
                raise ValueError(f"nonfinite parameter: {name}")
        for a,b in ((self.v_chw_supply,self.v_chw_return),(self.v_cw_supply,self.v_cw_return)):
            if not ((a==b==0) or (a>0 and b>0)):
                raise ValueError("each header pair must be both zero or both positive")
        if self.v_cw_supply+self.v_cw_return>self.volume+1e-9:
            raise ValueError("CW thermal inventories exceed the shared open water inventory")
        if not ((self.c_solid==self.g_solid==0) or (self.c_solid>0 and self.g_solid>0)):
            raise ValueError("solid capacitance and conductance must both be positive or both zero")
        if self.volume<=0 or self.c_max<=0 or self.b_max<0 or self.m_max<=0:
            raise ValueError("invalid water inventory or cap")
        if not (0<=self.tower_bypass_max<1 and 0<self.s_min<=1 and
                0<self.eta_chw<=1 and 0<self.eta_cw<=1 and
                0<=self.heat_frac_chw<=1 and 0<=self.heat_frac_cw<=1 and
                0<self.m_coil_min<=self.m_coil_max and self.min_on_s>=0 and self.min_off_s>=0 and
                0<self.plr_min<=1 and self.q_unit>0 and self.ka_ref>0 and self.m_da_ref>0 and
                0<self.tower_m_min<=self.tower_m_max and
                self.n_units>=1 and int(self.n_units)==self.n_units):
            raise ValueError("invalid component range")



@dataclass(frozen=True)
class Inputs:
    """Exogenous conditions held on one interval."""
    p_it: float               # W, workload reference power (service held fixed)
    tdb: float                # C, entering-air dry bulb
    twb: float                # C, entering-air wet bulb
    p_atm: float = 101325.0   # Pa
    c_makeup: float = 0.1     # kg/m3 tracer in makeup
    t_makeup: float = 20.0    # C
    t_dew_room: float = 8.0   # C


@dataclass(frozen=True)
class Commands:
    """Supervisory commands held on one interval."""
    tsa: float = 24.0               # C, CRAH supply-air setpoint
    tchws: float = 12.0             # C, chiller leaving-water setpoint
    tcws: float = 29.0              # C, CW supply setpoint
    ratio: float = 1.05             # CRAH/server airflow ratio
    n_on: int = 3                   # requested chillers on
    m_cw: float = 600.0             # kg/s
    blowdown: float = 5.0 / 3600.0  # m3/s


# ---------------------------------------------------------------- psychrometrics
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


# ------------------------------------------------------------------ IT and air
def it_map(p0, tin, P):
    """Synthetic IT electric power [W] and server airflow [kg/s] at inlet tin."""
    s = 1.0 + P.flow_slope * (tin - P.t_in_ref)
    pit = p0 * (1.0 + P.fan_share * (s ** 3 - 1.0) + P.leak_slope * (tin - P.t_in_ref))
    return pit, P.m_it_ref * (p0 / P.p_it_ref) * s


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


# ------------------------------------------------------------- CHW and chillers
def chw_distribution(air, tw_supply, n_on, P):
    """Coil outlet, minimum-evaporator-flow bypass and CHW pump (heat after coil)."""
    mc, qcoil = air["mw"], air["qcoil"]
    m_min = n_on * P.m_evap_min_unit if (P.chw_min_flow_bypass and n_on > 0) else 0.0
    mp = max(mc, m_min)
    vdot = mp / RHO
    head = P.dp0_chw + P.kh_chw * vdot ** 2
    pchw = vdot * head / P.eta_chw
    tco = tw_supply + qcoil / (mc * CW) if mc > 0.0 else tw_supply
    return dict(mc=mc, mb=mp - mc, mp=mp, tco=tco, head=head, pchw=pchw,
                hchw=P.heat_frac_chw * pchw)


def return_mix(dist, t_supply):
    """Chiller entering temperature for an algebraic return (coil + bypass + pump heat)."""
    mp = dist["mp"]
    if mp <= 0.0:
        return t_supply
    return (dist["mc"] * dist["tco"] + dist["mb"] * t_supply) / mp + dist["hchw"] / (mp * CW)


def chiller_evaporator(t_in, mp, t_set, n_on, P):
    """Leaving-water control with capacity saturation (attained vs commanded)."""
    q_avail = n_on * P.q_unit
    if n_on <= 0 or mp <= 0.0:
        return dict(q=0.0, t_out=t_in, plr=0.0, q_avail=q_avail, saturated=False)
    t_cap = t_in - q_avail / (mp * CW)
    t_out = min(t_in, max(t_set, t_cap))
    q = mp * CW * (t_in - t_out)
    return dict(q=q, t_out=t_out, plr=q / q_avail, q_avail=q_avail,
                saturated=t_cap > t_set + 1e-12)


def chiller_power(evap, t_cond_in, m_cw, P):
    """Synthetic lift map; closed form in leaving condenser temperature.

    Only the original continuously operating PLR domain is supported.
    Q_cond = Q_ch + P_ch; no invented cycling/unloading heat or power map.
    """
    q = evap["q"]
    plr = evap["plr"]
    if not P.plr_min-1e-12<=plr<=1+1e-12:
        raise Infeasible("chiller PLR outside continuous on-map; cycling/off not modeled")
    p_eff = plr
    alpha = q / (P.cop_ref * P.lift_ref) * (1.0 + P.plr_coef * (p_eff - P.plr_opt) ** 2)
    shift = P.approach_cond + P.approach_evap - evap["t_out"]
    mcp = m_cw * CW
    if mcp<=alpha or t_cond_in<P.t_cond_in_min:
        raise Infeasible("chiller condenser flow/inlet outside map")
    t_co = (t_cond_in + (q + alpha * shift) / mcp) / (1.0 - alpha / mcp)
    lift=t_co+shift
    if not (P.t_cond_out_min<=t_co<=P.t_cond_out_max and P.lift_min<=lift<=P.lift_max):
        raise Infeasible("condenser outlet/lift outside synthetic map")
    return alpha * lift, t_co, False


# ------------------------------------------------------------------------ tower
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


# ---------------------------------------------------------------- CW loop
def _cw_pump(m_cw, P):
    p = (m_cw / RHO) * P.dp_cw / P.eta_cw
    return p, P.heat_frac_cw * p


def cw_algebraic(evap, cmd, inp, P):
    """CW loop without inventory: condenser inlet equals the tower mixed outlet."""
    m = cmd.m_cw
    pcw, hcw = _cw_pump(m, P)

    def through(t_cs):
        pch, t_co, cyc = chiller_power(evap, t_cs, m, P)
        t_cwr = t_co + hcw / (m * CW)
        tw = tower_control(t_cwr, m, cmd.tcws, cmd.blowdown, inp, P)
        return dict(t_cs=t_cs, pch=pch, t_co=t_co, cycling=cyc, t_cwr=t_cwr,
                    t_tower_in=t_cwr, tower=tw, pcw=pcw, hcw=hcw)

    try:
        out=through(cmd.tcws)
        if abs(out["tower"]["t_mix"]-cmd.tcws)<1e-7: return out
    except Infeasible:
        pass
    def gap(t): return t-through(t)["tower"]["t_mix"]
    t_cs=_finite_search(gap,P.t_cond_in_min,P.t_cond_out_max,
                        "CW steady loop",residual_tol=1e-7)
    out=through(t_cs)
    if abs(out["tower"]["t_mix"]-t_cs)>1e-6:
        raise NumericalFailure("CW closure residual")
    return out


def cw_dynamic(evap, cmd, inp, P, t_supply, t_return):
    """CW loop with retained supply (basin) and return headers."""
    m = cmd.m_cw
    pcw, hcw = _cw_pump(m, P)
    pch, t_co, cyc = chiller_power(evap, t_supply, m, P)
    tw = tower_control(t_return, m, cmd.tcws, cmd.blowdown, inp, P)
    return dict(t_cs=t_supply, pch=pch, t_co=t_co, cycling=cyc, t_cwr=t_co + hcw / (m * CW),
                t_tower_in=t_return, tower=tw, pcw=pcw, hcw=hcw)


# ------------------------------------------------------------ operating point
def validate_inputs(inp,cmd,P,n):
    values=tuple(vars(inp).values())+tuple(vars(cmd).values())
    if not all(math.isfinite(v) for v in values):
        raise Infeasible("nonfinite input")
    if not (6e6<=inp.p_it<=1e7 and 15<=inp.tdb<=38 and
            10<=inp.twb<=min(30,inp.tdb) and 85000<=inp.p_atm<=110000 and
            inp.c_makeup>=0 and 0<=inp.t_makeup<=40 and 0<=inp.t_dew_room<=26 and
            20<=cmd.tsa<=26 and 10<=cmd.tchws<=16 and 20<=cmd.tcws<=34 and
            .95<=cmd.ratio<=1.2 and 150<=cmd.m_cw<=600 and 0<=cmd.blowdown<=P.b_max):
        raise Infeasible("input/command outside synthetic domain")
    if not math.isfinite(n) or n!=int(n) or not 1<=n<=P.n_units or not P.m_cw_unit_min<=cmd.m_cw/n<=P.m_cw_unit_max:
        raise Infeasible("chiller staging/CW flow outside positive-flow domain")
    w,_=inlet_air(inp.tdb,inp.twb,inp.p_atm)
    if not 0<=w<=w_sat(inp.tdb,inp.p_atm)+1e-12:
        raise Infeasible("invalid inlet psychrometric state")

def plant_point(inp, cmd, P, n=None, *, chw=None, cw=None, t_solid=None):
    """Solve one held operating point.

    chw, cw: None for an algebraic loop, or (t_supply, t_return) header states [C].
    t_solid: room solid temperature [C] or None. Concentration does not affect
    the thermal/water point in this plant.
    """
    if not math.isfinite(cmd.n_on) or cmd.n_on!=int(cmd.n_on) or not 1<=cmd.n_on<=P.n_units:
        raise Infeasible("requested staging outside positive-flow domain")
    n_req=cmd.n_on if n is None else n
    validate_inputs(inp,cmd,P,n_req)
    n=int(n_req)
    if t_solid is not None and not math.isfinite(t_solid): raise Infeasible("invalid solid state")
    if chw is not None and (not all(math.isfinite(t) for t in chw) or not 0<chw[0]<50 or not 0<chw[1]<50):
        raise Infeasible("CHW state outside liquid property domain")
    if cw is not None and (not all(math.isfinite(t) for t in cw) or not 0<cw[0]<50 or not 0<cw[1]<50):
        raise Infeasible("CW state outside liquid property domain")
    if (cmd.tchws if chw is None else chw[0])<inp.t_dew_room+P.dew_margin:
        raise Infeasible("dry coil dew-point margin; wet coil not modeled")
    if chw is None:
        t_sup = cmd.tchws
        air = air_side(inp.p_it, cmd.tsa, cmd.ratio, t_sup, t_solid, P)
        dist = chw_distribution(air, t_sup, n, P)
        t_ret = return_mix(dist, t_sup)
        evap = chiller_evaporator(t_ret, dist["mp"], cmd.tchws, n, P)
        if dist["mp"] > 0.0 and (n <= 0 or evap["saturated"]):
            raise Infeasible("chiller capacity below load at commanded algebraic CHW setpoint; "
                             "retain CHW headers to simulate the transient")
    else:
        t_sup, t_ret = chw
        air = air_side(inp.p_it, cmd.tsa, cmd.ratio, t_sup, t_solid, P)
        dist = chw_distribution(air, t_sup, n, P)
        evap = chiller_evaporator(t_ret, dist["mp"], cmd.tchws, n, P)
    if not P.m_evap_min_unit<=dist["mp"]/n<=P.m_evap_max_unit:
        raise Infeasible("evaporator flow outside continuous map; bypass only if installed")
    cwr = cw_algebraic(evap, cmd, inp, P) if cw is None else cw_dynamic(evap, cmd, inp, P, *cw)
    tw = cwr["tower"]
    pit, pfa = air["pit"], air["pfa"]
    pd = P.a0 + P.a1 * pit + P.a2 * pit ** 2
    pg = pit + pd + pfa + dist["pchw"] + cwr["pcw"] + cwr["pch"] + tw["ptf"] + P.p_aux
    f = tw["f_liq"]
    return dict(
        n_on=n, tsa=air["tsa"], tin=air["tin"], pit=pit, mit=air["mit"], ma=air["ma"],
        tex=air["tex"], tra=air["tra"], tci=air["tci"], pfa=pfa, q_solid=air["q_solid"],
        qcoil=air["qcoil"], air_saturated=air["air_saturated"],
        mc=dist["mc"], mb=dist["mb"], mp=dist["mp"], tco=dist["tco"], head=dist["head"],
        pchw=dist["pchw"], hchw=dist["hchw"],
        t_chw_supply=t_sup, t_chw_return=t_ret, qch=evap["q"], t_evap_out=evap["t_out"],
        plr=evap["plr"], chiller_saturated=evap["saturated"],
        pch=cwr["pch"], cycling=cwr["cycling"], qcond=evap["q"] + cwr["pch"],
        t_cw_supply=cwr["t_cs"], t_cond_out=cwr["t_co"], t_cwr=cwr["t_cwr"],
        t_tower_in=cwr["t_tower_in"], pcw=cwr["pcw"], hcw=cwr["hcw"], m_cw=cmd.m_cw,
        q_tower=cmd.m_cw * CW * (cwr["t_tower_in"] - tw["t_mix"]), tower=tw, ptf=tw["ptf"],
        e=tw["e"], d=tw["drift"], b=cmd.blowdown, f=f, m=tw["e"] + f, pd=pd, pg=pg)


def check_point(pt, inp, cmd, P):
    """Violated domain/safety/capacity limits and setpoint-tracking flags.

    Each entry is (name, value, limit): limit is (lo, hi) for range checks and
    the commanded value for 'track:' flags (attained differs from command).
    """
    out = []

    def rng(name, value, lo=-math.inf, hi=math.inf):
        if not (lo - 1e-9 <= value <= hi + 1e-9):
            out.append((name, value, (lo, hi)))

    rng("input:p_it", inp.p_it, 6e6, 1e7)
    rng("input:tdb", inp.tdb, 15.0, 38.0)
    rng("input:twb", inp.twb, 10.0, min(30.0, inp.tdb))
    rng("cmd:tsa", cmd.tsa, 20.0, 26.0)
    rng("cmd:tchws", cmd.tchws, 10.0, 16.0)
    rng("cmd:tcws", cmd.tcws, 20.0, 34.0)
    rng("cmd:ratio", cmd.ratio, 0.95, 1.2)
    rng("cmd:m_cw", cmd.m_cw, 150.0, 600.0)
    rng("cmd:blowdown", cmd.blowdown, 0.0, P.b_max)
    n = pt["n_on"]
    if n > 0:
        rng("cw_flow_per_unit", cmd.m_cw / n, P.m_cw_unit_min, P.m_cw_unit_max)
    rng("server_inlet", pt["tin"], P.t_in_min, P.t_in_max)
    rng("crah_airflow", pt["ma"], P.m_a_min, P.m_a_max)
    rng("crah_fan_power", pt["pfa"], hi=P.p_fan_max)
    rng("coil_dew_margin", pt["t_chw_supply"], lo=inp.t_dew_room + P.dew_margin)
    rng("chw_head", pt["head"], hi=P.dp_max_chw)
    rng("chw_pump_power", pt["pchw"], hi=P.p_max_chw)
    if n > 0 and pt["qch"] > 0.0:
        rng("chiller_plr", pt["plr"], P.plr_min, 1.0)
        rng("evap_flow_per_unit", pt["mp"] / n, P.m_evap_min_unit, P.m_evap_max_unit)
        lift = pt["t_cond_out"] + P.approach_cond - (pt["t_evap_out"] - P.approach_evap)
        rng("chiller_lift", lift, P.lift_min, P.lift_max)
        rng("cond_leaving", pt["t_cond_out"], P.t_cond_out_min, P.t_cond_out_max)
        rng("cond_entering", pt["t_cw_supply"], lo=P.t_cond_in_min)
    rng("cw_pump_power", pt["pcw"], hi=P.p_max_cw)
    tw = pt["tower"]
    rng("inlet_humidity", tw["w_in"], 0.0, w_sat(inp.tdb, inp.p_atm))
    if tw["branch"] != "off":
        rng("tower_air_outlet", tw["t_out_air"], inp.twb, pt["t_tower_in"])
        rng("evaporation", pt["e"], lo=0.0)
    rng("makeup", pt["m"], 0.0, P.m_max)
    rng("service_power", pt["pg"], hi=P.p_service_max)
    if pt["air_saturated"]:
        out.append(("track:supply_air", pt["tsa"], cmd.tsa))
    if abs(pt["t_evap_out"]-cmd.tchws)>1e-7:
        out.append(("track:evaporator_outlet", pt["t_evap_out"], cmd.tchws))
    if abs(pt["t_chw_supply"]-cmd.tchws)>1e-7:
        out.append(("track:chw_header", pt["t_chw_supply"], cmd.tchws))
    if abs(pt["t_cw_supply"]-cmd.tcws)>1e-7:
        out.append(("track:cw_header",pt["t_cw_supply"],cmd.tcws))
    if tw["branch"] in ("max_fan", "min_fan_overcool"):
        out.append((f"track:tower_{tw['branch']}", tw["t_mix"], cmd.tcws))
    return out
