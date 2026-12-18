# Chilled-water loop — `rod/components/chw_loop.py`, `rod/components/pumps.py`

**Boundary:** CHW distribution between chiller evaporators and CRAH coils. Pumps are a separate component (`pumps.py`).
**Ports:**
- coil duty;
- supply and return temperatures;
- evaporator flow;
- pump electricity, of which a fraction `heat_frac` heats the water.

| option | content | function |
|---|---|---|
| CHW0 | m = Q/(cp ΔT_design); pump at fixed head and efficiency; pump heat added to the return | `chw_fixed` |
| CHW1 | v6: quadratic system curve, optional minimum-flow bypass, return mixing | `chw_distribution`, `return_mix` |
| P0 | fixed head and wire-to-water efficiency (v6 CW pump = P0 with reference parameters) | `pump_fixed`, `_cw_pump` |
| P1 | flow–head–power map | not implemented. Data imported: `modelica_pump_curves` |

**Tests:** skeleton CHW energy balance (residual 0); v6 parity.

**Evidence:** unvalidated. Pump energy is ~3% of facility energy in the skeleton (385 of 13,311 kW at design). ESIF pump power is the only measured reference: 0.8–1.8% of IT by wet-bulb bin (`docs/esif_profile.txt` §4).
