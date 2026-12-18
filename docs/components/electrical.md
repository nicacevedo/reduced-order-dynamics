# Electrical distribution — `rod/components/electrical.py`

**Boundary:** utility meter to equipment terminals.
**Ports:**
- equipment loads in;
- distribution loss (heat to electrical rooms, not to chilled water);
- facility power out.

| option | content |
|---|---|
| E0 | v6 quadratic loss a0 + a1 P_IT + a2 P_IT² (100 kW + 2% + 3e-9 W⁻¹) |
| E1 | topology-specific UPS/PDU/transformer losses and heat destinations — not implemented |

**Tests:** site energy balance in every skeleton hour (electricity in = heat to tower water + tower fan + distribution + auxiliaries + pump heat not entering water); largest |residual|/P_facility ≈ 1e-15.

**Evidence:** unvalidated (ESIF facility/IT 1.024–1.071 by year bounds the non-cooling overhead of one HPC site only).
