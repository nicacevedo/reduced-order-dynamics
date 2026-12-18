"""Resource accounting kept outside the physical plant.

site_water        withdrawal, consumption and discharge from plant flows
upstream_water    electricity-attributed water (average factors: attribution,
                  not the causal effect of a load change)
net_water_change  on-site change plus upstream change, with break-even
                  grid intensities (deck mini report Q8 / proposal section 27)
decompose         model-vs-reference outcome difference split into physical
                  prediction discrepancy and decision-induced difference, in
                  both orders (the split is order dependent)
"""
from __future__ import annotations


def site_water(evaporation, drift, blowdown):
    """Volumes or rates; makeup is withdrawal at steady level."""
    makeup = evaporation + drift + blowdown
    return dict(withdrawal=makeup, consumption=evaporation + drift, discharge=blowdown)


def upstream_water(energy_kWh, factor_L_per_kWh):
    """Attributed upstream water [m3] for energy [kWh] at an average factor."""
    return energy_kWh * factor_L_per_kWh / 1000.0


def net_water_change(delta_energy_kWh, evaporation_avoided_m3, coc,
                     grid_consumption_L_per_kWh, grid_withdrawal_L_per_kWh):
    """Net change [m3] when evaporation_avoided_m3 of on-site evaporation is saved
    at the cost of delta_energy_kWh more electricity (fixed cycles, liquid losses
    returned, constant grid factors)."""
    site_cons = -evaporation_avoided_m3
    site_wd = -evaporation_avoided_m3 * coc / (coc - 1.0)
    up_cons = upstream_water(delta_energy_kWh, grid_consumption_L_per_kWh)
    up_wd = upstream_water(delta_energy_kWh, grid_withdrawal_L_per_kWh)
    out = dict(site_consumption=site_cons, site_withdrawal=site_wd,
               upstream_consumption=up_cons, upstream_withdrawal=up_wd,
               net_consumption=site_cons + up_cons, net_withdrawal=site_wd + up_wd)
    if delta_energy_kWh > 0:
        out["breakeven_consumption_L_per_kWh"] = 1000.0 * evaporation_avoided_m3 / delta_energy_kWh
        out["breakeven_withdrawal_L_per_kWh"] = 1000.0 * (-site_wd) / delta_energy_kWh
    return out


def decompose(y_m_um, y_r_um, y_r_ur, y_m_ur=None):
    """Y_m(u_m) - Y_r(u_r) = [Y_m(u_m) - Y_r(u_m)] + [Y_r(u_m) - Y_r(u_r)]  (order A);
    with Y_m(u_r): = [Y_m(u_m) - Y_m(u_r)] + [Y_m(u_r) - Y_r(u_r)]       (order B).
    Order A: physical discrepancy at the model's plan + decision-induced
    difference judged by the reference. Both orders and their mean are returned
    when Y_m(u_r) is given."""
    total = y_m_um - y_r_ur
    out = dict(total=total, physical_A=y_m_um - y_r_um, decision_A=y_r_um - y_r_ur)
    if y_m_ur is not None:
        out.update(decision_B=y_m_um - y_m_ur, physical_B=y_m_ur - y_r_ur)
        out["physical_mean"] = 0.5 * (out["physical_A"] + out["physical_B"])
        out["decision_mean"] = 0.5 * (out["decision_A"] + out["decision_B"])
    return out
