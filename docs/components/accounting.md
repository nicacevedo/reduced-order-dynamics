# Resource accounting — `rod/accounting.py`

Kept outside the physical plant.

- **`site_water`:** withdrawal = evaporation + drift + blowdown; consumption = evaporation + drift; discharge = blowdown.
- **`upstream_water`:** electricity × average grid factor. Average factors attribute water; they are not the causal effect of a load change. Data: `grid_water_factors_macknick2012`, `eia_thermoelectric_water_2024`.
- **`net_water_change`:** on-site change plus upstream change, with break-even grid intensities.
- **`decompose`:** Y_m(u_m) − Y_r(u_r) split into a physical discrepancy and a decision-induced difference, in both orders and their mean. The split is order dependent.

**Tests:** proposal example (65 kWh vs 1.0 m³ evaporation at CoC 4, 0.24 / 36.6 L/kWh): net consumption −0.984 m³, net withdrawal +1.046 m³, break-even 15.4 / 20.5 L/kWh; decomposition identities.
