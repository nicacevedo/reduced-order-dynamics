"""R1/R6: price vs cap decision tests on the rebuilt plant (exact DP on a discrete grid).

python -m experiments.decision_tests --grid      # ~2 min: plant grids -> data/derived/r1_grid.csv.gz
python -m experiments.decision_tests > docs/results/decision_tests.txt   # analysis (+ figure CSVs)

Problem (one local-standard-time day, hourly; status: model, synthetic plant)
  IT load: ESIF 2019 shape, 10 MW peak (same hour-of-year mapping as the coverage run).
  Decisions: (a) CW setpoint offset o in {0,1,2,3} K above max(twb + 4, 20) C, per hour;
             (b) cycles of concentration CoC in {3, 4, 6} for the day.
             IT load is fixed (FLEX = 0; the flexible-load option of the code is kept but off),
             so every model serves the same IT work.
  Cost: TOU electricity + water supply/scarcity on makeup + discharge on blowdown +
        CoC treatment cost on makeup (TARIFF below; assumptions, not site tariffs).
  Cap: daily makeup <= B. Caps are set from the reference's own range so the reference
       is always feasible: B = Wmin + q (Wunc - Wmin), q in {0.25, 0.5, 0.75}, plus the
       plan's B = 0.9 Wunc (may be below Wmin: correct exclusion possible).
  Solver: exact DP over the cumulative flexible energy; for caps, a Pareto (makeup, cost)
          DP whose terminal frontier answers every cap (makeup merged within 0.01 m3).
  Models: WT0+CH0, WT0+CH1, WT1-braun+CH1, WT1-sat+CH1 against the reference
          WT2-poppe+CH1, and against each ensemble member {sat, Braun, Poppe}+CH1.
  Repair (projected regret): load schedule fixed (no hindsight on moved load); after the
          first hour whose metered cumulative makeup exceeds the plan's prediction, the
          operator may change setpoint offsets and the CoC. D = sum |offset change| [K]
          + |CoC grid steps|. D* = smallest D that meets the cap; Rproj = least reference
          cost within D*.
  Margins (R6): the model plans to B (1 - delta); delta is chosen on half the days (the
          smallest delta with no violations) and tested on the other half, both ways.
"""
from __future__ import annotations

import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived"
FIGDATA = ROOT / "docs" / "results" / "figures"
GRID = DERIVED / "r1_grid.csv.gz"

SITES = {"golden_2019": -7, "houston_2023": -6, "phoenix_2023": -7}   # UTC offset of local standard time
DAYS_PER_SITE = 6
MODELS = ("WT0+CH0", "WT0+CH1", "WT1-braun+CH1", "WT1-sat+CH1", "WT2-poppe+CH1")
APPROX = MODELS[:4]
REF = "WT2-poppe+CH1"
ENSEMBLE = ("WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1")
OFFSETS = (0, 1, 2, 3)
COCS = (3, 4, 6)
STEP = 0.5e6            # W (and 0.5 MWh per hour)
FLEX, WINDOW, P_MAX = 0.0, 6, 10e6
TARIFF = dict(e_off=0.06, e_on=0.14, on_hours=(12, 20),       # $/kWh; on-peak 12:00-20:00 local std time
              water=12.0,                                      # $/m3 makeup: $2 supply + $10 scarcity
              discharge=2.5,                                   # $/m3 blowdown
              treat={3: 0.0, 4: 0.5, 6: 3.0})                  # $/m3 makeup, CoC treatment (assumed)
D_WEIGHTS = dict(setpoint_K=1.0, coc_step=1.0)
CAPS = (("loose", 1.0), ("q75", 0.75), ("q50", 0.50), ("q25", 0.25), ("tight", 0.0), ("below", -1.0))
EPS_W = 1e-4            # m3, Pareto merge tolerance


# ----------------------------------------------------------------------------- days and grids
def day_inputs():
    """Local-standard-time days with every hour >= 1 C dry bulb, 30 per site spread over the year."""
    from rod.inputs.load import esif_it_shape
    from rod.inputs.weather import load_site
    shape = esif_it_shape(2019).to_numpy()
    out = []
    for site, off in SITES.items():
        w = load_site(site)
        n = min(len(w), len(shape))
        w = w.iloc[:n].assign(p_it=shape[:n])
        w.index = w.index + pd.Timedelta(hours=off)
        g = w.groupby(w.index.date)
        ok = [d for d, x in g if len(x) == 24 and np.isfinite(x[["tdb", "twb", "p", "p_it"]].to_numpy()).all()
              and x.tdb.min() >= 1.0]
        pick = [ok[int(i)] for i in np.linspace(0, len(ok) - 1, DAYS_PER_SITE).round()]
        for d in pick:
            x = g.get_group(d)
            out.append(dict(site=site, day=str(d), n_eligible=len(ok), hours=x.reset_index(drop=True)))
    return out


def flex_setup(L, flex=None):
    """Flexible arrivals a_h, flexible total F (grid), service options per hour."""
    flex = FLEX if flex is None else flex
    F = STEP / 1e6 * round(flex * L.sum() / 1e6 / (STEP / 1e6))          # MWh on the 0.5 grid
    a = F * 1e6 * L / L.sum()                                              # W arriving each hour
    base = L - a
    smax = np.floor(np.minimum(P_MAX - base, F * 1e6) / STEP + 1e-9).astype(int)
    return F, a, base, smax


def grid_task(job):
    from rod.plants.skeleton import Options, SkeletonPlant
    site, day, model, hours = job[:4]
    flex = job[4] if len(job) > 4 else FLEX
    plant = SkeletonPlant(Options(*model.split("+")))
    p0 = plant.p
    L = hours.p_it.to_numpy()
    F, a, base, smax = flex_setup(L, flex)
    rows = []
    import time
    for h, r in hours.iterrows():
        t0 = max(r.twb + p0.approach_ctl, p0.t_cws_min)
        for k in range(smax[h] + 1):
            p_it = base[h] + k * STEP
            for o in OFFSETS:
                plant.p = replace(p0, t_cws_fixed=t0 + o)
                t1 = time.perf_counter()
                res = plant.solve(float(p_it), float(r.tdb), float(r.twb), float(r.p))
                v = res.values
                rows.append(dict(site=site, day=day, model=model, h=h, k=k, o=o, status=res.status,
                                 p_it=p_it, p_fac=v.get("p_facility", np.nan), e=v.get("e", np.nan),
                                 drift=v.get("drift", np.nan), tdb=r.tdb, twb=r.twb, t_req=t0 + o,
                                 t_cws=v.get("t_cws", np.nan), t_solve=time.perf_counter() - t1, flex=flex))
    return rows


def build_grid():
    days = day_inputs()
    jobs = [(d["site"], d["day"], m, d["hours"]) for d in days for m in MODELS]
    jobs.sort(key=lambda j: j[2] != REF)
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as ex:
        rows = [r for part in ex.map(grid_task, jobs, chunksize=1) for r in part]
    g = pd.DataFrame(rows)
    meta = pd.DataFrame([dict(site=d["site"], day=d["day"], n_eligible=d["n_eligible"],
                              L=";".join(f"{x:.1f}" for x in d["hours"].p_it)) for d in days])
    DERIVED.mkdir(parents=True, exist_ok=True)
    g.to_csv(GRID, index=False)
    meta.to_csv(DERIVED / "r1_days.csv", index=False)
    print(f"wrote {GRID.relative_to(ROOT)}: {len(g)} grid points")


# ----------------------------------------------------------------------------- costs
def price_e(h):
    lo, hi = TARIFF["on_hours"]
    return TARIFF["e_on"] if lo <= h < hi else TARIFF["e_off"]


def hour_tables(gm, coc):
    """Per hour: arrays [k, o] of makeup [m3] and cost [$] for one model and CoC."""
    W, C = {}, {}
    for h, x in gm.groupby("h"):
        K = x.k.max() + 1
        w = np.full((K, len(OFFSETS)), np.inf)
        c = np.full((K, len(OFFSETS)), np.inf)
        ok = x.p_fac.notna().to_numpy()
        e = x.e.to_numpy() * 3600
        d = x.drift.to_numpy() * 3600
        m = e * coc / (coc - 1.0)
        b = np.maximum(m / coc - d, 0.0)
        m = np.where(m / coc - d >= 0, m, e + d)
        cost = (price_e(h) * x.p_fac.to_numpy() / 1e3 + (TARIFF["water"] + TARIFF["treat"][coc]) * m
                + TARIFF["discharge"] * b)
        ki, oi = x.k.to_numpy(), x.o.to_numpy()
        w[ki[ok], oi[ok]] = m[ok]
        c[ki[ok], oi[ok]] = cost[ok]
        W[h], C[h] = w, c
    return W, C


def bounds(F, a):
    """Cumulative service bounds in grid steps: A(h-6) <= S_h <= A(h+6), S_24 = F."""
    A = np.concatenate([[0.0], np.cumsum(a)]) / STEP          # cumulative arrivals after hour h (index h+1)
    n = len(a)
    lo = [math.ceil(A[max(0, min(n, h + 1 - WINDOW))] - 1e-9) for h in range(n)]
    hi = [math.floor(A[min(n, h + 1 + WINDOW)] + 1e-9) for h in range(n)]
    Fs = round(F * 1e6 / STEP)
    lo[-1] = hi[-1] = Fs
    return lo, hi


def pareto_dp(W, C, lo, hi):
    """Pareto DP over cumulative flexible steps. Returns terminal frontier: list of (w, c, plan)."""
    n = len(W)
    front = {0: [(0.0, 0.0, ())]}
    for h in range(n):
        new = {}
        for S, lst in front.items():
            K = W[h].shape[0]
            for k in range(K):
                S2 = S + k
                if S2 < lo[h] or S2 > hi[h]:
                    continue
                for o in range(len(OFFSETS)):
                    wk, ck = W[h][k, o], C[h][k, o]
                    if not math.isfinite(ck):
                        continue
                    new.setdefault(S2, []).extend((w + wk, c + ck, pl + ((k, o),)) for w, c, pl in lst)
        front = {S: _prune(v) for S, v in new.items()}
    return front.get(lo[-1], [])


def _prune(lst):
    lst.sort(key=lambda t: (t[0], t[1]))
    out, best = [], math.inf
    for t in lst:
        if t[1] < best - 1e-9:
            if out and t[0] - out[-1][0] < EPS_W:
                if t[1] < out[-1][1]:
                    out[-1] = t
                    best = t[1]
                continue
            out.append(t)
            best = t[1]
    return out


def evaluate(plan, coc, tabW, tabC):
    W, C = tabW[coc], tabC[coc]
    w = sum(W[h][k, o] for h, (k, o) in enumerate(plan))
    c = sum(C[h][k, o] for h, (k, o) in enumerate(plan))
    return w, c


def energy(plan, gm):
    idx = gm.set_index(["h", "k", "o"]).p_fac
    return sum(idx.get((h, k, o), np.nan) for h, (k, o) in enumerate(plan)) / 1e6      # MWh


class DayModel:
    """Frontiers of one model on one day: per CoC, terminal (makeup, cost, plan) frontier."""

    def __init__(self, gm, lo, hi):
        self.gm = gm
        self.W, self.C, self.front = {}, {}, {}
        for coc in COCS:
            self.W[coc], self.C[coc] = hour_tables(gm, coc)
            self.front[coc] = pareto_dp(self.W[coc], self.C[coc], lo, hi)

    def optimum(self, cap=math.inf):
        best = None
        for coc, fr in self.front.items():
            for w, c, pl in fr:
                if w <= cap + 1e-9 and (best is None or c < best[1]):
                    best = (w, c, pl, coc)
        return best

    def w_min(self):
        return min(w for fr in self.front.values() for w, _, _ in fr)


def repair(plan, coc, model_plan_w_by_hour, ref, cap):
    """Restricted recourse after detection: offsets and CoC for later hours. Returns (D*, w, c) or None."""
    n = len(plan)
    Wr = {c: ref.W[c] for c in COCS}
    Cr = {c: ref.C[c] for c in COCS}
    cum_ref = np.cumsum([Wr[coc][h][k, o] for h, (k, o) in enumerate(plan)])
    cum_mod = np.cumsum(model_plan_w_by_hour)
    over = np.nonzero(cum_ref > cum_mod + 1e-9)[0]
    h0 = int(over[0]) + 1 if len(over) else n            # first hour that can still change
    w_fix = cum_ref[h0 - 1] if h0 > 0 else 0.0
    c_fix = sum(Cr[coc][h][k, o] for h, (k, o) in enumerate(plan[:h0]))
    best = None
    for coc2 in COCS:
        dcoc = abs(COCS.index(coc2) - COCS.index(coc)) * D_WEIGHTS["coc_step"]
        if h0 >= n and dcoc:
            continue
        # frontier over (D, w, c) for hours h0..n-1
        front = {0.0: [(0.0, 0.0)]}
        for h in range(h0, n):
            k, o_m = plan[h]
            new = {}
            for D, lst in front.items():
                for o in range(len(OFFSETS)):
                    wk, ck = Wr[coc2][h][k, o], Cr[coc2][h][k, o]
                    if not math.isfinite(ck):
                        continue
                    D2 = D + abs(OFFSETS[o] - OFFSETS[o_m]) * D_WEIGHTS["setpoint_K"]
                    new.setdefault(D2, []).extend((w + wk, c + ck) for w, c in lst)
            front = {D: [(w, c) for w, c, _ in _prune([(w, c, ()) for w, c in v])] for D, v in new.items()}
        for D, lst in front.items():
            for w, c in lst:
                if w_fix + w <= cap + 1e-9:
                    cand = (D + dcoc, c_fix + c, w_fix + w)
                    if best is None or cand[0] < best[0] - 1e-9 or (abs(cand[0] - best[0]) < 1e-9 and cand[1] < best[1]):
                        best = cand
    return best


# ----------------------------------------------------------------------------- analysis
SOLVED = ("ok", "limited")


def audit(g):
    """Supported-action audit: per hour, catalog points solved, setpoint attained, distinct states, resource range."""
    rows = []
    for (site, model, day, h), x in g[g.k == 0].groupby(["site", "model", "day", "h"], sort=False):
        sup = x[x.status.isin(SOLVED)]
        att = sup[(sup.t_cws - sup.t_req).abs() < 0.05]
        e = sup.e + sup.drift
        rows.append(dict(site=site, model=model, day=day, h=h, n_supported=len(sup), n_attained=len(att),
                         n_distinct=sup.t_cws.round(1).nunique(),
                         w_range=(e.max() - e.min()) / e.mean() if len(sup) > 1 else 0.0,
                         e_range=(sup.p_fac.max() - sup.p_fac.min()) / sup.p_fac.mean() if len(sup) > 1 else 0.0))
    return pd.DataFrame(rows)


def complete(gm):
    """True if every catalog point of this model-day solved: only then is infeasibility proven."""
    return bool(gm.status.isin(SOLVED).all())


def classify(dm_m, dm_r, B, comp_m, comp_r):
    """Outcome of planning with model m and checking in reference r under daily makeup cap B."""
    plan = dm_m.optimum(B)
    r_opt = dm_r.optimum(B)
    if plan is None:
        if not comp_m:
            return dict(outcome="unknown", why="model catalog incomplete"), None, r_opt
        if r_opt is not None:
            return dict(outcome="missed feasibility"), None, r_opt
        return (dict(outcome="correct exclusion") if comp_r else dict(outcome="unknown", why="reference catalog incomplete")), None, r_opt
    w_r, c_r = evaluate(plan[2], plan[3], dm_r.W, dm_r.C)
    if not math.isfinite(c_r):
        return dict(outcome="unknown", why="plan unsupported in reference"), plan, r_opt
    rec = dict(W_plan=plan[0], W_ref=w_r, violation=w_r - B, violation_rel=(w_r - B) / B, cost_ref=c_r)
    if w_r <= B + 1e-9:
        rec.update(outcome="feasible", regret=c_r - r_opt[1], regret_rel=(c_r - r_opt[1]) / r_opt[1])
    else:
        rec.update(outcome="false feasibility")
    return rec, plan, r_opt


def analyse():
    import time
    g = pd.read_csv(GRID)
    meta = pd.read_csv(DERIVED / "r1_days.csv")
    A = audit(g)
    recs, dec, marg, tdp = [], [], [], []
    for (site, day), gd in g.groupby(["site", "day"], sort=False):
        L = np.array([float(x) for x in meta[(meta.site == site) & (meta.day == day)].L.iloc[0].split(";")])
        F, a, base, smax = flex_setup(L)
        lo, hi = bounds(F, a)
        dm, comp = {}, {}
        for m in MODELS:
            t0 = time.perf_counter()
            dm[m] = DayModel(gd[gd.model == m], lo, hi)
            tdp.append(dict(model=m, dp_s=time.perf_counter() - t0))
            comp[m] = complete(gd[gd.model == m])
        for ref in ENSEMBLE:
            r = dm[ref]
            r_unc = r.optimum()
            if r_unc is None:                                      # no supported reference plan this day
                for m in MODELS:
                    if m != ref:
                        recs += [dict(ref=ref, model=m, site=site, day=day, cap=c, outcome="unknown",
                                      why="no supported reference plan") for c, _ in CAPS]
                continue
            wmin = r.w_min()
            for m in MODELS:
                if m == ref:
                    continue
                mm = dm[m]
                u = mm.optimum()
                if u is not None:                                  # priced (no cap)
                    w_r, c_r = evaluate(u[2], u[3], r.W, r.C)
                    dec.append(dict(ref=ref, model=m, site=site, day=day, cost_ref_opt=r_unc[1], cost_ref_of_plan=c_r,
                                    regret=c_r - r_unc[1], regret_rel=(c_r - r_unc[1]) / r_unc[1],
                                    W_plan=u[0], W_ref_of_plan=w_r, W_ref_opt=r_unc[0], coc_m=u[3], coc_r=r_unc[3]))
                for cname, q in CAPS:
                    B = wmin * 0.98 if q < 0 else wmin + q * (r_unc[0] - wmin)
                    rec, plan, r_opt = classify(mm, r, B, comp[m], comp[ref])
                    rec.update(ref=ref, model=m, site=site, day=day, cap=cname, B=B)
                    if rec["outcome"] == "false feasibility":
                        rep = repair(plan[2], plan[3], [mm.W[plan[3]][h][k, o] for h, (k, o) in enumerate(plan[2])], r, B)
                        if rep is None:
                            rec.update(repair="no admissible repair")
                        else:
                            rec.update(repair="repaired", D_star=rep[0], repair_cost=rep[1] - r_opt[1],
                                       repair_cost_rel=(rep[1] - r_opt[1]) / r_opt[1] if r_opt else np.nan)
                    recs.append(rec)
            # margins: plan to B (1 - delta) at cap q50 of this reference
            B = wmin + 0.5 * (r_unc[0] - wmin)
            r_opt = r.optimum(B)
            for m in MODELS:
                if m == ref:
                    continue
                for delta in DELTAS:
                    mc = dm[m].optimum(B * (1 - delta))
                    row = dict(ref=ref, model=m, site=site, day=day, delta=delta, plan=int(mc is not None))
                    if mc is not None:
                        w_r, c_r = evaluate(mc[2], mc[3], r.W, r.C)
                        row.update(viol=int(w_r > B + 1e-9), unknown=int(not math.isfinite(c_r)),
                                   regret_rel=(c_r - r_opt[1]) / r_opt[1] if w_r <= B + 1e-9 else np.nan)
                    marg.append(row)
    report(A, pd.DataFrame(recs), pd.DataFrame(dec), pd.DataFrame(marg), pd.DataFrame(tdp), g, meta)


DELTAS = (0.0, 0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50)
ORDER = ["feasible", "false feasibility", "missed feasibility", "correct exclusion", "unknown"]


def crossfit(M):
    """Delta chosen on one half of the days (smallest with no violation under every reference), tested on the other."""
    out = []
    days = sorted(M.day.unique())
    halves = (set(days[0::2]), set(days[1::2]))
    for m, x in M.groupby("model", sort=False):
        for a, b in ((0, 1), (1, 0)):
            tr, te = x[x.day.isin(halves[a])], x[x.day.isin(halves[b])]
            v = tr.groupby("delta").viol.max()                   # worst over references and days
            ok = v[v == 0]
            d = float(ok.index.min()) if len(ok) else np.nan
            if not np.isfinite(d):
                out.append(dict(model=m, fold=a, delta=np.nan, ref="none", n=0))
                continue
            t = te[te.delta == d]
            for ref, y in t.groupby("ref"):
                out.append(dict(model=m, fold=a, delta=d, ref=ref, n=len(y), viol=y.viol.mean(),
                                no_plan=1 - y.plan.mean(), unknown=y.unknown.mean(), regret_rel=y.regret_rel.median()))
    return pd.DataFrame(out)


def report(A, R, D, M, T, g, meta):
    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    print(f"days (local standard time, spread over the year): {meta.groupby('site').size().to_dict()} (eligible: all 24 local hours >= 1 C; "
          f"{meta.groupby('site').n_eligible.first().to_dict()})")
    print(f"catalog per hour: setpoint offsets {OFFSETS} K x CoC {COCS} (CoC for the whole day); IT load fixed")
    print(f"tariff: {TARIFF}; repair distance weights: {D_WEIGHTS}")

    print("\n0. Supported-action audit (share of hours; distinct = attained CW temperature differs by >= 0.1 K)")
    for (site, m), x in A.groupby(["site", "model"], sort=False):
        nd = x.n_distinct
        sup = x[x.n_supported >= 2]
        print(f"  {site.split('_')[0]:8s} {m:15s} distinct actions 0: {(nd == 0).mean():4.0%}  1: {(nd == 1).mean():4.0%}  "
              f">=2: {(nd >= 2).mean():4.0%} | all 4 attained {(x.n_attained == 4).mean():4.0%} | "
              f"range across offsets: water {sup.w_range.median():5.1%}, facility power {sup.e_range.median():5.1%} (median hour)")
    print("  CoC 3 -> 6 changes makeup by -20% for every model (basin mass balance, same evaporation).")
    caps = R.drop_duplicates(["ref", "site", "day", "cap"]).pivot_table(index=["ref", "site", "day"], columns="cap", values="B")
    print("  daily makeup range the catalog spans (reference, Wmin / W at priced optimum): median "
          + ", ".join(f"{ref.split('+')[0]} {(caps.xs(ref)['tight'] / caps.xs(ref)['loose']).median():.1%}" for ref in ENSEMBLE))

    print("\n1. Priced (no cap): plan with model m, cost in reference r. Regret = cost_r(u_m) - min cost_r [$/day]")
    for (ref, m), x in D.groupby(["ref", "model"], sort=False):
        print(f"  ref {ref.split('+')[0]:9s} plan {m:15s} n={len(x):2d}  regret median ${x.regret.median():7.1f} "
              f"({x.regret_rel.median():.3%}), max ${x.regret.max():7.1f} ({x.regret_rel.max():.3%}) | own water error "
              f"{((x.W_plan - x.W_ref_of_plan) / x.W_ref_of_plan).median():+.1%}")

    print("\n2. Capped: outcomes (count / days), by cap tightness. Cap B = Wmin + q (Wpriced - Wmin) of the reference;")
    print("   'below' = 0.98 Wmin (reference infeasible). Violation = W_ref(plan) - B; regret on feasible plans only.")
    for ref, gr in R.groupby("ref", sort=False):
        print(f" reference {ref}")
        for m, x in gr.groupby("model", sort=False):
            for cap, y in x.groupby("cap", sort=False):
                c = y.outcome.value_counts()
                s = " ".join(f"{o.split()[0][:5]}:{c.get(o, 0):2d}" for o in ORDER)
                ff, fe = y[y.outcome == "false feasibility"], y[y.outcome == "feasible"]
                extra = ""
                if len(fe):
                    extra += f" | regret med {fe.regret_rel.median():.2%}"
                if len(ff):
                    rp = ff[ff.repair == "repaired"]
                    extra += (f" | viol med {ff.violation.median():.1f} m3 ({ff.violation_rel.median():.1%}) "
                              f"repaired {len(rp)}/{len(ff)}" + (f" D* med {rp.D_star.median():.0f}, cost {rp.repair_cost_rel.median():+.2%}" if len(rp) else ""))
                print(f"  {m:15s} {cap:6s} n={len(y):2d} {s}{extra}")

    print("\n3. Matrix at cap q50: false feasibility / returned plans (plan-with rows x check-in columns)")
    q = R[R.cap == "q50"]
    tab = q.groupby(["model", "ref"]).apply(lambda y: f"{(y.outcome == 'false feasibility').sum()}/{y.outcome.isin(['feasible', 'false feasibility']).sum()}",
                                           include_groups=False).unstack("ref").reindex(list(MODELS))
    print(tab.fillna("-").to_string())

    print("\n4. Margins, cap q50: delta chosen on half the days (no violation under any reference), tested on the other half")
    O = crossfit(M)
    for (m, fold), x in O.groupby(["model", "fold"], sort=False):
        if not np.isfinite(x.delta.iloc[0]):
            print(f"  {m:15s} fold {fold}: no delta <= {max(DELTAS):.0%} gives zero training violations")
            continue
        print(f"  {m:15s} fold {fold}: delta {x.delta.iloc[0]:.0%} -> " + "  ".join(
            f"{r.ref.split('+')[0]}: viol {r.viol:.0%} no-plan {r.no_plan:.0%} regret {r.regret_rel:.2%}" for r in x.itertuples()))
    ins = M.groupby(["model", "delta"]).agg(viol=("viol", "mean"), regret=("regret_rel", "median"), no_plan=("plan", lambda v: 1 - v.mean()))

    print("\n5. Cost of each model (this machine): plant solve per catalog point, DP per day")
    for m in MODELS:
        print(f"  {m:15s} solve median {g[g.model == m].t_solve.median() * 1e3:7.2f} ms  "
              f"DP median {T[T.model == m].dp_s.median():.2f} s")

    FIGDATA.mkdir(parents=True, exist_ok=True)
    A.to_csv(DERIVED / "r1_audit.csv", index=False)
    R.to_csv(DERIVED / "r1_outcomes.csv", index=False)
    D.to_csv(DERIVED / "r1_priced.csv", index=False)
    M.to_csv(DERIVED / "r1_margins.csv", index=False)
    st = "model; synthetic plant, cross-reference (no reference is truth)"
    A.groupby(["site", "model"]).agg(share_0=("n_distinct", lambda v: (v == 0).mean()), share_1=("n_distinct", lambda v: (v == 1).mean()),
                                    share_2plus=("n_distinct", lambda v: (v >= 2).mean()), water_range_median=("w_range", "median"),
                                    power_range_median=("e_range", "median")).reset_index().assign(status=st).to_csv(FIGDATA / "r1_audit.csv", index=False)
    R.groupby(["ref", "model", "cap", "outcome"]).size().rename("count").reset_index().assign(status=st).to_csv(FIGDATA / "r1_outcomes.csv", index=False)
    ins.reset_index().assign(status=st).to_csv(FIGDATA / "r1_margins_insample.csv", index=False)
    O.assign(status=st).to_csv(FIGDATA / "r1_margins_crossfit.csv", index=False)
    pd.DataFrame([dict(model=m, solve_ms=g[g.model == m].t_solve.median() * 1e3, dp_s=T[T.model == m].dp_s.median())
                  for m in MODELS]).assign(status="measured runtime, this machine").to_csv(FIGDATA / "r1_runtime.csv", index=False)


if __name__ == "__main__":
    if "--grid" in sys.argv:
        build_grid()
    else:
        analyse()
