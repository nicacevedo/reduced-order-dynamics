"""Step 2: common Almeria benchmark for every wet-tower option.

python -m experiments.tower_benchmark > docs/results/tower_benchmark.txt
(also writes docs/results/tower_benchmark_points.csv: one row per test point
with the measurement and every option's prediction, for inspection).

Sections
  A  conditional water loss at measured duty and airflow (no fitted coefficient)
  B  forward outlet temperature: conductance law fitted on outlet T only,
     Serrano split (calibrate Exp1, validate Exp3; Exp2 also reported) and
     leave-one-campaign-out; baselines with constant approach/effectiveness
  C  joint duty and water loss from the same forward runs
  D  control: fan command needed for the measured outlet at the measured duty
  E  reproduction and diagnosis of pue_wue's Braun replay (6.55-8.53 K)
"""
from __future__ import annotations

import csv
import math
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np

from rod.benchmarks import almeria as B
from rod.components import tower as T
from rod.core.numerics import Infeasible

warnings.filterwarnings("ignore", message=".*valid_range.*")
OUT = Path(__file__).resolve().parents[1] / "docs" / "results"
KEYS = ("n", "bias", "mae", "rmse", "mape", "within_u")


def fmt(d):
    return "  ".join(f"{k}={d[k]:.3f}" if isinstance(d[k], float) else f"{k}={d[k]}" for k in KEYS if k in d)


def wape(pred, meas):
    m = np.isfinite(pred)
    return 100 * np.sum(np.abs(pred[m] - meas[m])) / np.sum(meas[m])


def main():
    obs = B.load_almeria()
    site = B.TowerSite()
    A = B.arrays(obs, site)
    camp = A.campaign
    rows = {"campaign": camp, "index": [o.index for o in obs], "tdb": A.tdb, "rh": A.rh,
            "twb": A.twb, "t_in": A.t_in, "t_out_meas": A.t_out, "m_w": A.m_w, "q_W": A.q,
            "fan_pct_meas": A.fan_pct, "m_da_hz": A.m_da, "lost_lh_meas": A.lost_lh}
    f_meas = (A.lost_lh / 3.6e6 - A.drift) * 1000.0 * B.h_fg(A.t_out) / A.q

    print("Common wet-tower benchmark: CIEMAT-PSA pilot (Zenodo 10806201, CC BY 4.0)")
    print("=" * 78)
    print(f"points {len(A)}: " + "  ".join(f"{c}={np.sum(camp == c)}" for c in ("Exp1", "Exp2", "Exp3"))
          + "  (Serrano 2024: Exp1 Poppe calibration, Exp2 ANN training, Exp3 validation)")
    print(f"same inputs for every option: pressure {site.p_atm:.0f} Pa (500 m, assumed), airflow from the")
    print("published fan correlation read in Hz (percent reading as sensitivity), drift 1e-5 of flow,")
    print("water loss = makeup meter (evaporation + drift), one property basis, one conductance law")
    print("KaA = ka_ref (m_da/5)^a (m_w/5)^b for WT1-sat, WT1-braun and WT2-poppe.")
    print(f"measured effective latent fraction f_L: median {np.median(f_meas):.3f}, "
          f"p10-p90 {np.percentile(f_meas, 10):.3f}-{np.percentile(f_meas, 90):.3f}")

    # ------------------------------------------------------------------ A
    print("\nA. Conditional water loss at measured duty and airflow [L/h] (moisture closure only)")
    f_fit = B.calibrate_latent_fraction(A.take(camp == "Exp1"))
    cond = {}
    for m in B.MODELS:
        pe = B.conditional(m, A, f_latent=f_fit)
        cond[m] = pe
        rows[f"cond_{m}_lh"] = pe
        tag = f" (f_L={f_fit:.3f} from Exp1)" if m == "WT0-fit" else ""
        print(f"  {m:10s} all   {fmt(B.score(pe, A.lost_lh, A.u_lost_lh))}{tag}")
        e3 = camp == "Exp3"
        print(f"  {'':10s} Exp3  {fmt(B.score(pe[e3], A.lost_lh[e3], A.u_lost_lh[e3]))}")
    print("  sensitivity (median change of predicted loss; MAPE all points):")
    for label, s2 in (("airflow read in percent", replace(site, airflow_unit="pct")),
                      ("airflow x0.8", replace(site, airflow_scale=0.8)),
                      ("airflow x1.2", replace(site, airflow_scale=1.2)),
                      ("pressure 101325 Pa", replace(site, p_atm=101325.0))):
        A2 = B.arrays(obs, s2)
        parts = []
        for m in ("WT1-sat", "WT1-braun", "WT2-poppe"):
            pe2 = B.conditional(m, A2)
            parts.append(f"{m} {100*np.nanmedian(pe2/cond[m]-1):+5.1f}% (MAPE {B.score(pe2, A.lost_lh)['mape']:.2f})")
        print(f"    {label:24s} " + "  ".join(parts))
    rh = A.rh
    print("  bias by ambient RH (mean % error):  RH bins 0-.2 / .2-.3 / .3-.45 / .45-1")
    for m in ("WT1-sat", "WT1-braun", "WT2-poppe"):
        err = 100 * (cond[m] - A.lost_lh) / A.lost_lh
        vals = [np.nanmean(err[(rh >= lo) & (rh < hi)]) for lo, hi in ((0, .2), (.2, .3), (.3, .45), (.45, 1.01))]
        print(f"    {m:10s} " + " / ".join(f"{v:+5.1f}" for v in vals))
    r = T.poppe_integrate(A.t_in, A.t_out, A.m_w, A.m_da, A.w_in, A.h_in, A.p)
    print(f"  Poppe exit air supersaturated (mist) at {int(np.sum(r['supersaturated_out']))} of {len(A)} points; "
          f"invalid (driving potential <= 0) {int(np.sum(~r['valid']))}")
    rows["poppe_exit_supersaturated"] = r["supersaturated_out"].astype(int)

    # ------------------------------------------------------------------ B, C
    print("\nB/C. Forward: measured inlet T, water flow and fan -> outlet T, duty, water loss")
    print("     conductance law fitted on outlet temperature only (residual / u_T), same bounds and start")
    splits = [("Serrano split: fit Exp1", camp == "Exp1")] + \
             [(f"LOCO: fit without {h}", camp != h) for h in ("Exp1", "Exp2", "Exp3")]
    fits = {}
    for m in B.FIT_MODELS:
        print(f"  {m}")
        pooled = {"t": np.full(len(A), np.nan), "l": np.full(len(A), np.nan), "q": np.full(len(A), np.nan)}
        for label, train in splits:
            f = B.fit(m, A.take(train), site)
            fits[(m, label)] = f
            th, sd = f["theta"], f["sd"]
            pr = B.forward(m, th, A, site)
            test = ~train
            print(f"    {label:24s} ka_ref={th[0]:.3f}±{sd[0]:.3f} a={th[1]:.3f}±{sd[1]:.3f} "
                  f"b={th[2]:.3f}±{sd[2]:.3f} corr(a,b)={f['corr_ab']:+.2f} train rms/u={f['rms_norm']:.2f}")
            for c in ("Exp1", "Exp2", "Exp3"):
                msk = test & (camp == c)
                if msk.any():
                    print(f"      held-out {c} outlet T [K] {fmt(B.score(pr['t_out'][msk], A.t_out[msk], A.u_t_out[msk]))}")
                    print(f"      {'':12s} water [L/h]  {fmt(B.score(pr['lost_lh'][msk], A.lost_lh[msk], A.u_lost_lh[msk]))}"
                          f"  duty MAPE {B.score(pr['q'][msk], A.q[msk])['mape']:.2f}%")
            if label.startswith("LOCO"):
                for key, v in (("t", pr["t_out"]), ("l", pr["lost_lh"]), ("q", pr["q"])):
                    pooled[key][test] = v[test]
        print(f"    LOCO pooled outlet T [K] {fmt(B.score(pooled['t'], A.t_out, A.u_t_out))}")
        print(f"    LOCO pooled water [L/h]  {fmt(B.score(pooled['l'], A.lost_lh, A.u_lost_lh))}")
        print(f"    LOCO pooled duty MAPE {B.score(pooled['q'], A.q)['mape']:.2f}%")
        rows[f"fwd_loco_{m}_t_out"] = pooled["t"]
        rows[f"fwd_loco_{m}_lost_lh"] = pooled["l"]
    print("  baselines (fit on the same training points; no transfer physics):")
    for label, train in splits:
        test = ~train
        app = np.mean(A.t_out[train] - A.twb[train])
        eff = np.mean((A.t_in[train] - A.t_out[train]) / (A.t_in[train] - A.twb[train]))
        p_app = A.twb + app
        p_eff = A.t_in - eff * (A.t_in - A.twb)
        print(f"    {label:24s} const approach {app:.2f} K: {fmt(B.score(p_app[test], A.t_out[test], A.u_t_out[test]))}")
        print(f"    {'':24s} const effectiveness {eff:.3f}: {fmt(B.score(p_eff[test], A.t_out[test], A.u_t_out[test]))}")

    # ------------------------------------------------------------------ D
    print("\nD. Control: measured duty and measured outlet T as the target -> fan command, water")
    print("   (fan command from the inverse airflow correlation, Hz reading; same theta as LOCO fits)")
    for m in B.FIT_MODELS:
        fan = np.full(len(A), np.nan)
        lost = np.full(len(A), np.nan)
        for h in ("Exp1", "Exp2", "Exp3"):
            msk = camp == h
            th = fits[(m, f"LOCO: fit without {h}")]["theta"]
            c = B.control(m, th, A.take(msk), site)
            fan[msk], lost[msk] = c["fan_pct"], c["lost_lh"]
        ok = np.isfinite(fan)
        print(f"  {m:10s} solved {ok.sum()}/{len(A)} within fan range; fan % {fmt(B.score(fan, A.fan_pct))}")
        print(f"  {'':10s} water [L/h] {fmt(B.score(lost, A.lost_lh, A.u_lost_lh))}")
        rows[f"ctl_loco_{m}_fan_pct"] = fan
        rows[f"ctl_loco_{m}_lost_lh"] = lost

    # ------------------------------------------------------------------ E
    print("\nE. pue_wue Braun replay (independent_reference_audit/cooling_validation CV06), reproduced")
    print("   load-driven mode: measured duty -> outlet T (inlet = outlet + range); NTU = c (m_w/m_a)^0.4")
    c_can = 1.3084258718216364
    variants = [("pue_wue setting: percent airflow, 101325 Pa", "pct", 101325.0),
                ("airflow read in Hz, 101325 Pa", "hz", 101325.0),
                ("airflow in Hz, site pressure", "hz", site.p_atm)]
    for label, unit, p in variants:
        s2 = replace(site, airflow_unit=unit, p_atm=p)
        A2 = B.arrays(obs, s2)
        A2 = replace(A2, m_da=B.airflow_published(A2.fan_pct, unit))  # as pue_wue: correlation = dry air
        c_pt = np.full(len(A2), np.nan)
        for k in range(len(A2)):
            try:
                ntu = T.braun_ntu_from_duty(A2.t_in[k], A2.t_out[k], A2.m_w[k], A2.m_da[k], A2.h_in[k], A2.p)
                c_pt[k] = ntu / (A2.m_w[k] / A2.m_da[k]) ** 0.4
            except Infeasible:
                pass
        print(f"  {label}: per-point implied c median {np.nanmedian(c_pt):.3f} (p10-p90 "
              f"{np.nanpercentile(c_pt, 10):.3f}-{np.nanpercentile(c_pt, 90):.3f}); unbracketed {int(np.isnan(c_pt).sum())}")
        for cname in ("canonical c=1.308", "median c of other campaigns"):
            parts = []
            for h in ("Exp1", "Exp2", "Exp3"):
                msk = camp == h
                c = c_can if cname.startswith("canonical") else np.nanmedian(c_pt[~msk])
                t_pred = np.full(msk.sum(), np.nan)
                l_pred = np.full(msk.sum(), np.nan)
                for j, k in enumerate(np.where(msk)[0]):
                    ntu = c * (A2.m_w[k] / A2.m_da[k]) ** 0.4
                    try:
                        t_pred[j] = T.braun_outlet_given_duty(A2.q[k], A2.m_w[k], A2.m_da[k], ntu, A2.h_in[k],
                                                              A2.p, A2.twb[k] - 10.0)
                        l_pred[j] = (T.braun_moisture(A2.q[k], A2.m_da[k], ntu, A2.w_in[k], A2.h_in[k], A2.p)["e"]
                                     + A2.drift[k]) * 3.6e6
                    except (Infeasible, ValueError):
                        pass
                rmse = math.sqrt(np.nanmean((t_pred - A2.t_out[msk]) ** 2))
                parts.append(f"{h} RMSE {rmse:5.2f} K, water WAPE {wape(l_pred, A2.lost_lh[msk]):5.2f}%")
            print(f"    {cname:28s} " + " | ".join(parts))
    print("   pue_wue reported (canonical vs fitted): RMSE Exp1 6.55/5.89, Exp2 8.53/3.31, Exp3 7.52/2.75 K;")
    print("   water WAPE 9.92/16.02, 7.03/8.61, 5.95/9.83 %.")

    OUT.mkdir(parents=True, exist_ok=True)
    keys = list(rows)
    with (OUT / "tower_benchmark_points.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(keys)
        for i in range(len(A)):
            w.writerow([f"{rows[k][i]:.6g}" if isinstance(rows[k][i], (float, np.floating)) else rows[k][i]
                        for k in keys])
    print("\nper-point table: docs/results/tower_benchmark_points.csv")


if __name__ == "__main__":
    main()
