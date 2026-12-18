# Wet cooling tower — `rod/components/tower.py`

**Boundary:** counterflow wet tower. Fill, spray and rain zones are lumped.
**Ports:**
- water in (T_in, m_w) and out (T_out);
- air in (tdb, w or twb, p) and out;
- evaporation, drift;
- fan electricity.

**Duty:** Q = m_w cw (T_in − T_out), on the inlet flow.
**Conservation:**
- water: m_w,in − m_w,out = m_da (w_out − w_in);
- energy: m_da Δh_air = m_w,in cw T_in − m_w,out cw T_out (Poppe, sat-exit). Braun's Merkel-type balance sets m_da Δh_air = Q, which neglects the enthalpy of the evaporated water, about 5% of Q.

**Common conductance law:** KaA = k m_da^a m_w^b.
- Almería: k = ka_ref/(5^a 5^b), fitted.
- Plants: a = 0.6, b = 0.4, with k set by `rate()` so that each closure meets one design rating (`TowerRating`). With this law, Braun's NTU = c (m_w/m_a)^0.4 and k = c.

| option | thermal closure | moisture closure | functions |
|---|---|---|---|
| WT0 | prescribed approach | E = f_L Q/(ρ h_fg(T_out)) | `wt0_*`, `wt0_setpoint` |
| WT1-sat | Merkel integral, saturated exit air | air energy balance at saturation | `sat_exit_*`, v6 `_tower_eval`, `tower_control`, `tower_fixed_fan` |
| WT1-braun | Braun ε-NTU (linearized h_sat, Le = 1) | effective-saturation state, exit may be unsaturated | `braun_*` |
| WT2-poppe | Poppe ODEs (Bosnjakovic Lewis factor, water loss, supersaturated branch) | integrated w(T_w) | `poppe_integrate`, `poppe_outlet` |

**Plant interface (all closures):** `required_conductance`, `outlet_state`, `outlet_at_airflow` (load-driven), `tower_setpoint` (fan holds T_out within [s_min, 1]; otherwise status `limited` at the fan bound), `rate`.

**Validity:**
- Positive-duty branch only, twb < T_out < T_in < 60 °C.
- No icing, plume, fan-off, free convection, basin heat gains or drift model. Drift is a fixed fraction (1e-5).
- Fan power is cubic in dry-air mass flow; the density effect at altitude is neglected.

**Tests:** `tests/test_rod_components.py::TowerTests`.
- Braun duty↔NTU and outlet round trips.
- Poppe energy residual/Q < 1e-5, exact water balance, step convergence (n = 40 vs 160: KaA < 1e-4, e < 2e-3).
- Poppe outlet inverts integrate.
- Sat-exit energy balance.
- Every closure meets its rating.
- `limited` is reported.
- The Braun rating reproduces pue_wue's c = 1.3084.

**Evidence** (`docs/results/tower_benchmark.txt`; CIEMAT-PSA pilot, 165 points; Serrano split and leave-one-campaign-out):

| option × quantity | state |
|---|---|
| WT1-sat / WT2-poppe: water at measured duty and airflow | validated (Almería, all campaigns, no fit): MAPE 4.67% / 4.67% (Exp3 4.76% / 3.70%); bias −3.3% / −3.5% |
| WT1-braun: water at measured duty and airflow | validated, biased: MAPE 9.29%, bias −8.8% (about 5 points from the Q_air = Q convention) |
| WT0: water | validated as inadequate: f_L = 1 gives MAPE 11.7%; f_L fitted on Exp1 (1.024) gives 13.2% on all. Measured f_L varies from 0.84 to 1.05 (p10–p90) |
| WT1-sat / -braun / -poppe: outlet T (forward) | validated: LOCO pooled MAE 0.45 / 0.47 / 0.47 K vs 1.8–6.3 K for constant-approach or constant-effectiveness baselines. Residuals are 1.7–3.1 × instrument uncertainty, and exponents shift between campaigns beyond their SE: model-form or input (airflow) error remains |
| forward water | validated: LOCO MAPE 7.8 / 9.2 / 7.7%. Dominated by duty error (~7%), not by the moisture closure |
| airflow input | conditional: the published correlation is read in Hz (inference), and 105 of 165 points lie below its 30% fitted range |
| fan command (control) | validated: MAE 1.8–2.1 percentage points, 163/165 solved |
| annual water in a 10 MW plant | unvalidated. Same hours, ratio to Poppe: sat-exit 1.06 (Golden) to 1.30 (Phoenix), Braun 0.94–0.97, WT0 (f_L = 1) 0.88–1.25 (`docs/results/skeleton_coverage.txt`) |
| hot-dry / high-L/G water | unvalidated. Closures diverge: sat-exit is +30% (design 35/24) to +45% (41/21) above Poppe in the 10 MW skeleton at L/G 0.75. No dataset covers this regime |

**Not implemented:** fan-off or natural draft, plume, icing, hybrid wet/dry (SOLhycool combined-cooling data is fetched: `solhycool_cc`, `solhycool_dc`).
