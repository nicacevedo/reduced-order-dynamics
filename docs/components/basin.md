# Basin and circulating-water chemistry — `rod/components/basin.py`

**Boundary:** tower basin plus circulating water.
**Ports:** evaporation and drift (from the tower), blowdown (controlled), makeup (withdrawal).
**Conservation:**
- volume: dV/dt = M − E − B − D;
- conservative tracer: d(Vc)/dt = c_M M − c (B + D).

| option | content | function |
|---|---|---|
| WC0 | steady fixed cycles: M = E·CoC/(CoC−1), B = M/CoC − D. If drift alone exceeds M/CoC, B = 0 and the attained cycles are reported (`limited`) | `wc0_fixed_coc` |
| WC1 | dynamic tracer at regulated level (exact held-flow update) plus sampled feedback blowdown (v6, unchanged) | `solute_step`, `blowdown_command` |
| WC2 | dynamic level and constituent limits (silica, hardness) | not implemented |

**Validity:** conservative tracer only; no scaling, corrosion or treatment chemistry.

**Tests:**
- WC0 water and tracer balances, and the limited branch (`tests/test_rod_components.py::BasinTests`);
- WC1 exactness (`tests/test_dynamics.py`).

**Evidence:**

| option | state |
|---|---|
| WC0 / WC1 balances | verified |
| cycles of concentration | plausibility only. GSA DFC-95 (Denver Federal Center, 2017; `gsa_dfc95_tower`) has tower/makeup conductivity 1780/209 µS/cm, i.e. CoC ≈ 8.5 if conductivity is conservative. The skeleton default CoC = 4 is conservative for withdrawal |
| makeup per chiller kWh | plausibility only. GSA: 16.8 L/kWh annual (14–19 in cooling months; 61 in December, when the chiller barely runs, which points to non-chiller tower use). Without heat-rejection or blowdown series it cannot validate evaporation |
