"""ESIF HPC data center: measured heat capture, energy and peak profile.

python -m examples.esif_profile > docs/esif_profile.txt

Data (scripts/fetch_external_data.py esif_heat esif_power_weather):
  heat  - 1-min air/liquid loop heat removal and supply/return temperatures,
          Sep 2016-Aug 2017 (third-party repo M-D-Murphy/Data-Centre-Waste-Heat;
          heat computation method and flows not published with it);
  power - OEDI 8616 1-min IT, cooling (tower fans, heat trace, filter pump),
          pump, HVAC and plug/light kW, Nov 2015-Aug 2025;
  weather - OEDI 8616 outdoor dry bulb (F) and RH (%).
No water meter data are included in either source.
Golden, CO site pressure ~82.4 kPa (1,730 m) used for wet bulb.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import dc_validation as V

EXT = Path(__file__).resolve().parents[1] / "data" / "external"
P_GOLDEN = 101325.0 * (1 - 2.25577e-5 * 1730.0) ** 5.25588
POWER_COLS = ["it_power_kw", "cooling_kw", "pump_kw", "hvac_kw", "plug_and_light_kw"]


def load_heat() -> tuple[pd.DataFrame, dict]:
    d = next((EXT / "esif_heat").glob("Data-Centre-Waste-Heat-*"))
    frames, raw_rows = [], 0
    for f in sorted(d.glob("NREL_HPCDC_*.csv")):
        x = pd.read_csv(f, encoding="utf-8-sig")
        x.columns = ["time", "q_air", "t_air_s", "t_air_r", "q_liq", "t_liq_s", "t_liq_r"]
        raw_rows += len(x)
        t = pd.to_datetime(x.time, format="%m/%d/%Y %H:%M", errors="coerce")
        t2 = pd.to_datetime(x.time, format="%m/%d/%y %H:%M", errors="coerce")
        x["ts"] = t.fillna(t2)
        frames.append(x.drop(columns="time"))
    h = pd.concat(frames)
    bad_time = int(h.ts.isna().sum())
    dup = int(h.ts.duplicated().sum())
    h = h.dropna(subset=["ts"]).groupby("ts").mean().sort_index()
    full = pd.date_range("2016-09-01", "2017-08-31 23:59", freq="1min")
    gaps = h.index.to_series().diff().dt.total_seconds().div(60)
    q = dict(raw_rows=raw_rows, unparsed_times=bad_time, duplicate_stamps=dup,
             unique_minutes=len(h), coverage=len(h) / len(full),
             gaps_over_1h=int((gaps > 60).sum()), longest_gap_h=float(gaps.max() / 60))
    return h, q


def load_power() -> pd.DataFrame:
    p = pd.read_parquet(EXT / "esif_power_weather" / "PUE.combined.parquet",
                        columns=["ts"] + POWER_COLS)
    p = p.sort_values("ts").set_index("ts")
    # Physical screen: no negative power; drop components above 2x the 99.9th percentile
    for c in POWER_COLS:
        hi = 2 * p[c].quantile(0.999)
        p.loc[(p[c] < 0) | (p[c] > hi), c] = np.nan
    return p


def load_weather() -> pd.DataFrame:
    w = pd.read_parquet(EXT / "esif_power_weather" / "outside.combined.parquet",
                        columns=["ts", "outdoor_air_temp", "outdoor_air_humidity"])
    w = w[w.ts >= "2015-01-01"].sort_values("ts").set_index("ts")
    w.loc[(w.outdoor_air_temp < -30) | (w.outdoor_air_temp > 110), "outdoor_air_temp"] = np.nan
    w.loc[(w.outdoor_air_humidity <= 0) | (w.outdoor_air_humidity > 100), "outdoor_air_humidity"] = np.nan
    w["tdb"] = (w.outdoor_air_temp - 32) / 1.8
    w["rh"] = w.outdoor_air_humidity / 100
    return w[["tdb", "rh"]]


def hourly(df, min_count=45):
    g = df.resample("1h")
    m, n = g.mean(), g.count()
    return m.where(n >= min_count)


def main():
    heat, hq = load_heat()
    power = load_power()
    wx = load_weather()

    print("ESIF HPC data center: measured heat capture, energy and peaks")
    print("=" * 78)
    print("heat data quality:", ", ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}"
                                         for k, v in hq.items()))
    print(f"power: {power.index.min()} to {power.index.max()}, {len(power)} rows (timezone not stated)")
    print(f"weather: {wx.index.min()} to {wx.index.max()}, {len(wx)} rows")

    hh = hourly(heat[["q_air", "q_liq"]])
    hp = hourly(power[POWER_COLS], 40)
    # Clock alignment: lag maximizing correlation of hourly total heat with IT power
    tot = (hh.q_air + hh.q_liq).dropna()
    best = max(range(-12, 13), key=lambda L: tot.corr(hp.it_power_kw.shift(L)))
    corr0 = tot.corr(hp.it_power_kw)
    print(f"\n1. Clock alignment: corr(heat, IT) lag 0 = {corr0:.3f}; best lag {best:+d} h "
          f"corr = {tot.corr(hp.it_power_kw.shift(best)):.3f}")
    it = hp.it_power_kw.shift(best)
    j = pd.concat([hh, it.rename("it")], axis=1, sort=True).dropna()
    j["cap"] = (j.q_air + j.q_liq) / j.it
    j["liq_share_it"] = j.q_liq / j.it
    print(f"\n2. Heat capture relative to measured IT power (hourly, {len(j)} matched hours)")
    print("   (air+liquid loop heat)/IT percentiles 1/10/50/90/99: "
          + " ".join(f"{v:.3f}" for v in j.cap.quantile([.01, .1, .5, .9, .99])))
    print("   liquid heat / IT median {:.3f}; air heat / IT median {:.3f}".format(
        j.liq_share_it.median(), (j.q_air / j.it).median()))
    b = np.polyfit(j.it, j.q_air + j.q_liq, 1)
    print(f"   regression: heat_kW = {b[1]:.1f} + {b[0]:.3f} * IT_kW")
    m = j.resample("ME").agg({"q_air": "mean", "q_liq": "mean", "it": "mean", "cap": "median"})
    print("   month     IT kW   air kW  liquid kW  median capture")
    for t, r in m.iterrows():
        print(f"   {t:%Y-%m}  {r.it:7.1f}  {r.q_air:6.1f}  {r.q_liq:8.1f}   {r.cap:.3f}")
    # Minute-level identity test: is liquid heat a residual of IT power?
    itm = power.it_power_kw.copy()
    itm.index = itm.index + pd.Timedelta(hours=best)
    itm = itm.resample("1min").mean()
    mm = pd.concat([heat[["q_air", "q_liq"]], itm.rename("it")], axis=1, sort=True).dropna()
    resid = (mm.q_air + mm.q_liq - mm.it).abs()
    print(f"\n2b. Identity test on {len(mm)} matched minutes: |q_air + q_liq - IT| < 0.02 kW in "
          f"{(resid < 0.02).mean():.1%}; < 1 kW in {(resid < 1).mean():.1%}")
    print("   FINDING: the 'liquid heat' series equals measured IT power minus air-loop heat")
    print("   (to the 0.01 kW printing precision) in most minutes. It is a computed residual,")
    print("   not a liquid-loop heat-meter measurement, so neither the ~0.80 liquid share nor")
    print("   capture ~1.000 is independent evidence. Liquid supply/return temperatures and the")
    print("   air-loop heat may still be measured; implied liquid flow = q_liq/(cp dT) is circular.")

    # Annual energy and peak metrics from power data
    fac = power[POWER_COLS].sum(axis=1, min_count=5)
    p15 = fac.resample("15min").mean()
    it15 = power.it_power_kw.resample("15min").mean()
    cool15 = power[["cooling_kw", "pump_kw"]].sum(axis=1, min_count=2).resample("15min").mean()
    print("\n3. Facility energy and peak stress by year (15-min means; complete-ish years only)")
    print("   year  cov   IT MWh  fac MWh  PUE_E   cool+pump MWh  peak15 kW  mean kW  peak/mean  "
          "P99.9/mean  max 1h ramp kW")
    for y in range(2016, 2025):
        s = p15[str(y)]
        cov = s.notna().mean()
        if cov < 0.5:
            continue
        e_fac = s.mean() * 8.76 * (366 if y % 4 == 0 else 365) / 365
        e_it = it15[str(y)].mean() * 8.76 * (366 if y % 4 == 0 else 365) / 365
        e_cool = cool15[str(y)].mean() * 8.76
        ramp = s.resample("1h").mean().diff().abs().max()
        print(f"   {y}  {cov:.2f}  {e_it:7.0f}  {e_fac:7.0f}  {e_fac/e_it:.3f}  {e_cool:13.1f}  "
              f"{s.max():9.0f}  {s.mean():7.0f}  {s.max()/s.mean():9.2f}  "
              f"{s.quantile(.999)/s.mean():10.2f}  {ramp:13.0f}")
    print("   PUE_E = annual facility energy / IT energy (ratio of integrals).")

    # Weather dependence of cooling auxiliaries
    wh = hourly(wx, 30)
    wh["twb"] = [V.twb_from_rh(t, r, P_GOLDEN) if np.isfinite(t) and np.isfinite(r) else np.nan
                 for t, r in zip(wh.tdb, wh.rh)]
    k = pd.concat([wh, hp], axis=1, sort=True).dropna()
    k["cool"] = k.cooling_kw + k.pump_kw
    k["cool_per_it"] = k.cool / k.it_power_kw
    print(f"\n4. Cooling auxiliaries vs weather ({len(k)} matched hours, 2016-2025)")
    print("   wet bulb bin C   hours   IT kW   tower fans+heat trace kW   pumps kW   (cool+pump)/IT")
    for lo, hi in ((-40, -5), (-5, 0), (0, 5), (5, 10), (10, 15), (15, 25)):
        s = k[(k.twb >= lo) & (k.twb < hi)]
        if len(s):
            print(f"   [{lo:4d},{hi:3d})   {len(s):6d}  {s.it_power_kw.median():6.0f}   "
                  f"{s.cooling_kw.median():18.1f}       {s.pump_kw.median():7.1f}    "
                  f"{s.cool_per_it.median():.4f}")
    print(f"   corr(cool+pump, twb) = {k.cool.corr(k.twb):.3f}; corr(cool+pump, IT) = "
          f"{k.cool.corr(k.it_power_kw):.3f}")
    print("   Water use is not in these sources: tower makeup must come from NREL-reported")
    print("   annual figures or a data request (see docs/data_acquisition.md).")


if __name__ == "__main__":
    main()
