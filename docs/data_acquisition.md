# Data acquisition status (2026-12-18, updated after pue_wue review)

`scripts/fetch_external_data.py` retrieves everything that is openly downloadable; see [data registry](../data/README.md). This page lists what failed or must be obtained by hand, in priority order, with exactly what is needed from each.

## Fetched automatically

| Dataset | Status |
|---|---|
| Almeria pilot wet tower (Zenodo 10806201) | OK, 8.0 MB |
| ESIF air/liquid heat (GitHub, pinned commit) | OK, 5.2 MB |
| ESIF power and weather (OEDI 8616) | OK, 110 MB + 59 MB. The OEDI page links `data.nrel.gov`, which no longer resolves (NREL renamed NLR); the same paths work on `data.nlr.gov` |
| SOLhycool combined cooling (Zenodo 17312546) and dry cooler (17312369); Serrano 2026 paper (18245487) | OK, publisher md5 and SHA256SUMS verified. 17312546 holds the same 24 points as the GitHub `cc_out_exp.csv`. Zenodo 17312530 is a surface-condenser dataset, not hybrid cooling |
| NOAA ISD 2023, Houston and Phoenix | OK, 13.7 MB, from the NOAA Open Data bucket. The first fetch from `ncei.noaa.gov/data/global-hourly/access` saved an HTML page served with HTTP 200; the fetcher now rejects HTML |

## Imported from the local pue_wue tree

See [source register](../data/source_register.csv). Resolved by local files: the Serrano et al. (2024) paper is open access (CC BY) and now imported; its split is Exp1 = calibration, Exp2 = ANN tuning, **Exp3 (17 points) = validation** for the published 0.87% / 3.74% MAPE. Measured RP-1043 chiller workbooks exist locally in `~/Downloads/DC Modeling/ASHRAE RP-1043.zip` (not redistributable; not committed).

**Open issue:** the paper prints Eq. 6 as a function of fan frequency *percentage* (fitted at 30–100%). Evaluated in percent it peaks at 62% and falls to 2.70 kg/s at 100%; `dc_validation.py` reads it in Hz (f = 0.5 × percent), which is monotonic and gives 4.7% vs 11% water MAPE. The Hz reading is an inference, not confirmed by the source. Strong supporting evidence (`docs/results/tower_benchmark.txt` §E): with pue_wue's canonical Braun coefficient (c = 1.308, no refit), reading the correlation in percent reproduces pue_wue's 6.55 / 8.53 / 7.52 K outlet RMSE exactly, and reading it in Hz gives 0.87 / 1.48 / 0.73 K. The SOLhycool `wct_exp1_exp.csv` column `mair_kgs` equals the water mass flow, so it does not settle the question.

Also imported from `~/Downloads` (raw inputs of data-center-externalities-modeling available on this laptop): Frontier 2023 facility data (fetched from figshare, byte-identical to the local copy), its Sci Data descriptor, the raw City of Prineville water billing workbooks, and the NREL thermosyphon report.

## To obtain by hand

| # | Item | Why it matters | How to get it |
|---|---|---|---|
| 1 | Navarro et al. (2024) Poppe-vs-Merkel paper on the same tower (Serrano 2024 now imported) | Published Merkel errors on this tower, to compare with `docs/tower_validation.txt` | MIT Libraries; doi:10.1016/j.applthermaleng.2024.123718 as cited in the pue_wue registry (not yet confirmed to be the Poppe-vs-Merkel paper) |
| 2 | Almeria site details from the CIEMAT-PSA authors | Unit of Eq. 6 (percent vs Hz); site pressure/elevation, makeup temperature, tower fan electrical power, drift. (SOLhycool `cc_out_exp.csv` gives combined cooler electricity, not tower-only.) | Email the corresponding author listed in the paper (dataset authors: L. Roca, P. Palenzuela, CIEMAT-PSA) |
| 3 | ESIF liquid-loop heat-meter data (flow, supply/return, metered kW) and tower makeup/blowdown water | The public "liquid heat" is IT minus air heat, not a measurement; no ESIF water data are public | Data request to the NLR HPC data center operations team via the contact on nlr.gov/computational-science/measuring-efficiency-pue. Ask for 1-min or 15-min tower makeup, blowdown, conductivity, and ERW/tower water loop flows and temperatures, 2016 onward |
| 4 | ~~NREL thermosyphon cooler report~~ | Resolved: NREL/TP-2C00-72196 imported from `~/Downloads/DC Modeling` (first-year WUE 0.70 L/kWh) | — |
| 5 | Reuse terms for the ESIF heat repository | No license file; needed before redistribution or publication | Ask the repository owner (GitHub M-D-Murphy) or cite the associated paper only |
| 6 | TMY weather for annual runs (optional now) | Actual-year 2023 data for Houston and Phoenix (NOAA ISD) and Golden 2019 (ESIF station) already drive the coverage runs; TMY adds typical-year totals | Openly downloadable, EnergyPlus `weather/` folder on GitHub or climate.onebuilding.org (TMYx). Can be added to the fetcher once sites are chosen |
| 7 | Modelica Buildings v14 and OpenModelica (Phase 4) | Code-to-code check of the chiller plant | `git clone --branch v14.0.0 https://github.com/lbl-srg/modelica-buildings`; OpenModelica from openmodelica.org (macOS: official Docker image) |
| 8 | Measured chiller performance (ASHRAE RP-1043) | Credible chiller map beyond synthetic and catalog curves | Already local: `~/Downloads/DC Modeling/ASHRAE RP-1043.zip`; copy into `data/external/ashrae_rp1043/` only for local use (not redistributable). EnergyPlus `Chillers.idf` and ASHRAE 90.1 curves are now fetched |
| 9 | Meta facility energy/water primary source | The imported panel is a secondary extraction; every value needs checking against the primary report | Meta sustainability report data index (2022–2024 editions); also obtain 2021 and consumption if reported |
| 10 | NIST IBAL exact release | Pin the version of the imported 2017 IBAL files | catalog.data.gov 'Intelligent Building Agents Project Data' (contact listed there) |
| 11 | City of Prineville data description (`City-of-Prinville-Data-Description.txt`) | Confirms billing units (assumed CCF = 2,831.685 L) and meter/rate-code meanings for the imported Prineville workbooks | Locate the original records-request package, or ask the City of Prineville utility billing office |
| 12 | Frontier coolant properties | The waste-heat column implies a coolant ~0.89x water's rho*cp; needed to recompute heat from flow and dT | Read the imported Sci Data descriptor; otherwise ask ORNL OLCF facility authors |
