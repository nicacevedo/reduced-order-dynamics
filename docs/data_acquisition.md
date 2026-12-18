# Data acquisition status (2026-12-18)

`scripts/fetch_external_data.py` retrieves everything that is openly downloadable; see [data registry](../data/README.md). This page lists what failed or must be obtained by hand, in priority order, with exactly what is needed from each.

## Fetched automatically

| Dataset | Status |
|---|---|
| Almeria pilot wet tower (Zenodo 10806201) | OK, 8.0 MB |
| ESIF air/liquid heat (GitHub, pinned commit) | OK, 5.2 MB |
| ESIF power and weather (OEDI 8616) | OK, 110 MB + 59 MB. The OEDI page links `data.nrel.gov`, which no longer resolves (NREL renamed NLR); the same paths work on `data.nlr.gov` |

## To obtain by hand

| # | Item | Why it matters | How to get it |
|---|---|---|---|
| 1 | Serrano et al. (2024), *Energy* 303, 131844, full text; and the companion Navarro et al. (2024) Poppe-vs-Merkel paper on the same tower | Which points trained/tested the published Poppe errors (0.87% outlet T, 3.74% water MAPE); their Merkel results; confirm the fan correlation's input unit (% vs Hz) | MIT Libraries via DOI 10.1016/j.energy.2024.131844; an accepted manuscript may be in the UMH repository, handle 11000/35400 (dspace.umh.es). Put PDFs in `data/external/papers/` |
| 2 | Almeria site details from the CIEMAT-PSA authors | Site pressure/elevation, makeup water temperature, fan electrical power, drift; needed to close the remaining thermal error and score fan power | Email the corresponding author listed in the paper (dataset authors: L. Roca, P. Palenzuela, CIEMAT-PSA) |
| 3 | ESIF liquid-loop heat-meter data (flow, supply/return, metered kW) and tower makeup/blowdown water | The public "liquid heat" is IT minus air heat, not a measurement; no ESIF water data are public | Data request to the NLR HPC data center operations team via the contact on nlr.gov/computational-science/measuring-efficiency-pue. Ask for 1-min or 15-min tower makeup, blowdown, conductivity, and ERW/tower water loop flows and temperatures, 2016 onward |
| 4 | NREL thermosyphon cooler report (OSTI 1471661) | Annual water savings and WUE of the dry-then-wet hybrid; the only public ESIF water figures | Download the PDF from osti.gov/biblio/1471661 |
| 5 | Reuse terms for the ESIF heat repository | No license file; needed before redistribution or publication | Ask the repository owner (GitHub M-D-Murphy) or cite the associated paper only |
| 6 | TMY weather for annual runs (Phase 2) | Full-year coverage tests at several climates | Openly downloadable, EnergyPlus `weather/` folder on GitHub or climate.onebuilding.org (TMYx). Can be added to the fetcher once sites are chosen |
| 7 | Modelica Buildings v14 and OpenModelica (Phase 4) | Code-to-code check of the chiller plant | `git clone --branch v14.0.0 https://github.com/lbl-srg/modelica-buildings`; OpenModelica from openmodelica.org (macOS: official Docker image) |
| 8 | Measured chiller performance (ASHRAE RP-1043) | Credible chiller map beyond synthetic and catalog curves | Purchase from ASHRAE. Free fallback: EnergyPlus `datasets/Chillers.idf` EIR curves (catalog-based, not measured) |
