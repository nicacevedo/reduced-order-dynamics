# Data and provenance

- `f1_parameters.csv`: generated default `Params` values plus approximate fluid properties. Regenerate with `python -m examples.parameter_registry > data/f1_parameters.csv`. All defaults are synthetic engineering assumptions or explicit constant-property approximations; no measured distributions or manufacturer ratings.
- `variables.csv`: representative, not exhaustive, interface fields and reporting support; source of truth for implemented field types is the Python dataclasses and model specification.
- `synthetic_schedule.csv`: three held half-hour input rows, deliberately invented; constant reference service within each row, local entering-air weather, illustrative prices in generic currency/kWh and currency/m³. Time is elapsed seconds (not calendar observations), initial design condition and chemistry are specified in the example. This is not telemetry, tariff data, a typical meteorological year, or a validation dataset.

No third-party dataset copied into this repository. See [source register](../docs/sources.md) for candidates, what they can support and necessary validation. Before importing, record origin, version/subset/date, license, field units, timestamp/timezone and QC/transformation lineage. Store raw files separately from processed inputs; avoid committing private telemetry or bulky unlicensed vendor data. Preserve checksums and missing-value/quality flags.

## External evidence (not committed)

`python scripts/fetch_external_data.py` downloads raw third-party files into `data/external/` (git-ignored) and writes `data/external/MANIFEST.csv` with URL, size, SHA-256 and retrieval time. Install `requirements-data.txt` to read them. Files are never edited; screening happens in the adapters (`rod/benchmarks/almeria.py`, `rod/inputs/weather.py`, `rod/inputs/load.py`, `examples/esif_profile.py`). The fetcher verifies publisher checksums where published and rejects HTML pages served with HTTP 200.

`python scripts/import_local_sources.py` copies selected local files from the sibling `pue_wue` working tree (default `../pue_wue`) and from `~/Downloads` (raw records not otherwise available) into the same folder and manifest, recording the origin path. Only data without a stable public URL, or with manual scraping/transcription done there, are imported; everything else is fetched from its origin.

**[`source_register.csv`](source_register.csv) is the complete register** (36 entries): status (fetched / imported / registered / excluded), evidence class (measured, reported, modeled, transcribed), period, resolution, licence, origin, what it supports, value and limits. The table below covers only the datasets already used by analyses.

| Dataset | Content | License / terms | Known limits | Used in |
|---|---|---|---|---|
| `almeria_wct` (Zenodo 10806201) | 165 steady points, CIEMAT-PSA pilot wet tower: ambient T/RH, water in/out T, flow, fan %, water consumed | CC BY 4.0; cite Serrano et al., Energy 303 (2024) 131844 | No pressure, fan power, exit air or makeup temperature; README says 132 points, files hold 165; airflow correlation consistent only when read in Hz | `rod/benchmarks/almeria.py` → `docs/results/tower_benchmark.txt` (and earlier `docs/tower_validation.txt`) |
| `esif_heat` (GitHub M-D-Murphy/Data-Centre-Waste-Heat @ f2f733a) | 1-min air/liquid heat and supply/return T, ESIF Sep 2016–Aug 2017 | Repository states no license; reuse rights unconfirmed | Local time (−6 h vs OEDI); 86.7% coverage, 3,651 duplicate stamps; **liquid heat = IT power − air heat** (computed residual, not a meter) | `examples/esif_profile.py` → `docs/esif_profile.txt` |
| `esif_power_weather` (OEDI 8616) | 1-min IT, cooling, pump, HVAC, plug kW and outdoor T(°F)/RH, Nov 2015–Aug 2025 | OEDI public data | `pue` column is derived from the components; outliers screened; no water; OEDI links to `data.nrel.gov` are dead, files served from `data.nlr.gov` | `examples/esif_profile.py`; Golden 2019 weather and the IT load shape in `experiments/skeleton_coverage.py` |
| `noaa_isd_2023` (NOAA Open Data, ISD global-hourly) | Houston IAH and Phoenix PHX 2023: dry bulb, dew point, station pressure (FM-15 METAR) | public domain | Airport stations; QC codes applied; wet bulb derived; the NCEI `global-hourly/access` path now returns an HTML page | `rod/inputs/weather.py` → `docs/results/skeleton_coverage.txt` |

What could not be fetched automatically and how to get it by hand: [docs/data_acquisition.md](../docs/data_acquisition.md).
