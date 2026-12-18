"""E2/E3: conservation and annual coverage of the skeleton plant and the v6 reference.

python -m experiments.skeleton_coverage > docs/results/skeleton_coverage.txt
python -m experiments.skeleton_coverage --from-csv   # report only, from the saved hours
python -m experiments.skeleton_coverage --add WT1-braun+CH2   # solve listed configs, merge, report
ROD_STRIDE=1 python -m experiments.skeleton_coverage > docs/results/skeleton_coverage_full.txt   # all 8,760 h
(per-hour rows: data/derived/skeleton_coverage_hours[_full].csv.gz, not in git)

Sites: Golden CO 2019 (NREL ESIF weather station, 82.2 kPa), Houston 2023
and Phoenix 2023 (NOAA ISD). Loads: constant 10 MW IT, and the 2019 ESIF IT
shape scaled to a 10 MW peak (by hour of year at every site; a load
trajectory, not a site record). Every 5th hour is solved (1,752 hours per
year; 5 and 24 are coprime so every hour of the day is sampled); annual
totals are the sample sums x 5.

Status per hour (rod.core.trace): ok, limited (a setpoint or command not
attained), unsupported (outside a component's declared domain; values may
still be reported as extrapolations), failed (numerical). The v6 reference
plant is run with default commands except the CW setpoint, which follows the
same law as the skeleton (max(twb + 4, 20) C, capped at its 34 C limit);
its validate_inputs domain decides unsupported hours.
"""
from __future__ import annotations

import math
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

STRIDE = int(os.environ.get("ROD_STRIDE", "5"))   # 5: every 5th hour (speed option); 1: full year
CONFIGS = ("WT0+CH0", "WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1", "WT1-braun+CH2",
           "v6-reference")
SAME_HOURS = ("WT0+CH0", "WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1")   # WUE comparison set
LOADS = ("const_10MW", "esif_shape")
ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived"
HOURS_FILE = "skeleton_coverage_hours.csv.gz" if STRIDE == 5 else f"skeleton_coverage_hours_stride{STRIDE}.csv.gz"
if STRIDE == 1:
    HOURS_FILE = "skeleton_coverage_hours_full.csv.gz"


def inputs(site, load):
    from rod.inputs.load import esif_it_shape
    from rod.inputs.weather import load_site
    w = load_site(site)
    if load == "const_10MW":
        p_it = np.full(len(w), 10e6)
    else:
        shape = esif_it_shape(2019).to_numpy()
        n = min(len(shape), len(w))
        p_it = np.full(len(w), np.nan)
        p_it[:n] = shape[:n]
    df = w.assign(p_it=p_it).iloc[::STRIDE]
    return df, w.attrs["qc"]


def run_v6(df):
    import dc_plant as dp
    P = dp.Params()
    rows = []
    for ts, r in df.iterrows():
        rec = dict(ts=ts, status="ok", note="")
        if not np.isfinite([r.tdb, r.twb, r.p, r.p_it]).all():
            rec.update(status="missing")
            rows.append(rec)
            continue
        cmd = replace(dp.Commands(), tcws=min(max(r.twb + 4.0, 20.0), 34.0))
        inp = dp.Inputs(p_it=float(r.p_it), tdb=float(r.tdb), twb=float(r.twb), p_atm=float(r.p))
        try:
            pt = dp.plant_point(inp, cmd, P)
            flags = dp.check_point(pt, inp, cmd, P)
            rec.update(status="limited" if flags else "ok", note="; ".join(str(f[0]) for f in flags),
                       p_it=pt["pit"], p_facility=pt["pg"], e=pt["e"], drift=pt["d"],
                       makeup=pt["m"], blowdown=pt["b"], t_cws=pt["t_cw_supply"], bal=math.nan)
        except dp.Infeasible as exc:
            rec.update(status="unsupported", note=str(exc))
        except dp.NumericalFailure as exc:
            rec.update(status="failed", note=str(exc))
        rows.append(rec)
    return rows


def run_skeleton(df, config):
    from rod.plants.skeleton import Options, SkeletonPlant
    tower, chiller = config.split("+")
    plant = SkeletonPlant(Options(tower, chiller))
    rows = []
    for ts, r in df.iterrows():
        rec = dict(ts=ts, status="ok", note="")
        if not np.isfinite([r.tdb, r.twb, r.p, r.p_it]).all():
            rec.update(status="missing")
            rows.append(rec)
            continue
        res = plant.solve(float(r.p_it), float(r.tdb), float(r.twb), float(r.p))
        v = res.values
        notes = [lim for e in res.trace for lim in e.limits] + [e.note for e in res.trace
                                                                 if e.status in ("unsupported", "failed")]
        rec.update(status=res.status, note="; ".join(n for n in notes if n))
        if v:
            bal = max(abs(b) for e in res.trace for k, b in e.balances.items()
                      if k in ("energy", "water_side", "site_energy"))     # W-valued balances
            rec.update(p_it=v["it"], p_facility=v["p_facility"], e=v["e"], drift=v["drift"],
                       makeup=v["makeup"], blowdown=v["blowdown"], t_cws=v["t_cws"], fan_s=v["fan_s"],
                       bal=bal / v["p_facility"])
        rows.append(rec)
    return rows


def task(args):
    site, load, config = args
    df, qc = inputs(site, load)
    rows = run_v6(df) if config == "v6-reference" else run_skeleton(df, config)
    out = pd.DataFrame(rows)
    out.insert(0, "config", config)
    out.insert(0, "load", load)
    out.insert(0, "site", site)
    for col in ("tdb", "twb", "p"):
        out[col] = df[col].to_numpy()
    for col in ("p_it", "p_facility", "e", "drift", "makeup", "blowdown", "t_cws", "fan_s", "bal"):
        if col not in out:
            out[col] = np.nan
    return out, qc


def summarize(g):
    n = len(g)
    c = Counter(g.status)
    solved = g[g.p_facility.notna()] if "p_facility" in g else g.iloc[0:0]
    it = solved.p_it.sum() * STRIDE / 1e6          # MWh (1-h steps)
    fac = solved.p_facility.sum() * STRIDE / 1e6
    cons = (solved.e + solved.drift).sum() * 3600 * STRIDE
    wd = solved.makeup.sum() * 3600 * STRIDE
    non_ok = solved.status != "ok"
    share = ((solved.e + solved.drift)[non_ok].sum() / (solved.e + solved.drift).sum()) if len(solved) else math.nan
    return dict(n=n, ok=c["ok"], limited=c["limited"], unsupported=c["unsupported"], failed=c["failed"],
                missing=c["missing"], it_MWh=it, PUE=fac / it if it else math.nan, cons_m3=cons, wd_m3=wd,
                WUE_cons=cons * 1000 / (it * 1000) if it else math.nan,
                WUE_wd=wd * 1000 / (it * 1000) if it else math.nan, water_share_non_ok=share,
                max_rel_balance=float(np.nanmax(solved.bal)) if "bal" in solved and solved.bal.notna().any() else math.nan)


def solve_all(configs=CONFIGS):
    from rod.inputs.weather import SITES
    jobs = [(s, ld, c) for s in SITES for ld in LOADS for c in configs]
    jobs.sort(key=lambda j: j[2] != "WT2-poppe+CH1")      # slow jobs first
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as ex:
        results = list(ex.map(task, jobs))
    hours = pd.concat([r[0] for r in results], ignore_index=True)
    qcs = {site: qc for (site, _, _), (_, qc) in zip(jobs, results)}
    path = DERIVED / HOURS_FILE
    if set(configs) != set(CONFIGS) and path.exists():          # --add: merge into the saved hours
        old = pd.read_csv(path, parse_dates=["ts"])
        hours = pd.concat([old[~old.config.isin(configs)], hours], ignore_index=True)
        cats = list(CONFIGS) + [c for c in dict.fromkeys(hours.config) if c not in CONFIGS]
        hours["config"] = pd.Categorical(hours.config, categories=cats, ordered=True)
        hours = hours.sort_values(["site", "load", "config", "ts"], kind="stable").reset_index(drop=True)
        hours["config"] = hours.config.astype(str)
    DERIVED.mkdir(parents=True, exist_ok=True)
    hours.to_csv(DERIVED / HOURS_FILE, index=False)
    return hours, qcs


def report(hours, qcs):
    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    print("weather QC:")
    for s, qc in qcs.items():
        print(f"  {s}: " + ", ".join(f"{k}={v}" for k, v in qc.items() if k != "source"))
    w = hours.drop_duplicates(["site", "ts"])
    print(f"sampled weather (every {STRIDE}th hour): tdb / twb percentiles 1-50-99, pressure")
    for s, g in w.groupby("site"):
        print(f"  {s:13s} tdb {np.nanpercentile(g.tdb, 1):6.1f} {np.nanpercentile(g.tdb, 50):6.1f} "
              f"{np.nanpercentile(g.tdb, 99):6.1f}   twb {np.nanpercentile(g.twb, 1):6.1f} "
              f"{np.nanpercentile(g.twb, 50):6.1f} {np.nanpercentile(g.twb, 99):6.1f}   p {g.p.mean() / 1e3:6.1f} kPa")

    S = pd.DataFrame([dict(site=s, load=ld, config=c, **summarize(g))
                      for (s, ld, c), g in hours.groupby(["site", "load", "config"], sort=False)])
    pd.set_option("display.width", 250)
    for ld in LOADS:
        print(f"\nE3 coverage and annual totals over each configuration's solved hours, load = {ld}")
        print(f"(hours = sampled hours; totals x{STRIDE}; water_share_non_ok = share of water from limited or")
        print(" unsupported-but-solved hours)")
        t = S[S.load == ld].set_index(["site", "config"]).drop(columns="load")
        print(t.to_string(float_format=lambda x: f"{x:.4g}"))

    print("\nE2 conservation: largest |balance| / facility power over all solved skeleton hours")
    sk = hours[hours.config != "v6-reference"]
    print(f"  {np.nanmax(sk.bal):.2e} over {sk.bal.notna().sum()} hour-solves")

    print("\nReasons for non-ok hours (top 6 per configuration, all sites and loads)")
    for c, g in hours[hours.status.isin(["limited", "unsupported", "failed"])].groupby("config", sort=False):
        top = Counter(n.split(":")[0][:80] for n in g.note.fillna("")).most_common(6)
        print(f"  {c}: " + " | ".join(f"{k or '(none)'} x{v}" for k, v in top))

    print("\nSame hours for the five CH0/CH1 skeleton configurations (hours solved by all five): WUE")
    print("consumption and withdrawal [L/kWh_IT], PUE, and ratio of consumption to WT2-poppe+CH1")
    sk = hours[hours.config.isin(SAME_HOURS) & hours.p_facility.notna()]
    for (s, ld), g in sk.groupby(["site", "load"], sort=False):
        n_cfg = g.groupby("ts").config.nunique()
        common = n_cfg[n_cfg == len(SAME_HOURS)].index
        gc = g[g.ts.isin(common)]
        agg = gc.groupby("config", sort=False).apply(
            lambda x: pd.Series(dict(cons=(x.e + x.drift).sum() * 3.6e9 / x.p_it.sum(),
                                     wd=x.makeup.sum() * 3.6e9 / x.p_it.sum(),
                                     pue=x.p_facility.sum() / x.p_it.sum())), include_groups=False)
        ref = agg.loc["WT2-poppe+CH1", "cons"]
        print(f"  {s:13s} {ld:10s} n={len(common):4d}  " + "  ".join(
            f"{c} {r.cons:.3f}/{r.wd:.3f} PUE {r.pue:.4f} ({r.cons / ref:.3f})" for c, r in agg.iterrows()))
    print(f"\nper-hour rows: data/derived/{HOURS_FILE}")


def main():
    import sys
    if "--add" in sys.argv:
        configs = tuple(a for a in sys.argv[sys.argv.index("--add") + 1:] if not a.startswith("--"))
        hours, qcs = solve_all(configs)
    elif "--from-csv" in sys.argv:
        hours = pd.read_csv(DERIVED / HOURS_FILE, parse_dates=["ts"])
        from rod.inputs.weather import SITES, load_site
        qcs = {site: load_site(site).attrs["qc"] for site in SITES}
    else:
        hours, qcs = solve_all()
    report(hours, qcs)


if __name__ == "__main__":
    main()
