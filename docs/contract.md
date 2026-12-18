# Component contract (rod)

One file per subsystem in `rod/components/`, and a short card per subsystem in `docs/components/`. A plant (`rod/plants/`) only wires components together. Experiments (`experiments/`) only compose plants and data adapters, and write `docs/results/`. Rule: no new specification text without code and a test or result file that exercises it.

## Interface rules

1. **Units.** SI throughout: W, kg/s, m³/s for water volumes, Pa, °C. Liquid enthalpy is referenced to liquid water at 0 °C; moist-air enthalpy uses hfg0 = 2 501 kJ/kg at 0 °C. One property basis: `rod/core/properties.py`.
2. **Pure functions.** Each option is a function with explicit inputs (state, commands, parameters). It returns a dict of outputs, including the intermediate quantities needed to check it. No hidden global state.
3. **Options are named.** Each name is stable: `WT0`, `WT1-sat`, `WT1-braun`, `WT2-poppe`, `CH0`, `CH1`, `AS0`, `CHW0`, `P0`, `WC0`, `E0`, `IT-input`. An option that is not implemented is listed on its card with its data source; it is never a silent fallback.
4. **Domain.** Each function raises `Infeasible` outside its declared validity domain. It raises `NumericalFailure` when a solver fails inside the domain. A plant converts these into a trace status. They are never swallowed.
5. **Status vocabulary** (`rod/core/trace.py`):
   - `ok`: inside the domain, command attained.
   - `limited`: solved, but an attained value differs from its command (fan limit, capacity, floor).
   - `unsupported`: outside a declared domain. Values may still be reported, flagged as extrapolated.
   - `failed`: numerical failure.
6. **Balances.** Every plant evaluation records signed residuals: energy, water, tracer, and loop temperature. The site energy balance (electricity in = heat out) is checked every hour (E2).
7. **Calibration is separate from components.**
   - Coefficients enter as parameters: `TowerRating` and conductance `k`; `TowerSite` for Almería.
   - Fitting lives in `rod/benchmarks/`.
   - A calibrated parameter set always names its data split.
8. **Trace.** A plant evaluation returns a `Trace` (an `Evaluation` per component call: inputs, outputs, balances, limits, status, note). Every intermediate step can be printed (`Trace.text()`) or exported (`Trace.rows()`).
9. **Regression.**
   - The v6 10 MW reference plant (`dc_plant.py`, composed from rod components) must equal the frozen v6 code bit for bit (`experiments/v6_parity.py`).
   - Option changes are made in new options, not by editing the reference.

## Evidence states (one per option × quantity, on each card)

| state | meaning |
|---|---|
| verified | Code solves its stated equations (conservation, round trips, convergence, independent reimplementation agree) |
| validated (data, split, metric) | Compared with independent measurements on held-out data, with the metric stated |
| calibrated only | Parameters fitted to data, no held-out test |
| plausibility | Checked against published ranges or ratings only |
| unvalidated | No evidence beyond verification |

A quantity's evidence state never exceeds that of the inputs it depends on. For example, forward water is limited by forward duty.
