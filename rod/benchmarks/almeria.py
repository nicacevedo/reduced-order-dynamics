"""Common wet-tower benchmark on the CIEMAT-PSA (Almeria) pilot.

Data: Zenodo 10806201 (CC BY 4.0; Serrano et al., Energy 303 (2024) 131844),
fetched by scripts/fetch_external_data.py, not stored in git.

Every tower option receives the same campaign points, site pressure,
psychrometric basis, measured water temperatures and flow, the same airflow
reading of the published fan correlation, the same water-loss definition
(makeup meter = evaporation + drift; drift 1e-5 of circulation, not measured)
and the same calibration split. Four tests (proposal section 13.5):

  conditional  measured duty and airflow -> water loss (isolates the
               moisture closure; no conductance coefficient is needed)
  forward      inlet temperature, flows and fan -> outlet temperature
               (conductance law fitted on outlet temperature only)
  joint        the same forward runs -> duty and water loss together
  control      measured duty and outlet temperature as the target ->
               attained fan command and water loss

Instrument uncertainties are the README specifications, used as standard
uncertainty bounds; nothing else is invented.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, least_squares

import dc_plant as dp
from rod.components import tower as T
from rod.core.numerics import Infeasible, NumericalFailure
from rod.core.properties import (CW, RHO, h_fg, inlet_air, pressure_at_altitude,  # noqa: F401
                                 twb_from_rh)

EXTERNAL = Path(__file__).resolve().parents[2] / "data" / "external"
ALMERIA_DIR = EXTERNAL / "almeria_wct" / "wct_pilot_plant_dataset" / "data"

# Assumed site pressure: PSA lies in the Tabernas desert (400-800 m); ~500 m
# standard atmosphere. Not measured in the dataset; sensitivity is reported.
P_ALMERIA = pressure_at_altitude(500.0)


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
_A2, _A1, _A0 = -0.0014, 0.1743, -0.7251


def airflow_published(fan_pct, unit="hz"):
    """Published PSA correlation m_a = -0.0014 f^2 + 0.1743 f - 0.7251 [kg/s].

    The README says f is the fan frequency percentage, but evaluated in percent
    the curve peaks at 62% and falls to 2.70 kg/s at 100%, which is not
    physical for a fan. Evaluated in Hz (f = 0.5 * percent of 50 Hz) it rises
    monotonically 1.2 -> 4.5 kg/s over 25-100%. unit selects the reading.
    """
    f = fan_pct * 0.5 if unit == "hz" else fan_pct
    return _A2 * f * f + _A1 * f + _A0


def fan_pct_from_airflow(m_a, unit="hz"):
    """Inverse of airflow_published on its rising branch (fan command in %)."""
    disc = _A1 * _A1 - 4 * _A2 * (_A0 - np.asarray(m_a, float))
    f = (-_A1 + np.sqrt(np.where(disc >= 0, disc, np.nan))) / (2 * _A2)
    return 2.0 * f if unit == "hz" else f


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

    @property
    def theta(self):
        return (self.ka_ref, self.ka_speed_exp, self.ka_flow_exp)

    def with_theta(self, theta):
        return replace(self, ka_ref=float(theta[0]), ka_speed_exp=float(theta[1]),
                       ka_flow_exp=float(theta[2]))


def saturated_exit_evaporation(o: TowerObs, site: TowerSite, m_da=None):
    """Evaporation [m3/s] implied by measured duty at a given dry-air flow (WT1-sat).

    Closes the moist-air energy balance with saturated exit air exactly as
    dc_plant._tower_eval does; independent of KaA (no fitted coefficient).
    """
    inp = site.inputs(o)
    w_in, h_in = dp.inlet_air(inp.tdb, inp.twb, inp.p_atm)
    m_da = site.m_da(o, inp) if m_da is None else m_da
    f_liq = site.drift_frac * o.m_w / dp.RHO
    r = T.sat_exit_evaporation(o.duty, m_da, w_in, h_in, inp.p_atm, f_liq=f_liq,
                               t_makeup=inp.t_makeup, t_loss=o.t_out)
    return dict(e=r["e"], drift=f_liq, t_air_out=r["t_air_out"], m_da=m_da, inp=inp)


def implied_airflow(o: TowerObs, site: TowerSite):
    """Dry-air flow at which saturated-exit evaporation equals measured consumption."""
    def g(m):
        r = saturated_exit_evaporation(o, site, m)
        return r["e"] + r["drift"] - o.lost
    try:
        return brentq(g, 0.2, 30.0, xtol=1e-9)
    except ValueError:
        return float("nan")


def predict(o: TowerObs, site: TowerSite):
    """Forward replay at measured fan, water flow and inlet temperature (WT1-sat)."""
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


# ============================================================ common benchmark
MODELS = ("WT0-f1", "WT0-fit", "WT1-sat", "WT1-braun", "WT2-poppe")
FIT_MODELS = ("WT1-sat", "WT1-braun", "WT2-poppe")


@dataclass(frozen=True)
class Arrays:
    """All benchmark inputs as aligned vectors (one entry per test point)."""
    obs: tuple
    campaign: np.ndarray
    tdb: np.ndarray
    rh: np.ndarray
    twb: np.ndarray
    w_in: np.ndarray
    h_in: np.ndarray
    t_in: np.ndarray
    t_out: np.ndarray
    m_w: np.ndarray
    q: np.ndarray
    lost_lh: np.ndarray
    fan_pct: np.ndarray
    m_da: np.ndarray
    drift: np.ndarray        # m3/s
    t_makeup: np.ndarray
    u_t_out: np.ndarray
    u_lost_lh: np.ndarray
    p: float

    def take(self, mask):
        mask = np.asarray(mask)
        vals = {k: (v[mask] if isinstance(v, np.ndarray) else v) for k, v in vars(self).items()}
        vals["obs"] = tuple(o for o, m in zip(self.obs, mask) if m)
        return Arrays(**vals)

    def __len__(self):
        return len(self.obs)


def arrays(obs, site: TowerSite) -> Arrays:
    rows = []
    for o in obs:
        inp = site.inputs(o)
        w_in, h_in = inlet_air(inp.tdb, inp.twb, inp.p_atm)
        rows.append((inp.twb, w_in, h_in, site.m_da(o, inp), inp.t_makeup))
    twb, w_in, h_in, m_da, t_mk = (np.array(c) for c in zip(*rows))
    f = lambda a: np.array([a(o) for o in obs], float)  # noqa: E731
    return Arrays(obs=tuple(obs), campaign=np.array([o.campaign for o in obs]), tdb=f(lambda o: o.tdb),
                  rh=f(lambda o: o.rh), twb=twb, w_in=w_in, h_in=h_in, t_in=f(lambda o: o.t_in),
                  t_out=f(lambda o: o.t_out), m_w=f(lambda o: o.m_w), q=f(lambda o: o.duty),
                  lost_lh=f(lambda o: o.lost_lh), fan_pct=f(lambda o: o.fan_pct), m_da=m_da,
                  drift=site.drift_frac * f(lambda o: o.m_w) / RHO, t_makeup=t_mk,
                  u_t_out=f(lambda o: o.u_t_out), u_lost_lh=f(lambda o: o.u_lost_lh), p=site.p_atm)


def _lh(e_m3s):
    return np.asarray(e_m3s) * 3.6e6


def calibrate_latent_fraction(A: Arrays):
    """WT0-fit: f_L = sum(measured evaporation) / sum(Q / (rho h_fg(T_out)))."""
    evap = A.lost_lh / 3.6e6 - A.drift
    return float(np.sum(evap) / np.sum(A.q / (RHO * h_fg(A.t_out))))


def conditional(model, A: Arrays, *, f_latent=None):
    """Water loss [L/h] from measured duty and airflow (no conductance law)."""
    n = len(A)
    e = np.full(n, np.nan)
    if model == "WT0-f1":
        e = T.wt0_evaporation(A.q, A.t_out, 1.0)
    elif model == "WT0-fit":
        e = T.wt0_evaporation(A.q, A.t_out, f_latent)
    elif model == "WT1-sat":
        for k in range(n):
            e[k] = T.sat_exit_evaporation(A.q[k], A.m_da[k], A.w_in[k], A.h_in[k], A.p,
                                          f_liq=A.drift[k], t_makeup=A.t_makeup[k],
                                          t_loss=A.t_out[k])["e"]
    elif model == "WT1-braun":
        for k in range(n):
            try:
                ntu = T.braun_ntu_from_duty(A.t_in[k], A.t_out[k], A.m_w[k], A.m_da[k], A.h_in[k], A.p)
                e[k] = T.braun_moisture(A.q[k], A.m_da[k], ntu, A.w_in[k], A.h_in[k], A.p)["e"]
            except Infeasible:
                pass
    elif model == "WT2-poppe":
        r = T.poppe_integrate(A.t_in, A.t_out, A.m_w, A.m_da, A.w_in, A.h_in, A.p)
        e = np.where(r["valid"], r["e"], np.nan)
    else:
        raise ValueError(model)
    return _lh(e + A.drift)


def _ka(theta, m_da, m_w, site=TowerSite()):
    return T.merkel_conductance(m_da, m_w, theta[0], theta[1], theta[2], site.m_da_ref, site.m_w_ref)


def forward(model, theta, A: Arrays, site: TowerSite = TowerSite()):
    """Outlet temperature, duty and water loss at measured inlet T, flows and fan."""
    n = len(A)
    t = np.full(n, np.nan)
    e = np.full(n, np.nan)
    if model == "WT1-sat":
        s = site.with_theta(theta)
        for k, o in enumerate(A.obs):
            try:
                r = predict(o, s)
                t[k], e[k] = r["t_out"], r["e"]
            except (Infeasible, NumericalFailure):
                pass
    elif model == "WT1-braun":
        ka = _ka(theta, A.m_da, A.m_w, site)
        for k in range(n):
            ntu = ka[k] / A.m_da[k]
            try:
                t[k] = T.braun_outlet(A.t_in[k], A.m_w[k], A.m_da[k], ntu, A.h_in[k], A.p,
                                      A.twb[k] - 5.0)
                qk = A.m_w[k] * CW * (A.t_in[k] - t[k])
                e[k] = T.braun_moisture(qk, A.m_da[k], ntu, A.w_in[k], A.h_in[k], A.p)["e"]
            except (Infeasible, ValueError):
                t[k] = np.nan
    elif model == "WT2-poppe":
        ka = _ka(theta, A.m_da, A.m_w, site)
        t = T.poppe_outlet(A.t_in, A.m_w, A.m_da, ka, A.w_in, A.h_in, A.p, A.twb + 0.05)
        ok = np.isfinite(t)
        if ok.any():
            r = T.poppe_integrate(A.t_in[ok], t[ok], A.m_w[ok], A.m_da[ok], A.w_in[ok], A.h_in[ok], A.p)
            e[ok] = r["e"]
    else:
        raise ValueError(model)
    q = A.m_w * CW * (A.t_in - t)
    return dict(t_out=t, q=q, lost_lh=_lh(e + A.drift))


def fit(model, A: Arrays, site: TowerSite = TowerSite(), x0=None):
    """Least squares on outlet temperature / u_T over training points; theta = (ka_ref, a, b)."""
    x0 = np.array([np.log(7.0), 0.7, 0.35]) if x0 is None else np.asarray(x0, float)

    def resid(x):
        th = (math.exp(x[0]), x[1], x[2])
        r = (forward(model, th, A, site)["t_out"] - A.t_out) / A.u_t_out
        return np.where(np.isfinite(r), r, 50.0)

    r = least_squares(resid, x0, bounds=([np.log(0.05), 0.0, -1.0], [np.log(100.0), 1.5, 1.5]),
                      x_scale=[1.0, 0.3, 0.3], diff_step=1e-4)
    J = r.jac
    cov = np.linalg.pinv(J.T @ J) * (2 * r.cost / max(1, len(A) - 3))
    sd = np.sqrt(np.diag(cov))
    theta = (math.exp(r.x[0]), r.x[1], r.x[2])
    return dict(theta=theta, sd=(theta[0] * sd[0], sd[1], sd[2]), cost=r.cost,
                rms_norm=math.sqrt(2 * r.cost / len(A)), cond=float(np.linalg.cond(J)),
                corr_ab=float(cov[1, 2] / (sd[1] * sd[2])) if sd[1] * sd[2] > 0 else math.nan)


def control(model, theta, A: Arrays, site: TowerSite = TowerSite(), unit="hz"):
    """Fan command needed to reach the measured outlet T at the measured duty."""
    n = len(A)
    m = np.full(n, np.nan)
    e = np.full(n, np.nan)
    lo_m, hi_m = 0.3, site.m_da_ref     # same airflow range for every option (s <= 1)
    if model == "WT1-sat":
        s0 = site.with_theta(theta)
        P = s0.params()
        for k, o in enumerate(A.obs):
            inp = s0.inputs(o)

            def g(s):
                r, _ = T._tower_eval(s, o.m_w, o.t_in, o.t_out, o.t_out, A.drift[k], inp,
                                     A.w_in[k], A.h_in[k], P)
                return r
            try:
                s = dp._finite_search(g, lo_m / s0.m_da_ref, hi_m / s0.m_da_ref,
                                      "control fan", residual_tol=1e-8)
            except Infeasible:
                continue
            _, info = T._tower_eval(s, o.m_w, o.t_in, o.t_out, o.t_out, A.drift[k], inp,
                                    A.w_in[k], A.h_in[k], P)
            m[k], e[k] = s * s0.m_da_ref, info["e"]
    elif model == "WT1-braun":
        for k in range(n):
            def g(md):
                ntu = _ka(theta, md, A.m_w[k], site) / md
                return T.braun_capacity(A.t_in[k], A.t_out[k], A.m_w[k], md, float(ntu), A.h_in[k], A.p)[0] - A.q[k]
            try:
                if g(lo_m) > 0 or g(hi_m) < 0:
                    continue
                m[k] = brentq(g, lo_m, hi_m, xtol=1e-10)
                ntu = float(_ka(theta, m[k], A.m_w[k], site)) / m[k]
                e[k] = T.braun_moisture(A.q[k], m[k], ntu, A.w_in[k], A.h_in[k], A.p)["e"]
            except (Infeasible, ValueError):
                m[k] = np.nan
    elif model == "WT2-poppe":
        lo, hi = np.full(n, lo_m), np.full(n, hi_m)

        def excess(md):   # required minus available conductance; decreasing in airflow
            r = T.poppe_integrate(A.t_in, A.t_out, A.m_w, md, A.w_in, A.h_in, A.p)
            return np.where(r["valid"], r["ka_required"], np.inf) - _ka(theta, md, A.m_w, site)
        ok = (excess(lo) > 0) & (excess(hi) < 0)
        for _ in range(45):
            mid = 0.5 * (lo + hi)
            pos = excess(mid) > 0
            lo, hi = np.where(pos, mid, lo), np.where(pos, hi, mid)
        m = np.where(ok, 0.5 * (lo + hi), np.nan)
        good = np.isfinite(m)
        if good.any():
            r = T.poppe_integrate(A.t_in[good], A.t_out[good], A.m_w[good], m[good], A.w_in[good],
                                  A.h_in[good], A.p)
            e[good] = r["e"]
    else:
        raise ValueError(model)
    moist = m * (1.0 + A.w_in) / site.airflow_scale
    return dict(m_da=m, fan_pct=fan_pct_from_airflow(moist, unit), lost_lh=_lh(e + A.drift))
