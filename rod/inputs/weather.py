"""Hourly site weather (tdb, twb, pressure) from external records, with QC counts.

Sources (fetched by scripts/fetch_external_data.py; not stored in git)
  NOAA ISD global-hourly (noaa_isd_2023): routine METAR reports (FM-15);
    TMP and DEW in tenths of C with quality codes; station pressure from MA1
    (else the standard atmosphere at the station elevation). Wet bulb from
    dry bulb, dew point and pressure. Timestamps are UTC.
  NREL ESIF outside weather station (esif_power_weather): dry bulb in F and
    relative humidity in %; exact-zero readings of both are dropouts.
    Pressure is not recorded: standard atmosphere at 1,730 m (Golden, CO).
    Timezone not stated by the publisher.
Hours are hourly means of the accepted reports; gaps up to 3 h are
interpolated linearly, longer gaps stay missing and are counted.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from rod.core.properties import pressure_at_altitude, twb_from_dewpoint, twb_from_rh

EXTERNAL = Path(__file__).resolve().parents[2] / "data" / "external"
NOAA = {"houston_2023": "noaa_isd_2023/72243012960_houston_2023.csv",
        "phoenix_2023": "noaa_isd_2023/72278023183_phoenix_2023.csv"}
ESIF_OUTSIDE = "esif_power_weather/outside.combined.parquet"
GOLDEN_ELEVATION_M = 1730.0
_BAD_QC = set("2367")


def _isd_value(field: pd.Series, scale=10.0, missing=9999):
    parts = field.astype(str).str.split(",", expand=True)
    v = pd.to_numeric(parts[0], errors="coerce")
    ok = (v.abs() != missing) & ~parts[1].isin(_BAD_QC)
    return (v / scale).where(ok)


def _finish(df, year, qc):
    idx = pd.date_range(f"{year}-01-01", f"{year + 1}-01-01", freq="1h", inclusive="left")
    h = df.resample("1h").mean().reindex(idx)
    qc["hours_with_reports"] = int(h["tdb"].notna().sum())
    h = h.interpolate(limit=3, limit_area="inside")
    ok = h[["tdb", "twb", "p"]].notna().all(axis=1)
    qc["hours_after_gap_fill"] = int(ok.sum())
    qc["hours_missing"] = int((~ok).sum())
    h.attrs["qc"] = qc
    return h


def load_noaa_isd(site: str) -> pd.DataFrame:
    path = EXTERNAL / NOAA[site]
    d = pd.read_csv(path, usecols=["DATE", "REPORT_TYPE", "ELEVATION", "TMP", "DEW", "MA1"], dtype=str)
    qc = dict(source=str(path.relative_to(EXTERNAL)), reports=len(d))
    d = d[d["REPORT_TYPE"].str.strip() == "FM-15"].copy()
    qc["fm15_reports"] = len(d)
    elev = float(pd.to_numeric(d["ELEVATION"]).iloc[0])
    tdb = _isd_value(d["TMP"])
    tdp = _isd_value(d["DEW"])
    ma1 = d["MA1"].fillna("99999,9,99999,9").str.split(",", expand=True)
    p_st = pd.to_numeric(ma1[2], errors="coerce")
    p_st = (p_st * 10.0).where((p_st != 99999) & ~ma1[3].isin(_BAD_QC))   # tenths of hPa -> Pa
    qc["station_pressure_share"] = float(p_st.notna().mean())
    p = p_st.fillna(pressure_at_altitude(elev))
    ok = tdb.notna() & tdp.notna() & (tdp <= tdb + 0.05)
    qc["accepted_reports"] = int(ok.sum())
    tdb, tdp, p = tdb[ok], np.minimum(tdp[ok], tdb[ok]), p[ok]
    twb = [twb_from_dewpoint(a, b, c) for a, b, c in zip(tdb, tdp, p)]
    df = pd.DataFrame(dict(tdb=tdb.values, twb=twb, p=p.values),
                      index=pd.to_datetime(d.loc[ok.index[ok], "DATE"]))
    qc["elevation_m"] = elev
    return _finish(df, int(df.index[0].year), qc)


def load_esif_outside(year: int = 2019) -> pd.DataFrame:
    path = EXTERNAL / ESIF_OUTSIDE
    d = pd.read_parquet(path, columns=["ts", "outdoor_air_temp", "outdoor_air_humidity"])
    d = d[(d.ts >= f"{year}-01-01") & (d.ts < f"{year + 1}-01-01")]
    qc = dict(source=str(path.relative_to(EXTERNAL)), reports=len(d))
    drop = (d.outdoor_air_temp == 0) & (d.outdoor_air_humidity == 0)
    bad = drop | (d.outdoor_air_humidity <= 0) | (d.outdoor_air_humidity > 100)
    qc["dropouts_removed"] = int(bad.sum())
    d = d[~bad]
    h = d.set_index("ts")[["outdoor_air_temp", "outdoor_air_humidity"]].resample("1h").mean()
    h = h.dropna()
    p = pressure_at_altitude(GOLDEN_ELEVATION_M)
    tdb = (h.outdoor_air_temp - 32.0) / 1.8
    rh = (h.outdoor_air_humidity / 100.0).clip(0.01, 1.0)
    df = pd.DataFrame(dict(tdb=tdb, twb=[twb_from_rh(a, b, p) for a, b in zip(tdb, rh)], p=p), index=h.index)
    qc["elevation_m"] = GOLDEN_ELEVATION_M
    return _finish(df, year, qc)


def load_site(name: str) -> pd.DataFrame:
    if name == "golden_2019":
        return load_esif_outside(2019)
    return load_noaa_isd(name)


SITES = ("golden_2019", "houston_2023", "phoenix_2023")
