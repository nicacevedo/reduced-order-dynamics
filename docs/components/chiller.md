# Chillers — `rod/components/chiller.py`

**Boundary:** chiller bank.
**Ports:**
- evaporator flow and temperatures;
- condenser flow and temperatures;
- electricity.

**Conservation:** Q_cond = Q_evap + P.

| option | content | function |
|---|---|---|
| CH0 | fixed COP; capacity is a hard limit | `ch0_fixed_cop` |
| CH1 | v6 synthetic lift map, P = Q (1 + c (PLR − PLR_opt)²) · lift / (COP_ref · lift_ref), closed form in the leaving condenser temperature. The skeleton stages the fewest units that carry the load | `chiller_evaporator`, `chiller_power` |
| CH2 | equipment EIR curves (EnergyPlus Chiller:Electric:EIR = Modelica ElectricEIR):
- P = n Q_unit CAPFT / COP_ref · EIRFT · EIRFPLR(PLR);
- CAPFT and EIRFT are biquadratic in (leaving CHW, entering condenser), EIRFPLR quadratic;
- 8 published records with their domains; the unit capacity is rescaled to 4 MW, curves are normalized;
- staging uses the fewest units with PLR ≤ PLR_max;
- extrapolation outside a record's domain is flagged `unsupported`, with values still reported.

Default record C3-006 (McQuay WSC 816 kW). | `ch2_eir`, `load_eir_records` |

**Validity (CH1):**
- PLR ≥ 0.25;
- condenser inlet ≥ 20 °C;
- condenser outlet 20–42 °C;
- lift 10–40 K;
- no low-lift, cycling or free-cooling branch.

**Tests:**
- v6 parity (`experiments/v6_parity.py`, 0 differences);
- `tests/test_rod_components.py::ChillerTests` (CH0 balance and capacity; CH2 rated COP, staging, extrapolation flags);
- the skeleton energy balance closes in every hour.

**Further data, not yet used:**
- 162 Chiller:Electric:EIR objects in `energyplus_chillers`;
- `chiller_catalog_transcriptions` (167 pairs, checked equal to pue_wue's);
- `manufacturer_ratings_cv` (138 chiller ratings) — the next CH2 check, at rated points.

**Evidence:**

| option | state |
|---|---|
| CH0 | plausibility only |
| CH1 | unvalidated (synthetic map) |
| CH2 | verified (all 8 records reproduce their rated COP within 4.3% at the reference point; curve normalization). Not validated against measured chillers. Domain finding: the 8 records stop at a condenser-entering temperature of 23.9–29.4 °C, and only 3 reach a 12 °C CHW supply. Warm-condenser data-center hours are extrapolations for every published record |

**Coverage:** the 20 °C condenser floor makes the CH1 plant unsupported in ~13% of Golden hours under the part-load ESIF shape. Without a tower bypass, fan-off or economizer branch, the tower overcools at minimum fan (`docs/results/skeleton_coverage.txt`).
