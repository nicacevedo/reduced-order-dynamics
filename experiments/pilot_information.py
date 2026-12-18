"""Pilot information experiment: how much does each tower model gain from 0, 1 or 2 measured campaigns?

python -m experiments.pilot_information > docs/results/pilot_information.txt   # ~2 min, parallel

Data: CIEMAT-PSA Almeria pilot, 165 steady states in three campaigns (measured).
For every held-out campaign h, each model gets n in {0, 1, 2} of the other two campaigns:
  n = 0: no measured campaign (nominal information only);
  n = 1: one of the other campaigns (both choices, averaged);
  n = 2: both other campaigns (= leave-one-campaign-out).
Tasks, scored on the held-out campaign only:
  conditional water: water loss at measured duty and airflow [MAPE, %]. The moisture closures
    (sat-exit, Braun, Poppe) have no fitted parameter; WT0 uses f_L = 1 at n = 0, fitted f_L at n >= 1.
  forward: outlet temperature [MAE, K] and water loss [MAPE, %] from measured inlet water, flow and fan.
    Conductance law (ka_ref, a, b) fitted on outlet temperature; constant-approach baseline (1 parameter).
    At n = 0 no conductance law exists without a rating: reported as unavailable.
Also recorded: parameters fitted and time per forward evaluation (cost of the model).
Status: measured data, conditional on the airflow correlation read in Hz (inferred, see claims B2).
"""
from __future__ import annotations

import time
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from rod.benchmarks import almeria as B

ROOT = Path(__file__).resolve().parents[1]
FIGDATA = ROOT / "docs" / "results" / "figures"
CAMPS = ("Exp1", "Exp2", "Exp3")
FIT = ("WT1-sat", "WT1-braun", "WT2-poppe")


def _data():
    obs = B.load_almeria()
    site = B.TowerSite()
    return B.arrays(obs, site), site


def fit_job(job):
    model, train = job
    A, site = _data()
    msk = np.isin(A.campaign, train)
    t0 = time.perf_counter()
    f = B.fit(model, A.take(msk), site)
    fit_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    pr = B.forward(model, f["theta"], A, site)
    per_pt = (time.perf_counter() - t0) / len(A)
    return model, tuple(train), pr["t_out"], pr["lost_lh"], fit_s, per_pt


def mape(p, m):
    ok = np.isfinite(p)
    return float(np.mean(np.abs(p[ok] - m[ok]) / m[ok]) * 100) if ok.any() else np.nan


def main():
    A, site = _data()
    camp = A.campaign
    trains = [(c,) for c in CAMPS] + list(combinations(CAMPS, 2))
    with ProcessPoolExecutor(max_workers=9) as ex:
        res = list(ex.map(fit_job, [(m, t) for m in FIT for t in trains]))
    fwd = {(m, t): (tt, ll, fs, pp) for m, t, tt, ll, fs, pp in res}

    rows = []
    # conditional water
    t0 = time.perf_counter()
    cond = {m: B.conditional(m, A) for m in FIT}
    cond_t = (time.perf_counter() - t0) / len(A) / len(FIT)
    wt0_f1 = B.conditional("WT0-f1", A)
    for h in CAMPS:
        te = camp == h
        others = [c for c in CAMPS if c != h]
        for m in FIT:
            for n in (0, 1, 2):
                rows.append(dict(task="conditional water", model=m, n=n, held_out=h,
                                 water_mape=mape(cond[m][te], A.lost_lh[te]), params=0))
        rows.append(dict(task="conditional water", model="WT0", n=0, held_out=h,
                         water_mape=mape(wt0_f1[te], A.lost_lh[te]), params=0))
        for n, sets in ((1, [(c,) for c in others]), (2, [tuple(others)])):
            v = []
            for s in sets:
                f_l = B.calibrate_latent_fraction(A.take(np.isin(camp, s)))
                v.append(mape(B.conditional("WT0-fit", A, f_latent=f_l)[te], A.lost_lh[te]))
            rows.append(dict(task="conditional water", model="WT0", n=n, held_out=h, water_mape=np.mean(v), params=1))
        # forward
        for m in FIT:
            rows.append(dict(task="forward", model=m, n=0, held_out=h, t_mae=np.nan, water_mape=np.nan, params=3))
            for n, sets in ((1, [(c,) for c in others]), (2, [tuple(sorted(others))])):
                tm, wm = [], []
                for s in sets:
                    tt, ll, _, _ = fwd[(m, s)]
                    tm.append(float(np.nanmean(np.abs(tt[te] - A.t_out[te]))))
                    wm.append(mape(ll[te], A.lost_lh[te]))
                rows.append(dict(task="forward", model=m, n=n, held_out=h, t_mae=np.mean(tm),
                                 water_mape=np.mean(wm), params=3))
        rows.append(dict(task="forward", model="const. approach", n=0, held_out=h, t_mae=np.nan, params=1))
        for n, sets in ((1, [(c,) for c in others]), (2, [tuple(others)])):
            tm = []
            for s in sets:
                tr = np.isin(camp, s)
                app = np.mean(A.t_out[tr] - A.twb[tr])
                tm.append(float(np.mean(np.abs(A.twb[te] + app - A.t_out[te]))))
            rows.append(dict(task="forward", model="const. approach", n=n, held_out=h, t_mae=np.mean(tm), params=1))
    R = pd.DataFrame(rows)

    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    print("points: " + ", ".join(f"{c} {int((camp == c).sum())}" for c in CAMPS))
    print("\nMean over the three held-out campaigns (n = measured campaigns used; '-' = unavailable)")
    S = R.groupby(["task", "model", "n"], sort=False)[["water_mape", "t_mae"]].mean().reset_index()
    for task, g in S.groupby("task", sort=False):
        print(f"\n {task}")
        piv_w = g.pivot(index="model", columns="n", values="water_mape").reindex(g.model.unique())
        if task == "forward":
            piv_t = g.pivot(index="model", columns="n", values="t_mae").reindex(g.model.unique())
            print("  outlet T MAE [K]      n=0     n=1     n=2")
            for m, r in piv_t.iterrows():
                print(f"   {m:16s} " + " ".join(f"{v:7.2f}" if np.isfinite(v) else "      -" for v in r))
            print("  water MAPE [%]        n=0     n=1     n=2")
            for m, r in piv_w.iterrows():
                print(f"   {m:16s} " + " ".join(f"{v:7.2f}" if np.isfinite(v) else "      -" for v in r))
        else:
            print("  water MAPE [%]        n=0     n=1     n=2")
            for m, r in piv_w.iterrows():
                print(f"   {m:16s} " + " ".join(f"{v:7.2f}" if np.isfinite(v) else "      -" for v in r))
    print("\nPer held-out campaign, forward outlet T MAE [K] at n = 1 / n = 2")
    for m in FIT + ("const. approach",):
        x = R[(R.task == "forward") & (R.model == m)]
        print(f"   {m:16s} " + "  ".join(
            f"{h}: {x[(x.held_out == h) & (x.n == 1)].t_mae.iloc[0]:.2f} / {x[(x.held_out == h) & (x.n == 2)].t_mae.iloc[0]:.2f}"
            for h in CAMPS))
    print("\nCost of each model (this machine)")
    print(f"   conditional moisture closure: {cond_t * 1e3:.2f} ms per point (mean of sat, Braun, Poppe)")
    for m in FIT:
        fs = [v[2] for k, v in fwd.items() if k[0] == m]
        pp = [v[3] for k, v in fwd.items() if k[0] == m]
        print(f"   {m:10s} fit {np.median(fs):6.1f} s (median of 6), forward {np.median(pp) * 1e3:6.2f} ms per point, 3 parameters")
    print("   WT0: 1 parameter (f_L), closed form; constant approach: 1 parameter, closed form")
    FIGDATA.mkdir(parents=True, exist_ok=True)
    S.assign(status="measured data; conditional on Hz airflow").to_csv(FIGDATA / "pilot_information.csv", index=False)


if __name__ == "__main__":
    main()
