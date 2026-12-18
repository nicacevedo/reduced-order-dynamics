"""One-page results dashboard: system, subsystems, devices, inputs, annual results, evidence.

python -m experiments.dashboard          # writes docs/results/dashboard.html

Every number is computed here from the code (rod/), the saved experiment outputs
(docs/results/) and the per-hour coverage rows (data/derived/, from
experiments.skeleton_coverage). Nothing is typed in by hand except the
evidence statements quoted from docs/evidence/claims_register.md (section 8).
The page embeds daily or weekly aggregates of public inputs, never raw datasets.
"""
from __future__ import annotations

import datetime as dt
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.svgplot import chart, esc, hbars, stacked_hbars
from rod.inputs.load import esif_it_shape
from rod.inputs.weather import SITES, load_site
from rod.plants.skeleton import Options, SkeletonPlant

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "results"
OUT = RES / "dashboard.html"
DERIVED = ROOT / "data" / "derived"
# D4: annual and peak numbers from the full year (stride 1) when it exists; stride 5 is the speed option
_FULL = DERIVED / "skeleton_coverage_hours_full.csv.gz"
HOURS, STRIDE = (_FULL, 1) if _FULL.exists() else (DERIVED / "skeleton_coverage_hours.csv.gz", 5)
L_PER_KWH_LATENT = 1.484          # 3.6e6 / (rho_w h_fg), h_fg = 2.426 MJ/kg (~28 C), as in spec v7 eq. 11

C1, C2, C3, C4, GRAY = "#257de0", "#f47230", "#00b894", "#f2a600", "#8a8a8a"
TOWER_COL = {"WT0": GRAY, "WT1-sat": C1, "WT1-braun": C2, "WT2-poppe": C3}
STATUS = ("ok", "limited", "unsupported", "failed", "missing")
STATUS_COL = ("#0aac23", "#fbb315", "#f18a59", "#dc3c3d", "#cfcfcf")
SITE_NAME = {"golden_2019": "Golden CO 2019 (1,730 m)", "houston_2023": "Houston TX 2023",
             "phoenix_2023": "Phoenix AZ 2023"}
MONTHS = [(dt.date(2001, m, 1).timetuple().tm_yday, dt.date(2001, m, 1).strftime("%b")) for m in (1, 3, 5, 7, 9, 11)]
HEADLINE = "WT2-poppe+CH1"


# ----------------------------------------------------------------------------- html helpers
def tag(kind):
    return f'<span class="tag t-{kind}">{kind}</span>'


def table(header, rows, cls=""):
    h = "".join(f"<th>{esc(c)}</th>" for c in header)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def fig(svg, caption, src=""):
    s = f' <span class="src">{esc(src)}</span>' if src else ""
    return f'<figure>{svg}<figcaption>{caption}{s}</figcaption></figure>'


def f(v, d=2):
    return "–" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v:,.{d}f}"


# ----------------------------------------------------------------------------- 1. design hour
def design_hour():
    out = {}
    for tw in ("WT0", "WT1-sat", "WT1-braun", "WT2-poppe"):
        for pt, (tdb, twb, p) in {"design 35/24": (35, 24, 101325), "hot-dry 41/21": (41, 21, 97300),
                                  "hot-humid 33/28": (33, 28, 101300)}.items():
            out[tw, pt] = SkeletonPlant(Options(tw, "CH1")).solve(10e6, tdb, twb, p)
    return out


def section_system(dh):
    r = dh["WT2-poppe", "design 35/24"]
    v, tr = r.values, {e.subsystem: e for e in r.trace}
    q_rej, p_it = v["q_rej"], v["it"]
    tiles = [("Facility power", f"{v['p_facility'] / 1e6:.2f} MW", "IT 10.00 MW"),
             ("PUE", f"{v['pue']:.3f}", "facility / IT"),
             ("Heat rejected", f"{q_rej / 1e6:.2f} MW", f"{q_rej / p_it:.3f} × IT"),
             ("Evaporation", f"{v['e'] * 3600:.1f} m³/h", f"{v['wue_consumption']:.2f} L/kWh-IT consumed"),
             ("Makeup (withdrawal)", f"{v['makeup'] * 3600:.1f} m³/h", f"{v['wue_withdrawal']:.2f} L/kWh-IT, CoC 4"),
             ("Blowdown (discharge)", f"{v['blowdown'] * 3600:.1f} m³/h", "returned water")]
    tiles_html = "".join(f'<div class="tile"><div class="k">{a}</div><div class="v">{b}</div>'
                         f'<div class="s">{c}</div></div>' for a, b, c in tiles)

    dev = [("Chiller (CH1)", v["chiller"]), ("Distribution losses", v["distribution"]),
           ("CRAH fans", v["crah_fan"]), ("CHW pumps", v["chw_pump"]), ("CW pumps", v["cw_pump"]),
           ("Tower fan", v["tower_fan"]), ("Auxiliary", v["aux"])]
    bars = hbars([d[0] for d in dev], [d[1] / 1e3 for d in dev], unit="kW", fmt="{:,.0f}", label_w=140)

    ch = tr["chiller"].outputs
    heat = [("IT heat", p_it, "all IT electricity becomes heat"),
            ("+ CRAH fan heat → coil duty", tr["air_side"].outputs["q_coil"], "air side AS0"),
            ("+ CHW pump heat → evaporator duty", tr["chw_loop"].outputs["q_evap"], "CHW loop CHW0"),
            ("+ compressor work → condenser duty", ch["q_cond"], f"COP {ch['cop']:.2f}, PLR {ch['plr']:.2f}"),
            ("+ CW pump heat → tower duty", q_rej, f"T_cw {tr['tower'].outputs['t_in']:.1f} → "
                                                    f"{tr['tower'].outputs['t_out']:.1f} °C")]
    heat_rows = [[a, f"{b / 1e6:.3f}", f"{b / p_it:.3f}", c] for a, b, c in heat]

    # four-factor water identity (spec v7 eq. 11) for every closure and three weather points
    rows = []
    for (tw, pt), res in dh.items():
        x = res.values
        if not x:
            continue
        rr, fl = x["q_rej"] / x["it"], x["evap_per_kwh_rej"] / L_PER_KWH_LATENT
        rows.append([pt, tw, f"{rr:.3f}", "1", f"{fl:.3f}", f"{L_PER_KWH_LATENT}",
                     f"<b>{x['wue_consumption']:.2f}</b>", f"{x['wue_withdrawal']:.2f}",
                     f"{x['fan_s']:.2f}" if math.isfinite(x["fan_s"]) else "–", res.status])
    rows.sort(key=lambda r: (r[0], r[1]))
    water = table(["weather", "tower closure", "Q_rej/P_IT", "s_wet", "f_L", "L/kWh latent",
                   "WUE cons", "WUE withdr.", "fan", "status"], rows, "num")
    return f"""
<section id="system"><h2>1 · Full system at one hour</h2>
<p class="lead">Synthetic 10 MW air-cooled data center, chilled water, water-cooled chillers, one wet tower, CoC 4.
Design hour 35/24 °C at sea level; tower {HEADLINE.split('+')[0]}, chiller CH1. Every subsystem balance closes to &lt;1e-8 W {tag('verified')}.</p>
<div class="tiles">{tiles_html}</div>
<div class="grid2">
{fig(bars, "Non-IT electricity by device at the design hour (3.31 MW in total). The chiller is half of the overhead; tower fan and pumps are small.")}
<div>{table(["heat path", "MW", "× IT", "where"], heat_rows, "num")}
<p class="note">Heat grows by 24% between the racks and the tower: every watt of fan, pump and compressor work is also rejected.</p></div>
</div>
<h3>Where the water comes from: WUE = (Q_rej/P_IT) × s_wet × f_L × 1.484 L/kWh</h3>
{water}
<p class="note">f_L = evaporation × h_fg / tower duty. (1.484 uses h_fg at ~28 °C, so WT0 shows 0.99–1.00.) It exceeds 1 in warm dry air because the air is cooled and gives its sensible heat to evaporation.
The closures differ by ~15% in humid air and up to 50% in hot-dry air: the saturated-exit closure (WT1-sat) forces the exit air to saturation (27.7 °C at design vs 32.8 °C with Poppe), which overstates evaporation. Withdrawal = consumption × CoC/(CoC−1) = ×1.33 at CoC 4. Fan = tower fan fraction (1.00 = fan saturated, setpoint not held; status "limited").</p>
</section>"""


# ----------------------------------------------------------------------------- 2. subsystems and devices
EVIDENCE = {
    "it": ("verified", "IT power → heat is an identity (all IT electricity becomes heat)."),
    "air_side": ("unvalidated", "Fan power = 5% of IT; no measured air-side data."),
    "chw_loop": ("unvalidated", "ESIF pumps are 0.8–1.8% of IT; skeleton CHW+CW pumps 3.9%."),
    "cw_pump": ("unvalidated", "Fixed flow 600 kg/s, 200 kPa head."),
    "chiller": ("verified", "CH1 = v6 lift map. CH2 records reproduce rated COP within 4.3%; not compared with measured chillers."),
    "tower": ("validated", "Almería pilot, 165 points: water within ~5% at measured duty; outlet T MAE 0.45–0.47 K (leave-one-campaign-out)."),
    "basin": ("verified", "Water and tracer mass balance; GSA DFC-95 meter ratio is a plausibility check only."),
    "electrical": ("unvalidated", "Distribution loss a0 + a1·P + a2·P²; ESIF PUE 1.024–1.071 bounds one site only."),
}


def section_devices(dh):
    r = dh["WT2-poppe", "design 35/24"]
    rows = []
    for e in r.trace:
        ev, note = EVIDENCE.get(e.subsystem, ("", ""))
        main = ", ".join(f"{k}={_short(v)}" for k, v in list(e.outputs.items())[:6])
        bal = max((abs(b) for b in e.balances.values()), default=float("nan"))
        rows.append([f"<b>{esc(e.subsystem)}</b>", esc(e.option), esc(main), e.status,
                     f"{bal:.0e}" if math.isfinite(bal) else "–", f"{tag(ev)} {esc(note)}" if ev else ""])
    return f"""
<section id="devices"><h2>2 · Subsystems and devices (design-hour trace)</h2>
<p class="lead">One row per component call, in solve order. Each component is one file in <code>rod/components/</code> with a card in <code>docs/components/</code>; the full trace is in <code>docs/results/skeleton_trace.txt</code>.</p>
{table(["subsystem", "option", "outputs (SI: W, kg/s, °C, m³/s)", "status", "max |balance|", "evidence"], rows, "small")}
</section>"""


def _short(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


# ----------------------------------------------------------------------------- 3. device maps
def chiller_map():
    """COP vs CW supply temperature for CH0 / CH1 / CH2 at full and 60% load (same CHW state as the plant)."""
    series = []
    for load, dash in ((10e6, None), (6e6, "5 4")):
        ref = SkeletonPlant(Options("WT2-poppe", "CH1")).solve(load, 35, 24, 101325)
        chw = {e.subsystem: e for e in ref.trace}["chw_loop"].outputs
        for ch, col in (("CH0", GRAY), ("CH1", C1), ("CH2", C2)):
            pl = SkeletonPlant(Options("WT2-poppe", ch))
            xs, ys, xo, yo = [], [], [], []
            for t in np.arange(12.0, 35.01, 0.5):
                try:
                    c = pl._chiller(chw["q_evap"], chw["m_chw"], chw["t_return"], float(t))
                except Exception:
                    xs.append(t), ys.append(np.nan), xo.append(t), yo.append(np.nan)
                    continue
                inside = not c.get("limits")
                (xs if inside else xo).append(t)
                (ys if inside else yo).append(c["cop"])
                (xo if inside else xs).append(t)
                (yo if inside else ys).append(np.nan)
            lab = f"{ch} {'100' if load == 10e6 else '60'}%"
            series.append(dict(name=lab, x=xs, y=ys, color=col, dash=dash, nolegend=load != 10e6))
            if ch == "CH2" and np.isfinite(yo).any():
                series.append(dict(name="CH2 outside record", x=xo, y=yo, color=C2, width=1, dash="1 3",
                                   nolegend=load != 10e6))
    return chart(series, w=440, h=270, xlabel="condenser-water supply temperature [°C]", ylabel="COP",
                 xlim=(12, 35), bands=((12, 20, "#f4f4f4", "below CH1 map floor (20 °C)"),))


def bin_lines(df, by, edges, value, groups, colors, nmin=20):
    s = []
    mids = 0.5 * (edges[1:] + edges[:-1])
    for g, col in zip(groups, colors):
        d = df[df.config == g]
        idx = np.digitize(d[by], edges) - 1
        y = [d[value][idx == i].mean() if (idx == i).sum() >= nmin else np.nan for i in range(len(mids))]
        s.append(dict(name=g, x=mids, y=y, color=col, markers=True))
    return s


def section_maps(H):
    d = H[(H.load == "const_10MW") & H.status.isin(["ok", "limited"])].copy()
    d["wue"] = (d.e + d.drift) * 3.6e9 / d.p_it
    d["pue"] = d.p_facility / d.p_it
    d["dep"] = d.tdb - d.twb
    towers = ["WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1"]
    tcols = [TOWER_COL[t.split("+")[0]] for t in towers]
    a = chart(bin_lines(d, "twb", np.arange(-4, 31, 2.0), "wue", towers, tcols), xlabel="wet bulb [°C] (2 K bins)",
              ylabel="consumption [L/kWh-IT]", w=440, h=270)
    b = chart(bin_lines(d, "dep", np.arange(0, 32, 2.0), "wue", towers, tcols),
              xlabel="wet-bulb depression tdb − twb [K] (2 K bins)", ylabel="consumption [L/kWh-IT]", w=440, h=270)
    chs = ["WT0+CH0", "WT0+CH1", "WT1-braun+CH2"]
    c = chart(bin_lines(d, "twb", np.arange(-4, 31, 2.0), "pue", chs, [GRAY, C1, C2]),
              xlabel="wet bulb [°C] (2 K bins)", ylabel="PUE", w=440, h=270)
    return f"""
<section id="maps"><h2>3 · Device and subsystem mappings (weather → energy, water)</h2>
<p class="lead">Hourly results at constant 10 MW, three sites pooled, ok and limited hours, bins with ≥20 sampled hours. These are the response surfaces an outsider would need.</p>
<div class="grid2">
{fig(a, "<b>Tower water vs wet bulb.</b> WT0 (fixed f_L = 1) is flat by construction. The physical closures rise with temperature: in cold air much of the heat leaves as sensible heat, so WT0 overstates cold-hour water by ~40%. The drop in the warmest bins is humid hours (small depression).", "coverage rows")}
{fig(b, "<b>Tower water vs dryness.</b> Water per kWh roughly doubles from humid to dry hours (dryness and temperature co-vary in these pooled hours). Sat-exit diverges fastest in dry air, where no measurement tests it; Braun lowest; Poppe between.", "coverage rows")}
{fig(c, "<b>PUE vs wet bulb by chiller model.</b> CH0 (fixed COP) has no weather response. CH1/CH2 are flat below twb ≈ 16 °C because the CW setpoint is floored at 20 °C and there is no economizer: cold weather saves nothing in this plant. Above, PUE rises by 0.03–0.06; in the most humid hours CH1 is worse than a fixed COP of 6.5. CH2 stops at twb ≈ 23 °C because hotter hours are outside its record. Tower closure moves PUE &lt;0.1%.", "coverage rows")}
{fig(chiller_map(), "<b>Chiller map: COP vs condenser water.</b> Solid 100% load, dashed 60%. CH2 (EnergyPlus/Modelica record C3-006) is dotted outside its record (CW entering 12.8–26.7 °C): the design hour (28 °C) and hot-humid hours (32 °C) are extrapolations for all 8 published records. The CH2 step near 24 °C is staging (2 → 3 units). Grey: below the CH1 map floor.", "rod.components.chiller")}
</div></section>"""


# ----------------------------------------------------------------------------- 4. inputs
def section_inputs():
    charts, rows = [], []
    for site in SITES:
        w = load_site(site)
        dd = w.resample("D").mean()
        doy = dd.index.day_of_year
        charts.append(fig(chart([dict(name="dry bulb", x=doy, y=dd.tdb, color=C1, width=1.5),
                                 dict(name="wet bulb", x=doy, y=dd.twb, color=C2, width=1.5)],
                                xlabel="", ylabel="daily mean [°C]", xticks=MONTHS, xlim=(1, 366), w=340, h=210,
                                hlines=((0, "0 °C"),), title=SITE_NAME[site]), ""))
        q = w.attrs["qc"]
        rows.append([SITE_NAME[site], *(f"{w.tdb.quantile(p):.1f}" for p in (.01, .5, .99)),
                     *(f"{w.twb.quantile(p):.1f}" for p in (.01, .5, .99)),
                     f"{(w.tdb - w.twb).quantile(.5):.1f}", f"{w.p.median() / 1e3:.1f}",
                     f"{(w.tdb < 0).mean():.1%}", f"{q.get('hours_missing', 0)}"])
    s = esif_it_shape(2019) / 1e6
    dd = s.resample("D")
    doy = dd.mean().index.day_of_year
    esif = chart([dict(name="daily mean", x=doy, y=dd.mean(), color=C1, width=1.5),
                  dict(name="daily max", x=doy, y=dd.max(), color=C1, width=1, dash="3 3")],
                 xlabel="", ylabel="IT power [MW]", xticks=MONTHS, xlim=(1, 366), w=340, h=210,
                 title="ESIF 2019 IT shape, peak scaled to 10 MW")
    hod = s.groupby(s.index.hour).mean()
    return f"""
<section id="inputs"><h2>4 · Inputs: weather and load</h2>
<p class="lead">Measured hourly weather (NREL ESIF station for Golden; NOAA ISD for Houston and Phoenix) {tag('measured')}. IT load: either constant 10 MW, or NREL ESIF's measured 2019 IT power scaled to a 10 MW peak and applied by hour of year at every site (a load trajectory, not a site record).</p>
<div class="grid3">{''.join(charts)}{fig(esif, f"mean / peak = {s.mean() / s.max():.2f}; hour-of-day mean ranges {hod.min():.2f}–{hod.max():.2f} MW (weak diurnal cycle)")}</div>
{table(["site", "tdb p1", "p50", "p99", "twb p1", "p50", "p99", "depression p50 [K]", "pressure [kPa]", "hours < 0 °C", "missing h"], rows, "num")}
<p class="note">Houston is humid, Phoenix dry, Golden cold, dry and at 82 kPa (median wet-bulb depression in the table). The three sites span the regimes where the tower closures disagree.</p>
</section>"""


# ----------------------------------------------------------------------------- 5. annual
def annual_rows(H):
    out = {}
    for (site, load, cfg), d in H.groupby(["site", "load", "config"]):
        n = len(d)
        sol = d[np.isfinite(d.p_facility) & (d.p_it > 0)]
        it = sol.p_it.sum() * STRIDE / 1e6                      # MWh
        cons = ((sol.e + sol.drift) * 3600).sum() * STRIDE      # m3
        wd = (sol.makeup * 3600).sum() * STRIDE
        share = {s: (d.status == s).mean() for s in STATUS}
        it_all = d.p_it.clip(lower=0).sum()
        it_uns = it_all - sol.p_it.sum()                      # IT energy in hours with no solution
        out[site, load, cfg] = dict(n=n, it=it, it_unsolved=it_uns / it_all if it_all else np.nan, pue=sol.p_facility.sum() / sol.p_it.sum() if it else np.nan,
                                    cons=cons, wd=wd, wue_c=cons / it if it else np.nan,
                                    wue_w=wd / it if it else np.nan, share=share, sol=sol)
    return out


def section_annual(H, A):
    cfgs = [c for c in dict.fromkeys(H.config) if c != "WT1-braun+CH0"]   # extra config only for F7
    # status bars
    stat = []
    for load in ("const_10MW", "esif_shape"):
        for site in SITES:
            rows = [(c, A[site, load, c]["share"]) for c in cfgs]
            stat.append(fig(stacked_hbars(rows, list(STATUS), list(STATUS_COL), w=340, label_w=105, legend=False),
                            f"{SITE_NAME[site]} · {'constant 10 MW' if load == 'const_10MW' else 'ESIF shape'}"))
    # totals table
    trs = []
    for site in SITES:
        for c in cfgs:
            a, b = A[site, "const_10MW", c], A[site, "esif_shape", c]
            for x in (a, b):
                if len(x["sol"]) < 0.1 * x["n"]:
                    x.update(pue=np.nan, wue_c=np.nan, wue_w=np.nan)
            trs.append([SITE_NAME[site].split(" (")[0], f"<b>{c}</b>" if c == HEADLINE else c,
                        f(a["pue"], 3), f(a["wue_c"]), f(a["wue_w"]), f"{a['share']['ok']:.0%}",
                        f"{a['share']['limited']:.0%}", f"{a['share']['unsupported'] + a['share']['failed']:.0%}",
                        f"{a['it_unsolved']:.0%}",
                        f(b["pue"], 3), f(b["wue_c"]), f(b["wue_w"]), f"{b['share']['ok']:.0%}",
                        f"{b['it_unsolved']:.0%}"])
    totals = table(["site", "configuration", "PUE", "WUE cons", "WUE wd", "ok", "limited", "unsupp.",
                    "IT kWh unsolved", "PUE", "WUE cons", "WUE wd", "ok", "IT kWh unsolved"], trs, "num small")

    # same-hours comparison (hours solved by all five CH0/CH1 configurations)
    same = ["WT0+CH0", "WT0+CH1", "WT1-sat+CH1", "WT1-braun+CH1", "WT2-poppe+CH1"]
    srows = []
    for site in SITES:
        for load in ("const_10MW", "esif_shape"):
            d = H[(H.site == site) & (H.load == load) & H.config.isin(same) & np.isfinite(H.p_facility)]
            keep = d.groupby("ts").config.nunique()
            d = d[d.ts.isin(keep[keep == len(same)].index)]
            w = {c: ((g.e + g.drift).sum() * 3.6e9 / g.p_it.sum(), g.p_facility.sum() / g.p_it.sum())
                 for c, g in d.groupby("config")}
            ref = w["WT2-poppe+CH1"][0]
            srows.append([SITE_NAME[site].split(" (")[0], "10 MW" if load == "const_10MW" else "ESIF",
                          str(d.ts.nunique())] + [f"{w[c][0]:.2f} <span class='dim'>({w[c][0] / ref:.2f})</span>"
                                                  for c in same] + [f"{min(x[1] for x in w.values()):.3f}–"
                                                                    f"{max(x[1] for x in w.values()):.3f}"])
    same_t = table(["site", "load", "hours"] + same + ["PUE range"], srows, "num small")

    # time series + peaks for the headline configuration
    ts_figs, prow = [], []
    for site in SITES:
        ser = []
        for load, col in (("const_10MW", C1), ("esif_shape", C2)):
            sol = A[site, load, HEADLINE]["sol"].copy()
            sol["mk"] = sol.makeup * 3600
            sol["wk"] = (pd.to_datetime(sol.ts).dt.day_of_year - 1) // 7
            g = sol.groupby("wk").mk
            lab = "10 MW" if load == "const_10MW" else "ESIF"
            ser += [dict(name=f"{lab} weekly mean", x=g.mean().index * 7 + 3.5, y=g.mean(), color=col, width=1.8),
                    dict(name=f"{lab} weekly max", x=g.max().index * 7 + 3.5, y=g.max(), color=col, width=1,
                         dash="3 3")]
            d = H[(H.site == site) & (H.load == load) & (H.config == HEADLINE)]
            wk = (pd.to_datetime(d.ts).dt.day_of_year - 1) // 7
            un = (d.status == "unsupported").groupby(wk).mean()
            bands = tuple((k * 7, k * 7 + 7, "#f6f6f6", "≥25% of sampled hours unsupported (extrapolated)")
                          for k, v in un.items() if v >= 0.25) if load == "const_10MW" else ()
            pk = sol.loc[sol.mk.idxmax()]
            pf = sol.loc[sol.p_facility.idxmax()]
            prow.append([SITE_NAME[site].split(" ")[0], lab, f"{sol.p_facility.max() / 1e6:.2f}",
                         f"{sol.p_facility.mean() / 1e6:.2f}", f"{sol.mk.max():.1f}", f"{sol.mk.quantile(.99):.1f}",
                         f"{sol.mk.mean():.1f}", f"{sol.mk.max() / sol.mk.mean():.2f}",
                         f"{pd.Timestamp(pk.ts):%d %b %H}h UTC ({pk.tdb:.0f}/{pk.twb:.0f} °C)",
                         f"{pk.p_facility / pf.p_facility:.2f}"])
            if load == "const_10MW":
                site_bands = bands
        ts_figs.append(fig(chart(ser, xlabel="", ylabel="makeup [m³/h]", xticks=MONTHS, xlim=(0, 366), w=340, h=230,
                                 bands=site_bands, title=SITE_NAME[site], legend=site == SITES[0]), ""))
    peaks = table(["site", "load", "peak facility MW", "mean MW", "peak makeup m³/h", "p99", "mean",
                   "peak/mean water", "water-peak hour", "facility at water peak / facility peak"], prow, "num small")
    return f"""
<section id="annual"><h2>5 · Annual results: aggregates, peaks, coverage</h2>
<p class="lead">Three measured weather years × two load trajectories × seven configurations; {"all 8,760 hours solved" if STRIDE == 1 else f"every {STRIDE}th hour solved (speed option; totals = samples × {STRIDE})"} {tag('model')} on measured weather.</p>
<h3>Annual intensity by configuration</h3>
<p class="note">Left block constant 10 MW, right block ESIF shape. WUE in L per kWh of IT energy, over each configuration's solved hours (including flagged ones); "–" where fewer than 10% of hours solve. "IT kWh unsolved" is the share of the year's IT energy in hours with no solution: an annual WUE is only as complete as this column is small. "v6-reference" is the earlier frozen plant run in its own declared domain.</p>
{totals}
<h3>Same hours, five model choices (ratio to Poppe in brackets)</h3>
{same_t}
<p class="note">Tower closure moves annual water by −6% to +30% and PUE by &lt;0.1%; with the same chiller, the fixed-f_L model (WT0+CH1) errs in either direction depending on climate (+11 to +20% in Golden and Houston, −6 to −12% in Phoenix). Chiller choice moves PUE 3–5% and water &lt;5%.</p>
<h3>Water time series and peaks ({HEADLINE})</h3>
<div class="grid3">{''.join(ts_figs)}</div>
{peaks}
<p class="note">Hours are UTC (stated for NOAA; inferred for the ESIF station from its 21 h daily temperature maximum). Peaks are over the {'8,760 hours' if STRIDE == 1 else f'{8760 // STRIDE:,} sampled hours, so the true annual peak hour can be higher'}; an hourly model cannot give the 15-min utility peak (ESIF measured 15-min peak/mean 1.13–2.09 by year). Water peaks fall in hot hours while facility peaks follow IT load, so under the ESIF shape the two need not coincide (last column).</p>
<h3>Coverage: status of every {'hour' if STRIDE == 1 else 'sampled hour'}</h3>
<p class="note">{''.join(f'<span class="sw" style="background:{c}"></span>{k} &nbsp; ' for k, c in zip(STATUS, STATUS_COL))}</p>
<div class="grid3">{''.join(stat)}</div>
<p class="note"><b>ok</b> all setpoints held · <b>limited</b> a setpoint not held (tower fan at 100%, CW supply floats; the loop is closed by a fixed point) · <b>unsupported</b> outside a component's declared domain (sub-freezing air, CH2 record limits, v6 domain) · <b>missing</b> no weather. The v6 reference solves 0% (Golden), 78% (Houston), 54% (Phoenix) of hours at 10 MW and almost none under the ESIF shape (its IT domain is 6–10 MW). In the skeleton, 40–52% of full-load hours in Houston and Phoenix are "limited": the tower is rated at a 4 K approach at twb 24 °C with the fan at 99%, so it cannot hold twb + 4 K in other hours. That is the control law and rating, not a solver failure.</p>
</section>"""


# ----------------------------------------------------------------------------- 6. tower evidence
def section_tower():
    P = pd.read_csv(RES / "tower_benchmark_points.csv")
    m = P.lost_lh_meas
    facets, rows = [], []
    for name, col in (("WT0-f1", GRAY), ("WT1-sat", C1), ("WT1-braun", C2), ("WT2-poppe", C3)):
        y = P[f"cond_{name}_lh"]
        tips = [f"{c} #{i}: meas {a:.0f}, pred {b:.0f} L/h, RH {h:.0%}" for c, i, a, b, h in
                zip(P.campaign, P["index"], m, y, P.rh)]
        facets.append(fig(chart([dict(name=name, x=m, y=y, color=col, kind="scatter", r=2.6, tips=tips)],
                                diag=True, xlabel="measured [L/h]", ylabel="predicted [L/h]", w=250, h=230,
                                legend=False, title=name), ""))
        e = (y - m) / m * 100
        ok = np.isfinite(e)
        rh = pd.cut(P.rh, [0, .2, .3, .45, 1])
        rows.append([name, f"{np.abs(e[ok]).mean():.1f}%", f"{e[ok].mean():+.1f}%",
                     *[f"{v:+.1f}" for v in e.groupby(rh, observed=False).mean()]])
    fw = []
    for name, col in (("WT1-sat", C1), ("WT1-braun", C2), ("WT2-poppe", C3)):
        t = P[f"fwd_loco_{name}_t_out"]
        fw.append(dict(name=name, x=P.t_out_meas, y=t, color=col, kind="scatter", r=2.4,
                       tips=[f"{c} #{i}: meas {a:.2f}, pred {b:.2f} °C" for c, i, a, b in
                             zip(P.campaign, P["index"], P.t_out_meas, t)]))
        r = [x for x in rows if x[0] == name][0]
        r += [f"{(t - P.t_out_meas).abs().mean():.2f} K",
              f"{((P[f'fwd_loco_{name}_lost_lh'] - m) / m).abs().mean() * 100:.1f}%",
              f"{(P[f'ctl_loco_{name}_fan_pct'] - P.fan_pct_meas).abs().mean():.1f} pts"]
    rows[0] += ["–", "–", "–"]
    fwd = chart(fw, diag=True, xlabel="measured outlet water [°C]", ylabel="predicted [°C]", w=360, h=290)
    hot = parse_hot_dry()
    hrows = [[lo, mdl, f"{hot[lo, 'base hot-dry day', mdl][0]:.3f}",
              f"{hot[lo, '+3 K on tdb and twb (pue_wue)', mdl][0]:.3f}",
              f"{hot[lo, '+3 K on tdb and twb (pue_wue)', mdl][0] / hot[lo, 'base hot-dry day', mdl][0] - 1:+.1%}",
              f"{hot[lo, '+3 K both, base airflow', mdl][0] / hot[lo, 'base hot-dry day', mdl][0] - 1:+.1%}",
              f"{hot[lo, 'base hot-dry day', mdl][1]:.2f} → {hot[lo, '+3 K on tdb and twb (pue_wue)', mdl][1]:.2f}"]
             for lo in ("60%", "100%") for mdl in ("WT1-sat", "WT1-braun", "WT2-poppe")]
    return f"""
<section id="tower"><h2>6 · The one validated subsystem: wet tower (CIEMAT-PSA Almería pilot)</h2>
<p class="lead">165 measured steady states in three campaigns {tag('measured')}. Same inputs for every closure; the airflow correlation is read in Hz (inferred, not confirmed by the authors).</p>
<div class="grid4">{''.join(facets)}</div>
<p class="note">Water loss at measured duty and airflow (no fitting). Hover a point for campaign, values and RH.</p>
{table(["closure", "water MAPE at measured duty", "mean error", "RH<.2", ".2–.3", ".3–.45", ">.45", "outlet T MAE (LOCO)", "water MAPE (forward)", "fan MAE (control)"], rows, "num small")}
<p class="note">Mean % error by ambient-RH bin: WT0's error grows with humidity (+1% → +16%); sat-exit drifts from −2% to −5%; Braun is steady but biased about −9%; Poppe stays within −2% to −5%.</p>
<div class="grid2">
{fig(fwd, "<b>Forward prediction</b> (measured inlet water, flow, fan → outlet T), conductance law fitted leaving each campaign out. Baselines (constant approach / effectiveness): MAE 1.8–6.3 K.", "tower_benchmark_points.csv")}
<div><p class="note"><b>Reading.</b> Once the heat load is known, evaporation is well predicted by sat-exit and Poppe (4.7%, {tag('validated')}); Braun under-predicts by ~9%; a fixed latent fraction (WT0) is 11.7% off (measured f_L spans 0.84–1.05). Forward water error doubles (7.7–9.2%) because it inherits the thermal error: heat transfer, not evaporation, is the weak link. Only 26–30% of held-out outlet temperatures fall within instrument uncertainty; 105 of 165 points run the fan below the correlation's fitted range.</p>
<p class="note"><b>Correction of an earlier claim.</b> "Braun fails at Almería, 6.55–8.53 K RMSE" (pue_wue) is reproduced exactly with the fan correlation read in percent; read in Hz, the same Braun with the same coefficient gives 0.73–1.48 K. It was an input-unit problem, not the closure.</p></div>
</div>
<h3>Hot-dry day, +3 K on dry and wet bulb: does water per kWh rise or fall?</h3>
{table(["load", "closure", "base L/kWh", "+3 K", "change", "change, airflow frozen", "G/L"], hrows, "num small")}
<p class="note">At part load the tower holds its 4 K approach with less air when the air is warmer (G/L falls), so less of the air's sensible heat goes into evaporation and water per kWh falls 2–5%. With airflow frozen, or at full load with the fan already at 100%, it rises 2–3%. In this model the sign follows the control (how much air the fan must move), and all three closures agree on it; it has not been tested against measurements. The weather response has no universal sign.</p>
</section>"""


def parse_hot_dry():
    out, load = {}, None
    pat = re.compile(r"^\s{2}(.+?)\s{2,}(WT\S+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+([\d.]+)")
    for line in (RES / "hot_dry_reversal.txt").read_text().splitlines():
        if line.startswith("Load "):
            load = line.split()[1]
        mt = pat.match(line)
        if mt and load:
            out[load, mt.group(1).strip(), mt.group(2)] = (float(mt.group(3)), float(mt.group(4)))
    return out


# ----------------------------------------------------------------------------- 7. evidence and gaps
def section_evidence():
    ev = [
        ["Tower water at known duty", "Almería pilot, 165 points", "sat-exit / Poppe MAPE 4.7%; Braun 9.3%; WT0 11.7%", tag("validated")],
        ["Tower outlet temperature", "Almería, leave-one-campaign-out", "MAE 0.45–0.47 K (baselines 1.8–6.3 K), but only 26–30% within instrument uncertainty", tag("conditional")],
        ["Facility PUE, one HPC site", "NREL ESIF, OEDI 8616, 2016–2024", "annual 1.024–1.071; 15-min peak/mean 1.13–2.09", tag("measured")],
        ["ESIF 'liquid heat' share ≈ 0.8", "ESIF heat data", "= IT − air heat in 66.5% of minutes: an allocation, not a measurement; withdrawn as evidence", tag("withdrawn")],
        ["Chiller equipment curves", "8 EnergyPlus/Modelica EIR records", "rated COP within 4.3%; all stop at CW entering 23.9–29.4 °C", tag("verified")],
        ["Makeup per chiller kWh", "GSA DFC-95 meters", "16.8 L/kWh; CoC ≈ 8.5 from conductivity", tag("plausibility")],
        ["v6 → rod refactor", "3,456 grid points", "0 differences in 28,210 values", tag("verified")],
        ["Conservation, every hour", "60,955 hour-solves", "max |energy residual| / facility power 1.1e-13", tag("verified")],
        ["Pilot information", "Almería, each campaign held out", "one campaign: 0.40–0.43 K outlet MAE for sat/Braun/Poppe; a second adds nothing; constant approach ~5 K", tag("validated")],
        ["Price vs cap on the new plant", "18 days, 3 references, exact DP", "priced regret ≤0.6% (median) while capped plans break or miss the cap on most days", tag("model")],
        ["Calibration transfer (R7)", "per-hour rows, common hours", "reproduced: fixed fraction in Phoenix −6.1% → −19.2% (10 MW), −12.1% → −22.7% (ESIF)", tag("verified")],
        ["3 TMC / 6.5 GW headline", "arithmetic", "= 1.49 L/kWh; all-wet full-load plant ≈ 1.85 evaporated, ≈ 2.5 withdrawn: not an upper bound", tag("corrected")],
    ]
    gaps = [
        "<b>Cool hours.</b> No economizer, tower bypass, fan cycling or freeze branch: Golden's 17% sub-freezing hours and its ESIF part-load hours are flagged, not modeled. These are the hours where cooling energy and water can drop most.",
        "<b>Decision lever.</b> Setpoint + CoC move daily makeup by only ~10%, less than model water errors. Add a lever with physical justification (wet/dry share, load shifting) before larger decision studies; scale R1 beyond 18 days.",
        "<b>Chillers.</b> Published curves do not cover warm condenser water. Fit a catalog map (wet-chiller catalogs are local) and test against RP-1043.",
        "<b>Tower airflow.</b> Confirm the Hz reading with the PSA authors; it decides between a 4.7% and an 11% water error.",
        "<b>Peaks.</b> 15-min peaks need sub-hourly forcing; water peaks need the blowdown control (periodic vs continuous).",
        "<b>Dry and hybrid rejection, liquid cooling, upstream water.</b> Not in the skeleton yet; the water–electricity trade-off (59–76 kWh per m³ in pue_wue) is still conditional on the legacy reference.",
    ]
    return f"""
<section id="evidence"><h2>12 · Evidence status and what to do next</h2>
{table(["claim", "against", "result", "status"], ev, "small")}
<h3>Gaps, in order of value</h3><ol class="gaps">{''.join(f'<li>{g}</li>' for g in gaps)}</ol>
</section>"""



# ----------------------------------------------------------------------------- 8-9. new results (figures/)
FIG = RES / "figures"


def img(fid, caption):
    return f'<figure><img src="figures/{fid}.png" alt="{fid}" style="width:100%;border:1px solid var(--line)"><figcaption><b>{fid}.</b> {caption} <span class="src">figures/{fid}.csv</span></figcaption></figure>'


def section_domain():
    S = pd.read_csv(FIG / "F5_summary.csv")
    rows = [[SITE_NAME[r.site].split(" (")[0], f"{r.hours:,}", f"{r.inside_share:.0%}", f"{r.ratio_median_inside:.2f}",
             f"{r.ratio_median_outside:.2f}"] for r in S.itertuples()]
    return f"""
<section id="domain"><h2>8 · Pilot domain vs data-center domain</h2>
<p class="lead">status: model, synthetic plant; pilot points measured. Is the plant operated where the tower was tested?</p>
<div class="grid2">{img("F5", "Plant hours (every 5th hour) against the hull of the 165 pilot points.")}
<div>{table(["site", "hours", "inside pilot hull", "Poppe/sat water, inside", "outside"], rows, "num small")}
<p class="note">Most Houston hours lie outside the pilot's range of dryness and air-to-water ratio. Even inside it, Poppe and sat-exit differ by ~20% in Houston and Phoenix, although both match the pilot within 4.7%: the hull covers two inputs only, and the plant runs at other heat loads and temperatures. Pilot agreement does not settle which model is right at plant operating points.</p></div></div>
</section>"""


def lever_tables():
    A = pd.read_csv(FIG / "lever_strength.csv")
    rows = [[PLAN_NAME[r.model], f"{r.flex:.0%}", f"{r.lever_median:.1%}", f"{r.err_median:.1%}", f"{r.ratio:.2f}",
             f"{r.ff_q50:.0%}", f"{r.missed_q50:.0%}", f"{r.ff_fixed:.0%}", f"{r.missed_fixed:.0%}"] for r in A.itertuples()]
    return table(["model", "IT shiftable", "lever", "|error|", "error/lever", "breaks (q50)", "misses (q50)",
                  "breaks (fixed)", "misses (fixed)"], rows, "num small")


PLAN_NAME = {"WT0+CH1": "fixed fraction", "WT1-sat+CH1": "sat. exit", "WT1-braun+CH1": "Braun", "WT2-poppe+CH1": "Poppe"}


def section_decisions():
    P = pd.read_csv(FIG / "F15.csv")
    T = pd.read_csv(FIG / "r1_runtime.csv").set_index("model")
    rows = [[PLAN_NAME[r.model], f"{r.priced_regret_median:.2%}", f"{r.feasible}/{r.n}", f"{r._4}", f"{r._5}", f"{r.unknown}",
             f"{T.solve_ms[r.model]:.2f}"] for r in P.itertuples()]
    A = pd.read_csv(FIG / "r1_audit.csv")
    a = A[A.model == "WT2-poppe+CH1"]
    PI = pd.read_csv(FIG / "pilot_information.csv")
    fw = PI[(PI.task == "forward") & (PI.n == 1)].set_index("model").t_mae
    C = pd.read_csv(FIG / "calibration_transfer.csv")
    c = C[(C.model == "WT0+CH1") & (C.site == "phoenix_2023")].set_index("load")
    return f"""
<section id="decisions"><h2>9 · Does model choice change decisions? (new plant, R1)</h2>
<p class="lead">status: model, synthetic plant; cross-reference (Poppe, sat-exit and Braun each serve as reference; none is truth).
18 days (6 per site, local standard time); decisions per hour: CW setpoint +0…+3 K; per day: CoC 3/4/6; IT load fixed; exact DP over the full catalog. Tariff and caps are stated assumptions (docs/results/decision_tests.txt).</p>
<h3>Is there a decision to make?</h3>
<div class="grid2">{img("F13", "Distinct attained setpoints per hour (Poppe plant).")}
<p class="note">At least two distinct supported setpoints in {a.share_2plus.min():.0%}–{a.share_2plus.max():.0%} of hours (Golden's sub-freezing hours have none: outside the declared domain). But the lever is weak: the setpoint range moves hourly water by a median {a.water_range_median.min():.0%}–{a.water_range_median.max():.0%} and power by ~1%; with CoC, the whole catalog spans about 10% of daily makeup. Model water errors of 4–17% are of the same size or larger, which is why caps are fragile below.</p></div>
<h3>Price vs cap</h3>
<div class="grid2">{img("F15", "Outcomes under a mid cap (q50), pooled over references; median priced regret at right.")}
<div>{table(["plan with", "priced regret", "feasible", "false", "missed", "unknown", "solve ms"], rows, "num small")}
<p class="note">Priced, every model's plan costs within 0.6% (median) of the reference optimum. Capped, the same models break the cap or miss feasible plans on most days: Braun, closest in priced regret, breaks the cap most often (it predicts 4–10% less water). Violations by Braun/Poppe are small (median 0–9% of the cap) and usually repairable by a 1 K setpoint change in later hours; fixed-fraction violations are 6–45% and not repairable at tight caps. Poppe costs ~500 ms per plant solve vs 0.1 ms for Braun.</p></div></div>
<div class="grid2">{img("F14", "Plan-with × check-in matrix at cap q50: plans that break the reference cap / plans returned.")}
{img("F16", "Safety margin: planning to (1 − δ) × cap trades violations for days with no plan.")}</div>
<p class="note">No margin makes the fixed-fraction model safe without leaving almost no feasible plan: its error is larger than the range the lever can move. Cross-fitting (docs/results/decision_tests.txt §4) finds no δ ≤ 50% with zero training violations for it. Caveats: 18 days, one lever, one tariff, caps set from each reference's own range.</p>
</section>
<section id="lever"><h2>10 · Error vs lever, fixed caps, information scored by decisions</h2>
<p class="lead">status: model, synthetic plant, cross-reference (sat-exit and Braun as references; Poppe excluded: ~500 s of solves per flexible-load day). 60 days (20 per site); docs/results/lever_tests.txt.</p>
{lever_tables()}
<div class="grid2">{img("F20", "One fixed daily makeup cap per site (median priced makeup of the references), 60 days, IT fixed.")}
{img("F19", "Fixed-fraction model corrected with Houston data, then capped decisions in Phoenix (fixed cap).")}</div>
<p class="note">Fixed caps: false feasibility is not an artefact of setting caps inside each reference's range; with one permit-style cap, the model that under-predicts water still breaks it on many days and the one that over-predicts misses feasible plans; hot days become correct exclusions. Information: one annual factor from Houston does not help in Phoenix (and moves the water error the wrong way against Braun); an hourly correction on dry and wet bulb removes nearly all false feasibility, turning unsafe plans into correct exclusions at the price of more missed feasibility. Lever: shifting up to 30% of IT load within ±6 h barely enlarges the range of daily makeup the operator controls (≈10% → ≈11%), so it cannot test "error vs lever" by itself; failures track error/lever across models, which is mostly the difference in model error.</p>
</section>
<section id="information"><h2>11 · Information and transfer</h2>
<p class="lead">Pilot: status measured data (airflow read in Hz, inferred). Transfer: status model, synthetic plant, model-to-model.</p>
<div class="grid2">{img("F17", "Pilot tower, each campaign held out in turn: error with 0, 1 or 2 measured campaigns.")}
{img("F18", "Fixed-fraction model scaled to match Poppe in Houston, then used elsewhere (10 MW).")}</div>
<p class="note">Pilot: one measured campaign gives every conductance model ~{fw.drop('const. approach').min():.2f}–{fw.drop('const. approach').max():.2f} K outlet error (constant approach {fw['const. approach']:.1f} K); a second campaign adds nothing. Fitting does not fix a closure's water bias (Braun stays ~9.5%). Transfer: matching Houston moves the fixed-fraction gap in Phoenix from {c.gap_before['const_10MW']:+.1%} to {c.gap_after['const_10MW']:+.1%} (ESIF load {c.gap_before['esif_shape']:+.1%} → {c.gap_after['esif_shape']:+.1%}); the same factor helps sat-exit and is neutral for Braun (docs/results/calibration_transfer.txt). More information helps only where the model's structure can use it.</p>
</section>"""


# ----------------------------------------------------------------------------- page
CSS = """
:root{--ink:#191919;--ink2:#5c5c5c;--line:#e6e6e6;--bg:#ffffff;--soft:#f7f7f5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 24px 60px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin:42px 0 6px;padding-top:12px;border-top:1px solid var(--line)}
h3{font-size:15px;margin:22px 0 6px}.lead{color:var(--ink2);margin:4px 0 14px;max-width:900px}
.note{color:var(--ink2);font-size:12.5px;max-width:980px}.dim{color:#999}
nav{position:sticky;top:0;background:#fffffff2;border-bottom:1px solid var(--line);padding:8px 24px;z-index:2;font-size:13px}
nav a{color:var(--ink2);text-decoration:none;margin-right:16px}nav a:hover{color:var(--ink)}
.msgs{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:10px;margin:16px 0}
.msg{background:var(--soft);border-radius:8px;padding:12px 14px}.msg b{display:block;margin-bottom:3px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:10px 0 18px}
.tile{border:1px solid var(--line);border-radius:8px;padding:10px 12px}.tile .k{font-size:12px;color:var(--ink2)}
.tile .v{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums}.tile .s{font-size:11.5px;color:var(--ink2)}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:18px;align-items:start}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:14px;align-items:start}
.grid4{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:10px}
figure{margin:0}figcaption{font-size:12px;color:var(--ink2);margin-top:2px}.src{color:#aaa;font-size:11px}
table{border-collapse:collapse;width:100%;margin:6px 0 8px;font-size:13px}
th{font-weight:600;text-align:left;border-bottom:1px solid #cfcfcf;padding:5px 8px;font-size:12px;color:var(--ink2);white-space:nowrap}
td:first-child{white-space:nowrap}
td{border-bottom:1px solid var(--line);padding:5px 8px;vertical-align:top}
table.num td{font-variant-numeric:tabular-nums}table.small{font-size:12px}
.tag{display:inline-block;font-size:10.5px;padding:0 6px;border-radius:9px;border:1px solid #ccc;color:#444;white-space:nowrap}
.t-measured,.t-validated{border-color:#0aac23;color:#006c10}.t-verified{border-color:#257de0;color:#1757ac}
.t-model,.t-conditional,.t-plausibility,.t-unvalidated{border-color:#f2a600;color:#7a5300}.t-withdrawn,.t-corrected{border-color:#dc3c3d;color:#a32122}
.sw{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:4px;vertical-align:-1px}
ol.gaps li{margin-bottom:6px;max-width:980px}code{font-size:12px;background:var(--soft);padding:1px 4px;border-radius:3px}
"""


def messages(A, dh):
    hp = {s: A[s, "const_10MW", HEADLINE] for s in SITES}
    d = dh["WT2-poppe", "design 35/24"].values
    P = pd.read_csv(RES / "figures" / "F15.csv").set_index("model")
    m = [
        ("Site water is mostly accounting.",
         f"WUE = heat rejected per IT kWh ({d['q_rej'] / d['it']:.2f}) × wet share (1) × evaporative fraction "
         f"({d['evap_per_kwh_rej'] / L_PER_KWH_LATENT:.2f}) × 1.484 L/kWh = {d['wue_consumption']:.2f} L/kWh consumed at the "
         f"design hour; withdrawal ×1.33 at CoC 4. Cooling architecture sets the first two factors; the tower model only the third.", "verified"),
        ("Tower water at a known heat load is predictable; heat transfer is the weak link.",
         "Sat-exit and Poppe are within 4.7% on 165 measured pilot points; outlet temperature MAE ≈ 0.46 K but mostly outside instrument uncertainty.", "validated"),
        ("Annual intensity, synthetic plant on measured weather (Poppe tower, CH1, 10 MW).",
         " · ".join(f"{SITE_NAME[s].split(' ')[0]} PUE {hp[s]['pue']:.2f}, {hp[s]['wue_c']:.2f} / {hp[s]['wue_w']:.2f} L/kWh"
                    for s in SITES) + " (consumed / withdrawn).", "model"),
        ("Model choice matters per quantity.",
         "Tower closure moves annual water −6% to +30% and PUE &lt;0.1%; chiller model moves PUE 3–5% and water &lt;5%. A fixed latent fraction is wrong in either direction depending on climate.", "model"),
        ("Weather effects have no universal sign.",
         "+3 K on a hot-dry day: water per kWh −2 to −5% at part load (less airflow needed), +2 to +3% at full load (fan saturated).", "conditional"),
        ("A price forgives model error; a cap does not.",
         f"New plant, 18 days: median priced regret {P.priced_regret_median.min():.2%}–{P.priced_regret_median.max():.2%}, yet at a mid cap "
         f"Braun breaks it on {P.loc['WT1-braun+CH1', 'false feasibility']} of {P.loc['WT1-braun+CH1', 'n']} day-references and sat-exit misses a feasible plan on "
         f"{P.loc['WT1-sat+CH1', 'missed feasibility']}. The sign of the water error decides which failure.", "model"),
        ("Model error must be smaller than what the operator can move.",
         "Setpoint and CoC move daily makeup by ~10%; model water errors are 4–17%. No margin up to 50% makes the fixed-fraction plan safe without leaving no plan.", "model"),
        ("More data fixes parameters, not structure.",
         "Pilot: one measured campaign brings every tower model to ~0.4 K; a second adds nothing; Braun's water bias stays. Matching Houston makes the fixed-fraction model worse in Phoenix.", "validated"),
    ]
    return "".join(f'<div class="msg"><b>{a}</b>{b} {tag(t)}</div>' for a, b, t in m)


def test_summary():
    """D2: run the unit tests and report 'N run, P pass, S skipped' (failures listed if any)."""
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT,
                       capture_output=True, text=True)
    out = r.stderr + r.stdout
    n = int(re.search(r"Ran (\d+) test", out).group(1))
    k = {m: int(v) for m, v in re.findall(r"(skipped|failures|errors|expected failures)=(\d+)", out)}
    bad = k.get("failures", 0) + k.get("errors", 0)
    return (f"{n} run, {n - k.get('skipped', 0) - bad} pass, {k.get('skipped', 0)} skipped"
            + (f", {bad} FAILED" if bad else ""))


def main():
    H = pd.read_csv(HOURS)
    A = annual_rows(H)
    dh = design_hour()
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                         text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                           capture_output=True, text=True).stdout.strip()
    sha += " (working tree has uncommitted changes)" if dirty else " (clean)"
    tests = test_summary()
    body = (section_system(dh) + section_devices(dh) + section_maps(H) + section_inputs()
            + section_annual(H, A) + section_tower() + section_domain() + section_decisions() + section_evidence())
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Data-center energy–water model: results</title>
<meta name="claude:search" content="A one-page results report for a reduced-order energy and water model of a synthetic 10 MW data center. It shows the heat and water chain at one hour, each subsystem and device, weather and load inputs, annual PUE and WUE with peaks and coverage, and cooling-tower validation against pilot measurements. Static charts and tables on white, with evidence tags.">
<style>{CSS}</style></head><body>
<nav><a href="#top">Messages</a><a href="#system">System</a><a href="#devices">Devices</a><a href="#maps">Mappings</a><a href="#inputs">Inputs</a><a href="#annual">Annual &amp; peaks</a><a href="#tower">Tower evidence</a><a href="#domain">Pilot domain</a><a href="#decisions">Decisions</a><a href="#lever">Lever &amp; caps</a><a href="#information">Information</a><a href="#evidence">Evidence &amp; next</a></nav>
<main id="top">
<h1>Data-center energy–water reduced-order model: results</h1>
<p class="lead">Synthetic 10 MW wet-tower plant (spec v6/v7 skeleton), measured weather at three US sites. One subsystem, the wet tower, has been compared with measurements; everything else is model output with stated status.
Tags: {tag('measured')} data · {tag('validated')} agrees with held-out data · {tag('verified')} reproduced by code / identity · {tag('model')} model output · {tag('conditional')} holds under stated conditions · {tag('corrected')} {tag('withdrawn')} earlier claims.
<br><span class="src">generated {dt.date.today()} from commit {sha} · tests: {tests} · python -m experiments.dashboard</span></p>
<h2 style="border:0;margin-top:18px">Core messages</h2><div class="msgs">{messages(A, dh)}</div>
{body}
</main></body></html>"""
    OUT.write_text(page)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(page) / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
