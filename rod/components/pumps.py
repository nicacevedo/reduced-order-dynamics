"""Pumps (and the hydraulic quantities they need).

Boundary: one pump or pump group. Ports: water mass flow [kg/s] and pressure
rise [Pa]; electricity in [W]; heat_frac of electricity enters the pumped
water (the rest is lost to the plant room).

Options
  P0  fixed head and wire-to-water efficiency (pump_fixed); the v6 CW pump
      (_cw_pump, unchanged) is this option with the reference parameters
  P1  coherent flow-head-power map (not implemented; candidate data:
      data/external/modelica_pump_curves)
"""
from __future__ import annotations

from rod.core.properties import RHO


def pump_fixed(m, head_pa, eta, heat_frac):
    if not (m >= 0 and head_pa >= 0 and 0 < eta <= 1 and 0 <= heat_frac <= 1):
        raise ValueError("invalid pump inputs")
    p = (m / RHO) * head_pa / eta
    return dict(p=p, q_heat=heat_frac * p)


def _cw_pump(m_cw, P):
    """v6 condenser-water pump (moved unchanged from dc_plant.py)."""
    p = (m_cw / RHO) * P.dp_cw / P.eta_cw
    return p, P.heat_frac_cw * p
