"""Phase 1: wet cooling tower against the CIEMAT-PSA pilot dataset.

python -m examples.almeria_tower  > docs/tower_validation.txt

Requires data/external/almeria_wct (scripts/fetch_external_data.py almeria_wct)
and netCDF4. Tests, in order:
  A  evaporation implied by measured duty with saturated exit air (no fitted
     coefficient; only the published airflow correlation and site pressure);
  B  sensitivity of A to airflow, pressure and makeup temperature;
  C  Merkel conductance (ka_ref, airflow and water-flow exponents) fitted on
     outlet water temperature, leave-one-campaign-out, forward replay at
     measured fan/flow/inlet temperature; held-out outlet and water lost;
  D  water-lost residual against ambient humidity (Merkel dry-air bias).
Published reference on the same data (Serrano et al. 2024, split not stated
here): Poppe MAPE 0.87% outlet temperature, 3.74% water consumption.
"""
from __future__ import annotations

import warnings
from dataclasses import replace

import numpy as np
from scipy.optimize import least_squares

import dc_plant as dp
import dc_validation as V

warnings.filterwarnings("ignore", message=".*valid_range.*")


def fmt(d):
    keys = ("n", "bias", "mae", "rmse", "mape", "mpe", "within_u", "within_2u")
    return "  ".join(f"{k}={d[k]:.3f}" if isinstance(d[k], float) else f"{k}={d[k]}"
                     for k in keys if k in d)


def evap_closure(obs, site):
    pe = np.array([(lambda r: (r["e"] + r["drift"]) * 3.6e6)(V.saturated_exit_evaporation(o, site))
                   for o in obs])
    return pe


def fit(train, site0):
    def unpack(x):
        return replace(site0, ka_ref=float(np.exp(x[0])), ka_speed_exp=float(x[1]),
                       ka_flow_exp=float(x[2]))

    def resid(x):
        s = unpack(x)
        out = []
        for o in train:
            try:
                out.append((V.predict(o, s)["t_out"] - o.t_out) / o.u_t_out)
            except (dp.Infeasible, dp.NumericalFailure):
                out.append(50.0)
        return np.array(out)

    x0 = np.array([np.log(site0.ka_ref), site0.ka_speed_exp, site0.ka_flow_exp])
    r = least_squares(resid, x0, bounds=([np.log(0.05), 0.0, -1.0], [np.log(100.0), 1.5, 1.5]),
                      x_scale=[1.0, 0.3, 0.3], diff_step=1e-4)
    J = r.jac
    cov = np.linalg.pinv(J.T @ J) * (2 * r.cost / max(1, len(train) - 3))
    sd = np.sqrt(np.diag(cov))
    corr = cov / np.outer(sd, sd)
    return unpack(r.x), r, sd, corr, np.linalg.cond(J)


def main():
    obs = V.load_almeria()
    site = V.TowerSite()
    camp = np.array([o.campaign for o in obs])
    lost = np.array([o.lost_lh for o in obs])
    u_lost = np.array([o.u_lost_lh for o in obs])
    duty = np.array([o.duty for o in obs])
    u_duty = np.array([o.u_duty for o in obs])
    f_meas = np.array([o.lost * dp.RHO * V.h_fg(o.t_out) / o.duty for o in obs])
    flag = (u_duty / duty > 0.10) | (f_meas < 0.5) | (f_meas > 1.2)

    print("Wet cooling tower validation: CIEMAT-PSA pilot (Zenodo 10806201, CC BY 4.0)")
    print("=" * 78)
    print(f"points: {len(obs)}  " + "  ".join(f"{c}={np.sum(camp == c)}" for c in ("Exp1", "Exp2", "Exp3")))
    print("note: dataset description says 132 points (Exp1: 19 tests); files hold 165 (Exp1: 33).")
    print(f"site pressure assumed {site.p_atm:.0f} Pa (500 m std atmosphere; not recorded)")
    print(f"duty kW: {duty.min()/1e3:.1f}-{duty.max()/1e3:.1f}; water lost L/h: {lost.min():.0f}-{lost.max():.0f}")
    print("measured latent fraction f_L = lost*h_fg/duty, percentiles 0/10/50/90/100: "
          + " ".join(f"{v:.3f}" for v in np.percentile(f_meas, [0, 10, 50, 90, 100])))
    print(f"screen flag (duty u>10% or f_L outside 0.5-1.2): {flag.sum()} points; "
          "all metrics given for all points and for unflagged points")

    print("\nA. Evaporation at measured duty, saturated exit air, no fitted coefficient [L/h]")
    for unit in ("hz", "pct"):
        pe = evap_closure(obs, replace(site, airflow_unit=unit))
        print(f"  airflow correlation read in {unit:>3}: all   {fmt(V.score(pe, lost, u_lost))}")
        print(f"  {'':31}  clean {fmt(V.score(pe[~flag], lost[~flag], u_lost[~flag]))}")
        if unit == "hz":
            pe_hz = pe
            for c in ("Exp1", "Exp2", "Exp3"):
                m = camp == c
                print(f"  {'':31}  {c}  {fmt(V.score(pe[m], lost[m], u_lost[m]))}")

    print("\nB. Sensitivity of A (median relative change in predicted water lost)")
    for label, s2 in (("airflow x0.8", replace(site, airflow_scale=0.8)),
                      ("airflow x1.2", replace(site, airflow_scale=1.2)),
                      ("pressure 101325 Pa", replace(site, p_atm=101325.0)),
                      ("pressure 92000 Pa", replace(site, p_atm=92000.0)),
                      ("makeup at 20 C", replace(site, makeup_at_ambient=False))):
        pe2 = evap_closure(obs, s2)
        print(f"  {label:20s} {100*np.median(pe2/pe_hz-1):+6.2f}%  "
              f"(MAPE {V.score(pe2, lost)['mape']:.2f}%)")
    print("  => with duty known, evaporation is insensitive to airflow: water prediction does not")
    print("     depend on the uncertain airflow map, but airflow cannot be identified from water.")

    print("\nC. Merkel conductance fit on outlet temperature, leave-one-campaign-out")
    print("   parameters: ka_ref [kg/s] at m_da=5, m_w=5 kg/s; ka ~ (m_da)^a (m_w)^b")
    allp_t, allp_l, allm_t, allm_l, allu_t, allu_l = [], [], [], [], [], []
    for hold in ("Exp1", "Exp2", "Exp3"):
        train = [o for o in obs if o.campaign != hold]
        test = [o for o in obs if o.campaign == hold]
        s_fit, r, sd, corr, cond = fit(train, site)
        pr = [V.predict(o, s_fit) for o in test]
        pt = np.array([p["t_out"] for p in pr]); mt = np.array([o.t_out for o in test])
        pl = np.array([p["lost"] * 3.6e6 for p in pr]); ml = np.array([o.lost_lh for o in test])
        ut = np.array([o.u_t_out for o in test]); ul = np.array([o.u_lost_lh for o in test])
        allp_t += list(pt); allm_t += list(mt); allp_l += list(pl); allm_l += list(ml)
        allu_t += list(ut); allu_l += list(ul)
        print(f"  hold out {hold}: ka_ref={s_fit.ka_ref:.3f}±{s_fit.ka_ref*sd[0]:.3f}  "
              f"a={s_fit.ka_speed_exp:.3f}±{sd[1]:.3f}  b={s_fit.ka_flow_exp:.3f}±{sd[2]:.3f}  "
              f"cond(J)={cond:.1e}  corr(a,b)={corr[1,2]:+.2f}")
        print(f"     train outlet RMS normalized residual {np.sqrt(2*r.cost/len(train)):.2f}")
        print(f"     held-out outlet T [K]  {fmt(V.score(pt, mt, ut))}")
        print(f"     held-out water [L/h]   {fmt(V.score(pl, ml, ul))}")
    print(f"  pooled held-out outlet T  {fmt(V.score(allp_t, allm_t, allu_t))}")
    print(f"  pooled held-out water     {fmt(V.score(allp_l, allm_l, allu_l))}")

    print("\nD. Water-lost residual (test A, hz) against ambient relative humidity")
    rh = np.array([o.rh for o in obs]); tdb = np.array([o.tdb for o in obs])
    err = 100 * (pe_hz - lost) / lost
    for lo, hi in ((0, .2), (.2, .3), (.3, .45), (.45, 1.01)):
        m = (rh >= lo) & (rh < hi) & ~flag
        if m.any():
            print(f"  RH {lo:.2f}-{hi:.2f}: n={m.sum():3d}  mean error {err[m].mean():+6.2f}%  "
                  f"median {np.median(err[m]):+6.2f}%  Tdb median {np.median(tdb[m]):.1f} C")
    b = np.polyfit(rh[~flag], err[~flag], 1)
    print(f"  linear trend (clean): error% = {b[1]:+.2f} {b[0]:+.2f}*RH")

    print("\nReference: Serrano et al. 2024 Poppe model MAPE 0.87% outlet T, 3.74% water consumption.")
    print("Pilot tower parameters do not transfer to the 10 MW synthetic tower; what transfers is")
    print("the tested evaporation closure (saturated-exit energy/moisture balance) and its bias.")


if __name__ == "__main__":
    main()
