"""IT electrical load and heat release.

Boundary: IT equipment in the white space. Ports: electrical input [W];
heat to the room air [W] (all IT electricity becomes heat); server airflow
[kg/s] (IT-thermal only). Utilization and useful-work rate are interface
fields from the start; no option models them yet.

Options
  IT-input    prescribed or metered electrical demand (it_input)
  IT-thermal  synthetic load- and inlet-temperature-dependent power and
              airflow of the v6 reference plant (it_map; coefficients synthetic)
"""
from __future__ import annotations

import math


def it_input(p_it, *, utilization=None, service_rate=None):
    """IT-input: electricity is given; heat to air equals electricity."""
    if not (math.isfinite(p_it) and p_it >= 0.0):
        raise ValueError("IT power must be finite and nonnegative")
    return dict(p_it=p_it, q_it=p_it, utilization=utilization, service_rate=service_rate)


def it_map(p0, tin, P):
    """Synthetic IT electric power [W] and server airflow [kg/s] at inlet tin."""
    s = 1.0 + P.flow_slope * (tin - P.t_in_ref)
    pit = p0 * (1.0 + P.fan_share * (s ** 3 - 1.0) + P.leak_slope * (tin - P.t_in_ref))
    return pit, P.m_it_ref * (p0 / P.p_it_ref) * s
