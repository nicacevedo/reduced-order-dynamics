"""Chilled-water distribution: coil flow, minimum-flow bypass, CHW pump, return mixing.

Boundary: CHW loop between chiller evaporators and CRAH coils (algebraic
headers unless the simulator retains them). Ports: coil flow and outlet
temperature in; evaporator flow and entering temperature out; pump
electricity in (a fraction heat_frac of it heats the water after the coil).

Options
  CHW0  flow from a design temperature rise; pump power from fixed head and
        efficiency (chw_fixed)
  CHW1  v6 reference: quadratic system curve, optional installed bypass
        (chw_distribution, return_mix; moved unchanged from dc_plant.py)
"""
from __future__ import annotations

from rod.core.properties import CW, RHO
from rod.components.pumps import pump_fixed


def chw_fixed(q_coil, t_supply, dt_design, head_pa, eta, heat_frac):
    """CHW0: m = Q / (cp dT_design); pump heat added to the return."""
    if not (q_coil >= 0 and dt_design > 0):
        raise ValueError("invalid coil duty or design temperature rise")
    m = q_coil / (CW * dt_design)
    pump = pump_fixed(m, head_pa, eta, heat_frac)
    t_return = t_supply + (q_coil + pump["q_heat"]) / (m * CW) if m > 0 else t_supply
    return dict(m=m, t_return=t_return, p_pump=pump["p"], q_pump_heat=pump["q_heat"])


# ------------------------------------------------------------- v6 reference (CHW1)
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
