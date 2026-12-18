"""Deck figures F1-F20: SVG + PNG (1600 x 900 px) + CSV of the plotted values.

python -m experiments.figures            # all figures whose inputs exist
python -m experiments.figures F5 F11     # selected figures

Inputs: docs/results/*.txt, docs/results/tower_benchmark_points.csv (local, from
experiments.tower_benchmark), data/derived/skeleton_coverage_hours.csv.gz (local, every 5th hour,
from experiments.skeleton_coverage), and the outputs of experiments.decision_tests,
.pilot_information and .calibration_transfer. Outputs: docs/results/figures/<id>.svg,
.png and .csv; CSVs that would repeat external data point by point (Almería points, hourly
weather) go to data/derived/figures/ instead and are listed as local in the README.
No titles inside images (the slide carries the title); the status is in each CSV.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "results"
OUT = RES / "figures"
LOCAL = ROOT / "data" / "derived" / "figures"
FULL = ROOT / "data" / "derived" / "skeleton_coverage_hours.csv.gz"     # every 5th hour (full year not run)

INK, WATER, ELEC, NEUTRAL, GRIDC, BG = "#14213D", "#23698A", "#A85A22", "#6B7280", "#D9D5C8", "#F7F6F1"
TOWER = {"WT0": ("fixed fraction", "#6B7280"), "WT1-sat": ("saturated exit", "#A85A22"),
         "WT1-braun": ("Braun", "#8FC3DC"), "WT2-poppe": ("Poppe", "#23698A")}
CAMP = {"Exp1": "#8FC3DC", "Exp2": "#23698A", "Exp3": "#14213D"}
SITE = {"golden_2019": "Golden 2019", "houston_2023": "Houston 2023", "phoenix_2023": "Phoenix 2023"}
STATUS_COL = {"ok": "#23698A", "limited": "#8FC3DC", "unsupported": "#A85A22", "failed": "#7F1D1D",
              "missing": "#D9D5C8"}
README = []

plt.rcParams.update({"font.family": "sans-serif", "font.size": 22, "axes.labelsize": 22, "xtick.labelsize": 20,
                     "ytick.labelsize": 20, "legend.fontsize": 19, "axes.edgecolor": NEUTRAL,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "text.color": INK,
                     "axes.grid": True, "grid.color": GRIDC, "grid.linewidth": 1.0, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.facecolor": BG, "axes.facecolor": BG,
                     "savefig.facecolor": BG, "svg.fonttype": "none", "svg.hashsalt": "rod"})


def fig(wide=False, **kw):
    return plt.subplots(figsize=(16, 7 if wide else 9), dpi=100, **kw)


def save(f, fid, data, note, status, cmd, local=False):
    OUT.mkdir(parents=True, exist_ok=True)
    f.savefig(OUT / f"{fid}.svg", metadata={"Date": None})
    f.savefig(OUT / f"{fid}.png", dpi=100)
    plt.close(f)
    d = data.copy()
    if "status" not in d:
        d["status"] = status
    tgt = (LOCAL if local else OUT) / f"{fid}.csv"
    tgt.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(tgt, index=False)
    README.append((fid, note, status, cmd, "local (data/derived/figures)" if local else "docs/results/figures"))
    print(f"{fid}: {note}")


def label_end(ax, x, y, text, color, dx=0.0):
    ax.annotate(text, (x, y), xytext=(6 + dx, 0), textcoords="offset points", va="center", color=color, fontsize=19)


# ----------------------------------------------------------------------------- tower (F1-F4)
def tower_points():
    p = RES / "tower_benchmark_points.csv"
    return pd.read_csv(p) if p.exists() else None


def F1():
    P = tower_points()
    if P is None:
        return
    f, axs = plt.subplots(1, 4, figsize=(16, 7), dpi=100, sharex=True, sharey=True)
    rows, summ = [], []
    for ax, (key, col) in zip(axs, (("WT0", "cond_WT0-f1_lh"), ("WT1-sat", "cond_WT1-sat_lh"),
                                    ("WT1-braun", "cond_WT1-braun_lh"), ("WT2-poppe", "cond_WT2-poppe_lh"))):
        lim = [0, 420]
        ax.fill_between(lim, [0, 0.9 * 420], [0, 1.1 * 420], color=GRIDC, alpha=0.6, lw=0)
        ax.plot(lim, lim, color=NEUTRAL, lw=1.5, ls="--")
        for c, g in P.groupby("campaign"):
            ax.scatter(g.lost_lh_meas, g[col], s=26, color=CAMP[c], label=c, edgecolor="white", lw=0.4)
        e = (P[col] - P.lost_lh_meas) / P.lost_lh_meas
        ok = e.notna()
        ax.text(0.04, 0.96, f"{TOWER[key][0]}\nMAPE {e[ok].abs().mean():.1%}\nbias {e[ok].mean():+.1%}",
                transform=ax.transAxes, va="top", fontsize=18)
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        ax.set_aspect("equal")
        ax.set_xticks([0, 200, 400])
        summ.append(dict(model=TOWER[key][0], n=int(ok.sum()), mape=e[ok].abs().mean(), bias=e[ok].mean()))
        rows += [dict(model=TOWER[key][0], campaign=c, index=i, measured_lh=m, predicted_lh=y)
                 for c, i, m, y in zip(P.campaign, P["index"], P.lost_lh_meas, P[col])]
    axs[0].set_ylabel("predicted water loss [L/h]")
    for ax in axs:
        ax.set_xlabel("measured [L/h]")
    axs[-1].legend(loc="lower right", frameon=False, fontsize=16, handletextpad=0.1)
    f.tight_layout()
    pd.DataFrame(summ).assign(status="validated").to_csv(OUT / "F1_summary.csv", index=False)
    save(f, "F1", pd.DataFrame(rows), "tower water at measured duty and airflow, 4 models, Almería 165 points "
         "(shaded: ±10%)", "validated", "python -m experiments.figures F1", local=True)


def F2():
    P = tower_points()
    if P is None:
        return
    bins = pd.cut(P.rh, [0, .2, .3, .45, 1], labels=["< 0.2", "0.2–0.3", "0.3–0.45", "> 0.45"])
    f, ax = fig()
    rows = []
    for i, (key, col) in enumerate((("WT0", "cond_WT0-f1_lh"), ("WT1-sat", "cond_WT1-sat_lh"),
                                    ("WT1-braun", "cond_WT1-braun_lh"), ("WT2-poppe", "cond_WT2-poppe_lh"))):
        e = ((P[col] - P.lost_lh_meas) / P.lost_lh_meas * 100).groupby(bins, observed=False).mean()
        x = np.arange(4) + (i - 1.5) * 0.2
        ax.bar(x, e.values, width=0.18, color=TOWER[key][1], label=TOWER[key][0])
        rows += [dict(model=TOWER[key][0], rh_bin=b, mean_error_pct=v,
                      n=int((bins == b).sum())) for b, v in e.items()]
    ax.axhline(0, color=INK, lw=1.2)
    ax.set_xticks(range(4), [f"RH {b}\n(n={int((bins == b).sum())})" for b in bins.cat.categories])
    ax.set_ylabel("mean error of water loss [%]")
    ax.legend(frameon=False, ncol=4, loc="upper left")
    f.tight_layout()
    save(f, "F2", pd.DataFrame(rows), "tower water bias by ambient relative humidity", "validated",
         "python -m experiments.figures F2")


def _bench_text():
    return (RES / "tower_benchmark.txt").read_text()


def F3():
    P = tower_points()
    if P is None:
        return
    txt = _bench_text()
    rows = []
    for key in ("WT1-sat", "WT1-braun", "WT2-poppe"):
        err = (P[f"fwd_loco_{key}_t_out"] - P.t_out_meas).abs()
        for c, g in err.groupby(P.campaign):
            rows.append(dict(model=TOWER[key][0], heldout=c, n=len(g), mae_K=g.mean()))
        rows.append(dict(model=TOWER[key][0], heldout="pooled", n=len(err), mae_K=err.mean()))
    for name, pat in (("constant effectiveness", r"LOCO: fit without (Exp\d)\s+.*?const effectiveness [\d.]+: n=(\d+)\s+bias=\S+\s+mae=([\d.]+)"),
                      ("constant approach", r"LOCO: fit without (Exp\d)\s+const approach [\d.]+ K: n=(\d+)\s+bias=\S+\s+mae=([\d.]+)")):
        m = re.findall(pat, txt, flags=re.S)
        fold = [dict(model=name, heldout=c, n=int(n), mae_K=float(v)) for c, n, v in m]
        rows += fold
        rows.append(dict(model=name, heldout="pooled", n=sum(r["n"] for r in fold),
                         mae_K=sum(r["n"] * r["mae_K"] for r in fold) / sum(r["n"] for r in fold)))
    D = pd.DataFrame(rows)
    order = ["saturated exit", "Braun", "Poppe", "constant effectiveness", "constant approach"]
    colors = [TOWER["WT1-sat"][1], TOWER["WT1-braun"][1], TOWER["WT2-poppe"][1], NEUTRAL, NEUTRAL]
    f, ax = fig()
    for i, (m, c) in enumerate(zip(order, colors)):
        pooled = D[(D.model == m) & (D.heldout == "pooled")].mae_K.iloc[0]
        ax.barh(i, pooled, color=c, height=0.6)
        pts = D[(D.model == m) & (D.heldout != "pooled")]
        ax.text(max(pooled, pts.mae_K.max()) + 0.1, i, f"{pooled:.2f} K", va="center", fontsize=20)
        ax.scatter(pts.mae_K, [i] * len(pts), color=INK, s=60, zorder=3, marker="o", facecolor="white", lw=1.5)
    u = float((0.03 + 0.005 * P.t_out_meas).median())
    ax.axvline(u, color=WATER, ls="--", lw=1.6)
    ax.text(u + 0.05, len(order) - 0.45, f"instrument uncertainty ≈ {u:.2f} K", color=WATER, fontsize=18)
    ax.set_yticks(range(len(order)), order)
    ax.invert_yaxis()
    ax.set_xlabel("held-out outlet water temperature, mean absolute error [K]")
    ax.text(0.98, 0.02, "bar: pooled · dots: each held-out campaign", transform=ax.transAxes, ha="right", fontsize=17, color=NEUTRAL)
    f.tight_layout()
    save(f, "F3", D, "held-out tower outlet temperature, leave-one-campaign-out", "validated",
         "python -m experiments.figures F3")


def F4():
    txt = _bench_text()
    blk = txt.split("E. pue_wue Braun replay")[1]
    pct = re.search(r"percent airflow.*?canonical c=1.308\s+Exp1 RMSE\s+([\d.]+) K.*?Exp2 RMSE\s+([\d.]+) K.*?Exp3 RMSE\s+([\d.]+) K", blk, re.S)
    hz = re.search(r"read in Hz, 101325 Pa.*?canonical c=1.308\s+Exp1 RMSE\s+([\d.]+) K.*?Exp2 RMSE\s+([\d.]+) K.*?Exp3 RMSE\s+([\d.]+) K", blk, re.S)
    D = pd.DataFrame([dict(campaign=f"Exp{i + 1}", reading=r, rmse_K=float(m.group(i + 1)))
                      for r, m in (("fan formula in percent", pct), ("fan formula in Hz", hz)) for i in range(3)])
    f, ax = fig()
    x = np.arange(3)
    for j, (r, c) in enumerate((("fan formula in percent", NEUTRAL), ("fan formula in Hz", WATER))):
        v = D[D.reading == r].rmse_K.to_numpy()
        ax.bar(x + (j - 0.5) * 0.36, v, width=0.34, color=c, label=r)
        for xi, vi in zip(x, v):
            ax.text(xi + (j - 0.5) * 0.36, vi + 0.12, f"{vi:.2f}", ha="center", fontsize=20)
    ax.set_xticks(x, ["Exp1", "Exp2", "Exp3"])
    ax.set_ylabel("outlet temperature RMSE [K]\n(Braun, canonical c = 1.308, no refit)")
    ax.legend(frameon=False)
    f.tight_layout()
    save(f, "F4", D, "the same Braun model with the fan formula read in percent vs Hz", "corrected",
         "python -m experiments.figures F4")


# ----------------------------------------------------------------------------- plant (F5-F11)
def full_hours():
    return pd.read_csv(FULL, parse_dates=["ts"]) if FULL.exists() else None


def F5():
    P, H = tower_points(), full_hours()
    if P is None or H is None:
        return
    from scipy.spatial import ConvexHull
    pil = pd.DataFrame(dict(dep=P.tdb - P.twb, gl=P.m_da_hz / P.m_w))
    hull = ConvexHull(pil[["dep", "gl"]].to_numpy())
    H = H[(H.load == "const_10MW") & H.status.isin(["ok", "limited"])]
    a = H[H.config == "WT2-poppe+CH1"].set_index(["site", "ts"])
    b = H[H.config == "WT1-sat+CH1"].set_index(["site", "ts"])
    j = a.join(b[["e", "drift"]], rsuffix="_sat", how="inner").reset_index()
    j["ratio"] = (j.e + j.drift) / (j.e_sat + j.drift_sat)
    j["dep"] = j.tdb - j.twb
    j["gl"] = j.fan_s * 800.0 / 600.0          # skeleton design m_da 800 kg/s, m_cw 600 kg/s
    f, ax = fig()
    sc = ax.scatter(j.dep, j.gl, c=j.ratio, cmap="cividis_r", s=6, vmin=0.6, vmax=1.05, rasterized=True)
    hv = pil.to_numpy()[hull.vertices]
    ax.fill(hv[:, 0], hv[:, 1], color=NEUTRAL, alpha=0.25, lw=2, ec=NEUTRAL)
    ax.scatter(pil.dep, pil.gl, s=14, color=NEUTRAL)
    ax.text(hv[:, 0].mean(), hv[:, 1].max() + 0.06, "pilot tower, 165 points", color=INK, fontsize=19, ha="center")
    cb = f.colorbar(sc, ax=ax, pad=0.01)
    cb.set_label("Poppe ÷ saturated-exit water, same hour")
    ax.set_xlabel("wet-bulb depression, dry bulb − wet bulb [K]")
    ax.set_ylabel("air-to-water mass ratio G/L [–]")
    f.tight_layout()
    inside = _in_hull(hull, j[["dep", "gl"]].to_numpy())
    print(f"  F5: {inside.mean():.1%} of skeleton hours fall inside the pilot hull; ratio median inside "
          f"{j.ratio[inside].median():.3f}, outside {j.ratio[~inside].median():.3f}")
    out = j[["site", "ts", "dep", "gl", "ratio"]].assign(inside_pilot_hull=inside)
    pd.DataFrame([dict(site=s, hours=len(g), inside_share=g.inside_pilot_hull.mean(),
                       ratio_median_inside=g.ratio[g.inside_pilot_hull].median(),
                       ratio_median_outside=g.ratio[~g.inside_pilot_hull].median())
                  for s, g in out.groupby("site")]).assign(status="model").to_csv(OUT / "F5_summary.csv", index=False)
    save(f, "F5", out, "validated (pilot) domain vs data-center hours; colour = Poppe/sat-exit water", "model",
         "python -m experiments.figures F5", local=True)


def _in_hull(hull, pts):
    eq = hull.equations
    return np.all(pts @ eq[:, :2].T + eq[:, 2] <= 1e-12, axis=1)


def F6():
    H = full_hours()
    if H is None:
        return
    H = H[(H.load == "const_10MW") & H.status.isin(["ok", "limited"]) & H.config.str.endswith("+CH1")
          & ~H.config.str.startswith("v6")]
    H = H.assign(dep=H.tdb - H.twb, wue=(H.e + H.drift) * 3.6e9 / H.p_it)
    edges = np.arange(0, 34, 2.0)
    H["bin"] = pd.cut(H.dep, edges, labels=edges[:-1] + 1)
    f, ax = fig()
    rows = []
    for cfg, key in (("WT0+CH1", "WT0"), ("WT1-braun+CH1", "WT1-braun"), ("WT2-poppe+CH1", "WT2-poppe"),
                     ("WT1-sat+CH1", "WT1-sat")):
        g = H[H.config == cfg].groupby("bin", observed=True).wue
        q = pd.DataFrame(dict(n=g.size(), p25=g.quantile(.25), med=g.median(), p75=g.quantile(.75)))
        q = q[q.n >= 20]
        x = q.index.astype(float)
        ax.fill_between(x, q.p25, q.p75, color=TOWER[key][1], alpha=0.18, lw=0)
        ax.plot(x, q.med, color=TOWER[key][1], lw=3)
        label_end(ax, x[-1], q.med.iloc[-1], TOWER[key][0], TOWER[key][1])
        rows += [dict(model=TOWER[key][0], depression_bin_mid=float(b), **r) for b, r in q.iterrows()]
    ax.set_xlabel("wet-bulb depression, dry bulb − wet bulb [K] (2 K bins, ≥ 20 h)")
    ax.set_ylabel("water consumed [L per kWh of IT]")
    ax.set_xlim(0, 34)
    f.tight_layout()
    save(f, "F6", pd.DataFrame(rows), "water vs dryness by tower model (median, interquartile band), "
         "3 sites pooled, chiller CH1, constant 10 MW, every 5th hour", "model", "python -m experiments.figures F6")


def same_hours(H, configs):
    g = H[H.config.isin(configs) & H.p_facility.notna()]
    n = g.groupby(["site", "load", "ts"]).config.nunique()
    keep = n[n == len(configs)].reset_index()[["site", "load", "ts"]]
    return g.merge(keep, on=["site", "load", "ts"])


def F7():
    H = full_hours()
    if H is None:
        return
    left_cfg = ["WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1"]
    s = same_hours(H, left_cfg)
    agg = s.groupby(["site", "load", "config"]).apply(
        lambda x: (x.e + x.drift).sum() / x.p_it.sum(), include_groups=False).unstack("config")
    ratio = agg[left_cfg[:3]].div(agg["WT2-poppe+CH1"], axis=0)
    right_cfg = [c for c in ("WT1-braun+CH0", "WT1-braun+CH1", "WT1-braun+CH2") if c in set(H.config)]
    r = same_hours(H[H.load == "const_10MW"], right_cfg)
    pue = r.groupby(["site", "config"]).apply(lambda x: x.p_facility.sum() / x.p_it.sum(),
                                              include_groups=False).unstack("config")
    f, (a1, a2) = plt.subplots(1, 2, figsize=(16, 9), dpi=100, gridspec_kw=dict(width_ratios=[1.6, 1]))
    xl = [f"{SITE[s].split()[0]}\n{'10 MW' if ld == 'const_10MW' else 'ESIF'}" for s, ld in ratio.index]
    x = np.arange(len(ratio))
    for i, (cfg, key) in enumerate(zip(left_cfg[:3], ("WT0", "WT1-sat", "WT1-braun"))):
        a1.bar(x + (i - 1) * 0.26, ratio[cfg] - 1, bottom=1, width=0.24, color=TOWER[key][1], label=TOWER[key][0])
    a1.axhline(1, color=INK, lw=1.5)
    a1.set_xticks(x, xl, fontsize=17)
    a1.set_ylabel("annual water ÷ Poppe tower (same chiller CH1, same hours)")
    a1.legend(frameon=False, fontsize=17, loc="upper left")
    xs = np.arange(len(pue))
    for i, (cfg, c) in enumerate(zip(right_cfg, (NEUTRAL, ELEC, "#D9A27A"))):
        a2.bar(xs + (i - 1) * 0.26, pue[cfg], width=0.24, color=c, label=cfg.split("+")[1])
    a2.set_ylim(1.2, 1.36)
    a2.set_xticks(xs, [SITE[s].split()[0] for s in pue.index], fontsize=17)
    a2.set_ylabel("annual PUE (Braun tower, 10 MW)")
    a2.legend(frameon=False, fontsize=17, ncol=3, loc="upper left")
    f.tight_layout()
    D = pd.concat([ratio.stack().rename("value").reset_index().assign(panel="water ratio to Poppe"),
                   pue.stack().rename("value").reset_index().assign(panel="PUE", load="const_10MW")])
    save(f, "F7", D, "which model choice moves which quantity (every 5th hour of each year, same hours)", "model",
         "python -m experiments.figures F7")


def F8():
    txt = (RES / "hot_dry_reversal.txt").read_text()
    pat = re.compile(r"^\s{2}(.+?)\s{2,}(WT\S+)\s+([\d.]+)\s+.*?\(([+-][\d.]+)%\)\s*$")
    rows, load = [], None
    for line in txt.splitlines():
        if line.startswith("Load "):
            load = line.split()[1]
        m = pat.match(line)
        if m and load:
            rows.append(dict(load=load, perturbation=m.group(1).strip(), model=m.group(2), change_pct=float(m.group(4))))
    D = pd.DataFrame(rows)
    names = {"+3 K on tdb and twb (pue_wue)": "dry and wet bulb +3 K", "+3 K tdb, same humidity ratio": "dry +3 K, same moisture",
             "+3 K tdb, same relative humidity": "dry +3 K, same RH", "+3 K twb only (tdb fixed)": "wet bulb +3 K only",
             "+3 K both, base airflow": "dry and wet +3 K, airflow frozen"}
    D["perturbation"] = D.perturbation.map(names)
    f, ax = fig()
    ylab = []
    y = 0
    for load in ("60%", "100%"):
        for p in names.values():
            x = D[(D.load == load) & (D.perturbation == p)]
            for r in x.itertuples():
                ax.scatter(r.change_pct, y, s=160, color=TOWER[r.model][1], edgecolor=INK, lw=0.6, zorder=3,
                           label=TOWER[r.model][0] if y == 0 else None)
            ylab.append(f"{load} load · {p}")
            y += 1
    ax.axvline(0, color=INK, lw=1.5)
    ax.axhline(4.5, color=GRIDC, lw=2)
    ax.set_yticks(range(len(ylab)), ylab, fontsize=17)
    ax.invert_yaxis()
    ax.set_xlabel("change in water evaporated per kWh of heat [%]  (hot-dry day)")
    ax.legend(frameon=False, loc="lower right", fontsize=17)
    f.tight_layout()
    save(f, "F8", D, "sign of a +3 K response: 5 definitions × 2 loads × 3 tower models", "conditional",
         "python -m experiments.figures F8")


def F9():
    H = full_hours()
    if H is None:
        return
    cfgs = ["WT0+CH0", "WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1", "WT1-braun+CH2", "v6-reference"]
    f, axs = plt.subplots(1, 2, figsize=(16, 9), dpi=100, sharey=True)
    rows = []
    for ax, load in zip(axs, ("const_10MW", "esif_shape")):
        labels, y = [], 0
        for site in SITE:
            for c in cfgs:
                g = H[(H.site == site) & (H.load == load) & (H.config == c)]
                if not len(g):
                    continue
                left = 0.0
                for st, col in STATUS_COL.items():
                    v = (g.status == st).mean()
                    ax.barh(y, v, left=left, color=col, height=0.8, label=st if y == 0 and load == "const_10MW" else None)
                    left += v
                    rows.append(dict(load=load, site=site, config=c, status_class=st, share=v, hours=len(g)))
                labels.append(f"{SITE[site].split()[0]} · {c.replace('v6-reference', 'old v6 plant')}")
                y += 1
            y += 0.6
            labels.append("")
        ax.set_xlim(0, 1)
        ax.set_xlabel("share of the 8,760 hours")
        ax.text(0, -1.4, "constant 10 MW" if load == "const_10MW" else "ESIF load shape", fontsize=20)
        ax.grid(axis="y", visible=False)
    ticks = [i for i, lab in enumerate(labels)]
    pos, k = [], 0
    for site in SITE:
        for c in cfgs:
            pos.append(k)
            k += 1
        k += 0.6
    axs[0].set_yticks(pos, [lab for lab in labels if lab], fontsize=12)
    axs[0].invert_yaxis()
    axs[0].legend(frameon=False, ncol=5, fontsize=16, loc="lower left", bbox_to_anchor=(0, 1.04))
    del ticks
    f.tight_layout()
    save(f, "F9", pd.DataFrame(rows), "hour status by site and configuration, every 5th hour", "model",
         "python -m experiments.figures F9")


def F10():
    from rod.plants.skeleton import Options, SkeletonPlant
    r = SkeletonPlant(Options("WT2-poppe", "CH1")).solve(10e6, 35, 24, 101325)
    t = {e.subsystem: e for e in r.trace}
    steps = [("IT heat", 10e6), ("+ air-handler\nfans", t["air_side"].outputs["q_coil"]),
             ("+ chilled-water\npumps", t["chw_loop"].outputs["q_evap"]),
             ("+ compressor\nwork", t["chiller"].outputs["q_cond"]), ("+ condenser pumps\n→ tower", r.values["q_rej"])]
    f, ax = fig(wide=True)
    prev = 0.0
    rows = []
    for i, (lab, v) in enumerate(steps):
        bottom = 0 if i == 0 else prev
        h = v / 1e6 - bottom
        ax.bar(i, h, bottom=bottom, color=WATER if i == 0 else ELEC, width=0.6)
        ax.text(i, v / 1e6 + 0.15, f"{v / 1e6:.2f}", ha="center", fontsize=22)
        if i:
            ax.plot([i - 1.3, i - 0.3], [bottom, bottom], color=NEUTRAL, lw=1, ls=":")
        rows.append(dict(step=lab.replace("\n", " "), cumulative_MW=v / 1e6, added_MW=h))
        prev = v / 1e6
    ax.set_xticks(range(len(steps)), [s for s, _ in steps], fontsize=18)
    ax.set_ylabel("heat [MW]")
    ax.set_ylim(0, 13.5)
    f.tight_layout()
    save(f, "F10", pd.DataFrame(rows), "heat chain at the design hour (35/24 °C, 10 MW IT)", "verified",
         "python -m experiments.figures F10")


def F11():
    H = full_hours()
    if H is None:
        return
    H = H[(H.load == "esif_shape") & (H.config == "WT2-poppe+CH1") & H.p_facility.notna()]
    f, axs = plt.subplots(1, 3, figsize=(16, 7), dpi=100, sharex=True, sharey=True)
    rows = []
    for ax, (site, g) in zip(axs, H.groupby("site")):
        x = g.p_facility / g.p_facility.max()
        y = g.makeup / g.makeup.max()
        top = y >= y.quantile(0.99)
        ax.scatter(x[~top], y[~top], s=5, color=NEUTRAL, alpha=0.35, rasterized=True)
        ax.scatter(x[top], y[top], s=22, color=WATER, label="top 1% water hours")
        ax.text(0.03, 0.97, f"{SITE[site]}\nat water peak: power {x[y.idxmax()]:.2f} of peak", transform=ax.transAxes,
                va="top", fontsize=17)
        ax.set_xlabel("facility power ÷ annual peak")
        rows.append(dict(site=site, hours=len(g), power_at_water_peak=x[y.idxmax()],
                         water_at_power_peak=y[x.idxmax()], top1pct_power_median=x[top].median(),
                         peak_over_mean_water=g.makeup.max() / g.makeup.mean(),
                         peak_over_mean_power=g.p_facility.max() / g.p_facility.mean()))
    axs[0].set_ylabel("makeup ÷ annual peak")
    axs[0].legend(frameon=False, loc="lower right", fontsize=16)
    f.tight_layout()
    save(f, "F11", pd.DataFrame(rows), "water and power peaks do not coincide (ESIF load shape, Poppe+CH1, "
         "every 5th hour; CSV holds the per-site summary)", "model", "python -m experiments.figures F11")


def F12():
    D = pd.DataFrame([
        dict(figure="Google, per AI text prompt", L_per_kWh=1.1, boundary="site", quantity="consumed", origin="stated",
             note="0.26 mL per prompt, converted by the operator's ≈1.1 L/kWh; flagged"),
        dict(figure="NREL ESIF, first year", L_per_kWh=0.70, boundary="site", quantity="consumed", origin="metered",
             note="hybrid wet/dry; per IT kWh"),
        dict(figure="NREL ESIF, tower-only counterfactual", L_per_kWh=1.27, boundary="site", quantity="consumed",
             origin="modeled", note="NREL/TP-2C00-72196"),
        dict(figure="Visakhapatnam plan (3 TMC / 6.5 GW)", L_per_kWh=1.49, boundary="site", quantity="unknown",
             origin="stated", note="boundary and utilization unknown"),
        dict(figure="Rebuilt plant, 3 US cities, annual", L_per_kWh=1.46, L_hi=1.87, boundary="site",
             quantity="consumed", origin="modeled", note="withdrawal 1.95–2.50"),
        dict(figure="Rebuilt plant, one hot hour, 4 tower models", L_per_kWh=1.83, L_hi=2.71, boundary="site",
             quantity="consumed", origin="modeled", note="35/24 °C"),
        dict(figure="US data centers 2023, on site", L_per_kWh=66 / 176, boundary="site", quantity="consumed",
             origin="modeled", note="66 billion L ÷ 176 TWh (LBNL 2024); per facility kWh"),
        dict(figure="US data centers 2023, power plants", L_per_kWh=800 / 176, boundary="grid", quantity="consumed",
             origin="modeled", note="≈800 billion L ÷ 176 TWh; average grid factors; per facility kWh"),
    ])
    mk = {"metered": "o", "modeled": "s", "stated": "D"}
    f, ax = fig()
    for i, r in enumerate(D.itertuples()):
        c = WATER if r.boundary == "site" else ELEC
        hi = r.L_hi if isinstance(r.L_hi, float) and np.isfinite(r.L_hi) else None
        if hi:
            ax.plot([r.L_per_kWh, hi], [i, i], color=c, lw=6, alpha=0.5, solid_capstyle="round")
        ax.scatter(r.L_per_kWh, i, s=220, marker=mk[r.origin], color=c, edgecolor=INK, lw=0.8, zorder=3,
                   facecolor="white" if r.figure.startswith("Google") else c)
    ax.set_xscale("log")
    ax.set_xlim(0.2, 8)
    ax.set_xticks([0.25, 0.5, 1, 2, 4], ["0.25", "0.5", "1", "2", "4"])
    ax.set_yticks(range(len(D)), D.figure, fontsize=17)
    ax.invert_yaxis()
    ax.set_xlabel("litres of water per kWh (log scale)")
    ax.text(0.99, 0.02, "● metered  ■ modeled  ◆ stated\nblue: on site · brown: at power plants", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=17, color=NEUTRAL)
    f.tight_layout()
    save(f, "F12", D, "reported water figures on one scale (open marker: converted per-prompt figure)",
         "measured/model/stated (per row)", "python -m experiments.figures F12")


# ----------------------------------------------------------------------------- new runs (F13-F18)
FIGD = RES / "figures"
DER = ROOT / "data" / "derived"
PLAN = {"WT0+CH0": ("fixed fraction, fixed COP", "#9CA3AF"), "WT0+CH1": ("fixed fraction", NEUTRAL),
        "WT1-sat+CH1": ("saturated exit", TOWER["WT1-sat"][1]), "WT1-braun+CH1": ("Braun", TOWER["WT1-braun"][1]),
        "WT2-poppe+CH1": ("Poppe", TOWER["WT2-poppe"][1])}


def F13():
    p = FIGD / "r1_audit.csv"
    if not p.exists():
        return
    A = pd.read_csv(p)
    A = A[A.model == "WT2-poppe+CH1"].reset_index(drop=True)
    f, ax = fig(wide=True)
    for i, r in A.iterrows():
        left = 0
        for v, c, lab in ((r.share_0, ELEC, "0"), (r.share_1, "#8FC3DC", "1"), (r.share_2plus, WATER, "≥2")):
            ax.barh(i, v, left=left, color=c, height=0.6)
            if v > 0.06:
                ax.text(left + v / 2, i, f"{lab}: {v:.0%}", ha="center", va="center", color="white" if c != "#8FC3DC" else INK, fontsize=20)
            left += v
        ax.text(1.02, i, f"water {r.water_range_median:.1%}, power {r.power_range_median:.1%}", va="center", fontsize=19)
    ax.set_yticks(range(len(A)), [SITE[s] for s in A.site])
    ax.set_xlim(0, 1)
    ax.set_xlabel("share of hours by number of distinct supported setpoints (catalog: +0 to +3 K)")
    ax.grid(False)
    f.subplots_adjust(left=0.17, right=0.68, bottom=0.18)
    f.text(0.69, 0.9, "median range across actions", fontsize=19, color=NEUTRAL)
    save(f, "F13", A, "supported-action audit: distinct attained setpoints per hour and the water/power range they span "
         "(Poppe+CH1 plant, R1 days)", "model", "python -m experiments.figures F13")


def F14():
    p = FIGD / "r1_outcomes.csv"
    if not p.exists():
        return
    R = pd.read_csv(p)
    q = R[R.cap == "q50"]
    rows = [m for m in PLAN if m in set(q.model)]
    cols = ["WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1"]
    f, ax = fig()
    out = []
    for i, m in enumerate(rows):
        for j, ref in enumerate(cols):
            y = q[(q.model == m) & (q.ref == ref)]
            c = y.set_index("outcome")["count"]
            n = int(c.sum())
            ff, fe = int(c.get("false feasibility", 0)), int(c.get("feasible", 0))
            unk = int(c.get("unknown", 0))
            share = ff / (ff + fe) if ff + fe else np.nan
            out.append(dict(model=m, ref=ref, false_feasibility=ff, feasible=fe, unknown=unk, n=n))
            if m == ref:
                ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, color=GRIDC))
                ax.text(j, i, "—", ha="center", va="center", fontsize=22, color=NEUTRAL)
                continue
            ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, color=plt.cm.Oranges(0.15 + 0.75 * share) if np.isfinite(share) else GRIDC))
            ax.text(j, i, f"{ff}/{ff + fe}", ha="center", va="center", fontsize=26,
                    color="white" if np.isfinite(share) and share > 0.6 else INK)
    ax.set_xlim(-.5, len(cols) - .5)
    ax.set_ylim(len(rows) - .5, -.5)
    ax.set_xticks(range(len(cols)), [f"check in {PLAN[c][0]}" for c in cols])
    ax.set_yticks(range(len(rows)), [f"plan with {PLAN[m][0]}" for m in rows])
    ax.grid(False)
    ax.tick_params(length=0)
    f.tight_layout()
    save(f, "F14", pd.DataFrame(out), "plan-with x check-in matrix at cap q50: plans that break the reference cap / plans returned (18 days; "
         "1 Golden day unknown in every cell: no supported reference plan)",
         "model", "python -m experiments.figures F14")


def F15():
    po, pp = FIGD / "r1_outcomes.csv", DER / "r1_priced.csv"
    if not (po.exists() and pp.exists()):
        return
    R, P = pd.read_csv(po), pd.read_csv(pp)
    R = R[R.cap == "q50"].groupby(["model", "outcome"])["count"].sum().unstack(fill_value=0)
    order = [("feasible", WATER), ("false feasibility", ELEC), ("missed feasibility", "#E3B58C"),
             ("correct exclusion", "#8FC3DC"), ("unknown", GRIDC)]
    models = [m for m in PLAN if m in R.index and m != "WT0+CH0"]
    f, ax = fig()
    out = []
    for i, m in enumerate(models):
        n = R.loc[m].sum()
        left = 0
        for o, c in order:
            v = R.loc[m].get(o, 0) / n
            ax.barh(i, v, left=left, color=c, height=0.6, label=o if i == 0 else None)
            if v > 0.07:
                ax.text(left + v / 2, i, f"{v:.0%}", ha="center", va="center", fontsize=19,
                        color="white" if c in (WATER, ELEC) else INK)
            left += v
        reg = P[P.model == m].regret_rel.median()
        ax.text(1.02, i, f"{reg:.2%}", va="center", fontsize=21)
        out.append(dict(model=m, n=int(n), **{o: int(R.loc[m].get(o, 0)) for o, _ in order}, priced_regret_median=reg))
    ax.text(1.02, -0.7, "priced regret\n(median)", fontsize=18, color=NEUTRAL, va="bottom")
    ax.set_yticks(range(len(models)), [f"plan with {PLAN[m][0]}" for m in models])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("capped (q50): share of day-reference pairs, all references pooled")
    ax.legend(frameon=False, ncol=3, fontsize=17, loc="upper left", bbox_to_anchor=(0, -0.13))
    ax.grid(False)
    f.subplots_adjust(left=0.24, right=0.84, top=0.9, bottom=0.3)
    save(f, "F15", pd.DataFrame(out), "price vs cap: median priced regret (right) vs outcomes under a cap (q50)", "model",
         "python -m experiments.figures F15")


def F16():
    p = FIGD / "r1_margins_insample.csv"
    if not p.exists():
        return
    M = pd.read_csv(p)
    f, ax = fig()
    for m, c in (("WT1-braun+CH1", WATER), ("WT0+CH1", ELEC)):
        y = M[M.model == m].sort_values("delta")
        x = np.arange(len(y))                                  # categorical: δ values are not evenly spaced
        ax.plot(x, y.viol * 100, marker="o", ms=10, lw=3.5, color=c, label=f"{PLAN[m][0]}: plan breaks the cap")
        ax.plot(x, y.no_plan * 100, marker="o", ms=8, lw=2.5, ls="--", color=c, label=f"{PLAN[m][0]}: no plan found")
    ds = sorted(M.delta.unique())
    ax.set_xticks(range(len(ds)), [f"{d * 100:g}" for d in ds])
    ax.set_xlim(-0.3, len(ds) - 0.7)
    ax.set_xlabel("safety margin δ: plan to (1 − δ) × cap [%] (uneven steps)")
    ax.set_ylabel("returned plans (solid) / days (dashed) [%]")
    ax.set_ylim(-3, 103)
    ax.legend(frameon=False, fontsize=18, loc="center right")
    f.tight_layout()
    save(f, "F16", M, "safety margin sweep at cap q50 (all references pooled): violations vs no plan", "model",
         "python -m experiments.figures F16")


def F17():
    p = FIGD / "pilot_information.csv"
    if not p.exists():
        return
    S = pd.read_csv(p)
    f, axs = plt.subplots(1, 2, figsize=(16, 9), dpi=100)
    col = {"WT0": TOWER["WT0"][1], "WT1-sat": TOWER["WT1-sat"][1], "WT1-braun": TOWER["WT1-braun"][1],
           "WT2-poppe": TOWER["WT2-poppe"][1], "const. approach": "#9CA3AF"}
    LAB = {("conditional water", "WT0"): ("fixed fraction", 0), ("conditional water", "WT1-braun"): ("Braun", -0.3),
           ("conditional water", "WT2-poppe"): ("Poppe ≈ sat. exit", 0), ("forward", "const. approach"): ("constant\napproach", 0),
           ("forward", "WT2-poppe"): ("sat. exit, Braun,\nPoppe ≈ 0.4 K", 0.25)}
    for ax, (task, met, lab) in zip(axs, (("conditional water", "water_mape", "water at measured duty: MAPE [%]"),
                                          ("forward", "t_mae", "outlet temperature, forward: MAE [K]"))):
        g = S[S.task == task]
        for m, y in g.groupby("model", sort=False):
            y = y[np.isfinite(y[met])]
            if not len(y):
                continue
            ax.plot(y.n, y[met], marker="o", ms=11, lw=3, color=col[m])
            if (task, m) in LAB:
                label_end(ax, y.n.iloc[-1], y[met].iloc[-1] + LAB[task, m][1], LAB[task, m][0], col[m])
        ax.set_xticks([0, 1, 2], ["none", "one", "two"])
        ax.set_xlim(-0.2, 3.2)
        ax.set_xlabel("measured campaigns used")
        ax.set_ylabel(lab)
    axs[0].set_ylim(0, 13)
    axs[1].set_ylim(0, 6)
    f.tight_layout()
    save(f, "F17", S, "pilot information: held-out error by number of measured campaigns (n=0: no conductance law "
         "without a rating)", "measured data; Hz airflow inferred", "python -m experiments.figures F17")


def F18():
    p = FIGD / "calibration_transfer.csv"
    if not p.exists():
        return
    R = pd.read_csv(p)
    R = R[(R.model == "WT0+CH1") & (R.load == "const_10MW")].reset_index(drop=True)
    f, ax = fig(wide=True)
    x = np.arange(len(R))
    ax.bar(x - 0.2, R.gap_before * 100, 0.38, color=NEUTRAL)
    ax.bar(x + 0.2, R.gap_after * 100, 0.38, color=WATER)
    for i, r in R.iterrows():
        for dx, v in ((-0.2, r.gap_before), (0.2, r.gap_after)):
            ax.text(i + dx, v * 100 + (1 if v >= 0 else -1), f"{v:+.1%}", ha="center", va="bottom" if v >= 0 else "top", fontsize=20)
    ax.axhline(0, color=INK, lw=1)
    ax.set_xticks(x, [SITE[s] for s in R.site])
    ax.set_ylabel("fixed fraction vs Poppe, WUE [%]")
    ax.text(0.01, 0.04, "grey: as built   blue: after matching Houston", transform=ax.transAxes, fontsize=19, va="bottom")
    ax.set_ylim(-28, 24)
    f.tight_layout()
    save(f, "F18", R, "calibration transfer: one water factor fitted to Poppe in Houston, applied elsewhere (10 MW, "
         "common sampled hours)", "model; model-to-model", "python -m experiments.figures F18")


def _outcome_bars(ax, rows, labels):
    order = [("feasible", WATER), ("false feasibility", ELEC), ("missed feasibility", "#E3B58C"),
             ("correct exclusion", "#8FC3DC"), ("unknown", GRIDC)]
    for i, r in enumerate(rows):
        left = 0
        for o, c in order:
            v = r.get(o, 0)
            ax.barh(i, v, left=left, color=c, height=0.6, label=o if i == 0 else None)
            if v >= 2:
                ax.text(left + v / 2, i, str(v), ha="center", va="center", fontsize=19,
                        color="white" if c in (WATER, ELEC) else INK)
            left += v
    ax.set_yticks(range(len(rows)), labels)
    ax.invert_yaxis()
    ax.grid(False)
    ax.legend(frameon=False, ncol=3, fontsize=17, loc="upper left", bbox_to_anchor=(0, -0.12))


def F19():
    p = FIGD / "lever_calibration.csv"
    if not p.exists():
        return
    C = pd.read_csv(p)
    f, ax = fig()
    rows = C.to_dict("records")
    _outcome_bars(ax, rows, [f"{r['calibration']} · check in {PLAN[r['ref']][0]}\n(water error {r['water_error_median']:+.0%})"
                             for r in rows])
    ax.set_xlabel("Phoenix days under a fixed daily makeup cap")
    f.subplots_adjust(left=0.33, right=0.97, top=0.95, bottom=0.27)
    save(f, "F19", C, "value of information scored by decisions: fixed-fraction model corrected with Houston data "
         "(none / annual factor / hourly on dry and wet bulb), capped decisions in Phoenix", "model; cross-reference",
         "python -m experiments.figures F19")


def F20():
    p = FIGD / "lever_fixed_cap.csv"
    if not p.exists():
        return
    B = pd.read_csv(p)
    f, ax = fig()
    rows = B.to_dict("records")
    _outcome_bars(ax, rows, [f"plan with {PLAN[r['model']][0]}\ncheck in {PLAN[r['ref']][0]}" for r in rows])
    ax.set_xlabel("days under one fixed daily makeup cap per site (60 days, IT fixed)")
    f.subplots_adjust(left=0.3, right=0.97, top=0.95, bottom=0.27)
    save(f, "F20", B, "fixed permit cap (one per site): outcomes by planning and checking model", "model; cross-reference",
         "python -m experiments.figures F20")


ALL = [F1, F2, F3, F4, F5, F6, F7, F8, F9, F10, F11, F12, F13, F14, F15, F16, F17, F18, F19, F20]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    want = set(sys.argv[1:])
    for fn in ALL:
        if not want or fn.__name__ in want:
            fn()
    if not want:
        lines = ["# Figures for the deck", "",
                 "Regenerate all: `python -m experiments.figures` (deterministic). Each figure: `<id>.svg`, `<id>.png` "
                 "(1600 × 900 or 1600 × 700 px) and `<id>.csv` with exactly the plotted values and their status. "
                 "Scope: synthetic 10 MW plant; measured weather and ESIF load shape; only the tower is compared with "
                 "measurements.", "", "| id | content | status | command | CSV |", "|---|---|---|---|---|"]
        lines += [f"| {a} | {b} | {c} | `{d}` | {e} |" for a, b, c, d, e in README]
        lines += ["", "Result tables written by the experiments (inputs to F13-F20): `r1_audit.csv`, `r1_outcomes.csv`, "
                  "`r1_margins_insample.csv`, `r1_margins_crossfit.csv`, `r1_runtime.csv` (`python -m experiments.decision_tests`), "
                  "`pilot_information.csv` (`python -m experiments.pilot_information`), `calibration_transfer.csv` "
                  "(`python -m experiments.calibration_transfer`), `lever_strength.csv`, `lever_fixed_cap.csv`, "
                  "`lever_calibration.csv` (`python -m experiments.lever_tests`). Plant figures (F5-F9, F11) use every 5th hour of each year; "
                  "the full 8,760-hour run (`ROD_STRIDE=1`) was not run."]
        (OUT / "README.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
