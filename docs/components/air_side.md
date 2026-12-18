# Air side (IT heat capture) — `rod/components/air_side.py`

**Boundary:** room air between server outlets and the CRAH coils.
**Ports:**
- IT heat in;
- CRAH fan electricity;
- coil duty to chilled water.

**Conservation:** Q_coil = Q_IT + P_fan (AS0). AS1 adds recirculation, bypass and coil saturation.

| option | content | function |
|---|---|---|
| AS0 | ideal capture; fan power is a fixed fraction of IT (0.05 in the skeleton, = v6 p_fan_ref / p_it_ref) | `capture_fixed_fan` |
| AS1 | v6: aisle mixing, cubic CRAH fan, counterflow ε-NTU dry coil with valve control | `aisle`, `air_side`, `coil_*` |

**Validity (AS1):**
- dry coil only (dew-point margin);
- supply air 20–26 °C;
- airflow ratio 0.95–1.2.

**Tests:** v6 parity; the AS0 energy balance in the skeleton trace.

**Evidence:**

| quantity | state |
|---|---|
| capture fraction | conditional. ESIF heat/IT ≈ 1.000 is not independent evidence: liquid heat = IT − air in 66.5% of minutes (`docs/esif_profile.txt`) |
| fan power | unvalidated |
