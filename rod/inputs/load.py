"""IT load shapes for plant runs.

esif_it_shape: hourly mean IT power of the NREL ESIF HPC data center
(esif_power_weather PUE.combined.parquet, it_power_kw), scaled so that its
annual maximum hour equals p_design. Measured shape of a ~1 MW HPC facility,
used only as a realistic load trajectory; it is not a 10 MW workload record.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

EXTERNAL = Path(__file__).resolve().parents[2] / "data" / "external"


def esif_it_shape(year: int = 2019, p_design: float = 10e6) -> pd.Series:
    d = pd.read_parquet(EXTERNAL / "esif_power_weather/PUE.combined.parquet", columns=["ts", "it_power_kw"])
    d = d[(d.ts >= f"{year}-01-01") & (d.ts < f"{year + 1}-01-01") & (d.it_power_kw > 0)]
    h = d.set_index("ts")["it_power_kw"].resample("1h").mean()
    idx = pd.date_range(f"{year}-01-01", f"{year + 1}-01-01", freq="1h", inclusive="left")
    h = h.reindex(idx).interpolate(limit=3, limit_area="inside")
    s = h / h.max() * p_design
    s.attrs["qc"] = dict(hours=int(s.notna().sum()), peak_kw=float(h.max()), mean_kw=float(h.mean()))
    return s
