"""Lever tests: is a plan reliable when model error is smaller than what the operator can move?

python -m experiments.lever_tests --grid                       # ~1 min, parallel
python -m experiments.lever_tests > docs/results/lever_tests.txt   # B, C in seconds; A ~4 min, parallel
python -m experiments.lever_tests --quick       # A on 5 days per site, f in {0, 10, 30%}, merge 0.01 m3 (~1 min)

Status: model, synthetic plant, cross-reference (no reference is truth). Same plant, tariff,
catalog and exact DP as experiments.decision_tests (setpoint +0..+3 K per hour, CoC 3/4/6 per day).
Models: WT0+CH1 (fixed fraction), WT1-sat+CH1, WT1-braun+CH1; references: sat and Braun.
Poppe is excluded here: with flexible load a day needs ~1,000 plant solves at ~0.5 s each.
  A. Lever strength: a share f in {0, 10, 20, 30%} of each day's IT energy may be served within
     +-6 h of arrival (same daily IT energy, IT <= 10 MW). 30 days (10 per site).
     lever = 1 - Wmin / Wpriced of the reference (share of daily makeup the operator can remove);
     error = |W_m(u_m) - W_r(u_m)| / W_r(u_m) for the model's own priced plan u_m.
     Outcomes at cap q50 of the reference's own range (as in decision_tests) and at the fixed cap of B.
  B. Fixed permit cap: one daily makeup cap per site for every day and model, equal to the median
     over the site's days and both references of the priced daily makeup at f = 0. 60 days (20 per site).
     Hot days may be infeasible for everyone (correct exclusion is then possible).
  C. Value of information scored by decisions (Phoenix, fixed cap, f = 0): the fixed-fraction model
     corrected with Houston data from the coverage run (ESIF load shape, every 5th hour) against the
     same reference: none; one annual factor; an hourly correction e_r ~ e_m (a + b tdb + c twb).
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from experiments import decision_tests as dt

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived"
FIGDATA = ROOT / "docs" / "results" / "figures"
GRID = DERIVED / "lever_grid.csv.gz"
MODELS = ("WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1")
REFS = ("WT1-sat+CH1", "WT1-braun+CH1")
FLEXES = (0.0, 0.1, 0.2, 0.3)
DAYS_PER_SITE = 20


def build_grid():
    dt.DAYS_PER_SITE = DAYS_PER_SITE
    days = dt.day_inputs()
    sweep = {(d["site"], d["day"]) for i, d in enumerate(days) if i % 2 == 0}      # 10 per site
    jobs = [(d["site"], d["day"], m, d["hours"], f) for d in days for m in MODELS for f in FLEXES
            if f == 0 or (d["site"], d["day"]) in sweep]
    jobs.sort(key=lambda j: (j[2] != "WT1-sat+CH1", -j[4]))                        # slow first
    with ProcessPoolExecutor(max_workers=9) as ex:
        rows = [r for part in ex.map(dt.grid_task, jobs, chunksize=1) for r in part]
    g = pd.DataFrame(rows)
    meta = pd.DataFrame([dict(site=d["site"], day=d["day"], n_eligible=d["n_eligible"],
                              L=";".join(f"{x:.1f}" for x in d["hours"].p_it)) for d in days])
    g.to_csv(GRID, index=False)
    meta.to_csv(DERIVED / "lever_days.csv", index=False)
    print(f"wrote {GRID.relative_to(ROOT)}: {len(g)} grid points, {len(days)} days")


def day_models(gd, L, flex, models=MODELS):
    F, a, base, smax = dt.flex_setup(L, flex)
    lo, hi = dt.bounds(F, a)
    return {m: dt.DayModel(gd[gd.model == m], lo, hi) for m in models}, {m: dt.complete(gd[gd.model == m]) for m in models}


def task(job):
    site, day, flex, gd, L, B_fixed, eps = job
    dt.EPS_W = eps                     # frontier merge tolerance [m3]; coarser only for flexible days in --quick
    dm, comp = day_models(gd, L, flex)
    out = []
    for ref in REFS:
        r = dm[ref]
        r_unc = r.optimum()
        if r_unc is None:
            out += [dict(site=site, day=day, flex=flex, ref=ref, model=m, cap=c, outcome="unknown")
                    for m in MODELS if m != ref for c in ("q50", "fixed")]
            continue
        wmin = r.w_min()
        lever = 1 - wmin / r_unc[0]
        for m in MODELS:
            if m == ref:
                continue
            u = dm[m].optimum()
            base = dict(site=site, day=day, flex=flex, ref=ref, model=m, lever=lever)
            if u is not None:
                w_r, _ = dt.evaluate(u[2], u[3], r.W, r.C)
                base.update(err=(u[0] - w_r) / w_r)
            for cname, B in (("q50", wmin + 0.5 * (r_unc[0] - wmin)), ("fixed", B_fixed)):
                rec, _, _ = dt.classify(dm[m], r, B, comp[m], comp[ref])
                out.append({**base, "cap": cname, **{k: rec.get(k) for k in ("outcome", "violation_rel", "regret_rel")}})
    return out


def priced_w(gd, L):
    dm, _ = day_models(gd, L, 0.0, REFS)
    return {ref: (dm[ref].optimum() or (np.nan,))[0] for ref in REFS}


def calibrations():
    """Houston corrections of the fixed-fraction model toward each reference (ESIF shape, every 5th hour)."""
    H = pd.read_csv(DERIVED / "skeleton_coverage_hours.csv.gz",
                    usecols=["site", "load", "config", "ts", "status", "tdb", "twb", "e"])
    H = H[(H.site == "houston_2023") & (H.load == "esif_shape") & H.status.isin(dt.SOLVED) & (H.e > 0)]
    m = H[H.config == "WT0+CH1"].set_index("ts")
    out = {}
    for ref in REFS:
        r = H[H.config == ref].set_index("ts")
        j = m.join(r[["e"]], rsuffix="_r", how="inner")
        annual = j.e_r.sum() / j.e.sum()
        X = np.column_stack([j.e, j.e * j.tdb, j.e * j.twb])
        coef, *_ = np.linalg.lstsq(X, j.e_r, rcond=None)
        out[ref] = dict(annual=annual, hourly=coef, n=len(j))
    return out


def report_bc(R0, g0, Ls, B_site):
    print("\nB. Fixed permit cap, IT fixed (f = 0), 60 days: outcome counts by reference")
    Bt = R0[R0.cap == "fixed"].groupby(["ref", "model"]).outcome.value_counts().unstack(fill_value=0)
    Bt = Bt.reindex(columns=dt.ORDER, fill_value=0)
    print(Bt.to_string())

    print("\nC. Value of information scored by decisions: fixed fraction in Phoenix, fixed cap, f = 0")
    cal = calibrations()
    C = []
    gp = g0[g0.site == "phoenix_2023"]
    for ref in REFS:
        k = cal[ref]
        print(f"  reference {ref}: Houston hours {k['n']}, annual factor {k['annual']:.3f}, hourly "
              f"a,b,c = {k['hourly'][0]:.3f}, {k['hourly'][1]:+.4f}/K, {k['hourly'][2]:+.4f}/K")
        for name in ("none", "annual", "hourly"):
            res, errs = [], []
            for (s, d), gd in gp.groupby(["site", "day"]):
                gd = gd.copy()
                w = gd.model == "WT0+CH1"
                if name == "annual":
                    gd.loc[w, "e"] *= k["annual"]
                elif name == "hourly":
                    a, b, c2 = k["hourly"]
                    gd.loc[w, "e"] *= a + b * gd.loc[w, "tdb"] + c2 * gd.loc[w, "twb"]
                dm, comp = day_models(gd, Ls[s, d], 0.0, ("WT0+CH1", ref))
                rec, plan, _ = dt.classify(dm["WT0+CH1"], dm[ref], B_site[s], comp["WT0+CH1"], comp[ref])
                res.append(rec["outcome"])
                u = dm["WT0+CH1"].optimum()
                if u is not None:
                    w_r, _ = dt.evaluate(u[2], u[3], dm[ref].W, dm[ref].C)
                    if np.isfinite(w_r):
                        errs.append((u[0] - w_r) / w_r)
            v = pd.Series(res).value_counts()
            C.append(dict(ref=ref, calibration=name, n=len(res), water_error_median=np.median(errs),
                          **{o: int(v.get(o, 0)) for o in dt.ORDER}))
            print(f"    {name:7s} water error median {np.median(errs):+6.1%} | " + "  ".join(f"{o}: {v.get(o, 0)}" for o in dt.ORDER))
    C = pd.DataFrame(C)

    st = "model; synthetic plant, cross-reference"
    Bt.reset_index().assign(status=st).to_csv(FIGDATA / "lever_fixed_cap.csv", index=False)
    C.assign(status=st).to_csv(FIGDATA / "lever_calibration.csv", index=False)
    R0.to_csv(DERIVED / "lever_outcomes_f0.csv", index=False)


def analyse():
    g = pd.read_csv(GRID)
    meta = pd.read_csv(DERIVED / "lever_days.csv")
    Ls = {(r.site, r.day): np.array([float(x) for x in r.L.split(";")]) for r in meta.itertuples()}
    g0 = g[g.flex == 0]
    pw = {k: priced_w(gd, Ls[k]) for k, gd in g0.groupby(["site", "day"])}
    B_site = {s: float(np.nanmedian([v for (s2, _), d in pw.items() if s2 == s for v in d.values()]))
              for s in meta.site.unique()}
    quick = "--quick" in sys.argv
    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    print(f"days: {meta.groupby('site').size().to_dict()}; fixed caps [m3/day]: "
          + ", ".join(f"{s.split('_')[0]} {b:.0f}" for s, b in B_site.items()), flush=True)
    jobs0 = [(s, d, 0.0, gd, Ls[s, d], B_site[s], dt.EPS_W) for (s, d), gd in g0.groupby(["site", "day"])]
    with ProcessPoolExecutor(max_workers=9) as ex:
        R0 = pd.DataFrame([r for part in ex.map(task, jobs0) for r in part])
    report_bc(R0, g0, Ls, B_site)
    sweep_days = sorted({(s, d) for s, d in zip(g.site[g.flex > 0], g.day[g.flex > 0])})
    if quick:                                          # 5 of the 10 sweep days per site
        keep = set()
        for site in meta.site.unique():
            keep |= set([x for x in sweep_days if x[0] == site][::2])
        sweep_days = keep
    flexes = (0.15, 0.3) if quick else tuple(f for f in FLEXES if f > 0)
    if quick:                                          # shares present in the grid: 10% and 30%
        flexes = (0.1, 0.3)
    jobs = [(s, d, f, gd, Ls[s, d], B_site[s], 0.01 if quick else dt.EPS_W)
            for (s, d, f), gd in g[g.flex > 0].groupby(["site", "day", "flex"])
            if (s, d) in set(sweep_days) and any(np.isclose(f, x) for x in flexes)]
    jobs.sort(key=lambda j: -j[2])
    with ProcessPoolExecutor(max_workers=9) as ex:
        Rf = pd.DataFrame([r for part in ex.map(task, jobs, chunksize=1) for r in part])
    sweep = set(sweep_days)
    R = pd.concat([R0[[ (s, d) in sweep for s, d in zip(R0.site, R0.day)]], Rf], ignore_index=True)
    print(f"\nA uses {len(sweep)} days, shares {(0.0,) + flexes}" + (" (quick)" if quick else ""))

    print("\nA. Lever strength vs model error (cap q50 and fixed cap; shares of day-reference pairs)")
    A = []
    for (m, flex), x in R[R.cap == "q50"].groupby(["model", "flex"]):
        y = R[(R.cap == "fixed") & (R.model == m) & (R.flex == flex)]
        e, lev = x.err.abs().median(), x.lever.median()
        row = dict(model=m, flex=flex, n=len(x), err_median=e, lever_median=lev, ratio=e / lev,
                   ff_q50=(x.outcome == "false feasibility").mean(), missed_q50=(x.outcome == "missed feasibility").mean(),
                   ff_fixed=(y.outcome == "false feasibility").mean(), missed_fixed=(y.outcome == "missed feasibility").mean())
        A.append(row)
    A = pd.DataFrame(A)
    for r in A.itertuples():
        print(f"  {r.model:14s} flex {r.flex:4.0%}  lever {r.lever_median:5.1%}  |error| {r.err_median:5.1%}  "
              f"error/lever {r.ratio:5.2f} | q50: breaks {r.ff_q50:4.0%} misses {r.missed_q50:4.0%} | fixed: breaks "
              f"{r.ff_fixed:4.0%} misses {r.missed_fixed:4.0%}  (n={r.n})")
    c = np.corrcoef(A.ratio, A.ff_q50 + A.missed_q50)[0, 1]
    print(f"  correlation of error/lever with (breaks + misses) at q50 across rows: {c:+.2f}")

    st = "model; synthetic plant, cross-reference"
    R.to_csv(DERIVED / "lever_outcomes.csv", index=False)
    A.assign(status=st).to_csv(FIGDATA / "lever_strength.csv", index=False)


if __name__ == "__main__":
    if "--grid" in sys.argv:
        build_grid()
    else:
        analyse()
