# Research protocol: choosing, identifying and using a reduced model

**v6 | 2026-12-18.** The [physical specification](model.md) is the common contract. This document describes how to select and test a member of that model family; it does not replace the equations or claim an implemented universal framework. The [implementation plan](implementation_plan.md) identifies the executable branches.

## 1. Define the experiment before choosing a model

Specify the question, quantity of interest (QoI), time horizon, decision authority, installed topology, service obligation, boundary and acceptable error/constraint margin. The objective is the least costly (data, implementation and computation) model that meets those requirements **on a specified domain**. More states or equations need not improve prediction if parameters are not identifiable.

- **Accounting/estimation:** infer current or past physical states and resource streams; use actual observations and their temporal support.
- **Prediction:** simulate stated inputs and policy with explicit initial conditions.
- **Policy intervention:** compare the same modeled plant under alternative controls; validate the model under the changed policy before interpreting effects.
- **Architecture/environment scenario:** change installed topology, location, workload or weather; specify exactly which comparison is intended. An unobserved architecture projection is not an empirically identified causal effect.
- **Optimization:** select commands, schedules or designs that meet service and physical constraints. Validate the resulting decisions, not only average fit.

The physical network has distinct electrical, heat-transfer, fluid/enthalpy, external-resource water, computational-service and information/control connections. A component can couple several of these. This is a contract for reasoning about ports, not a requirement to implement six software graphs. Conservation, constitutive closures, thermodynamic feasibility, equipment/control bounds and service constraints are distinct. Only conserved physical inventories receive conservation equations, with each internal transfer entering two boundaries with opposite signs. Computation has its own queue/accounting relationship, not a thermodynamic conservation law.

## 2. Select resolution

Specify the following independently rather than ordering F0–F3 as a universal accuracy ladder.

| Axis | Starting choice | Increase only if ... |
|---|---|---|
| Installed connectivity | Actual active circuit and bypasses | Additional paths/modes affect the question |
| Spatial | Contained zones; aggregate identical equipment with staging | Hotspots, common pressure or heterogeneous availability matter |
| State | Chemistry + actual slow storage/timers | Thermal peaks, dynamics or flexibility differ after omission |
| Time | Actual held forcing and supervisory grid; adaptive internal integration | Intersample variation or numerical error matters |
| Constitutive | Coherent rated/proxy component map | Temperature, flow, part-load or mode dependence is material |
| Control | Attained steady feedback, fixed or prescribed staging | Hysteresis, dynamics, anti-windup, or failures matter |
| Hydraulic | Prescribed flows or feasible aggregate head curve | Branch topology/valves determine flows |
| Thermodynamics | Constant-property sensible fluid, moist-air wet closure | Humidity, phase change, property changes matter |
| Information/uncertainty | Deterministic, provenance-labeled | Data justify parameter distributions, correlated forcing or model alternatives |
| Optimization surrogate | Individually verified finite points | Local interpolation or more complex solver yields demonstrable value |

Retain rack-level constraints or a validated hotspot bound if required; a mean does not certify a maximum. Extensive inventories sum without overlapping CVs; advected properties mix by mass flow and enthalpy. Concentration mixes by solute mass/volume. Aggregate COP is total useful duty divided by total power; PUE and WUE are ratios of integrated totals, not averages. Preserve feasible equipment-mode unions, staging, availability and per-machine minimum flows. Parallel heads and pump speed curves matter when flows are decisions.

Intrinsic response times and transport delays do **not** define decision frequency. Declare separate observation, input, control, decision, integration and reporting grids and horizon. A physical step must occur at the same physical time on all compared grids; a finer forcing segment must not silently permit a new supervisory commitment decision. Current runner treats rows as decision boundaries: subdivision with varying commitment requests is not a general multi-rate implementation. Test 5/15/30/60 minutes where relevant; distinguish solver convergence, physical-model reduction error, and changes in decision opportunity.

Steady, quasi-steady, transient, periodic steady, stationary and cyclostationary stochastic processes, and interval averages are different. Stationarity of a finite-mean inventory implies zero *expected* change, not zero realization-wise change. An ideal cubic fan at speeds 0.3/0.9 for equal duration averages 0.378 of rated power, versus 0.216 at mean speed (42.86% underestimate relative to the true mean). For constant specific heat, average heat duty is proportional to mean flow times mean temperature difference **plus their covariance**. A smooth small-fluctuation map may use a Hessian/covariance correction, but not across switching/saturation without validation. Otherwise integrate the original forcing or sample valid correlated subintervals.

## 3. Data contracts and parameterization

The executable defaults are enumerated in [f1_parameters.csv](../data/f1_parameters.csv) (generated from code). [Variable registry](../data/variables.csv) defines a representative implemented variable set. Parameters have a stable ID, numerical value, unit, component/scope, provenance, reference conditions/domain, uncertainty and calibration status; a real dataset must additionally specify equipment/version, acquisition date, license, location and transformations. The current records intentionally leave uncertainties unquantified rather than manufacture priors.

For each observation record include sensor, physical boundary, unit, timestamp/timezone, support (point/average/integral), quality/missing-value flag, calibration and uncertainty/covariance. Do not conflate model output with observation or estimated truth. Initial inventory and prehistory are separate data, not literature coefficients.

Prefer geometry/physical properties and installed manufacturer selection/commissioning data with known domains; quality-check site measurements. Coherent library maps provide proxies, not site ratings. One chiller COP/IPLV cannot identify a capacity/lift/PLR map; one HX condition may identify an effective UA but not resistance shares or flow exponents. Tower rating does not identify evaporation. Benchmark server power does not identify actual utilization, temperature feedback or useful work. See [sources](sources.md).

Choose joint component maps: a tuple (duty, actual ports, power, flow, water, mode) at a common input/command. Constants, schedules, curves, lookup tables, constrained splines, semi-physical models, and surrogate maps are alternatives, not strictly ascending fidelity. Fit residuals on compatible constitutive outputs and recompute coupled energy/mass paths; never independently correct energy, temperature and water to inconsistent values. Positive maps must respect bounds, passive driving forces and reference conditions; no extrapolation without justified envelope.

### Estimation and uncertainty

Observation operator: sample/average/integrate the actual simulated sensor quantity on its support; include bias and error. Use weighted constrained least squares for offline identification and constrained moving-horizon estimation when sufficient measurements are available. Separate states, parameters, latent inputs, disaggregation and fault/bias estimation. Do not fit arbitrary disturbances and unknown parameters simultaneously without independent information.

For reconciled vector $v$ with observations $v_o$, covariance $R>0$ and exact independent linear balances $Av=b$, minimize $(v-v_o)^T R^{-1}(v-v_o)$. The solution is $v=v_o-RA^T(ARA^T)^{-1}(Av_o-b)$, covariance $R-RA^T(ARA^T)^{-1}AR$ for the assumed error model. Store raw residuals and use reconciled estimates alongside original data; a persistent residual may be bias or missing flux. [dc_analysis.py](../dc_analysis.py) implements this restricted case; nonlinear, inequality and uncertain-balance reconciliation are not implemented.

For $Q=\dot m c_p (T_r-T_s)$, first-order variance is $g^T Rg$ with $g=(c_p\Delta T,\dot m\Delta T,\dot m c_p,-\dot m c_p)$ in the variable order (flow, property, return, supply). Use covariance, units and timing consistency; relative errors blow up at near-zero duty. The review's independent 0.2 K sensors, 5 K difference, 2% flow uncertainty imply 6% relative standard uncertainty. The helper computes absolute uncertainty even at zero duty. These are not instrument accuracy specifications.

With whitened and appropriately parameter-scaled sensitivity $R^{-1/2}\partial\hat y/\partial\theta$, test rank, conditioning and experimental coverage. Full local rank is not global identifiability. Use held-out chronological regimes, including changes of controls; report parameter correlations and predictive error. Only introduce stochastic innovations, priors or learned residuals when supported. Distinguish input/forecast, parameter, observation, structural, reduction and numerical errors; no assumption that all are independent or simply additive.

## 4. Reproducible scenario comparison

A scenario fixes topology/design, component parameters, initialized state/mode/history, forcing, policy, resolution, accounting boundaries, solver/tolerances and any random seed or input-generation rules. Baselines must be meaningful and feasible. For paired interventions keep the common inputs, initial state, demanded service and other unaffected factors identical. Compare integrated electricity, withdrawal, evaporation, discharge, concentration, sampled peak temperature and demand using a declared meter window, flags and terminal inventory/service. Report alternative minus baseline rather than selectively reporting savings. If terminal obligations differ, impose equivalent reserves or account for them explicitly before interpreting savings.

[dc_analysis.compare_policies](../dc_analysis.py) implements the same-plant, common-row deterministic comparison, not a general causal-inference engine. [Synthetic forcing](../data/synthetic_schedule.csv) is an invented short step profile with prices; [catalog study](catalog_study.txt) is a reproducible example. IT reference power is a fixed service proxy, not measured completed work. Equal requested service does not establish equivalent performance after thermal or workload throttling outside the modeled domain.

For stochastic extensions sample joint weather (dry bulb, humidity/pressure and derived wet bulb), workload, calendar and availability consistently; preserve time blocks when retained states carry chronology. Monte Carlo, Latin hypercube/Sobol for parameter designs, block bootstrap for historical sequences, or rare-event sampling are alternatives requiring assumptions. Do not assign distributions to synthetic values simply because they exist; report probability/quantile uncertainty conditional on an explicit sampling model and include infeasible runs. Representative hours cannot reproduce storage, commitment or chemistry chronology without appropriate transition links. No random external data are imported in v6.

## 5. Optimization stages and guarantees

The [implementation plan](implementation_plan.md#4-f2-exact-joint-operating-point-catalog) supplies the exact held-chemistry catalog constraints. Start from supported nonlinear points, store rejected commands with reason, select one point per stage, and replay on original plant with same initial state, forcing and commands. The discrete optimum is relative to the catalog. A finite steady-point set is a restricted feasible set **for those steady conditions**, not an inner approximation of dynamic trajectory feasibility. PWL interpolation may admit infeasible points; relaxation bounds only hold relative to a demonstrably containing feasible set and compatible objective.

Choose objective on absolute physical totals and explicit service/thermal constraints; use tariffs only with correct units/boundary, or use an epsilon-constraint sweep (e.g. minimize energy subject to withdrawal cap). Weighted sums can miss nonsupported Pareto optima; tie-break dominated solutions if reporting a frontier. Current solver supports cost, water cap and per-row mean power cap; set energy price to 1, other prices zero to minimize kWh. No utility demand tariff/window, storage dispatch, binary staging or forecast-recourse solver is implemented.

Separate local feedback, supervisory scheduling, workload and strategic design. In stochastic operation decisions at a time must be equal for indistinguishable information histories (nonanticipativity). Two-stage design with perfect-foresight per-scenario dispatch is an optimistic bound unless all scenario information is actually revealed before dispatch; multistage policy formulation is needed otherwise. Design additionally requires installed topology, capital/lifecycle costs, reliability and available resource constraints. No unsupported all-at-once design optimizer.

## 6. Verification and validation ladder

| Evidence level | Test or criterion | Current status |
|---|---|---|
| Equations and domains | Units, limiting cases, signed flow and conservation | Synthetic reference and operator tests |
| Numerical | Residuals, integration/refinement, independent enumeration | Tested branches only |
| Component | Matched vendor selections, duty/power/water/capacity across regimes | Pending |
| Plant | Matched Modelica/EnergyPlus boundary and topology | Pending |
| Empirical | Held-out synchronized field observations and uncertainty | Pending |
| Intervention | Observed control changes, comparable initial/service conditions | Pending |
| Optimization | Feasibility, objective/cap errors and terminal obligations in higher-fidelity replay | Internal synthetic replay only |

For each benchmark record topology, parameters and provenance, forcing/prehistory, expected balances, comparison methods and tolerances. Report bias/MAE/RMSE for appropriate energy/water rates, integrated bias, peak and max/violation duration for thermal outcomes, chemistry exceedances, delay and ramp errors, uncertainty coverage where justified; sample maxima are not certified extrema. Track DoF per active branch and check local rank/conditioning where algebraic coupling is ambiguous. A square equation count is neither proof of independence nor uniqueness. Do not call replay discrepancy regret: regret requires a feasible candidate and a suitably solved reference optimum on the same objective/constraints. Report infeasible candidates separately.

Prioritize external benchmark B1 (existing conventional wet plant). Next implement separately WSE, dry rejection, hybrid, direct liquid, ASE, TES, then variable-flow distributed states/workload/battery as required by QoI; variable-flow standalone parcel tests already exist. Stress tests for limits are required for each new supported branch; no fabricated off or failure-survival outputs. Full yearly uncertainty or design optimization should follow credible data and mode envelopes, not precede them.
