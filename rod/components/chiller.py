"""Vapour-compression chillers (evaporator control, compressor power, condenser heat).

Boundary: chiller bank. Ports: evaporator water flow and temperatures;
condenser water flow and temperatures; electricity in. Conservation:
Q_cond = Q_evap + P_comp (all compressor power is rejected to condenser water).

Options
  CH0  fixed COP and available capacity (ch0_fixed_cop)
  CH1  v6 reference synthetic lift map: P = Q (1 + c (PLR - PLR_opt)^2)
       lift / (COP_ref lift_ref), closed form in the leaving condenser
       temperature (chiller_evaporator, chiller_power; unchanged from dc_plant.py)
  CH2  equipment EIR curves (EnergyPlus Chiller:Electric:EIR / Modelica
       Buildings ElectricEIR): CAPFT and EIRFT biquadratic in (leaving CHW,
       entering condenser water), EIRFPLR quadratic in PLR. Records:
       data/external/modelica_chiller_eir_records (8 published records with
       their validity domains); unit capacity rescaled, curves normalized.
       Outside a record's domain the result is an extrapolation and is
       flagged (ch2_eir, load_eir_records)
"""
from __future__ import annotations

import ast
import csv
import math
from dataclasses import dataclass
from pathlib import Path

from rod.core.numerics import Infeasible
from rod.core.properties import CW

EIR_RECORDS = (Path(__file__).resolve().parents[2] / "data" / "external" / "modelica_chiller_eir_records"
               / "chiller_coefficients_v10.csv")


def ch0_fixed_cop(q_evap, cop, q_available):
    """CH0: P = Q/COP; capacity is a hard limit (no saturation branch)."""
    if not (q_evap >= 0 and cop > 0 and q_available > 0):
        raise ValueError("invalid chiller inputs")
    if q_evap > q_available * (1 + 1e-12):
        raise Infeasible("CH0: evaporator duty above available capacity")
    p = q_evap / cop
    return dict(p=p, q_cond=q_evap + p, plr=q_evap / q_available, cop=cop)


# ------------------------------------------------------------- v6 reference (CH1)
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


# ------------------------------------------------------------------- CH2 (EIR)
@dataclass(frozen=True)
class EIRRecord:
    record_id: str
    model: str
    q_ref: float                 # W, rated capacity of the record
    cop_ref: float
    plr_min: float
    plr_max: float
    t_evap_range: tuple          # leaving chilled water, C
    t_cond_range: tuple          # entering condenser water, C
    cap: tuple                   # CAPFT biquadratic
    eir_t: tuple                 # EIRFT biquadratic
    eir_plr: tuple               # EIRFPLR quadratic
    motor_eff: float = 1.0
    source: str = ""


def load_eir_records(path: Path = EIR_RECORDS) -> dict:
    """Published Modelica Buildings ElectricEIR records (coefficients and domains)."""
    out = {}
    with Path(path).open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            out[r["source_id"]] = EIRRecord(
                r["source_id"], r["model"], float(r["Q_ref_W"]), float(r["COP_ref"]), float(r["PLR_min"]),
                float(r["PLR_max"]), (float(r["T_evap_min_C"]), float(r["T_evap_max_C"])),
                (float(r["T_cond_min_C"]), float(r["T_cond_max_C"])), tuple(ast.literal_eval(r["cap_coeff"])),
                tuple(ast.literal_eval(r["eir_temp_coeff"])), tuple(ast.literal_eval(r["eir_plr_coeff"])),
                float(r["motor_efficiency"]), f"{r['source_url']} {r['locator']}")
    return out


def _biquad(c, x, y):
    return c[0] + c[1] * x + c[2] * x * x + c[3] * y + c[4] * y * y + c[5] * x * y


def ch2_eir(q_evap, t_chw_leaving, t_cond_entering, rec: EIRRecord, q_unit, n_units, n_on=None):
    """CH2: P = (Q_unit CAPFT / COP_ref) EIRFT EIRFPLR(PLR) per unit on, PLR = Q/(n Q_unit CAPFT).

    Staging: fewest units with PLR <= plr_max, unless n_on is held by the caller
    (a plant holds the stage while its CW supply floats). Q_cond = Q + motor_eff P.
    Returns 'limits' naming every record-domain violation (curve extrapolation)."""
    if not (q_evap >= 0 and q_unit > 0 and n_units >= 1):
        raise ValueError("invalid chiller inputs")
    capft = _biquad(rec.cap, t_chw_leaving, t_cond_entering)
    eirft = _biquad(rec.eir_t, t_chw_leaving, t_cond_entering)
    if capft <= 0 or eirft <= 0:
        raise Infeasible("CH2: curve value nonpositive (far outside record domain)")
    if n_on is None:
        n_on = max(1, math.ceil(q_evap / (q_unit * capft * rec.plr_max) - 1e-12))
    if n_on > n_units or q_evap > n_on * q_unit * capft * rec.plr_max * (1 + 1e-12):
        raise Infeasible("CH2: load above available capacity at these temperatures")
    plr = q_evap / (n_on * q_unit * capft)
    eirfplr = rec.eir_plr[0] + rec.eir_plr[1] * plr + rec.eir_plr[2] * plr * plr
    p = n_on * q_unit * capft / rec.cop_ref * eirft * eirfplr
    limits = []
    lo, hi = rec.t_evap_range
    if not lo - 1e-9 <= t_chw_leaving <= hi + 1e-9:
        limits.append(f"CHW leaving {t_chw_leaving:.1f} C outside record {lo:.1f}-{hi:.1f}")
    lo, hi = rec.t_cond_range
    if not lo - 1e-9 <= t_cond_entering <= hi + 1e-9:
        limits.append(f"condenser entering {t_cond_entering:.1f} C outside record {lo:.1f}-{hi:.1f}")
    if plr < rec.plr_min:
        limits.append(f"PLR {plr:.2f} below record minimum {rec.plr_min:.2f} (cycling/false loading not modeled)")
    return dict(p=p, q_cond=q_evap + rec.motor_eff * p, plr=plr, n_on=n_on, cop=q_evap / p if p > 0 else math.inf,
                capft=capft, eirft=eirft, eirfplr=eirfplr, limits=tuple(limits))
