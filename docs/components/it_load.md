# IT load — `rod/components/it_load.py`, inputs in `rod/inputs/load.py`

**Boundary:** IT equipment.
**Ports:**
- electricity in;
- heat to room air (all electricity becomes heat);
- server airflow (IT-thermal only).

| option | content |
|---|---|
| IT-input | prescribed electrical demand (`it_input`). Utilization and service-rate fields exist but no option models them |
| IT-thermal | v6 synthetic inlet-temperature-dependent power and airflow (`it_map`) |

**Inputs:** `esif_it_shape(year)` gives the hourly ESIF HPC IT power scaled to a chosen peak. It is a measured trajectory from a ~1–2 MW facility (2019: peak 1.88 MW, mean 1.19 MW, peak/mean 1.58), not a 10 MW workload record.

**Evidence:** IT-input exact by definition; IT-thermal unvalidated (synthetic coefficients).
