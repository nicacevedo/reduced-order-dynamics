# Implementation plan v6: dynamic F1 and restricted F2

**Status:** Limited positive-flow F1 is implemented in [dc_plant.py](../dc_plant.py) and [dc_simulator.py](../dc_simulator.py). The [original 10 MW reference](reference_case.md) remains the regression oracle; the [model specification](model.md) is the general physical contract. Restricted F2 is implemented in [dc_catalog.py](../dc_catalog.py): fixed positive staging, exact held chemistry, no thermal scheduling states. Section 4 remains the general formulation; see the [synthetic replay record](catalog_study.txt). No coefficients are site-validated.

## 1. F1 scope

| Implemented and tested | Not included; do not extrapolate |
|---|---|
| Algebraic normal plant reproducing three reference points | Off/zero-flow plant, chiller unloading/cycling, tower free convection/fan cycling, startup/failure dynamics |
| Optional CHW and CW header pairs; optional effective solid mass | Distributed pipe states inside the integrated plant; standalone transport operators remain available |
| Continuous-on chiller capacity, fully open CRAH valve, tower max/min fan, optional installed CW and CHW bypass | Wet coils, humidity dynamics, ASE, WSE, dry/hybrid rejection, FWS, TES, BESS/backlog |
| Fixed level and dynamic tracer, bounded blowdown helper, unit minimum on/off timers | Actual water-treatment chemistry and policies, variable level, unavailable or nonidentical units |
| Chronological replay with integrated meter totals, sampled caps and tracking flags | Certified continuous-time extrema, external validation, unrestricted annual envelope |

Bypasses are **off by default**. Only enable them when installed. Header volumes occur as positive pairs or both zero (algebraic circuit); CW volumes cannot exceed the fixed 150 m³ open inventory. Solid capacitance and conductance are paired. The illustrative test uses 50+50 m³ CHW, 75+75 m³ CW, 100 MJ/K solid and 0.1 MW/K conductance. Minimum on/off times of 30/15 min are adjustable synthetic assumptions, not vendor data.

| Category | Initial reference / extension |
|---|---|
| States | Tracer concentration, optional CHW/CW supply and return temperatures, optional solid temperature, individual unit mode and elapsed time in mode |
| Commands | CRAH supply, chiller leaving CHW, mixed tower outlet, airflow ratio, requested unit count, CW flow, blowdown |
| Inputs | Held workload reference, entering-air dry/wet bulb, pressure, makeup quality/temperature, room dew point |
| Outputs | Actual temperatures and flows, duties and powers, water fluxes, actual unit count and active branches |

Initialize retained temperatures from a supported equilibrium with actual concentration and unit prehistory supplied. Hold inputs/commands per row, reevaluate local controls and carry state. Internal integration does not create additional decision times. For independently varying disturbances, subdivide forcing segments while holding commands; restrict commitment changes to decision boundaries (the current runner checks eligibility at row boundaries).

## 2. Coupled interval equations and control branches

At positive flow, let $m_c,m_p,m_b=m_p-m_c$ be coil, evaporator and installed-bypass mass flows; $m$ CW flow. Optional balanced mixed headers use $C_i=\rho c_p V_i$:

$$
\begin{aligned}
C_s\dot T_s &= m_pc_p(T_e-T_s),\\
C_r\dot T_r &= m_cc_p(T_{co}-T_r)+m_bc_p(T_s-T_r)+H_{chw},\\
C_{cs}\dot T_{cs} &= mc_p(T_{mix}-T_{cs}),\\
C_{cr}\dot T_{cr} &= mc_p(T_{cond,out}+H_{cw}/(mc_p)-T_{cr}),\\
C_m\dot T_m &= Q_m,\quad Q_m=(1-e^{-G_m/(m_ac_{p,a})})m_ac_{p,a}(T_{ra}-T_m),\\
V\dot c &= c_M M-cF,\quad M=E+F,\quad F=B+D.
\end{aligned}
$$

$T_e$ is attained evaporator leaving, $T_{co}$ coil leaving water, $T_{mix}$ mixed rejection outlet, $H_{chw},H_{cw}$ assigned pump heat; $m_a,T_{ra}$ CRAH airflow/return. The solid intercepts signed heat upstream of the coil: $Q^{coil}=P^{IT}+P^{fan}-Q_m$. CW quasi-steady tower accounts for external liquid and moist-air enthalpy; for optional bypass, drift is tied to tower branch flow and liquid loss temperature is mixed basin temperature. These are specific topology assumptions.

| Component | Attained control in F1 |
|---|---|
| CRAH | Solve flow for target on 100–600 kg/s branch; at full valve solve actual supply with IT feedback within inlet map. Off/heating/unsupported low flow rejected. |
| Chiller | $T_e=\min(T_r,\max[T_e^{set},T_r-N Q_{unit}/(m_pc_p)])$ and $Q^{ch}=m_pc_p(T_r-T_e)$. Positive-flow continuous PLR only; no invented cycling efficiency or false-load heat. |
| CHW bypass | If installed, $m_p=\max(m_c,Nm_{evap,min})$, $m_b=m_p-m_c$; enforce actual flow and pump limits. |
| Wet tower | Solve feasible target fan; otherwise actual outlet at max or min fan, optionally installed bypass. Overcool is reported if min fan still exceeds requested cooling. No fabricated off/free-convection map. |
| CW algebraic loop | Converge actual supply to mixed outlet including condenser power/lift feedback. |
| Unit timers | Start/stop eligible units at boundary; carry status ages, report clipped request, check actual count and flows. |

When a header pair is disabled solve its algebraic balances, not a zero-capacitance ODE. In particular chiller capacity below coil/pump duty at commanded supply cannot close **at that commanded point**. A warmer steady equilibrium is not ruled out. The algebraic F1 branch rejects it; dynamic CHW/room states permit a supported heat-accumulation transient.

Roots use finite valid brackets, bounded search fallback and final residual checks; no invented large finite penalty or infinite endpoint. The synthetic tower compares two Gauss–Legendre rules, falls back to adaptive quadrature when they differ and independently checks the final integral adaptively. Search failure is not a global certificate or proof of general monotonicity.

Radau integrates coupled inventories and meter/duty/water/solute quadratures; algebraic mode retains the exact held solute map. Audit air, chiller, both header ports and loops, solid, tower process and moist-air energy, water and solute. Numerical balance is not physical validation. Check accepted integration boundaries and dense-output midpoints; tracking flags are separate from sampled hard violations. A solver trial outside a supported map is a numerical failure, not a global infeasibility proof. No fictitious continuation after rejected intervals.

**Optional chemistry policy:** use measured boundary concentration and forecast (not future observed) evaporation/drift, target $c^*>c_M$, and response time $\tau_c$:
$$
B=\mathrm{clip}_{[0,B_{max}]}\left[\frac{c_M\widehat E+V(c-c^*)/\tau_c}{c^*-c_M}-\widehat D\right].
$$
The steady feedforward term is exact at target for the assumed water model; feedback and clipping do not guarantee the cap under changing conditions. Check realized concentration, makeup and blowdown rates.

## 3. Verification gates

| Gate | Current status |
|---|---|
| Reference | Three normal cases reproduced within 1e-7 relative across outputs; original unsupported coil command now has attained branch. |
| Conservation | Per-step checked flux quadratures and state changes; scaled tolerance 1e-6. Shared definitions limit independence. |
| Thermal state | Steady initialization/hold, short supported capacity-shortfall event, actual load/setpoint/weather step. |
| Resolution | 5/30/60-minute identical physical step; compare dynamic trajectories and algebraic resources. [Study](dt_study.txt) is not decision-policy comparison. |
| Branches | Hot max fan, minimum fan overcooling, installed bypass, fully open CRAH, staging/timer clipping. |
| Broader envelope | **Pending:** long varying-day/year trajectories, off/low-load and startup controls, all installed-mode transitions, external data/reference, continuous-time constraints and margins. |

Use physics to screen candidate states, then compare matched dynamic and algebraic variants across intended cases. Separate numerical grid consistency, model reduction error, and optimization policy resolution (same underlying physical disturbance history, different command-update times). Numerical test tolerances are not application accuracy tolerances.

## 4. F2: exact joint operating-point catalog

**Implemented subset:** SciPy/HiGHS MILP with one binary per screened point, concentration disaggregation, bounded endpoint and terminal tracer, optional horizon makeup and per-row mean power caps. Fixed staging must match initial history. Typed failures are retained in the screening record. Stage prices in code are currency/kWh and currency/m³, with explicit conversions. No PWL interpolation, commitment scheduling, thermal/TES/backlog control or general robust optimization. Independent enumeration and algebraic replay test exactness within the catalog; dynamic replay is required to check the approximation. The replay wrapper checks terminal chemistry, horizon makeup and row-mean power caps on realized trajectories as well as forward sample feasibility; violations are not hidden (use explicit diagnostic replay to inspect failed obligations). See [research protocol](research_protocol.md).

Generate supported steady candidates $j\in\mathcal J_k$ at forecast $w_k$, including actual temperatures, flows, mode, duties, power/water, allowable commands. Each meets hard limits; explicitly decide allowed tracking deviations. Each point supplies the same workload/service. Use one binary $\delta_{kj}$ per point:
$$
\sum_j\delta_{kj}=1,\qquad v_k=\sum_j\delta_{kj}v_{kj}.
$$

For held flows, fixed volume and no concentration-to-UA feedback, define $s_{kj}=F_{kj}\Delta t/V$, $a_{kj}=e^{-s_{kj}}$, $b_{kj}=c_{M,k}M_{kj}\Delta t\phi(s_{kj})/V$ with $\phi(s)=(1-e^{-s})/s$, $\phi(0)=1$. Exact chemistry:
$$
\begin{aligned}
c_{min}\le c_k\le c_{max},\quad c_0&=\hat c_0,\\
c_{min}\delta_{kj}\le\chi_{kj}&\le c_{max}\delta_{kj},\quad c_k=\sum_j\chi_{kj},\\
c_{k+1}&=\sum_j(a_{kj}\chi_{kj}+b_{kj}\delta_{kj}).
\end{aligned}
$$

One selected point's $\chi$ equals $c_k$; all others are zero. This is exact relative to the held catalog. Keep blowdown in the joined catalog initially because actual liquid enthalpy and spray drift can affect fan, evaporation and power. Steady points are not exact transient feasible points: use state-conditioned bounds/maps or a screened scheduling approximation with dynamic replay.

### 4.1 Optional reduced catalog factorization

Only if **both** $E_{kj}$ is independent of selected blowdown and $D_k+L_k$ is independent of thermal choice (or appropriately grouped), use blowdown levels $B_l$, binaries $\beta_{kl}$, $F_{kl}=B_l+\bar D_k+\bar L_k$, $a_{kl}=e^{-F_{kl}\Delta t/V}$, $g_{kl}=c_{M,k}\Delta t\phi(F_{kl}\Delta t/V)/V$. For nonnegative $E_k\le E_{max,k}$:
$$
\begin{aligned}
\sum_j\delta_{kj}=1,\quad \sum_l\beta_{kl}=1,\quad E_k&=\sum_j\delta_{kj}E_{kj},\\
c_{min}\beta_{kl}\le\chi_{kl}&\le c_{max}\beta_{kl},\quad \sum_l\chi_{kl}=c_k,\\
0\le\varepsilon_{kl}&\le E_{max,k}\beta_{kl},\quad \sum_l\varepsilon_{kl}=E_k,\\
M_k&=E_k+\sum_l F_{kl}\beta_{kl},\\
c_{k+1}&=\sum_l[a_{kl}\chi_{kl}+g_{kl}(\varepsilon_{kl}+F_{kl}\beta_{kl})].
\end{aligned}
$$

This reduces binary count from $|J||L|$ to $|J|+|L|$ before other coupling constraints. For exact plant factorization all other outputs and constraints must separate; otherwise this is exact chemistry for an approximate decoupled-flow model only. Eq. (9) retains $F[h_l(T_M)-h_l(T_{loss})]$ and variable circulation/bypass alters drift. Fixed drift alone does **not** make factorization exact; no universal percentage bound on blowdown's effect is established. A correction involving joint thermal/blowdown products may erase savings. Use sensitivity/replay before adopting.

Generate candidates progressively (coarse feasible screening, local refinement, cache identical inputs and commands); benchmark coverage/time before approximate factorization or interpolation.

### 4.2 Objective, intertemporal obligations and replay

$$
\min\sum_{kj}\Delta t\,\delta_{kj}[p^e_kP_{kj}+p^w_kM_{kj}+p^d_kB_{kj}]+J_{peak}+J_{switch}+J_{terminal}.
$$

Currency/J and currency/m³; use actual billed definitions; no invented tariffs. If staging varies, include unit starts/stops, prior commitments, minimum durations and actual flows. For utility matching peak window, use appropriate peak epigraph. Account for terminal chemistry and inventory obligations; periodicity only for genuinely repeated cycles.

With nonbinding chemistry, commitment, peak and terminal links, the algebraic catalog decomposes into per-interval choices. This is a useful baseline, not proof of flexibility; chemistry can be significant when constrained. Replay selected commands in dynamic F1 and report attained temperatures, constraint status, resource differences, terminal obligations and cost. Catalog optimality is relative to points and forecast, not global continuous optimality.

## 5. Extensions and priorities

1. Broaden envelope with documented off/cycling, availability, actual control sequences and data; test chronological responses and transitions.
2. **For flexibility studies:** add one controllable intertemporal resource (e.g. physically connected two-layer TES, workload backlog or BESS); link useful charge/discharge, temperature/flow feasibility and terminal reserve.
3. **For water–energy/technology studies:** implement dry rejection and WSE as separate topology extensions, then coupled concurrent wet/dry and chiller/economizer modes.
4. Extend to liquid cooling and transport states where the objective/evidence justifies; standalone delay operators remain available.

No universal ordering of storage versus WSE/dry is justified. Each extension should revert to its prior model when genuinely disabled with comparable boundaries, pass conservation/regression checks and test mode transitions. Avoid an arbitrary all-at-once architecture.
