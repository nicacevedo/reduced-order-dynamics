# Claims register (2026-12-18)

Each claim is recorded with its source, its status and where the evidence sits. Sources are pinned in [pinned_sources.md](pinned_sources.md).

**Status:**
- **verified**: reproduced by code in this repository;
- **validated**: agrees with independent measurements under a stated split;
- **conditional**: true only under the stated conditions;
- **corrected**: the claim was wrong and the corrected statement is given;
- **withdrawn**: the claim should not be used;
- **open**: not yet tested.

## A. Code and data integrity

| id | claim | status | evidence |
|---|---|---|---|
| A1 | Extracting v6 into `rod/` changed no result | verified | 3,456 grid points (434 solved, 3,022 infeasible with identical exceptions), 28,210 values, 0 differences against `dc_plant.py` at d9e6910 (`docs/results/v6_parity.txt`); 55 unit tests pass |
| A2 | pue_wue's chiller catalog transcriptions equal the imported wet/dry catalogs | verified | 167 pairs (Gree 63, TICA 54, Multistack 25 + 25), 0 mismatches (`data/source_register.csv`, chiller_catalog_transcriptions) |
| A3 | NOAA ISD 2023 files were fetched | corrected | The first fetch saved an HTML page served with HTTP 200 (NCEI access path). Refetched from the NOAA Open Data bucket (Houston 8,756 and Phoenix 8,752 FM-15 reports). The fetcher now rejects HTML |
| A4 | SOLhycool hybrid dataset is a new source (proposal) | corrected | Zenodo 17312546 holds the same 24 combined-cooler points as the GitHub `cc_out_exp.csv`. Zenodo 17312530 is a surface-condenser dataset, not hybrid cooling. Dry cooler: 17312369. The combined-cooling .h5 was already local (md5 match) |
| A5 | Serrano 2024 Poppe errors (0.87% outlet T, 3.74% water) are validation errors | conditional | They are on Exp3 (17 points). Exp1 = Poppe calibration, Exp2 = ANN training (paper) |

## B. Wet tower (CIEMAT-PSA pilot, 165 points; `docs/results/tower_benchmark.txt`)

| id | claim | status | evidence |
|---|---|---|---|
| B1 | "Braun fails at Almería: 6.55–8.53 K outlet RMSE" (pue_wue deck slide 80; cooling_validation CV06) | withdrawn | Reproduced exactly: 6.55 / 8.53 / 7.52 K, water WAPE 9.95 / 7.05 / 5.97 vs reported 9.92 / 7.03 / 5.95%. Reading the fan correlation in Hz instead of percent, with the same canonical c = 1.308 and no refit, gives 0.87 / 1.48 / 0.73 K. The failure came from the input interpretation, not the closure |
| B2 | The PSA airflow correlation is evaluated in Hz, not percent | conditional (inference, strongly supported) | Monotone in Hz, non-monotone in percent; B1; Hz improves sat-exit water MAPE 11.0 → 4.7%. Not confirmed by the authors (data_acquisition item 2) |
| B3 | Water at measured duty and airflow: sat-exit and Poppe agree with measurements within ~5% | validated (conditional test, no fit) | MAPE 4.67 / 4.67%; Exp3 4.76 / 3.70%; within instrument uncertainty 96% / 93% of points |
| B4 | Braun's moisture closure under-predicts water at Almería | validated | Bias −8.8%, MAPE 9.29%. About 5 points come from Braun's Q_air = Q convention, which omits the enthalpy of the evaporated water |
| B5 | A fixed latent fraction (WT0) predicts tower water | withdrawn for water | f_L = 1: MAPE 11.7%. f_L fitted on Exp1 (1.024): 13.2% on all points. Measured f_L spans 0.84–1.05 (p10–p90) |
| B6 | Forward outlet T within ~0.5 K with a 3-parameter conductance law | validated (LOCO) | Pooled MAE 0.45 / 0.47 / 0.47 K (sat / Braun / Poppe) vs 1.8–6.3 K for constant approach or effectiveness. Normalized residuals are 1.7–3.1 × instrument uncertainty, and exponents move between campaigns beyond their SE: model-form or airflow error remains |
| B7 | Forward water error is set mainly by the thermal prediction | validated | Forward water MAPE 7.7–9.2% vs conditional 4.7%; duty MAPE ~7% |
| B8 | Poppe vs Merkel/sat-exit differ little on this tower | validated for this tower | Required-KaA ratio median 1.032 (p5–p95 0.962–1.099); exit air supersaturated at 76 of 165 points. One point (Exp2 #41) is invalid for Poppe: fan 21% and inlet air 36.1 °C hotter than inlet water 34.3 °C, so the driving potential reaches zero |
| B10 | The airflow correlation covers the test points | corrected | 105 of 165 points run the fan below 30%, the bottom of the correlation's fitted range (fan 21–100%). Airflow is extrapolated for most points; this is a candidate cause of the residual model-form error in B6 |
| B9 | Sat-exit, Braun and Poppe give similar water in data-center towers | corrected | They diverge at high L/G in hot-dry air. In the 10 MW skeleton (L/G 0.75), WUE at 35/24 °C is 2.71 / 1.99 / 2.09 L/kWh-IT and at 41/21 °C 3.73 / 2.46 / 2.57. Saturated exit forces the exit air to 27.7 °C where Poppe gives 32.8 °C, unsaturated (`docs/results/skeleton_trace.txt`). No dataset covers this regime |

## C. pue_wue reports (historical; `docs/results/hot_dry_reversal.txt`)

| id | claim | status | evidence |
|---|---|---|---|
| C1 | "Hot-dry: +3 °C lowers water per kWh of heat from 1.80 to 1.71 L/kWh" (mini report 3 p. 21) | conditional (physics, not error) | pue_wue's own `braun_hour` reproduces 1.760 → 1.710 at 60% load and is matched by ROD's Braun to 3 decimals. All three closures agree in sign at part load (−2.2 to −4.6%). At full load the fan is at 100% all day and the sign reverses (+2.2 to +2.6%), as it does with airflow frozen. Mechanism: holding a 4 K approach on a warmer saturation curve needs less air (G/L 1.05 → 0.90), so less sensible heat from the air goes into evaporation. "Water" is evaporation (V_cons), not makeup, so the units question raised in the critique is settled |
| C2 | Evaporation can exceed Q/h_fg | verified | f0 = latent/Q of 1.13–1.45 on the hot-dry day; the excess equals the sensible heat given up by the air |
| C3 | Workshop slide 5: "3 TMC / 6.5 GW ≈ 1.5 L/kWh is the most water-intensive design (all heat by evaporation)" | corrected | 3 TMC = 84.95 Mm³ over 56.94 TWh = 1.49 L/kWh. This is about the all-latent evaporation of IT heat alone, not an upper bound. With chiller heat, all-latent is ≈ 1.85 L/kWh-IT, makeup ≈ 2.5 at CoC 4, and hot-dry sat-exit hours reach 3.7 |
| C4 | ESIF liquid capture 79.6–83.0% (deck) | conditional | Liquid heat = IT − air heat in 66.5% of minutes (computed residual), so it is an allocation, not independent evidence (`docs/esif_profile.txt`) |
| C5 | "Pricing water saves at most ~5%" (mini report 4 TL;DR 6) | withdrawn | Holds only at a fixed 4 K approach. With the approach as a decision, mini report 3 p. 21 finds up to 19% (hot-dry) and 7.8% (shoulder) and asks for TL;DR 1 and 6 to be re-run |
| C6 | "Load breaks at +40% (CPU limit)" (TL;DR 9) | withdrawn | Mini report 3 §10 Q5: "The +40% 'break' is a horizon artifact"; a 0.85 limit makes +40% feasible |
| C7 | pue_wue fitted Braun (median per-point c of other campaigns) 5.89 / 3.31 / 2.75 K | verified (approximately) | 5.76 / 3.26 / 2.53 K reproduced; the gap is the property basis and median definition. Superseded by B1 |

## D. Plant and coverage (`docs/results/skeleton_coverage.txt`)

| id | claim | status | evidence |
|---|---|---|---|
| D1 | The skeleton plant conserves energy, water and tracer every hour | verified | Largest W-valued residual / facility power 1.1e-13 over 60,955 hour-solves (3 sites × 2 loads × 6 configurations × 1,752 sampled hours) |
| D2 | The v6 reference plant can be run over real years | corrected | Its declared domain (p ≥ 85 kPa, tdb 15–38 °C, twb 10–30 °C, P_IT 6–10 MW, evaporator flow map) excludes: Golden all hours (82 kPa); Houston 22% and Phoenix 46% of hours at constant 10 MW; > 99.6% of hours under the ESIF load shape. It is a regression configuration, not an annual model |
| D3 | Published equipment chiller curves cover data-center operating conditions | corrected | The 8 Modelica/EnergyPlus ElectricEIR records stop at a condenser-entering temperature of 23.9–29.4 °C, and only 3 reach a 12 °C CHW supply. At the design hour (CW 28 °C) and in hot-humid hours (CW 32 °C), CH2 is an extrapolation. Each record reproduces its rated COP within 4.3% (`tests/test_rod_components.py::ChillerTests`) |
| D4 | Annual skeleton WUE (Poppe tower, v6 chiller map, CoC 4; constant 10 MW) | conditional (synthetic plant, measured weather) | Consumption 1.46 / 1.54 / 1.88 L/kWh-IT and withdrawal 1.95 / 2.06 / 2.50 at Golden 2019 / Houston 2023 / Phoenix 2023. Tower closure is validated on one pilot tower only (B3–B9) |
| D5 | Tower closure choice moves annual water; chiller choice moves energy | verified (model sensitivity) | Same hours, ratio to Poppe: sat-exit 1.06–1.30 (largest in Phoenix); Braun 0.94–0.97; WT0 with f_L = 1 0.88–1.25 (sign depends on climate). Closure choice moves PUE < 0.1%. Chiller option moves PUE 3–5% (CH0 1.338; CH1 1.27–1.31; CH2 1.29–1.32) and water < 5% |
| D6 | Cold-climate coverage | open (model gap) | Golden: 17% of hours sub-freezing (no icing/fan-off model). Under the ESIF part-load shape, a further ~13% are unsupported with CH1 (Poppe: 29.7% unsupported in total): the tower at minimum fan overcools below the 20 °C map floor and there is no bypass or economizer branch. CH2 runs them down to its 12.8 °C record floor |
| D7 | "Limited" hours at full load | conditional | 40–52% of full-load hours in Houston and Phoenix (Poppe: 52% and 40%) hold the fan at 100%, with the CW supply floating above twb + 4 K. The tower rated at a 4 K approach at twb 24 °C cannot hold 4 K at lower wet bulb. This comes from the control law and rating, not a model failure |

## E. Accounting and methodology

| id | claim | status | evidence |
|---|---|---|---|
| E1 | Net-water example: 65 kWh vs 1.0 m³ evaporation, CoC 4, grid 0.24 / 36.6 L/kWh | verified | Net consumption −0.984 m³, net withdrawal +1.046 m³, break-even 15.4 / 20.5 L/kWh (`tests/test_rod_components.py`) |
| E2 | Model-vs-reference difference splits into physical and decision parts | verified (identity) | Both orders and their mean sum to the total; the split is order dependent (`rod/accounting.py`) |
| E3 | Ensemble references vs single-reference regret (critique) | done (F2–F5) | Methodological: score decisions against each ensemble member and report the spread, not one regret number |
| E4 | Margins calibrated on the selected schedule are biased (critique) | done (F5: cross-fitted) | Calibrate margins on held-out schedules or by cross-fitting |

## F. Decisions, information and transfer (2026-12-18; `docs/results/decision_tests.txt`, `pilot_information.txt`, `calibration_transfer.txt`)

| id | claim | status | evidence |
|---|---|---|---|
| F1 | The new plant has a real but weak operating lever | model | 83–100% of hours have ≥2 distinct attained setpoints (+0…+3 K); setpoint moves hourly water by a median 2–5% and power ~1%; setpoint + CoC span ~10% of daily makeup. Golden sub-freezing hours have no supported action (18 days, 6 per site) |
| F2 | Priced, model error costs little; capped, it breaks or misses the cap | model (cross-reference) | Median priced regret 0.00–0.58% of the reference optimum; at cap q50 (pooled over Poppe, sat, Braun references) false feasibility 0–58% and missed feasibility 0–59% of day-reference pairs. Exact DP over the declared catalog; one tariff (assumed); 18 days |
| F3 | Better priced regret does not mean safer capped plans | model (cross-reference) | Braun: regret ~0.00% but breaks the cap on 21 of 36 pairs; sat-exit: regret 0.05%, never breaks it but misses 17 of 36 |
| F4 | Small violations are repairable; large ones are not | model | Braun/Poppe violations median 0–9% of the cap, usually repaired by D* = 1 K in later hours (restricted recourse, no hindsight on past hours); fixed-fraction violations 6–45%, no admissible repair at tight caps |
| F5 | A margin cannot rescue a model whose error exceeds the lever's range | model | Fixed fraction: no δ ≤ 50% gives zero training violations; Braun: δ = 20% removes violations but leaves no plan on 91% of days |
| F6 | One measured campaign is enough to fit the tower's heat transfer; more does not help | validated (held-out campaigns) | Almería, each campaign held out: outlet T MAE 0.40–0.43 K with one or two campaigns (sat, Braun, Poppe); constant approach 5.0 K. Fitting does not change a closure's water bias (Braun 9.5%). Airflow in Hz is inferred (B2); three campaigns limit generalization |
| F7 | Simpler tower closures cost far less at equal accuracy | measured runtime | Plant solve median: Braun 0.13 ms, sat 2.5 ms, Poppe 523 ms; pilot fit: Braun 0.2 s, sat 7.6 s, Poppe 105 s; same held-out outlet T error |
| F8 | Matching Houston worsens the fixed-fraction model in Phoenix (R7) | verified (recomputed from per-hour rows) | −6.1% → −19.2% (10 MW), −12.1% → −22.7% (ESIF shape) vs Poppe, common sampled hours; the same factor improves sat-exit (+28% → +18%) and is neutral for Braun. Model-to-model, not measured |
| F9 | Pilot agreement does not settle plant-scale water | model | Inside the pilot's (dryness, G/L) hull, Poppe/sat water ratio median 0.81 (Houston) and 0.79 (Phoenix), although both match the pilot within 4.7% |
| F10 | False feasibility is not an artefact of caps set inside each reference's range | model (cross-reference) | One fixed daily cap per site, 60 days, sat-exit and Braun as references: Braun breaks it on 25 of 60 days checked in sat-exit; sat-exit never breaks it but misses 9; hot days are correct exclusions (`docs/results/lever_tests.txt` B) |
| F11 | Hourly information improves decisions; an annual factor does not | model (cross-reference) | Fixed-fraction model corrected with Houston data, capped decisions in Phoenix (20 days): false feasibility 10 → 11 (annual) → 0 (hourly) against sat-exit, 8 → 9 → 1 against Braun; missed feasibility rises (lever_tests C) |
| F12 | Shifting IT load within ±6 h does not strengthen the water lever | model | Daily makeup range the operator controls ≈10.3% → ≈10.7% with 0 → 30% shiftable IT; failures track error/lever across models (r ≈ 0.9) but this is mostly model error (lever_tests A, 30 days) |

