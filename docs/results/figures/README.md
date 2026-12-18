# Figures for the deck

Regenerate all: `python -m experiments.figures` (deterministic). Each figure: `<id>.svg`, `<id>.png` (1600 × 900 or 1600 × 700 px) and `<id>.csv` with exactly the plotted values and their status. Scope: synthetic 10 MW plant; measured weather and ESIF load shape; only the tower is compared with measurements.

| id | content | status | command | CSV |
|---|---|---|---|---|
| F1 | tower water at measured duty and airflow, 4 models, Almería 165 points (shaded: ±10%) | validated | `python -m experiments.figures F1` | local (data/derived/figures) |
| F2 | tower water bias by ambient relative humidity | validated | `python -m experiments.figures F2` | docs/results/figures |
| F3 | held-out tower outlet temperature, leave-one-campaign-out | validated | `python -m experiments.figures F3` | docs/results/figures |
| F4 | the same Braun model with the fan formula read in percent vs Hz | corrected | `python -m experiments.figures F4` | docs/results/figures |
| F5 | validated (pilot) domain vs data-center hours; colour = Poppe/sat-exit water | model | `python -m experiments.figures F5` | local (data/derived/figures) |
| F6 | water vs dryness by tower model (median, interquartile band), 3 sites pooled, chiller CH1, constant 10 MW, every 5th hour | model | `python -m experiments.figures F6` | docs/results/figures |
| F7 | which model choice moves which quantity (every 5th hour of each year, same hours) | model | `python -m experiments.figures F7` | docs/results/figures |
| F8 | sign of a +3 K response: 5 definitions × 2 loads × 3 tower models | conditional | `python -m experiments.figures F8` | docs/results/figures |
| F9 | hour status by site and configuration, every 5th hour | model | `python -m experiments.figures F9` | docs/results/figures |
| F10 | heat chain at the design hour (35/24 °C, 10 MW IT) | verified | `python -m experiments.figures F10` | docs/results/figures |
| F11 | water and power peaks do not coincide (ESIF load shape, Poppe+CH1, every 5th hour; CSV holds the per-site summary) | model | `python -m experiments.figures F11` | docs/results/figures |
| F12 | reported water figures on one scale (open marker: converted per-prompt figure) | measured/model/stated (per row) | `python -m experiments.figures F12` | docs/results/figures |
| F13 | supported-action audit: distinct attained setpoints per hour and the water/power range they span (Poppe+CH1 plant, R1 days) | model | `python -m experiments.figures F13` | docs/results/figures |
| F14 | plan-with x check-in matrix at cap q50: plans that break the reference cap / plans returned (18 days; 1 Golden day unknown in every cell: no supported reference plan) | model | `python -m experiments.figures F14` | docs/results/figures |
| F15 | price vs cap: median priced regret (right) vs outcomes under a cap (q50) | model | `python -m experiments.figures F15` | docs/results/figures |
| F16 | safety margin sweep at cap q50 (all references pooled): violations vs no plan | model | `python -m experiments.figures F16` | docs/results/figures |
| F17 | pilot information: held-out error by number of measured campaigns (n=0: no conductance law without a rating) | measured data; Hz airflow inferred | `python -m experiments.figures F17` | docs/results/figures |
| F18 | calibration transfer: one water factor fitted to Poppe in Houston, applied elsewhere (10 MW, common sampled hours) | model; model-to-model | `python -m experiments.figures F18` | docs/results/figures |
| F19 | value of information scored by decisions: fixed-fraction model corrected with Houston data (none / annual factor / hourly on dry and wet bulb), capped decisions in Phoenix | model; cross-reference | `python -m experiments.figures F19` | docs/results/figures |
| F20 | fixed permit cap (one per site): outcomes by planning and checking model | model; cross-reference | `python -m experiments.figures F20` | docs/results/figures |

Result tables written by the experiments (inputs to F13-F20): `r1_audit.csv`, `r1_outcomes.csv`, `r1_margins_insample.csv`, `r1_margins_crossfit.csv`, `r1_runtime.csv` (`python -m experiments.decision_tests`), `pilot_information.csv` (`python -m experiments.pilot_information`), `calibration_transfer.csv` (`python -m experiments.calibration_transfer`), `lever_strength.csv`, `lever_fixed_cap.csv`, `lever_calibration.csv` (`python -m experiments.lever_tests`). Plant figures (F5-F9, F11) use every 5th hour of each year; the full 8,760-hour run (`ROD_STRIDE=1`) was not run.
