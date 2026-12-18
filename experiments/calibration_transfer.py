"""Calibration transfer: match a simple model to Poppe in Houston, then use it in Phoenix and Golden.

python -m experiments.calibration_transfer > docs/results/calibration_transfer.txt   # seconds

Input: per-hour rows of the coverage run (every 5th hour of each measured weather year,
data/derived/skeleton_coverage_hours.csv.gz). For each site and load, hours solved (ok or
limited) by the model and by WT2-poppe+CH1 (common hours). One multiplicative factor s on
water is fitted so the model's Houston WUE (consumption) equals Poppe's; no refit elsewhere.
Reported: WUE gap relative to Poppe before and after, per site. Model-to-model comparison
(Poppe is a comparator, not truth), synthetic plant, sampled hours. Recomputes the R7 arithmetic
(which used rounded summaries) from the per-hour rows.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HOURS = ROOT / "data" / "derived" / "skeleton_coverage_hours.csv.gz"
FIGDATA = ROOT / "docs" / "results" / "figures"
REF = "WT2-poppe+CH1"
MODELS = ("WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1")
FIT_SITE = "houston_2023"


def wue(g):
    return (g.e + g.drift).sum() * 3.6e9 / g.p_it.sum()      # L per kWh IT


def main():
    H = pd.read_csv(HOURS, usecols=["site", "load", "config", "ts", "status", "p_it", "p_facility", "e", "drift"])
    H = H[H.status.isin(["ok", "limited"]) & np.isfinite(H.p_facility) & (H.p_it > 0)]
    rows = []
    for load, gl in H.groupby("load"):
        for m in MODELS:
            gap = {}
            for site, gs in gl.groupby("site"):
                a, r = gs[gs.config == m], gs[gs.config == REF]
                common = np.intersect1d(a.ts, r.ts)
                a, r = a[a.ts.isin(common)], r[r.ts.isin(common)]
                gap[site] = (wue(a), wue(r), len(common))
            s = gap[FIT_SITE][1] / gap[FIT_SITE][0]
            for site, (wm, wr, n) in gap.items():
                rows.append(dict(load=load, model=m, site=site, hours=n, wue_model=wm, wue_poppe=wr, factor=s,
                                 gap_before=wm / wr - 1, gap_after=s * wm / wr - 1))
    R = pd.DataFrame(rows)
    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    print("WUE consumption gap relative to Poppe (common hours), before -> after the Houston factor")
    for (load, m), g in R.groupby(["load", "model"], sort=False):
        print(f"  {load:11s} {m:14s} factor {g.factor.iloc[0]:.3f}  " + "  ".join(
            f"{x.site.split('_')[0]} {x.gap_before:+6.1%} -> {x.gap_after:+6.1%} (n={x.hours})" for x in g.itertuples()))
    R.assign(status="model; model-to-model, sampled hours").to_csv(FIGDATA / "calibration_transfer.csv", index=False)


if __name__ == "__main__":
    main()
