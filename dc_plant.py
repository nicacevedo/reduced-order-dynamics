"""Synthetic 10 MW reference plant (spec v6): parameters, inputs and composition.

Frozen regression configuration of docs/reference_case.md. The physics lives
in rod/components (one module per subsystem); this module composes it into
the v6 operating point and keeps every v6 name importable for backward
compatibility. SI units; temperatures in deg C. Coefficients are synthetic,
not vendor data.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from rod.core.numerics import (XTOL, RTOL, _gl, _GL32, _GL64, Infeasible,  # noqa: F401
                               NumericalFailure, _root, _finite_search)
from rod.core.properties import (CA, CW, RHO, p_sat, w_sat, h_ma, h_sat, h_liq,  # noqa: F401
                                 _h_sat_vec, inlet_air)
from rod.components.it_load import it_map  # noqa: F401
from rod.components.air_side import (aisle, eps_counterflow, coil_ua, coil_duty,  # noqa: F401
                                     air_side)
from rod.components.chw_loop import chw_distribution, return_mix  # noqa: F401
from rod.components.chiller import chiller_evaporator, chiller_power  # noqa: F401
from rod.components.tower import (_pinch, _tower_eval, tower_control,  # noqa: F401
                                  tower_fixed_fan)
from rod.components.pumps import _cw_pump  # noqa: F401
from rod.components.electrical import distribution_loss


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


# ------------------------------------------- CW loop (chiller-tower coupling)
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
    pd = distribution_loss(pit, P.a0, P.a1, P.a2)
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
