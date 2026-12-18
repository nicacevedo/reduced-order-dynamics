"""Measurement-to-model harness: data adapters, uncertainty and scoring.

First adapter: CIEMAT-PSA (Almeria) wet cooling tower pilot, Zenodo 10806201
(CC BY 4.0; Serrano et al., Energy 303 (2024) 131844). Data are not stored in
the repository; fetch them with scripts/fetch_external_data.py.

Conventions: SI units, temperatures in deg C. Measurement uncertainties are
the instrument specifications printed in the dataset README, treated as
standard-uncertainty bounds; no additional allowance is invented.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

import dc_plant as dp

EXTERNAL = Path(__file__).resolve().parent / "data" / "external"
ALMERIA_DIR = EXTERNAL / "almeria_wct" / "wct_pilot_plant_dataset" / "data"

# Assumed site pressure: PSA lies in the Tabernas desert (400-800 m); ~500 m
# standard atmosphere. Not measured in the dataset; sensitivity is reported.
P_ALMERIA = 101325.0 * (1 - 2.25577e-5 * 500.0) ** 5.25588


def h_fg(t):
    """Latent heat of vaporization of water [J/kg], linear fit 0-60 C."""
    return 2501.0e3 - 2370.0 * t


def twb_from_rh(tdb, rh, p):
    """Wet bulb consistent with dc_plant.inlet_air for relative humidity rh in [0,1]."""
    ps = dp.p_sat(tdb)
    w_target = 0.62198 * rh * ps / (p - rh * ps)
    lo, hi = -20.0, tdb
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if dp.inlet_air(tdb, mid, p)[0] > w_target:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


@dataclass(frozen=True)
class TowerObs:
    """One steady test point with measured inputs and outputs."""
    campaign: str
    index: int
    tdb: float        # C
    rh: float         # 0-1
    t_in: float       # C, water entering tower
    t_out: float      # C, water leaving tower (measured)
    q_m3h: float      # m3/h, circulating water
    fan_pct: float    # %, fan supply frequency percentage
    lost_lh: float    # L/h, water consumed by the tower (makeup meter)

    @property
    def m_w(self):    # kg/s with the model's density convention
        return self.q_m3h * dp.RHO / 3600.0

    @property
    def duty(self):   # W, water-side heat rejected
        return self.m_w * dp.CW * (self.t_in - self.t_out)

    @property
    def lost(self):   # m3/s
        return self.lost_lh / 1000.0 / 3600.0

    # Instrument specifications from the dataset README
    @property
    def u_t_out(self):
        return 0.03 + 0.005 * self.t_out

    @property
    def u_lost_lh(self):
        return 0.005 * 2000.0 + 0.025 * self.lost_lh   # 0.5% of 2 m3/h FS + 2.5% o.r.

    @property
    def u_duty(self):
        ut = math.hypot(0.03 + 0.005 * self.t_in, 0.03 + 0.005 * self.t_out)
        dT = self.t_in - self.t_out
        return self.duty * math.hypot(0.0065, ut / dT)


def load_almeria(directory: Path = ALMERIA_DIR) -> list[TowerObs]:
    import netCDF4  # optional dependency for this adapter only
    rows = []
    for camp in ("Exp1", "Exp2", "Exp3"):
        path = directory / f"{camp}.nc"
        if not path.exists():
            raise FileNotFoundError(f"{path} missing; run scripts/fetch_external_data.py almeria_wct")
        with netCDF4.Dataset(path) as nc:
            v = {k: np.asarray(nc.variables[k][:], dtype=float) for k in nc.variables}
        for i in range(len(v["Tin"])):
            rows.append(TowerObs(camp, i, v["Tamb"][i], v["HR"][i] / 100.0, v["Tin"][i],
                                 v["Tout"][i], v["q"][i], v["w_fan"][i], v["q_w_lost"][i]))
    return rows


# ---------------------------------------------------------------- airflow maps
def airflow_published(fan_pct, unit="hz"):
    """Published PSA correlation m_a = -0.0014 f^2 + 0.1743 f - 0.7251 [kg/s].

    The README says f is the fan frequency percentage, but evaluated in percent
    the curve peaks at 62% and falls to 2.70 kg/s at 100%, which is not
    physical for a fan. Evaluated in Hz (f = 0.5 * percent of 50 Hz) it rises
    monotonically 1.2 -> 4.5 kg/s over 25-100%. unit selects the reading.
    """
    f = fan_pct * 0.5 if unit == "hz" else fan_pct
    return -0.0014 * f * f + 0.1743 * f - 0.7251


@dataclass(frozen=True)
class TowerSite:
    """Per-plant parameter set and declared domain for the pilot tower."""
    p_atm: float = P_ALMERIA
    airflow_unit: str = "hz"
    airflow_scale: float = 1.0       # multiplies the published correlation
    m_da_ref: float = 5.0            # kg/s, airflow normalization (s = m_da / m_da_ref)
    m_w_ref: float = 5.0             # kg/s, water-flow normalization of KaA
    ka_ref: float = 3.0              # kg/s, Merkel conductance at reference flows
    ka_speed_exp: float = 0.8
    ka_flow_exp: float = 0.2
    drift_frac: float = 1.0e-5       # not measured at PSA; negligible at this scale
    makeup_at_ambient: bool = True   # makeup temperature not recorded

    def params(self) -> dp.Params:
        return replace(dp.Params(), m_da_ref=self.m_da_ref, m_cw_ref=self.m_w_ref,
                       ka_ref=self.ka_ref, ka_speed_exp=self.ka_speed_exp,
                       ka_flow_exp=self.ka_flow_exp, s_min=0.02, drift_frac=self.drift_frac,
                       tower_m_min=0.5, tower_m_max=10.0)

    def inputs(self, o: TowerObs) -> dp.Inputs:
        twb = twb_from_rh(o.tdb, o.rh, self.p_atm)
        t_mk = min(max(o.tdb, 0.0), 40.0) if self.makeup_at_ambient else 20.0
        return dp.Inputs(p_it=0.0, tdb=o.tdb, twb=twb, p_atm=self.p_atm, t_makeup=t_mk)

    def m_da(self, o: TowerObs, inp: dp.Inputs) -> float:
        w_in, _ = dp.inlet_air(inp.tdb, inp.twb, inp.p_atm)
        return self.airflow_scale * airflow_published(o.fan_pct, self.airflow_unit) / (1.0 + w_in)


def saturated_exit_evaporation(o: TowerObs, site: TowerSite, m_da=None):
    """Evaporation [m3/s] implied by measured duty at a given dry-air flow.

    Closes the moist-air energy balance with saturated exit air exactly as
    dc_plant._tower_eval does; independent of KaA (no fitted coefficient).
    """
    P = site.params()
    inp = site.inputs(o)
    w_in, h_in = dp.inlet_air(inp.tdb, inp.twb, inp.p_atm)
    m_da = site.m_da(o, inp) if m_da is None else m_da
    f_liq = site.drift_frac * o.m_w / dp.RHO
    hl_m, hl_loss = dp.h_liq(inp.t_makeup), dp.h_liq(o.t_out)
    p = inp.p_atm

    def balance(t):
        e = m_da * (dp.w_sat(t, p) - w_in) / dp.RHO
        return m_da * (dp.h_sat(t, p) - h_in) - o.duty - dp.RHO * ((e + f_liq) * hl_m - f_liq * hl_loss)

    from scipy.optimize import brentq
    t = brentq(balance, -10.0, 60.0, xtol=1e-12)
    e = m_da * (dp.w_sat(t, p) - w_in) / dp.RHO
    return dict(e=e, drift=f_liq, t_air_out=t, m_da=m_da, inp=inp)


def implied_airflow(o: TowerObs, site: TowerSite):
    """Dry-air flow at which saturated-exit evaporation equals measured consumption."""
    from scipy.optimize import brentq
    def g(m):
        r = saturated_exit_evaporation(o, site, m)
        return r["e"] + r["drift"] - o.lost
    try:
        return brentq(g, 0.2, 30.0, xtol=1e-9)
    except ValueError:
        return float("nan")


def predict(o: TowerObs, site: TowerSite):
    """Forward replay at measured fan, water flow and inlet temperature."""
    P = site.params()
    inp = site.inputs(o)
    s = site.m_da(o, inp) / site.m_da_ref
    f_liq = site.drift_frac * o.m_w / dp.RHO
    r = dp.tower_fixed_fan(o.t_in, o.m_w, s, f_liq, inp, P)
    duty = o.m_w * dp.CW * (o.t_in - r["t_out"])
    return dict(t_out=r["t_out"], e=r["e"], lost=r["e"] + f_liq, duty=duty,
                f_latent=r["e"] * dp.RHO * h_fg(r["t_out"]) / duty, twb=inp.twb)


# -------------------------------------------------------------------- scoring
def score(pred, meas, u=None):
    pred, meas = np.asarray(pred, float), np.asarray(meas, float)
    err = pred - meas
    out = dict(n=int(np.isfinite(err).sum()), bias=float(np.nanmean(err)),
               mae=float(np.nanmean(np.abs(err))), rmse=float(np.sqrt(np.nanmean(err ** 2))),
               mape=float(100 * np.nanmean(np.abs(err / meas))),
               mpe=float(100 * np.nanmean(err / meas)))
    if u is not None:
        u = np.asarray(u, float)
        out["within_u"] = float(np.nanmean(np.abs(err) <= u))
        out["within_2u"] = float(np.nanmean(np.abs(err) <= 2 * u))
    return out
