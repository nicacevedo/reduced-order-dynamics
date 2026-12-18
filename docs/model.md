# Data center reduced-order dynamics

**Model specification v6 | 2026-12-18**

## 0. Scope and recommended starting model

The purpose is to evaluate, simulate, estimate and optimize the electricity, water and thermal operation of a data center on a chosen **decision interval** (e.g. 5, 30 or 60 minutes). The interval determines when information is updated and commands can change; it does not impose the physical time constants or turn every process into steady state.

Start with the simplest closed, physically feasible model:

1. Represent the installed cooling architecture as a thermal/fluid network. Use algebraic operating-point equations for fast equipment and retain its temperature, flow, capacity and power constraints.
2. Retain slow inventories (especially open-loop water chemistry, actual storage, service backlog and equipment commitments where applicable). Retain thermal inventories and transport only where omitting them materially affects heat transfer, limits or decisions.
3. Use exact held-input scalar dynamics or fixed-flow delay weights when justified. For changing flow, use conservative mixed volumes in optimization or fluid parcels in simulation. Do not use a free fractional lag of IT power to represent controllable cooling.
4. Define actual local controls, solve the closed model, then derive a tractable scheduling approximation from joint feasible operating points. Replay candidate schedules against the original model.

The default architecture is contained air-cooled IT, CRAH coils, a chilled-water (CHW) circuit, water-cooled chillers, a condenser-water (CW) circuit and a wet tower. Independent modules extend it to direct liquid cooling, dry/hybrid rejection, integrated or exclusive economization, and storage. Only enable installed equipment and physically possible connections. The [reference case](reference_case.md) is a synthetic, reproducible positive-flow plant; the [dynamics checks](../tests/test_dynamics.py) verify individual mathematical operators. The [F1 simulator](../dc_simulator.py) additionally couples optional header and solid states to attained operating points and integrates resources chronologically. Its scope and tested branches are in the [implementation plan](implementation_plan.md). A [restricted joint-catalog optimizer](../dc_catalog.py) and reproducible [paired replay](catalog_study.txt) now implement the initial F2 case. For research design, estimation, data and resolution selection, see [research protocol](research_protocol.md) and [source register](sources.md). None constitutes validation of an actual facility. This specification is ready as a basis for research model construction, not a certified controller or fully implemented universal plant.

### 0.1 Notation and conventions

Use SI internally: power and heat-transfer rates $P,Q$ [W]; thermal/electrical energy inventories $S$ [J]; mass/volume flows $\dot m,\dot V$ [kg/s, m³/s]; temperature $T$ [K, or °C for consistent differences or explicitly Celsius-based correlations]; capacitance $C$ [J/K]; conductance $G,UA$ [W/K]; specific enthalpy $h$ [J/kg]; specific heat $c_p$ [J/(kg K)]; density $\rho$ [kg/m³]; time $t,\Delta t,d,\tau$ [s]. Use $C^f=\dot m c_p$ [W/K] for stream heat-capacity rate, distinct from stored capacitance. Water volume $V$ [m³], solute mass $Z$ [kg], concentration $c=Z/V$ [kg/m³], makeup/evaporation/blowdown/drift/leak $M,E,B,D,L$ [m³/s]. Humidity ratio $\omega$ [kg vapor/kg dry air]; moist-air enthalpy per kg dry air. $T_{db},T_{wb}$ are entering-air dry/wet bulb, not necessarily weather-station conditions.

Use hot-energy inventory throughout, including thermal storage. A positive heat transfer follows its declared arrow. $H_i$ is the assigned heat input including signed environmental exchange; $L_i^Q\ge0$ is a separate loss. Never count the same energy path in both. Port enthalpies share a consistent reference. Subscript $k$ denotes an interval, except states $x_k$ at its start; a bar denotes the true interval mean. In the numerical model, unbarred interval rates are approximations to those means, with a common representative-point convention (§3). In code, scope quantities by component, port and unit (e.g. `chw.supply.T_K`, `tower.water.evap_m3_s`). A command, an attained value, a state, and a reporting ratio are different things.

## 1. Architecture and conservation

Heat flows (not hydraulic flow direction):

```text
IT electricity → IT heat → air aisles → CRAH → CHW ──┬→ chiller (+ work) ─┐
                       └→ liquid → CDU → FWS ───────┼→ economizer HX ────┤
                                  └→ dedicated rejection if installed   ▼
                                              compatible rejection fluid loop
                                                   ├→ dry cooler → ambient
                                                   └→ wet tower → ambient
                                                      ↑ makeup ↓ vapor/discharge
Optional air-side economizer → ambient directly
Optional direct air-cooled chiller → ambient directly (no CW circuit)
```

CHW, CW, technology coolant and facility-water system (FWS) are distinct circuits unless actual piping connects them. Electricity, external water and temperature/flow limits apply separately. An air-cooled chiller's condenser is not a second independently dispatchable dry cooler.

### 1.1 Conservation at every physical boundary

For thermal graph incidence matrix $\mathsf I$ (−1 at source, +1 at receiver), with one transfer rate per edge:

$$
S_{i,k+1}-S_{i,k}=\Delta t\left[\sum_e\mathsf I_{ie}\bar Q_{e,k}+\bar H_{i,k}-\bar L^Q_{i,k}\right].
\tag{1}
$$

For mass and species, use the analogous net mass/species flux balance. The underlying first law uses advective enthalpy, work and heat (Appendix A.1). In a fluid network each instantaneous advective flux is $\dot m h$; at a massless adiabatic junction $\sum_{in}\dot m=\sum_{out}\dot m$ and $\sum_{in}\dot m h=\sum_{out}\dot m h$. Use **either** explicit fluid-port enthalpies **or** net heat-transfer edges for the same boundary, not both. A transport element has two port rates and an inventory; it is not a single instantaneous edge with different rates at its ends.

With true interval means (1) is exact; the reduced closures and numerical integration approximate these means. A quasi-steady node replaces the storage difference by zero; it does not remove the energy balance.

### 1.2 Shared-loop check

For air-cooled IT, negligible internal storage of server/CRAH/chiller/economizer, CHW and one shared CW loop, no air-side economizer or TES:

$$
\begin{aligned}
\Delta S^R/\Delta t &= Q^{IT}_{air}+H_R-L_R^Q-Q^{CRAH},\\
\Delta S^{CHW}/\Delta t &= Q^{CRAH}+H_{CHW}-L_{CHW}^Q-Q^{ch}-Q^{eco},\\
\Delta S^{CW}/\Delta t &= Q^{ch}+P^{ch\to CW}+Q^{eco}+H_{CW}-L_{CW}^Q-Q^{dry}-Q^{wet}.
\end{aligned}
\tag{2}
$$

$P^{ch\to CW}$ is the portion of actual chiller power entering this rejection path. $Q^{wet}$ is the **net process-side liquid duty**, not outdoor moist-air enthalpy gain (§6.3). Summing (2) cancels internal transfer: total accumulation = IT heat + assigned electrical heat + environmental gains − external losses − net rejection. If tower/coil/pipe storage is explicit, include it in the total and replace the respective equal-port duty with its actual inlet/outlet transfers. For a wet open system also include external liquid enthalpy fluxes and air moisture/enthalpy streams in a full site energy audit. A loop inventory is the sum of its physical states, not a temperature closure. Conservation is necessary, not sufficient: passive transfer needs actual driving potentials, refrigeration needs a physically feasible lift, and stored heat is not necessarily deliverable cooling. A reversible refrigerator between absolute-temperature reservoirs $T_L<T_H$ satisfies $COP\le T_L/(T_H-T_L)$; use actual refrigerant-side reservoirs (not arbitrary water temperatures) and compare on the same equipment boundary. This is a sanity check, not an equipment curve.

## 2. Which dynamics to retain?

Define $t_k=k\Delta t$. Select dynamics for each topology and research question, not from $\Delta t$ alone. For a physical capacitance and conductance use $\tau=C/G$; for fixed-flow pipe residence use $d=V_p/\dot V$; for allowed thermal swing $\Delta T_{allow}$, the maximum sensible buffer scale is $C\Delta T_{allow}/Q_{ref}$. Inspect $d/\Delta t$, $\tau/t_{forcing}$, within-step peaks and $|\Delta S|/(Q_{ref}\Delta t)$. Small net accumulation over a long period does not ensure small error within it.

| Component | Starting choice for normal 30–60 min scheduling | When to retain more dynamics |
|---|---|---|
| IT electricity, server heat release | Algebraic power and heat partition | Server mass if heat-release delay material; temperature-sensitive IT map for setpoint decisions |
| Aisles, CRAH, CDU, WSE | Algebraic mixing/HX maps | Storage, humidity, fast failure or spatial constraints |
| Room solids | Omit unless supported | Pre-cooling, thermal flexibility, strong response lag |
| CHW/CW/FWS | Explicit algebraic supply/return ports | Physical supply/return volumes and pipe transport; longer loops or 5-min changes |
| Chillers, dry/wet rejectors | Algebraic coupled performance | Startup, capacity response and coil/basin storage where material |
| Wet water level | Fixed if adequately regulated | Level or shortage/overflow constraints |
| Dissolved solids | Dynamic, one limiting conservative tracer per common water loop | Multiple species/treatment if needed |
| TES, battery, backlog, timers | Dynamic if present | Always retain when affecting feasible decisions |

Example only: 100 m³ CHW at 0.5 m³/s has 200 s nominal turnover and $C\approx418$ MJ/K. A 2 K swing stores 836 MJ, only 84 s of 10 MW load, but 28% of a five-minute 10 MW energy transfer. Thus hourly algebraic operation may be defensible, while finer transients may need retained states. This is not a site performance claim.

Use practical application profiles (not a total fidelity ordering): **F1** nonlinear forward reference with necessary states and local controls; **F2** scheduling using discrete feasible operating points or validated local PWL maps and the same slow balances; **F3** short-horizon nonlinear supervisory optimization with explicit thermal states when material. A separate **F0** high-fidelity fast transient/spatial model is needed for failure ride-through. To validate an algebraic reduction, compare it against a matched F1 variant with plausible physical inventories switched on and identical forcing, controls and equipment maps. Use physical scales to select candidate states first; both variants still need external validation. Compare only supported modes. Select independent spatial, state, forcing, closure, control, hydraulic and uncertainty resolutions according to the quantity of interest; see [research protocol](research_protocol.md#2-select-resolution). The first task is to close and verify each supported F1 branch, not optimize an incomplete physical model.

## 3. General reduced-order model

### 3.1 Variables and interface

| Set | Role | Examples |
|---|---|---|
| $x_k$ | Boundary states sufficient for prediction | Physical energy, water/solute, delay histories, actuator states, stored electricity, backlog, prior modes/timers |
| $z_k$ | Internal algebraic/interval variables | Attained temperatures, heat rates, flows, pressure, electric powers, evaporation |
| $u_k$ | Commands/decisions | Service allocation, setpoints, staging, speeds/valves where controllable, blowdown |
| $w_k$ | Exogenous inputs | Work arriving, weather, water quality, prices, availability |
| $\theta,\mathcal G$ | Parameters and installed graph | Volumes, property/curve coefficients, capacity, controls, connectivity |
| $m_k$ | Discrete mode/state | Unit status, active topology, timer history (may be included in $x_k$) |
| $d$ | Installed design choices | Capacity, topology, equipment selection |
| $y_k$ | Physical/model outputs | Metered quantities before measurement error, delivered service, constraints |
| $y_j^{obs}$ | Observations | Time-stamped samples, averages or cumulative meters with error/bias |

Roles are instance-specific: workload may be prescribed in $w$ or controllable in $u$; measured temperature is an output used in estimation. Known parameters are not independent decisions. Treat prices as objective inputs rather than physical dynamics.

Between decision times the generic active-mode model is

$$
\dot x=f(x,z,u,w;\theta,\mathcal G),\quad 0=g(x,z,u,w;\theta,\mathcal G),\quad y=h(x,z,u,w;\theta,\mathcal G).
$$

Discrete histories, mode updates and timers augment this DAE. Each active mode $m$ has its own closure $(f_m,g_m,h_m)$; on events $m^+=\Psi(m^-,x^-,u,w)$ and $x^+=\mathcal R(m^-,m^+,x^-,z^-)$, conserving physical inventories including any explicit event transfers. Observations are separately modeled as $y_j^{obs}=\mathcal H_j[x(\cdot),z(\cdot),u(\cdot)]+b_j+\epsilon_j$, where $\mathcal H_j$ specifies the meter support. A known input, its forecast, and a realized observation are different objects. The common interval model is

$$
\boxed{\begin{aligned}
0 &= R_{\Delta t}(x_k,x_{k+1},z_k,u_k,w_k;\theta,\mathcal G),\\
y_k &= H_{\Delta t}(x_k,x_{k+1},z_k,u_k,w_k;\theta,\mathcal G),\\
(x_k,x_{k+1},z_k,u_k)&\in\mathcal F_k.
\end{aligned}}\tag{3}
$$

Equivalently $x_{k+1}=F_{\Delta t}(x_k,z_k,u_k,w_k)$ and $0=G_{\Delta t}(x_k,x_{k+1},z_k,u_k,w_k)$ if solvable in that form. Including $x_{k+1}$ in the residual is important for implicit coupling. No claim of uniqueness follows from equation count; require solvable active branches and local rank/conditioning checks. For forward simulation specify a causal policy/commands; without it conservation alone does not determine all flows.

### 3.2 One decision grid; consistent numerical fluxes

$$
x_k=x(t_k),\qquad \bar q_k=\Delta t^{-1}\int_{t_k}^{t_{k+1}}q(t)dt.
$$

Hold commands per interval, not necessarily weather or local control signals. Sensor sampling, input resolution, local control, supervisory decision, numerical integration and reporting grids may all differ; record their alignment and event times independently (including irregular intervals $\Delta t_k=t_{k+1}-t_k$). For fast algebraic components solve one held operating point per interval. For coupled retained nonlinear thermal states, a simple optimization closure is backward Euler: evaluate connected constitutive laws and port fluxes at the same right-end representative state and use them in (1). For example

$$
C(T_{k+1}-T_k)/\Delta t=\dot m_k c_p(T_{in,k}^*-T_{k+1})+H_k-L^Q_k.
$$

This conserves the discretized fluxes, not necessarily the exact continuous trajectory. For linear held-input subsystems, exact discretization is preferable: $A_d=e^{A\Delta t}$, $B_d=\int_0^{\Delta t}e^{As}Bds$; $x_{k+1}=A_dx_k+B_dv_k$. Compute output integrals by augmentation (no inverse of possibly singular $A$). Forward simulation may use exact segments or finer implicit integration, without additional decision times. Nonlinear functions of average inputs generally differ from averages of nonlinear functions.

**Safety:** constrain initial and terminal states, attained points and relevant interior extrema. Exact scalar monotone solutions obey endpoint bounds for each held segment; implicit-Euler endpoints alone do not. At $\Delta t/\tau=2$ a 20°C initial temperature moving toward 25°C reaches 24.32°C exactly but 23.33°C by backward Euler. Impose equilibrium bounds as a sufficient conservative scalar alternative, exact updates/bounds, or validated error margins and replay. Coupled states may overshoot. Use consistent histories and reevaluate coefficients when changing the decision grid.

### 3.3 Available equipment, off modes and capacities

Installed $a_i$, availability $A_{i,k}$ and on indicator $b_{i,k}$ are binary; $b_{i,k}\le a_iA_{i,k}$. Active maps and bounds apply only in their declared domains, e.g. $b_iQ_i^{min}\le Q_i\le b_i Q_i^{max}(\xi)$, $b_i\dot m_i^{min}\le\dot m_i\le b_i\dot m_i^{max}$. Enforce actual flow/head, temperatures, power, speed, capacity and availability jointly. Specify passive transfer, bypass, standby or isolated off states separately—fan-off is not necessarily zero cooling. Never divide by zero flow, zero duty, zero COP or zero makeup concentration; undefined ratios are reporting nulls, not physics. Preserve states across mode changes; account for any reset/mixing energy and mass.

### 3.4 Four reusable operators (choose one per physical inventory)

**A. Algebraic (no retained inventory).** $r_k=f_i(\xi_k,u_k;\theta_i)$ on a calibrated/rated domain. When negligible accumulation is justified, $Q_{out}=Q_{in}+H-L^Q$. A capacity inequality alone is not a transfer law.

**B. Thermal inventory (default when heat buffering matters).**

$$
S_{k+1}=S_k+\Delta t(Q_{in,k}-Q_{out,k}+H_k-L_k^Q),\quad S=C(T-T_{ref}).
\tag{4}
$$

Use actual equipment-controlled $Q_{out}$ and constrain temperature/energy. For a fixed-volume well-mixed node $C\dot T=G(T_{in}-T)+H-L^Q$, $G=\dot m c_p$ (or other physically defined conductance), held equilibrium $T^*=T_{in}+(H-L^Q)/G$, $\tau=C/G$. With $a=e^{-\Delta t/\tau}$ and $b=(\tau/\Delta t)(1-a)$:

$$
T_{k+1}=aT_k+(1-a)T^*,\qquad \bar T_k=bT_k+(1-b)T^*.
\tag{5}
$$

For $G=0$ integrate the remaining net heat directly. Variable volume uses actual mass/enthalpy, not a fixed $C$ equation. In a coupled network use consistent numerical port fluxes, or integrate the coupled states; independent exact held-input updates are not generally exact for mutually evolving temperatures.

**C. First-order response (passive propagation or actuator).** $\tau\dot r+r=Kv$ has (5) with $T^*=Kv$ and $T$ replaced by $r$. Distinguish $r_{k+1}$ from $\bar r_k$. For a passive heat-rate lag, constant $\tau$, unit gain, define pending energy $S=\tau r$; $\dot S=v-r$. For changing flow/time constant use **inventory** rather than output as state:

$$
\dot S=v-S/\tau(t),\quad
S_{k+1}=a_kS_k+(1-a_k)\tau_k v_k,\quad
\bar r_k=v_k-(S_{k+1}-S_k)/\Delta t.
\tag{6}
$$

This is exact for held $v_k,\tau_k>0$. At no release ($\tau=\infty$), store input and set outflow zero. Changing $\tau$ changes the instantaneous rate $S/\tau$, not stored energy. Do not reset it when switching or use $S=\tau r$ with the ordinary variable-$\tau$ output lag (spurious $r\dot\tau$). Any nonunit heat gain needs a real alternate path/loss. An actuator lag in speed/position does not itself store heat.

**D. Transport (delay or distributed response).** For a lossless filled pipe at constant flow, $d=V_p/\dot V$, $h_{out}(t)=h_{in}(t-d)$. With held inlet referenced flux $q_k$, $d/\Delta t=n+\alpha$, $n=\lfloor d/\Delta t\rfloor$, $0\le\alpha<1$:

$$
\boxed{\bar q_{out,k}=(1-\alpha)q_{k-n}+\alpha q_{k-n-1}}.\tag{7}
$$

The corresponding transit inventory is $S_p(t)=\int_{t-d}^t q_{in}(s)ds$; initialize it from the same prehistory and update by (4). The boundary outlet is a delayed instantaneous sample, not (7). A 7.5-minute delay on a 5-minute grid gives $0.5q_{k-1}+0.5q_{k-2}$; on 30 minutes, $0.75q_k+0.25q_{k-1}$. No physical coefficient has changed. For a variable-flow filled pipe, find $d(t)$ from $\int_{t-d(t)}^t\dot V(s)ds=V_p$ and use **current** mass flow times delayed enthalpy. At zero flow no advective flux; retain fluid history. Use conservative parcels for forward simulation, mixed fixed-volume cells for optimization (§A.6). Never delay the past enthalpy *flux* unchanged through a variable-flow pipe.

For distributed passive transfer, $\bar r_k=\sum_{j=0}^J w_j v_{k-j}$ with nonnegative, fixed normalized weights, when justified by a finite response kernel. The exact pending energy at the interval boundary for this discrete kernel is

$$
S_k=\Delta t\sum_{j=1}^J w_j\sum_{\ell=1}^j v_{k-\ell}.
\tag{8}
$$

Then $S_{k+1}-S_k=\Delta t(v_k-\bar r_k)$ identically. Use consistent histories and include the response tail (or a tail inventory); a fixed gain less than one is not merely delay. Exact fractional delay followed by a lag uses two held segments per interval (§A.7); passing one averaged signal between arbitrary blocks is an additional approximation. Fixed kernels do not capture control-dependent thermal removal or independently guarantee temperatures. **For controllable cooling use (4) plus physical equipment maps.** Use (6)–(8) only for a physically justified transport/response element or a fixed-policy aggregate.

## 4. IT and heat capture

### 4.1 IT power, heat and service

For active groups $j$, workload descriptor $v_j$, count $N_j$, inlet/coolant temperature $T_j$:
$$
P^{IT}=\sum_j f_j(v_j,N_j,T_j),\quad Q^{IT}_{gen}\approx P^{IT},\quad
\Delta S^{IT}/\Delta t=Q^{IT}_{gen}-Q^{IT}_{air}-Q^{IT}_{liq}-Q^{IT}_{other}.
$$

The first approximation neglects nonthermal storage/export, not thermal accumulation. With negligible server heat accumulation, partition generated heat among actual paths; pure air-cooling alone gives $Q^{IT}_{air}\approx P^{IT}$. A first proxy is $N_j[P_{idle,j}+(P_{peak,j}-P_{idle,j})g_j(v_j)]$ with $0\le g_j\le1$ on its domain. For setpoint optimization use temperature-sensitive IT power/airflow [R12] (server fan and leakage), e.g. base power plus incremental fan $P_{fan,ref}(s^3-s_{ref}^3)$ and leakage relative to the same baseline; do not double-count existing fan power. Server $\dot m_{IT}=\dot m_{ref}s$, with speed set by hardware/load/temperature and limited. Use manufacturer/telemetry maps where possible. For a retained server thermal node use $S^{IT}=C_{IT}(T_s-T_{ref})$, $Q^{IT}_{air}=G_{sa}(T_s-T_a)$ and $Q^{IT}_{liq}=G_{sl}(T_s-T_l)$ with appropriate paths. Steady heat-capture fractions sum to one across all destinations, are generally not independent controls.

**Limits:** utilization, active server capacity, inlet/component/environmental limits, available air/liquid flow and IT electrical limits. If service rate $r_k$ is controlled, maintain backlog $J_{k+1}=J_k+\Delta t(\lambda_k-r_k)\ge0$ and capacity/deadline/terminal requirements (units of work and work/s); backlog alone does not enforce individual deadlines. Do not allow reduced service to be mistaken for efficiency.

### 4.2 Aisles and room

For one ideal contained sensible zone, CRAH supply $\dot m_a,T_{sa}$, server airflow $\dot m_{IT}$, inlet $T_{in}$, exhaust $T_{ex}$ and CRAH return $T_{ra}$. Define bypass $m_b=[\dot m_a-\dot m_{IT}]_+$, recirculation $m_r=[\dot m_{IT}-\dot m_a]_+$ (both kg/s):
$$
\begin{aligned}
\dot m_{IT}T_{in}&=(\dot m_{IT}-m_r)T_{sa}+m_rT_{ex},\\
Q^{IT}_{air}&=\dot m_{IT}c_{p,a}(T_{ex}-T_{in}),\\
\dot m_a T_{ra}&=(\dot m_{IT}-m_r)T_{ex}+m_bT_{sa}.
\end{aligned}
$$

For extra leakage both $m_b,m_r\ge0$ may coexist; $m_b-m_r=\dot m_a-\dot m_{IT}$ and $\dot m_{IT}-m_r>0$ under positive heat, with actual leakage map. Add auxiliary gains at the actual stream/node. Upstream fan heat adds $P^{fan\to air}/(\dot m_a c_p)$ to coil entering temperature. Solve the inlet/IT power/airflow feedback together, not from an arbitrary inlet assumption.

A retained sensible room balance is $\Delta S^R/\Delta t=Q^{IT}_{air}+H_R-L_R^Q-Q^{CRAH}_{air}-Q^{airEco,sens}$. If slow solids matter, split air and solid states:
$$
C_a\dot T_a=Q^{IT}_{air}+H_a-L_a^Q+G_{ma}(T_m-T_a)-Q^{CRAH}_{air}-Q^{airEco,sens},\quad
C_m\dot T_m=H_m-L_m^Q-G_{ma}(T_m-T_a).
$$
These aggregate balances are not independent extra storage if the corresponding material is already represented. Couple explicit inlet/return mixing to the actual airflow/solid heat exchange; the steady mixing equations above assume no storage/other gains within that aisle boundary. Use per-zone closure or validated hotspot margins.

**Limits:** rack inlet and component temperatures, airflow, humidity/dew point where relevant, cooling availability and interior temperature extrema. No steady air closure predicts safe failure survival.

### 4.3 CRAH and sensible heat exchangers

With positive flows, no phase change and negligible exchanger accumulation:
$$
Q^{CRAH}=\dot m_a c_{p,a}(T_{a,in}-T_{a,out})=\dot m_w c_{p,w}(T_{w,out}-T_{w,in})
=\epsilon C_{min}(T_{a,in}-T_{w,in}).
$$

$C_{min}=\min(C_a^f,C_w^f)$, $C_{max}=\max(\cdot)$, $NTU=UA/C_{min}$; use appropriate geometry-specific effectiveness (Appendix A.4), or a vendor map. A flow-dependent resistance proxy is $(UA)^{-1}=R_a(\dot m_a/\dot m_{a,ref})^{-n_a}+R_{wall}+R_w(\dot m_w/\dot m_{w,ref})^{-n_w}$; determine parameters from coherent ratings. For significant storage use $\Delta S^{coil}/\Delta t=Q_{air}-Q_{water}+H-L^Q$, with each side's conductance/port closure. In dry operation force zero advective duty when either side has no flow, except separately modeled passive/storage exchange.

**Limits:** capacity, flows, temperature, pressure drop, valve authority, fan/pump limits, frost and condensation. Conservative dry-coil screen: entering water above entering-air dew point with margin; otherwise use wet-coil moisture/condensate and enthalpy balances (B.3). An attainable supply setpoint determines valve/flow; if unattainable solve saturated operation or reject the command.

### 4.4 Liquid cooling/CDU and FWS

$$
\Delta S^{LC}/\Delta t=Q^{IT}_{liq}+H_{LC}-L^Q_{LC}-Q^{CDU}.
$$
The CDU HX is two actual liquid streams, with $Q^{CDU}=\epsilon C_{min}(T_{hot,in}-T_{sink,in})$ and equal sensible port duties under negligible storage/loss. Route it to CHW, higher-temperature FWS, or dedicated rejection as installed. Residual heat remains air-side. A rear-door HX intercepts exhaust heat, not an additional independent IT heat source. Use actual coolant properties; two-phase systems require phase enthalpy or suitable maps.

**Limits:** chip/coolant inlet/outlet limits, capture efficiency, flow and pressure, CDU capacity/approach, pump power, coolant compatibility, facility-side temperature class (applicable thermal guidelines/equipment limits [R7]) and availability. Do not merge a high-temperature loop with CHW if doing so erases free-cooling feasibility.

## 5. Fluid networks and cooling production

### 5.1 Hydraulic and thermal connections

Use explicit supply and return ports even if they are algebraic. For dynamic mixed supply/return headers, $C_i\dot T_i=\sum_{in}\dot m c_p(T_{in}-T_i)+H_i-L_i^Q$ for constant filled volume and balanced flow. Use (4) for other cases; a loop's total heat balance does not determine its supply temperature. A series path has the same flow absent leakage/storage; adjacent outlet/inlet enthalpies match or connect through a retained transport inventory. For parallel branches:
$$
\dot m=\sum_j\dot m_j,\qquad \dot m h_{mix}=\sum_j\dot m_j h_j .
$$
No advective mixed temperature is defined at zero total flow. For a primary-secondary decoupler, $\dot m_b=\dot m_p-\dot m_s$, $b^+=[\dot m_b]_+,b^-=[-\dot m_b]_+$:
$$
\dot m_s T_{s,load}=(\dot m_p-b^+)T_{s,plant}+b^-T_{r,load},\quad
\dot m_p T_{r,plant}=(\dot m_s-b^-)T_{r,load}+b^+T_{s,plant}
$$
for equal $c_p$. Model actual bypass including minimum evaporator circulation where present.

Solve steady mass and pressure continuity, pump curves, pipe/HX/valve losses and reference pressure per connected network. Positive-flow proxy $\Delta p=\Delta p_0+K_h\dot V^2$ only where applicable; common parallel node pressures and pump head must permit all flows. Include appropriate hydrostatic lift for open loops; avoid counting static/DP setpoint twice. Reversal requires signed upwind fluxes, not this nonreversing proxy.

**Limits:** supply/return temperatures, volume/energy bounds, flow/head and differential pressure, pump/valve limits, fluid freeze/boil protection, topology and availability.

### 5.2 Chillers

$$
\Delta S^{ch}/\Delta t=Q^{ch}+P^{ch}-Q^{cond}-Q^{other,ch},\qquad
Q^{ch}=\dot m_{CHW} c_p(T_{evap,in}-T_{evap,out}).
$$

With negligible storage and all modeled electric work rejected at the condenser, $Q^{cond}=Q^{ch}+P^{ch}$; otherwise subtract separately assigned heat paths. Water-cooled port: $Q^{cond}=\dot m_{CW}c_p(T_{cond,out}-T_{cond,in})$. Actual map:
$$
Q^{avail}=Q^{ref}f_{cap}(T_{evap,out},T_{cond,*}),\quad PLR=Q^{ch}/Q^{avail},\quad P^{ch}=f_P(Q^{ch},T_{evap,out},T_{cond,*},b^{ch}).
$$
Restrict useful duty to $Q^{ch}\le PLR_{max}Q^{avail}$ with the source-specific definition of PLR (the synthetic reference uses $PLR_{max}=1$). Use actual-duty COP $P=Q^{ch}/COP$ only if defined on that basis. EnergyPlus Electric:EIR and ReformulatedEIR use different condenser-temperature/PLR conventions; a common EIR map scales available capacity by reference EIR, temperature and PLR modifiers, then applies the source's cycling/unloading conventions [R1, R8]. Import the whole coherent map; reconcile any library false-load convention with the external first law, not an extra arbitrary condenser heat term. Parallel identical units with equal share: $P^{plant}=N f_P(Q^{ch}/N,\ldots)$; do not divide by zero at off. Leaving-condenser maps are coupled implicitly with the condenser port balance. Direct air-cooled chillers use their air-temperature map and no CW path.

**Limits:** derated capacity, continuous minimum PLR or modeled cycling/unloading, operating lift, entering/leaving temperatures, flows, electric input, staging/start and minimum run/off constraints, head pressure/freeze protection. Standby/false load depend on actual mode.

### 5.3 Water-side economizer (WSE)

$$
Q^{eco}=\dot m_h c_{p,h}(T_{h,in}-T_{h,out})=\dot m_c c_{p,c}(T_{c,out}-T_{c,in})=\epsilon C_{min}(T_{h,in}-T_{c,in})
$$
for a lossless quasi-steady two-stream HX. If directly connected rejection cools load water, use actual ports without a fictitious HX. An integrated series WSE precools return, then chiller trims:
$$
T_{mid}=T_{return}-Q^{eco}/(\dot m_{CHW}c_p),\quad T_{supply}=T_{mid}-Q^{ch}/(\dot m_{CHW}c_p).
$$
Parallel paths instead use separate flows and mixed supply enthalpy. Shared rejection-loop WSE and condenser must obey their own series temperatures or parallel split/head constraints. Nonintegrated modes impose exclusivity on the relevant unit [R3, R4, R10]. Screen only: $T_{eco,min}\approx T_{sink}+A_{total}$ with $T_{sink}=T_{db}$ dry or $T_{wb}$ conventional wet and realistic combined approaches; for a series path without overcooling,
$$
0\le Q^{eco}\le\min(Q^{eco,max},\dot m_h c_p[T_{return}-\max(T_{set},T_{eco,min})]_+).
$$
Not a substitute for the coupled HX/rejection and flow equations.

**Limits:** shared capacity/flow, HX UA and pressure loss, driving force, supply temperature, minimum chiller inlet/lift and actual valves/bypass, ambient/freeze limits. WSE has no compressor work for its delivered duty, but pumps/fans may increase.

### 5.4 Air-side economizer (ASE)

For balanced direct outdoor/relief dry-air mass flows $\dot m_{oa}$, use $Q^{airEco}=\dot m_{oa}(h_{exhaust}-h_{oa,eff})$ with compatible moist-air inventory, or the sensible-only counterpart $\dot m_{oa}c_p(T_{exhaust}-T_{oa,eff})$ with separate humidity balance (B.2). Mix outdoor and recirculated streams by dry-air mass-weighted moist enthalpy and humidity ratio; the trim coil sees the actual mixture. Account for conditioning/filtration, humidification, condensation and fan power. Indirect ASE uses separate air streams and an HX/evaporative model; do not import outside air into the room. Avoid counting the same air-side removal and CHW duty.

**Limits:** flow, supply/inlet temperature, humidity/dew point, contamination/filtration, pressure, frost/lockout and exclusive/integrated control.

## 6. Heat rejection and water

### 6.1 Dry cooler

$$
Q^{dry}=\dot m_fc_{p,f}(T_{f,in}-T_{f,out})
=\epsilon_d C_{min}(T_{f,in}-T_{db,in})
$$
for quasi-steady sensible HX with positive flow, actual flows/UA and suitable geometry. Air rise satisfies $\dot m_a c_{p,a}(T_{a,out}-T_{db,in})=Q^{dry}$ excluding separately allocated fan heat. Use vendor map and actual entering air temperature. No normal process water [R2]. If storage matters, $\Delta S^{dry}/\Delta t=Q^{dry,in}-Q^{dry,amb}+H-L^Q$ with separate loop/ambient duties.

**Limits:** temperature driving force and approach (passive positive cooling cannot cool below entering air dry bulb), fan/flow/pressure/thermal capacity, valid map range, freeze protection/glycol and off natural convection.

### 6.2 Wet tower / closed-circuit evaporative cooler

Open tower performance:
$$
T_{w,out}=T_{wb,in}+A_w(T_{wb,in},T_{w,in}-T_{w,out},\dot m_w,\dot m_{da};\theta),\quad
Q^{wet}=\dot m_wc_{p,w}(T_{w,in}-T_{w,out})
$$
with nearly equal process port flows. Approach is a map, not an arbitrary fixed decision; an effectiveness/Merkel or coherent rated map supplies outlet/duty, airflow and fan power. For unequal process flows use actual enthalpy fluxes. Closed-circuit evaporative coolers use process-fluid port duty through a coil and a separate spray inventory. Retain basin/coil thermal storage if material, but not twice with CW storage. Fan-off free convection, min speed/cycling, staging/bypass, max-speed saturation and freeze mode require actual maps.

**Limits:** positive finite driving potential in valid map domain, flow, fan/spray power, water availability, leaving temperature/approach, level/quality and freeze protection; capacity alone insufficient. Saturated-exit air is not an implication of Merkel [R2, R13, R14].

### 6.3 Evaporation: distinguish liquid duty from air enthalpy

A tower-and-basin CV has process inlet-minus-outlet enthalpy flux $Q^{wet}$ (or process-coil heat), allocated internal heat $H_t$ and net outdoor moist-air enthalpy gain $Q_a=\dot m_{da}(h_{out}-h_{in})$. With balanced dry air:
$$
\Delta U_t/\Delta t=Q^{wet}+H_t-L_t^Q-Q_a
+\rho_w[M h_l(T_M)-B h_l(T_B)-D h_l(T_D)-L h_l(T_L)],
\quad E=\dot m_{da}(\omega_{out}-\omega_{in})/\rho_w.
\tag{9}
$$
Use a consistent reference for all water/vapor enthalpies. Evaporation is already carried in moist-air enthalpy, not another subtractive energy term. If the tower/basin is included in CW inventory, (9) is the external boundary relation; otherwise include separate tower storage and process transfer. The reduced open-tower reference assumes equal circulating inlet/outlet flow with makeup replacing evaporation and discharge over the tower CV. 

For water estimation, pair actual finite-airflow thermal map with a validated outlet humidity model. Illustrative near-saturation closure: $h_{out}=h(T_{out},\omega_{sat}(T_{out},p))$, $\omega_{out}=\omega_{sat}(T_{out},p)$; solve (9) jointly with level and makeup. Check nonnegative evaporation, plausible exit, airflow and interior Merkel driving potential if using that family. At low load, fog or unsaturated exit use a validated alternative. The [reference case](reference_case.md) implements one synthetic coupled proxy, not a full Merkel/Poppe model. A simpler screening proxy $E\approx f_LQ^{wet}/(\rho_w h_{fg})$ requires calibrated effective latent ratio $f_L$, negligible extra thermal terms and known domain; it can exceed one if ambient sensible heat supplies evaporation. Do not infer evaporation from IT power or total dry+wet rejection. At no process load, separately represent wind/basin evaporation or off-cycle wetting if relevant.

### 6.4 Makeup, level, blowdown and chemistry

For each chemically communicating open inventory (entire circulating volume, not merely basin; exclude closed process fluid):
$$
V_{k+1}=V_k+\Delta t(M_k-E_k-B_k-D_k-L_k),\qquad
Z_{k+1}=Z_k+\Delta t(\overline{c_M M}-\overline{c F_{liq}}+R_Z),
\tag{10}
$$
where $c=Z/V$, $F_{liq}=B+D+L$, $R_Z$ net added/removed constituent mass [kg/s]. Nonvolatile conservative tracer: $R_Z=0$; evaporation carries no tracer; other losses assumed at circulating concentration. Add rain/reuse/specific outlet concentrations or reactions explicitly. Level control allows $V$ fixed and $M=E+F_{liq}$; basin level may need separate volume bounds. **Fixed volume does not imply fixed concentration.** For held flows and makeup quality, exact:
$$
\boxed{c_{k+1}=a_c c_k+(1-a_c)c_M M/F_{liq},\quad a_c=e^{-F_{liq}\Delta t/V}}\tag{11}
$$
when $F_{liq}>0$. At zero liquid loss, $c_{k+1}=c_k+\Delta t c_M M/V$. Evaluate the limit stably; endpoints suffice for this scalar monotone held segment. For variable $V$ integrate mass and solute jointly, maintain positivity and level. A change in source quality changes concentration forcing; CoC $=c/c_M$ only when $c_M>0$.

For **both** steady level and steady conservative solute with constant makeup quality:
$$
F_{liq}=E/(CoC-1),\quad M=E\,CoC/(CoC-1),\quad B=E/(CoC-1)-D-L.
$$
Requires $CoC>1$ and nonnegative blowdown. Maximum allowed cycles is not necessarily the achieved value. Use dynamic chemistry for scheduling or variable/intermittent operation. At constant positive liquid loss, the held steady concentration is $c_{\infty}=c_M M/F_{liq}$; if it and the initial concentration are below the cap, fixed blowdown need not cause a violation. If above, the cap may be crossed depending on the initial state and time constant. A sampled blowdown policy can use forecast evaporation and measured tracer; clip to physical limits and check realized concentration. Drift $D=d_{drift}\dot V_{circ}$ uses actual open/spray circulation and equipment rating. With upstream water treatment recovery $r$, raw withdrawal $M/r$, reject $M/r-M$; use treated concentration. Conductivity can proxy chemistry but scaling/corrosion/biological limits require actual treatment requirements [R5].

**Limits:** volume/basin level, nonnegative solute, $0\le Z\le c_{max}V$, makeup and blowdown flow, source/discharge allocation and chemistry/temperature limits including any within-step extrema.

### 6.5 Adiabatic precooling

An upstream evaporative pad reduces dry-coil entering-air temperature: $T_{pre}=T_{db}-\eta_{sat}(T_{db}-T_{wb})$, $0\le\eta_{sat}\le1$. Approximate adiabatic moist enthalpy constant only if liquid enthalpy/heat gains negligible; infer humidity from compatible psychrometrics, $E_{pre}=\dot m_{da}(\omega_{pre}-\omega_{amb})/\rho_w$. Dry coil uses $T_{pre}$; pad water is not the fraction of full dry-coil heat. Once-through makeup equals evaporation plus drain/drift/other losses; recirculating pads have own (10). Direct wetting of coil requires coupled map.

**Limits:** water/airflow, pad effectiveness, humidification/saturation, freeze lockout, pump/fan capacity, wetting policy/flush. A single adiabatic coil is not two independent heat-rejection paths.

### 6.6 Simultaneous dry/wet rejection

For genuine parallel simultaneously available branches:
$$
Q^{rej}=Q^{dry}+Q^{wet},\quad \alpha_{dry}=Q^{dry}/Q^{rej}\quad(Q^{rej}>0).
$$
Use duties as variables, not products of independent percentages. Heat fraction differs from flow fraction. Enforce branch temperatures, flows, head, shared pumps/airflows and maps. Series branches use the same flow and sequential temperature drops; coupled hybrid equipment uses a joint map. Exclusive single machines require a mode choice; a wet tower's latent/sensible processes are not independently controllable dry/wet branches.

| Configuration | Model |
|---|---|
| Separate parallel dry cooler and wet tower | Two maps, shared constraints and mixed outlet; distinct water circuit state for wet only |
| Series cooler/tower | Intermediate temperature, same process flow |
| Hybrid tower with shared air/fan or spray coil | Coupled rated map and shared limits |
| Independent staged modules | Per-mode/unit maps; concurrent if physically supported |
| Exclusive dry/wet machine | Binary modes or justified within-step switching |
| Adiabatic dry cooler | Precooler + one dry HX, water balance |

Same thermal conservation structure; different driving forces, performance, water and possibly physical time constants. Retain separate physical branch states only where their inventories/dynamic effects are significant; a common thermal state is valid only for an actual well-represented shared inventory and compatible port closures.

## 7. Electricity, controls, storage and outputs

### 7.1 Electricity and heat destinations

Baseline electric load:
$$
P^{facility}=P^{IT}+P^{ch}+\sum_iP_i^{fan}+\sum_iP_i^{pump}+P^{aux}+P^{dist,loss}.
$$
Define IT meter downstream of UPS/PDU, including actual server fans. Record all backed loads and actual distribution boundaries; for each device $P^{in}=P^{out}+P^{loss}$, e.g. on-mode loss map $P^{loss}=a_0+a_1P^{out}+a_2(P^{out})^2$ or vendor efficiency $P^{out}(1/\eta-1)$ at loaded operation. Off/eco modes separate. For each dissipative power not already assigned (IT and chiller work excluded here), allocate $H_j=\sum_i\gamma_{ij}P_i$, $\sum_j\gamma_{ij}+\gamma_{i,ext}=1$. Include electrical/mechanical room cooling if heat is indoors. Store/export separately when relevant; do not double count mechanical work and its dissipation.

**Limits:** real/apparent load and power factor as needed, grid and distribution ratings, UPS modes and reserve, redundancy and standby. Do not infer rated load equals actual consumption.

### 7.2 Fans and pumps

$$
P^{elec}=\dot V\Delta p/\eta_{total}
$$
or vendor electrical input map; for similar fan/pump conditions $\dot V\propto s$, $\Delta p\propto s^2$, shaft power $\propto s^3$. Electric cubic proxy requires suitable efficiency and system curve. Fixed-flow/head or DP-controlled proxy may be $P=\dot V(\Delta p_0+K_h\dot V^2)/\eta$ on its range. Fluid mechanical power dissipates along the path; assign external motor/drive losses separately. Include water-treatment/controls/other auxiliaries at actual schedule.

**Limits:** feasible pump/fan head-flow-speed envelope, efficiency, motor rating, staged equipment, pressure losses, minimum flow and dead-head/standby behavior.

### 7.3 Local control and operating modes

Simulation prescribes a policy $u_k=\pi(x_k,w_k)$ or commands; optimization respects the actual supervisory interface. If target attainable, solve target equality and actuator map; otherwise clamp actuator at the relevant physical bound and compute attained target. An upper-bound capacity map depending on attained temperature must be solved implicitly. The setpoint-attaining regression rejects unsupported commands. The positive-flow F1 extension solves upper CRAH/evaporator and fan limits and installed bypass/overcool branches where the maps admit a solution. Tracking deviation is not necessarily a safety violation. Without CHW accumulation, evaporator capacity smaller than cooling load at commanded supply cannot close (2) at those setpoints. A different steady equilibrium may exist. Retain physical CHW/room states to study transients and stop outside map validity. Off/cycling/free-convection and failure branches require their own power, thermal and water maps, not extrapolation or a fabricated zero-duty state. An actuator state can use (5) with commanded speed as forcing.

For binary $b_k$ use $b_k-b_{k-1}=v_k^{start}-v_k^{stop}$, with binary start/stop, sum at most one. Minimum on/off interval counts $L=\lceil t_{min}/\Delta t\rceil$ imply rolling sums of starts $\le b_k$, stops $\le1-b_k$ over the respective trailing $L$ intervals, including prior commitments. Carry residual commitments beyond horizon; model startup losses/ramp/availability and physical sequencing. Ramp command or actual rate as specified, e.g. $|u_k-u_{k-1}|\le r_u\Delta t$. For exclusive modes $\sum_m b_{m,k}\le1$. Duty-cycle fractions represent time in separate modes, not simultaneous independent heat fractions; valid only if physical switching, minimum runtime and intra-interval state effects are respected.

### 7.4 Thermal storage (TES)

Ideal fixed-total-volume two-layer tank, fixed $T_c<T_h$ and $V_c+V_h=V_{tank}$:
$$
\begin{aligned}
S^{TES}&=\rho c_p[V_c(T_c-T_{ref})+V_h(T_h-T_{ref})],\\
Q^{charge}&=\rho c_p\dot V_{charge}(T_h-T_c),\quad Q^{discharge}=\rho c_p\dot V_{discharge}(T_h-T_c),\\
\Delta S^{TES}/\Delta t&=Q^{discharge}-Q^{charge}+H_{amb},\\
\Delta V_c/\Delta t&=\dot V_{charge}-\dot V_{discharge}-H_{amb}/[\rho c_p(T_h-T_c)].
\end{aligned}
$$
Last line assumes ambient gain degraded ideal cold volume at fixed layer temperatures. If layer temperatures change or available cold volume is exhausted, this closure fails; use actual layer inventories and heat transfer. Charge adds production duty, discharge supplies load; signs opposite in connected CVs. Mixing destroys temperature quality, not energy. Ice/TES of other types use phase enthalpy or appropriate calibrated maps.

**Limits:** $0\le V_c\le V_{tank}$, actual cold reserve and discharge temperature, charging/discharging flow, installed topology, prevent impossible simultaneous operation and include terminal reserve. Do not credit passive transit as dispatchable storage.

### 7.5 Battery/UPS storage, backup and generation

For bus-side powers and efficiencies:
$$
S^{bat}_{k+1}=S^{bat}_k+\Delta t(\eta_cP^{charge}-P^{discharge}/\eta_d-P^{selfloss}),\quad
P^{grid,in}+P^{gen}+P^{discharge}=P^{facility}+P^{charge}+P^{grid,out}.
$$
Battery and converter dissipation has real heat destinations; count it once. Generator fuel/heat/export if in declared boundary. Enforce SOC/energy, charging/discharging and inverter power, protected backup reserve, grid and transfer/availability constraints; exclude simultaneous operation where required. Define PUE electrical accounting explicitly when storage/generation crosses reporting boundaries.

### 7.6 Resource outputs

$$
\mathcal E^{facility}=\sum_k\Delta tP_k^{facility},\quad W^{withdrawal}=\sum_k\Delta t M^{site}_k,\quad W^{evap}=\sum_k\Delta t\sum_i E_{i,k}.
$$
Sum external raw withdrawal once, including pretreatment, humidification, adiabatic feed, treatment and other in-scope loads; do not count reused water twice. Separately report discharge, consumptive loss with stated destinations, and inventory change. Blowdown is not automatically consumptive. J to kWh divide by $3.6\times10^6$; m³ to L multiply by 1000. For nonzero IT energy,
$$
PUE=\mathcal E^{facility}/\mathcal E^{IT},\qquad WUE_{withdrawal}=W^{withdrawal}[L]/\mathcal E^{IT}[kWh].
$$
Ratios of integrated quantities, not average interval ratios; neither a smaller PUE nor a smaller WUE alone proves a smaller resource footprint or more useful work. Report evaporation and consumption intensity separately, the latter using explicitly defined ultimate water destinations and return flows; the custom withdrawal WUE is not automatically ISO WUE. If relevant, derive water per unit of delivered service, source-specific freshwater withdrawal, useful heat export at required supply temperature, and upstream electricity-related water/carbon from a declared location/time/intensity convention. Scarcity-weighted impacts are not physical volumes. Use actual utility peak window and separately report site versus upstream water/carbon, with consistent intensity units and boundaries [R9].

## 8. Integrated plant and technology choices

Production (chiller vs economizer) and terminal rejection (dry vs wet) are distinct. For compatible shared loops, quasi-steady equations (2) imply
$$
Q^{cool}=Q^{ch}+Q^{eco}=Q^{CRAH}+H_{CHW}-L^Q_{CHW},\quad
Q^{dry}+Q^{wet}=Q^{cool}+P^{ch\to CW}+H_{CW}-L^Q_{CW}.
$$
With storage use (2), not these equalities. Define economizer fraction $\beta_{eco}=Q^{eco}/Q^{cool}$ for positive production and dry fraction as §6.6; they are derived from feasible duties, not four independent fractions of IT load. The chiller adds work and its operating conditions depend on shared rejection, so the two fraction choices are coupled.

| Installed option | Valid representation |
|---|---|
| Air-cooled chiller; dry cooler with water-cooled chiller | First rejects directly to air; second has CW process loop |
| Chiller + wet tower | CW and tower water/quality |
| Dry WSE/direct dry cooling | Dry-bulb and complete HX/coil approach/flows |
| Wet WSE | Wet-bulb and tower/HX water and capacity |
| Integrated WSE plus chiller (dry or wet) | Series precool/trim or parallel branch mixing, shared rejection/hydraulics |
| Nonintegrated WSE | Exclusive modes for relevant circuits/units |
| Packaged free-cooling refrigeration/hybrid equipment | Vendor mode-specific joint map, not independent arbitrary duties |
| Integrated ASE/mechanical | Air mixing and moisture + trim coil; ASE bypasses CW |

For independent loops, separate port temperatures, balances and physically needed states. The same abstract variable types and dynamics operators apply; switching topology changes the residuals, constraints and active states, not conservation. A one-state aggregate is defensible only if it preserves feasible port temperatures, stored energy and distinct water effects for the problem. See [reference case](reference_case.md) for a fully specified initial water-cooled example.

## 9. Using the specification

### 9.1 Data and first proxy

| Quantity | Obtain without fitting where possible | What remains uncertain |
|---|---|---|
| Physics/properties | Standard laws and fluid/psychrometric correlations | Correct fluid, state and property range |
| Ratings, capacity, power, flow limits | Vendor selections and coherent library maps | Installed equipment, fouling, staging and validity domains |
| HX UA, hydraulics | Multiple ratings; drawings and pipe/valve data | Flow dependence, effective resistance |
| Physical thermal mass/delay | Material mass/properties, geometry, $V_p/\dot V$, $C/G$ | Effective coupled mass, bypass/mixing, control response |
| Lag/discrete coefficients | Calculated from physical time constants and decision grid | Physical response may be multistate |
| Water/solute | Open volume, drift rating, quality and treatment policy | Actual operating policy and site-specific losses |
| $w$ and $u$ | Workload/weather/price datasets and control design | Future forecasts; permitted actions |
| Initial $x$ | Measurements, actual prehistory, or stated warm-up | Literature cannot identify current state |

No universal percentage is defensible. A representative plant may be specified without estimation, using coherent choices and explicit uncertainty. A site-accurate model requires site evidence. Derive the reduction parameters from physics/design first; use measurements to identify only material unknowns (e.g. effective solid mass, air leakage, UA degradation), test identifiability and sensitivity. No independent tuning of time-delay weights solely to fit the decision grid.

### 9.2 Simulation and estimation

Specify topology, every active component/port equation and domain, initial states and delay histories, weather/workload/quality, control policies, initial modes/commitments, and numerical solver. At each interval solve (3), update states and report resources, residuals and feasibility. Inactive states keep their physical values. Initialize algebraic variables consistently; remove redundant constraints and identify any ambiguous roots. If a root is not found distinguish numerical failure from proven infeasibility. For state estimation use matching measurement timing (boundary or interval-average) and constrained least squares, e.g.
$$
\min_{x_0,\theta_{unknown},x,z}\sum_k\|y_k^{meas}-H^{meas}_k\|_{R^{-1}}^2+\|\theta-\theta_0\|_{W_\theta}^2+\|x_0-\hat x_0\|_{W_0}^2
$$
subject to the original model, admissible bounds and explicit process-noise paths if needed. Separate calibration and validation data. Aggregate meter response alone may not distinguish separate delay, thermal mass and controller lag.

### 9.3 Optimization interface

Choose $u,z,x$ over $k=0,\ldots,N-1$, including modes as required:
$$
\begin{aligned}
\min\quad &\sum_k\Delta t(c^e_kP^{grid,in}_k+c^w_kM^{site}_k+c^d_kB^{site}_k)+J_{peak}+J_{switch}+J_{terminal}\\
\text{s.t.}\quad &R_{\Delta t}(x_k,x_{k+1},z_k,u_k,w_k;\theta,\mathcal G)=0,\\
&(x_k,x_{k+1},z_k,u_k)\in\mathcal F_k,\quad x_0=\hat x_0,\quad x_N\in\mathcal X_f\ \text{if imposed}.
\end{aligned}
$$
Prices in currency/J or currency/m³; billed discharge $B^{site}$ only if applicable. Include all service, capacity and environmental constraints and tariff-specific rules. Explicitly report any permitted slack or curtailed service. Account for residual heat/transit, tank/battery reserves, solute/water and workload obligations at horizon end; periodic state/history only for genuinely repeating periods. Otherwise terminal limits/value must avoid misleading savings from postponed obligations. Actual first steps must be feasible under forecast uncertainty.

**First tractable formulation:** solve F1 operating points for each weather/load/state-relevant regime and physical command combination. Use finite feasible points per mode, coupled output tuples (duties, power, water, ports, attained controls). Discrete selection is the safest initial approximation for the sampled steady-state plant, not a guarantee for unmodeled states/weather. For a validated local PWL relaxation choose one cell $b_{mc,k}$, vertex weights $\lambda_{mcj,k}\ge0$:
$$
\sum_{mc}b_{mc,k}=1,\quad \sum_j\lambda_{mcj,k}=b_{mc,k},\quad v_k=\sum_{mcj}\lambda_{mcj,k}v_{mcj,k}.
$$
Use joint tuples from identical operating points; no independent favorable power/water epigraphs. Interpolation can yield infeasible physical points even with feasible vertices. If dynamic states affect the maps, index envelopes by those states with consistent coupling or keep exact equations. For composition with storage, distinguish production and load duty. Enforce shared modes, temperature margins and true state balances. For a fixed-water-volume catalog in which each chosen point fixes $M_j,F_j,c_M$ over the interval, **retain exact chemistry in a MILP without approximating concentration products**. Define $a_{kj}=\exp(-F_{kj}\Delta t/V)$, $\beta_{kj}=c_{M,k}M_{kj}\Delta t\,\phi(F_{kj}\Delta t/V)/V$, where $\phi(s)=(1-e^{-s})/s$, $\phi(0)=1$; let $\delta_{kj}$ select exactly one point. With bounded $c_k\in[c_{min},c_{max}]$ and disaggregated variables $\chi_{kj}$:
$$
\sum_j\delta_{kj}=1,\quad c_{min}\delta_{kj}\le\chi_{kj}\le c_{max}\delta_{kj},\quad
c_k=\sum_j\chi_{kj},\quad c_{k+1}=\sum_j(a_{kj}\chi_{kj}+\beta_{kj}\delta_{kj}).
$$
The selected $\chi_{kj}$ equals $c_k$ and the others are zero, so the linear formulation is exact for held catalog flows, conservative tracer and constant volume. An optional smaller factorized catalog separates blowdown only if evaporation is independent of that choice and liquid loss is independent of thermal choice (or grouped under fixed valid conditions); see the [implementation plan](implementation_plan.md). In Eq. (9), changing blowdown can affect heat and evaporation via liquid enthalpy and fan control. Dropping that coupling is an approximation, not exact simply because drift is fixed. Do not interpolate these coefficients to represent arbitrary continuously varying flow. With continuous flows, scheduling may use a validated conservative solute upper bound with valid intra-interval lower $c^L_k$, $Z^{upper}_{k+1}=Z^{upper}_k+\Delta t(c_M M-c^L_kF_{liq})$ for exact held inflows, initialized above true mass, or bounded partitions/McCormick with replay. A provisional concentration or relaxed product is not a safety certificate. See [implementation plan](implementation_plan.md) for staged work.

### 9.4 Verification gate before use

1. Check conservation independently at each connected boundary and overall; include initial/final states and all resource streams.
2. Check actual equation residual, units and domain, existence/ambiguity, initial conditions, positive flow/zero cases, and mode transitions.
3. Separate numerical grid consistency (identical forcing and commands), model reduction error (dynamic versus algebraic variant) and decision-policy resolution (different allowed command updates with the same physical disturbance trajectory). Test fractional transport, stagnation, changing flows, temperature peaks and chemistry. A constant-input exact chemistry semigroup test alone is not a thermal transient study.
4. Evaluate energy, water, peak and temperature errors relative to intended tolerances; use held-out facility data or trusted detailed simulation before site prediction.
5. Replay an optimization candidate with original equipment/controls, states, weather and limits; reject/refine infeasible or materially inaccurate schedules.

A tiny numerical balance residual checks implemented equations, not predictive accuracy. Set quantitative tolerances by application and constraint margins; do not claim universal accuracy. The repository contains operator tests, synthetic normal-plant and positive-flow coupled thermal replay checks (including a load/setpoint/weather step), and a restricted finite-catalog optimization with nonlinear replay. It does not establish a full hybrid plant, site validation or globally optimal continuous control.

## Appendix A — Physical laws and specialized dynamics

### A.1 Control-volume energy, mass and species laws

For a fixed control volume, the general first-law energy rate (neglecting nuclear/chemical sources unless included) is

$$
 \frac{dE_{CV}}{dt}=\dot Q_{in}-\dot W_{out}
 +\sum_{in}\dot m(h+v^2/2+gz)-\sum_{out}\dot m(h+v^2/2+gz).
$$

$E_{CV}$ contains internal, kinetic and potential energy; $\dot W_{out}$ is net work out (electrical/mechanical input is negative work out); enthalpy includes flow work. For most building thermal inventories, changes in kinetic/potential energy are negligible relative to thermal terms, and we track internal energy $U$. Mechanical work that becomes heat remains accounted for at the appropriate destination. For a closed lump of fixed mass and approximately constant specific heat, $dU\approx mc\,dT$; in liquid sensible models use $c_p\approx c_v$ and negligible pressure contribution. In a compressible or phase-changing inventory, use the relevant property relation, not constant $mc_p$ by default.

Mass conservation is $\dot m_{CV}=\sum_{in}\dot m-\sum_{out}\dot m$. For a constituent mass $Z$ with mass fraction $X$, $\dot Z=\sum_{in}\dot m X-\sum_{out}\dot m X+R_Z$. For constant-density water and concentration $c$ per volume, the species flux is $c\dot V$. The first law and mass/species conservation hold during transients, at steady state and at any observation resolution.

Integrating these laws over an interval gives the discrete inventory differences in the main specification exactly in terms of true interval averages. The constitutive laws and numerical approximation to those averages, not the conservation identity, cause reduced-model error.

### A.2 Steady, quasi-steady, statistical and averaged assumptions

| Assumption | Physical meaning | Consequence in model |
|---|---|---|
| Steady state | State derivative zero | Input and output flows balance at every instant |
| Quasi-steady component | Accumulation small compared with relevant transfer | Algebraic balance at changing operating point |
| Time-averaged negligible accumulation | Small net state change over selected interval | Approximately equal integrated flows, not necessarily instantaneous flows |
| Statistical stationarity | Distribution/moments do not change in time | May support probabilistic aggregation; does not imply zero sample-wise accumulation |
| Transient | State change materially affects output/feasibility | Retain inventory, delay, or appropriate dynamic state |
| Definition/identity | No temporal equilibrium required | E.g., interval averaging, CoC ratio and energy conservation |

A steady operating-point performance map can be used in a time-varying dynamic model when the underlying equipment responds sufficiently fast relative to its changing conditions. Stationarity is neither required for exact interval averaging nor a substitute for energy conservation. For a stationary stored energy with finite mean, expected net accumulation may vanish; individual intervals can still accumulate heat. An hourly model is not inherently a steady-state model.

### A.3 Enthalpy transport, heat transfer and storage

Physical enthalpy flux is $\dot m h$. At equal instantaneous mass flows across a component, the enthalpy difference rate is $\dot m(h_{out}-h_{in})$. For a nearly incompressible fluid without phase change and small pressure contributions, $h_{out}-h_{in}\approx c_p(T_{out}-T_{in})$; $\dot m=\rho\dot V$. This is an enthalpy transport relationship, not itself proof that heat transfer equals the enthalpy difference. The latter requires negligible accumulation and other work/heat terms within the selected control volume. Under variable flow, $\overline{\dot m\Delta T}\ne\overline{\dot m}\,\overline{\Delta T}$ in general.

For convection, a common local closure is $dQ=h_c(T_s-T_f)dA$; for conduction, Fourier's law $\mathbf q=-k_{th}\nabla T$. A thermal RC network approximates integrated transfer by $Q=G(T_i-T_j)$ and storage by $C_i\dot T_i$. Thermal resistance $R=1/G$; a single node with fixed driving conditions has $\tau=RC=C/G$. Material capacitance is a physical mass–property quantity; *effective* capacitance can differ when only part of a solid equilibrates on the relevant time scale. Multiple coupled nodes have multiple response times.

For a one-dimensional pipe with negligible axial dispersion, approximately constant density, cross-sectional area $A_p$, velocity $v_f=\dot V/A_p$, and no heat exchange, the simplified transport equation is

$$
 \frac{\partial h}{\partial t}+v_f(t)\frac{\partial h}{\partial \ell}=0.
$$

Characteristics give the plug-flow time delay in §A.6. Real pipes also have dispersion, wall storage, insulation loss and flow maldistribution. A mixed tank of volume $V$ has $\rho Vc_p\dot T=\dot m c_p(T_{in}-T)$ for constant balanced flow and no heat input; its characteristic time $V/\dot V$ equals nominal residence time but its response is exponential, **not** a pure delay. A chain of tanks can represent dispersion. Do not use a plug delay plus a full mixed volume to model the same inventory unless their combined mass/energy has been physically partitioned or justified. [R6]

### A.4 Sensible heat exchanger physics

A distributed sensible HX satisfies local heat transfer $dQ=U_{loc}\Delta T_{loc}dA$ and stream energy balances. For suitable steady conditions, the total may be expressed as $Q=UA F_{corr}\Delta T_{lm}$ with the geometry correction $F_{corr}$ and appropriate terminal temperature differences. For a counterflow exchanger with positive terminal differences $\Delta T_1,\Delta T_2$,

$$
 \Delta T_{lm}=\frac{\Delta T_1-\Delta T_2}{\ln(\Delta T_1/\Delta T_2)},
$$

with its continuous equal-difference limit. This is not valid with arbitrary terminal temperature crossing/incorrect flow arrangement. Equivalently use the effectiveness–NTU relation:

$$
 Q_{max}=C_{min}(T_{h,in}-T_{c,in}),\quad \epsilon=Q/Q_{max},\quad NTU=UA/C_{min},\quad C_r=C_{min}/C_{max}.
$$

For ideal counterflow, $\epsilon=[1-\exp(-NTU(1-C_r))]/[1-C_r\exp(-NTU(1-C_r))]$ when $C_r\ne1$; for $C_r=1$, $\epsilon=NTU/(1+NTU)$. Other configurations have different functions. With zero stream flow or zero driving difference, use the appropriate limiting/off-state equation instead of undefined ratios. A rated operating point with flows and temperatures may identify an equivalent UA under these assumptions; it does not determine its full dependence on flow or fouling. Metal/fluid thermal accumulation invalidates instantaneous equality of hot- and cold-side duties; retain an HX state where required. Wet heat exchangers and two-phase devices require different closure relations.

### A.5 Moist air and sensible/latent heat

Use moist-air enthalpy per unit dry-air mass $h_{ma}(T,\omega)$, with $\omega=m_{vapor}/m_{dry\ air}$. For an ideal moist-air proxy at moderate temperatures, with $T$ in °C and $h$ in kJ/kg dry air:

$$
 h_{ma}\approx1.006T+\omega(2501+1.86T).
$$

Use consistent property/reference conventions and air pressure for humidity, wet-bulb and saturation calculations. The full air energy flux is $\dot m_{da}h_{ma}$. Evaporative or condensing equipment also transfers water mass, so both air moisture and liquid enthalpy must be accounted for. The approximation $Q\approx\dot m_a c_{p,a}\Delta T$ is justified only for a sensible process (or where latent effects are negligible for the objective). Evaporative processes are often constrained by ambient wet-bulb temperature, but performance depends on more than a single temperature (air/water flows, approach, humidity, air recirculation and pressure). A psychrometric model or validated empirical map closes these relationships.

### A.6 Transport delays and variable-flow approximation

For a lossless constant-flow plug-flow segment of volume $V_p$,

$$
 d=V_p/\dot V,\qquad h_{out}(t)=h_{in}(t-d).
$$

At constant mass flow the same delay applies to the referenced enthalpy flux $q=\dot m(h-h_{ref})$. For a held inlet signal $q_k$, let $d/\Delta t=n+\alpha_d$, $n=\lfloor d/\Delta t\rfloor$, $0\le\alpha_d<1$. The exact average outlet is

$$
 \boxed{\bar q_{out,k}=(1-\alpha_d)q_{in,k-n}+\alpha_d q_{in,k-n-1}}.
$$

The endpoint outlet is the delayed instantaneous inlet value, not generally the average above. The history must include the pre-horizon input; a zero delay returns the current input. Repeatedly applying averaged-delay blocks to a cascade is an approximation if intermediate signals are not held. Combine pure delays in continuous time or preserve transition times when exactness is required.

The delay inventory is $S_p(t)=\int_{t-d}^t q_{in}(s)ds$ relative to the reference, with $\dot S_p=q_{in}-q_{out}$. This energy is in transit. Do not also count it in a lumped inventory representing the same volume.

For variable positive flow and a fixed filled volume,

$$
 \int_{t-d(t)}^t\dot V(s)\,ds=V_p,
 \qquad h_{out}(t)=h_{in}(t-d(t))
$$

under ideal plug flow without losses or dispersion. The instantaneous output flux is $\dot m(t)[h_{out}(t)-h_{ref}]$, **not** the past inlet flux at the past mass flow. A conservative parcel/volume-shift implementation can store fluid volumes and enthalpy, advance them by $\int\dot Vdt$, and calculate outlet enthalpy from discharged parcels. At zero flow, no advective energy exits; the fluid history remains stored. Allow heat loss during stagnation if material. Flow reversal, branching, mixing and pipe-wall storage require appropriate separate treatment.

A simple constant-flow heat-loss closure for uniform ambient $T_a$ and pipe conductance $UA_p$ is

$$
 T_{out}(t)=T_a+[T_{in}(t-d)-T_a]\exp[-UA_p/(\dot m c_p)].
$$

This neglects independent wall dynamics and assumes properties and ambient remain effectively constant during traversal. Account for the corresponding pipe heat loss and inventory; under variable operation use parcel heat exchange or a lumped pipe model rather than assuming steady inlet–outlet heat loss instantaneously.

**Variable-flow optimization:** the parcel exit index depends discontinuously on flow history. Use parcels in the forward simulator, not a decision-dependent interpolated lag index in a standard MILP/NLP. For optimization, omit immaterial segments or replace them with a conservative cascade of fixed-volume mixed cells, $C_j\dot T_j=\dot m c_p(T_{j-1}-T_j)-UA_j(T_j-T_{amb})$, with optional pipe-wall state $C_{wall,j}\dot T_{wall,j}=G_{fw}(T_j-T_{wall,j})-G_{wa}(T_{wall,j}-T_{amb})$ and opposite fluid-wall flux in the fluid balance **in place of** the direct ambient UA term for the same surface. Alternatively select validated discrete flow regimes while preserving inventory across switching. For $N$ equal cells at fixed flow the residence-time distribution has mean $d$ and variance $d^2/N$; select the order by a measured or higher-fidelity step response, not by arbitrary refinement. The cell cascade introduces dispersion. During stagnation solve wall/fluid heat exchange with zero advective flux. For a moving parcel at constant ambient and uniform distributed UA, the loss exponent is $-UA_p d/(\rho V_pc_p)$, not $-UA_p/(\dot m(t)c_p)$ for variable flow. Repeated averaged delays in a closed loop can accumulate numerical dispersion.

### A.7 First-order plus dead time

For first-order plus dead time (FOPDT), $\tau\dot r+r=Kv(t-d)$. Its exact held-input fractional-delay update can be obtained by propagating the lag over two subintervals: $v_1=v_{k-n-1}$ for duration $\ell_1=\alpha_d\Delta t$ and $v_2=v_{k-n}$ for $\ell_2=(1-\alpha_d)\Delta t$. For each segment,

$$
 r^+=e^{-\ell/\tau}r^-+(1-e^{-\ell/\tau})Kv,
$$
$$
 I_r=Kv\ell+\tau(1-e^{-\ell/\tau})(r^- -Kv).
$$

The full interval average is $(I_{r,1}+I_{r,2})/\Delta t$; omit zero-length segments. An averaged delayed input used as a held lag input is a simpler, nonexact approximation. FOPDT parameters should not be interpreted as literal independent physical volumes unless derived accordingly.

### A.8 Distributed delays and FIR

A causal, linear, time-invariant passive propagation model may be written

$$
 r(t)=\int_0^\infty h_d(s)v(t-s)ds,
$$

with impulse-response kernel $h_d$ (units 1/s for a dimensionless gain; Dirac masses permitted). For held inputs, the exact interval-average weights are

$$
 w_j=\frac{1}{\Delta t}\int_0^{\Delta t}\int_{\max(0,t+(j-1)\Delta t)}^{t+j\Delta t}h_d(s)\,ds\,dt,
 \qquad j=0,1,\ldots,
$$

using the usual measure interpretation for point masses. Equivalently $w_j=\int_0^\infty h_d(s)\max(0,1-|s/\Delta t-j|)ds$. Thus

$$
 \boxed{\bar r_k=\sum_{j=0}^\infty w_jv_{k-j}}.
$$

For lossless nonnegative heat propagation, $w_j\ge0$, $\sum_j w_j=1$. A gain less than one represents other pathways or heat loss, not storage alone. A finite truncation needs an explicit tail approximation (e.g., a remaining storage state or lumping the omitted tail into the final bin); dropping the tail loses energy. Equation (8) gives the exactly initialized pending energy for the finite discrete kernel. Normalizing truncated weights changes timing and must be validated.

For a conservative finite kernel, the pending-energy inventory at boundary $k$ can be tracked by $S_{k+1}=S_k+\Delta t(v_k-\bar r_k)$, initialized consistently with prehistory. For nonnegative referenced inputs and normalized weights, this represents heat still awaiting release; it must not be added again to other states modeling the same heat. A cascade of mixed volumes gives an alternative low-order physical kernel. With changing flow, topology or control, fixed convolution weights may cease to be valid; use state-dependent transport or piecewise models with conserved histories.

**Use restriction:** an IT-to-heat-rejection FIR or lag can be suitable for a baseline plant with fixed/known cooling policy. It does not represent independent cooling decisions or temperature safety by itself. For control optimization, make heat removal an equipment-dependent flow, explicitly bound the associated thermal inventories, and use lags only for justified transport or response.

## Appendix B — Physical-to-reduced derivations and validation register

This appendix makes the control-volume choices, approximations, and retained quantities explicit. A relation called “reduced” below is conditional, not a universally exact physical equality. The component sections give the operational bounds and performance closures; the register explains why those reduced equations follow from the physical model.

### B.1 IT electrical-to-thermal conversion

**Physical:** for IT equipment, electric input can become thermal energy, other stored energy, or exported nonthermal energy/work. At the equipment boundary,

$$
 P^{IT}=Q^{IT}_{gen}+\dot E^{nonthermal}_{stored}+P^{nonthermal}_{export},
 \qquad
 \dot U_{IT}=Q^{IT}_{gen}-Q^{IT}_{air}-Q^{IT}_{liq}-Q^{IT}_{other}.
$$

**Reduction:** $Q^{IT}_{gen}\approx P^{IT}$ assumes negligible net nonthermal storage and energy export. This is not a thermal steady-state assumption; almost all conventional computing electricity ultimately becomes heat. The separate relation $Q^{IT}_{air}\approx P^{IT}$ additionally assumes negligible server thermal accumulation and negligible other heat paths. If liquid capture is present, use the sum of air/liquid paths and an optional server state. If storage is material, retain $S^{IT}$ or a conservative passive lag with physical time constant. Do not delay electrical consumption merely because heat release is delayed.

**Abstract mapping:** $P^{IT},Q^{IT}_{gen},Q^{IT}_{air},Q^{IT}_{liq}\in z$; workload is $u$ or $w$; optional $S^{IT}\in x$; power/capture/conductance parameters in $\theta$. Electrical conversion and heat partition are distinct closures (§4.1).

### B.2 Room and air transport

**Physical:** the room control volume has incoming IT heat, auxiliary heat, building exchange, air enthalpy flows and coil heat extraction. In a lumped sensible closed-air representation, $\dot U_R=Q^{IT}_{air}+H_R-L_R^Q-Q^{CRAH}_{air}$; add ventilation removal or other streams for open air. In a spatial model, air advection and mixing depend on airflow and recirculation; equipment surfaces exchange heat with the air. Moisture has its own balance when humidification, condensation or outdoor air is material. For a well-mixed moist-air space of dry-air inventory $m_{da}$ and balanced dry-air flow, $m_{da}\dot\omega=\sum_{in}\dot m_{da,in}(\omega_{in}-\omega)+\dot m_{v,source}-\dot m_{cond}$.

**Reduction:** the normal operating default is conservative cold/hot-aisle mixing; separate air/solid states approximate spatial storage, and a single effective $C_R$ is only a validated aggregate alternative; transport delay may represent a separately accounted air path. The further equality $Q^{CRAH}_{air}\approx Q^{IT}_{air}$ assumes room heat accumulation negligible, cooling adequately tracks demand, and auxiliary/environmental/other cooling paths are negligible. It is not valid simply because the decision interval is hourly. For inlet safety, add air-distribution closure, margins or multiple zones.

**Abstract mapping:** $S^R,T_R,\omega$ (if retained) in $x$; room heat rates, representative supply/inlet temperatures and airflows in $z$; fan/setpoints in $u$; air distribution, capacitance and environmental conductance in $\theta$. (§4.2, §5.4)

### B.3 CRAH and CDU heat exchange

**Physical:** the air enthalpy flux difference is $\dot m_{da}(h_{ma,in}-h_{ma,out})$. For a wet air-side coil with condensate leaving the selected CV, a quasi-steady actual transfer to the coil is

$$
 Q_{a\to coil}=\dot m_{da}(h_{ma,in}-h_{ma,out})-\dot m_{cond}h_l(T_{cond}),
 \quad \dot m_{cond}=\dot m_{da}(\omega_{in}-\omega_{out}),
$$

assuming no other heat/work or air/water accumulation and consistent enthalpy references. If air accumulation matters, subtract its energy derivative as well and retain the moisture balance. For the combined coil metal/internal fluid volume, $\dot U_{coil}=Q_{a\to coil}-Q^{CRAH}_{water}+H_{coil}-L^Q_{coil}$, where $Q^{CRAH}_{water}$ is net water enthalpy gain. An analogous balance applies to a CDU with two liquid streams. The detailed temperature field follows conduction/convection and the stream transport equations.

**Reduction:** $Q_{air}\approx\rho_a\dot V_a c_{p,a}(T_{a,in}-T_{a,out})$ assumes sensible air cooling, representative properties and negligible air accumulation when interpreted as actual coil duty. $Q_{water}\approx\rho_w\dot V_wc_{p,w}(T_{w,out}-T_{w,in})$ is the equal-flow sensible water enthalpy difference. Equality of air and water duties assumes negligible coil metal/fluid accumulation and other terms. Use $\epsilon$–NTU or vendor maps for actual duty, not just the conservation equality. Possible physical capacitance $C_{coil}\approx m_mc_m+\rho_wV_wc_{p,w}$ requires a common effective temperature; otherwise retain separate states. Air/water residence times $V/\dot V$ differ from metal response $C_m/(G_a+G_w)$.

**Abstract mapping:** optional $S^{coil}$ in $x$; duty, flow and port temperatures in $z$; fan/pump/valve controls in $u$; geometry, UA, capacity map and volume in $\theta$. Condensate is a separate mass stream if present (§4.3 and §4.4).

### B.4 CHW, CW and transport networks

**Physical:** for each pipe, tank or loop, first-law energy balance includes net incoming enthalpy flux, heat exchange and pump work; closed-loop aggregate balance is $\dot U_\ell=\sum Q_{added}-\sum Q_{removed}+H_\ell-L_\ell^Q$. Hydraulics also obey continuity, pressure/momentum relationships and the pump characteristic. For a steady incompressible pipe segment, the Darcy–Weisbach pressure loss is $\Delta p_{loss}=(f_D L_p/D_p+\sum K_j)\rho v_f^2/2$, with pipe length $L_p$, hydraulic diameter $D_p$, Darcy friction factor $f_D$ and minor-loss coefficients $K_j$. Add elevation and acceleration terms when material; the friction factor depends on Reynolds number and relative roughness. This yields a quadratic system-curve proxy only where coefficients are approximately constant. A fluid can store heat without a dedicated storage tank. Transport is determined by velocity history and mixing, not an arbitrary fraction of current IT power.

**Reduction:** use one or more lumped inventories, with $C\approx\rho Vc_p$ plus justified coupled wall mass. Set $\sum Q_{added}\approx\sum Q_{removed}$ only when accumulation and extra net heat are negligible. For an isolated transport segment use plug flow, mixed volumes, or a calibrated conservative distributed-delay operator as described in §3. In a quasi-steady hydraulic model neglect pressure/flow inertial transients; retain static head, losses and branch coupling. This is unsuitable for water hammer or fast pressure transients. Avoid duplicating thermal mass between delay, mixed node and fitted lag.

**Abstract mapping:** loop/pipe energy and histories in $x$; fluid flow, temperature, enthalpy and pressure in $z$; pump and valve decisions in $u$; volumes, loss coefficients and transport/UA data in $\theta$. (§5.1)

### B.5 Mechanical refrigeration

**Physical:** the refrigerant evaporator absorbs heat, compressor receives work, and condenser rejects heat. For the complete chiller control volume, $\dot U_{ch}=Q^{ch}+P^{ch}-Q^{cond}-Q^{other,ch}$ with any other energy paths explicitly assigned. For a steady ideal refrigeration cycle, $Q^{cond}=Q^{ch}+W_{comp}$ when work and heat terms use the same boundary. Actual chiller electrical input may include additional motor/auxiliary losses. COP is useful evaporator duty divided by corresponding power at nonzero load/power. For an ideal refrigerator between constant absolute-temperature reservoirs, $COP_{Carnot}=T_L/(T_H-T_L)$; real finite heat transfer, pressure drops and compressor losses give lower performance for that reservoir comparison. Actual fluid supply temperatures are not identical to refrigerant saturation temperatures; Carnot COP is not a vendor power map.

**Reduction:** $Q^{cond}\approx Q^{ch}+P^{ch}$ requires negligible internal accumulation and all relevant electrical dissipation to reach that condenser. An actual-duty COP map or consistent capacity/EIR curves close power; do not assume constant COP from steady operation. At zero load use the actual off/cycling relation; no undefined division. Direct air-cooled condensers reject heat directly without a condenser-water path. Startup, heat recovery, compressor unloading, variable-speed limits and other heat destinations require additional terms/models.

**Abstract mapping:** optional $S^{ch}$ in $x$; evaporator/condenser duties, power, temperatures and COP in $z$; staging/setpoint/actuator in $u$; performance maps and capacity/temperature limits in $\theta$. (§5.2)

### B.6 Economizers

**Physical:** a water-side economizer is a heat exchanger driven by available temperature difference; it transfers heat between streams, with internal storage and losses in the general HX balance. It does not supply compressor work to move heat against the gradient. An air-side economizer uses direct ventilation or indirect HX and is governed by air mass, energy and moisture balances. The terminal heat sink can be a dry or evaporative cooler; the attainable temperature depends on the entire chain of thermal resistances/approaches and flow rates.

**Reduction:** equal load-side and sink-side economizer duties require negligible HX accumulation/losses; use effectiveness or performance maps and physical port relations. Approximate $T_{sink}+A_{total}$ screening is an additional engineering proxy, not a fundamental law or guaranteed outlet. Integrated series or parallel equipment can deliver partial mechanical/free cooling only where topology and controls permit. Nonintegrated devices require mode exclusivity. Free cooling avoids compressor power for that duty but not fans/pumps or water consumption.

**Abstract mapping:** optional HX states in $x$; $Q^{eco},Q^{airEco}$, flow and temperature in $z$; valves, mode/setpoints and outdoor-air fraction in $u$; approaches/UA, performance and connectivity in $\theta$; ambient state in $w$. (§5.3 and §5.4, §8)

### B.7 Dry heat rejection

**Physical:** process fluid transfers sensible heat to ambient air across a coil by conduction/convection; the general balance includes fluid and metal energy storage, air enthalpy gain, fan heat and environmental losses. A dry cooler rejects heat only with a suitable temperature difference unless another active cooling mechanism is present.

**Reduction:** identify fluid enthalpy loss with ambient heat gain when coil/fluid accumulation and other terms are negligible; use effectiveness/UA or vendor maps. Dry-bulb is the usual ambient temperature input, but local inlet air recirculation may change it. Normally no evaporation occurs on the process/air side. Add coil state or conservative lag if the response matters. Adiabatic precooling changes the air state before the dry HX and needs its own moisture/water balance.

**Abstract mapping:** optional $S^{dry}$ in $x$; $Q^{dry}$, port temperatures, flows and power in $z$; fan and bypass controls in $u$; curve and capacity in $\theta$; dry-bulb/weather in $w$. (§6.1, §6.5)

### B.8 Wet heat rejection and evaporation

**Physical:** a wet tower combines air–water heat and mass transfer. A local evaporation model may relate vapor mass flux to a vapor concentration/humidity driving force at the wetted interface, and local sensible heat transfer to water–air temperature difference. Coupled balances integrate these over the fill. The Merkel approximation combines sensible and latent transfer into an enthalpy-potential formulation. In a standard steady counterflow formulation, using saturated moist-air enthalpy $h_s(T_w)$ at the local water temperature and bulk air enthalpy $h_a$, a local transfer closure is

$$
 dQ=K_a\,[h_s(T_w)-h_a]dA,\qquad dQ\approx\dot m_wc_{p,w}dT_w=\dot m_{da}dh_a,
$$

with coordinate increasing from cold water/entering air to hot water/leaving air. $K_a$ is a compatible mass-transfer-based conductance per area (kg dry air/(s·m²)), and $A$ is wetted contact area. With constant water and dry-air flows, integrating gives the characteristic tower relation

$$
 \frac{K_aA}{\dot m_w}\approx\int_{T_{w,out}}^{T_{w,in}}\frac{c_{p,w}\,dT}{h_s(T)-h_a(T)},\qquad
 h_a(T)\approx h_{a,in}+\frac{\dot m_wc_{p,w}}{\dot m_{da}}(T-T_{w,out}),
$$

for constant equivalent $K_a$, positive driving potential and consistent mass/enthalpy bases. The approximation assumes a saturated interface, an appropriate near-unity Lewis-factor convention, negligible water-flow change from evaporation in the thermal calculation, and negligible fan heat in this transfer closure. More detailed models retain those effects and separately integrate water mass loss. This is a particular engineering model, not an exact general conservation law. Air outlet state may require an additional moisture/psychrometric closure. The tower first law in §6.3 explicitly accounts for moist-air enthalpy, liquid makeup/discharge and storage.

**Reduction:** the default is a jointly consistent finite-air-capacity thermal/airflow map plus the full lumped first law, moisture balance and a near-saturated outlet closure. Vendor/empirical or Merkel-type maps approximate the water-side heat-rejection relationship under their operating domain. Saturation is independently assumed, not predicted by Merkel. As a lower-fidelity alternative, $Q^{wet}\approx\rho_w E h_{fg}+Q^{sens}$ neglects tower accumulation and small auxiliary/liquid enthalpy corrections under the selected convention. $E\approx f_L Q^{wet}/(\rho_w h_{fg})$ is then a conditional latent-fraction approximation, separate from the quasi-steady assumption. Assuming $f_L=1$ neglects sensible heat; it is not implied by energy conservation. Even negative sensible rejection is possible in suitable hot-dry conditions. For better evaporation prediction, use moisture balance and psychrometric air outlet estimates, with actual fan airflow. Closed-circuit wet coolers separate process and spray water; the process loop is not itself necessarily evaporating.

**Abstract mapping:** optional tower thermal state in $x$; heat rejection, airflow, evaporation, range and approach in $z$; fan/spray commands in $u$; thermal and evaporation maps in $\theta$; air temperature/humidity in $w$. (§6.2 and §6.3)

### B.9 Water, solute and drift

**Physical:** $\dot V=M-E-B-D-L$ follows constant-density water mass conservation for the listed streams. $\frac{d}{dt}(Vc_C)=c_M M-c_C(B+D+L)+R_Z$ follows conservation of a well-mixed nonvolatile constituent with same outlet concentrations. Other inflows, concentration differences or chemical reactions must be added. These laws do not assume steady state. $CoC=c_C/c_M$ is a definition for nonzero makeup concentration. The physical concentration time depends on turnover through liquid losses, not evaporation alone.

**Reduction:** $M\approx E+B+D+L$ assumes small water inventory change (e.g., regulated level). It does **not** imply small solute inventory change. The CoC-based formulas in §6.4 require both balances quasi-steady, constant supply quality and conservative-solute assumptions. They are derived by $M=E+F_{liq}$ and $c_M M=c_C F_{liq}$, hence $M=CoC\,F_{liq}$ and $F_{liq}=E/(CoC-1)$. The resulting blowdown must be nonnegative. Drift $D=d_{drift}\dot V_{circ}$ is an empirical equipment relation, not a conservation identity or a universal constant. The true drift rate depends on eliminator design, airflow and operating conditions. If the actual level/blowdown controllers cycle inside the interval, model average actions with valid inventory dynamics rather than assume a particular instantaneous flow.

**Abstract mapping:** $V,Z$ in $x$ (or fixed $V$ and either $Z$ or equivalent $c_C$ as the single state); $M,E,B,D,L$ in $z$, $c_C=Z/V$ derived when $Z$ is the state, CoC a reporting ratio; makeup/blowdown controls in $u$ or fixed policy; supply chemistry in $w$; total communicating water volume, basin capacity, drift and water-treatment bounds in $\theta$. (§6.4)

### B.10 Fans, pumps, electrical supply and storage

**Physical:** fluid mechanical power is $\dot V\Delta p$ for incompressible flow with the relevant total pressure/head rise (pump head power $\rho g\dot V H$). Shaft/electrical power is greater by losses; compression/large density changes require the appropriate compressible-flow work model. Motor and drive energy accumulation is generally small during established operation but can be important for fast transients. The electrical bus satisfies power balance; batteries and other stored energy obey independent inventory balances. Conversion losses become heat or other accounted energy destinations.

**Reduction:** quasi-steady power curves neglect mechanical/electrical transients; affinity laws assume dynamically similar operating points and fixed geometry, and cubic electrical power additionally needs suitable efficiency/system behavior. UPS efficiency relations assume normal conversion without net battery storage at that device boundary. Constant power is an empirical operating assumption, not a steady-state law. Storage efficiency models must distinguish useful available energy from actual physical internal energy and allocate losses consistently.

**Abstract mapping:** $P_i,\dot V,\Delta p,\eta$ in $z$; speeds and stages in $u$; performance curves in $\theta$; optional actuator, battery and dedicated thermal storage states in $x$. (§7.1, §7.2, §7.4 and §7.5)

### B.11 Temporal aggregation and delay coefficients

**Physical:** any interval energy $\mathcal E=\int Pdt$ equals $\bar P\Delta t$ by definition. The same applies to integrated volume and heat transfer. A continuous process can change within every observation interval. Transport shifts enthalpy in time, and storage temporarily changes an inventory. Neither reduces total energy merely because the output is delayed.

**Reduction:** hold decisions/inputs where justified; use exact linear/lag/constant-flow fractional-delay maps under the specified assumptions. For nonlinear variables use integration or declared representative-point approximations. A unit-gain propagation kernel ensures integrated heat preservation over the complete response (including prehistory and tail); it does not independently guarantee temperature feasibility or correct physics under changing topology. Physical time constants are not chosen to match the decision interval. Under changing discretization, derive new weights; do not keep a fixed “one-hour lag” coefficient at a different sampling grid unless it is intentionally defined in physical time.

**Abstract mapping:** interval average flows in $z$, boundary states/history in $x$, physical delays/response parameters in $\theta$; $F_{\Delta t}$ and $H_{\Delta t}$ depend on decision interval. (§3, Appendix A.6–A.8, §9)

**Additional mappings.** Local feedback is not a conservation law: for a monotone actuator map, solve the target equality when the command is attainable, otherwise fix the actuator at its physical bound and solve the attained output. Commands are in $u$, actual actuator and temperatures in $z$ (or $x$ if dynamics retained), controller limits and sequence in $\theta$. For a stratified tank with two fixed layer temperatures, constant total volume, and a moving interface, differentiating the hot-energy inventory gives $\dot S^{TES}=\rho c_p(T_h-T_c)(-\dot V_c)=Q^{discharge}-Q^{charge}+H_{amb}$. This assumes ideal stratification, fixed layer temperatures and matched displacement; mixing reduces usable temperature quality, not total energy. Actual layer mass and energy states replace the volume proxy when these assumptions fail. UPS direct polynomial loss coefficients describe energized standby, load-dependent and resistive losses; all are assigned to heat destinations, with battery energy separately conserved.

### B.12 Master reduction and verification table

Set tolerances for the intended outputs and constraints. Numerical test tolerances and predictive validation targets are distinct.

| Reduction | Quantitative check before accepting | 5 min / 1 h normal-operation default |
|---|---|---|
| IT generation ≈ electrical input | Nonthermal storage/export fraction of input, boundary audit | Algebraic / algebraic |
| Server release ≈ generated heat | $\lvert \Delta S_{IT} \rvert/(Q_{ref}\Delta t)$; liquid-capture fraction and component-temperature constraints | Conditional state / algebraic if justified |
| Aisle mixing, air quasi-steady | Air turnover/forcing time; mismatch $\dot m_a/\dot m_{IT}$; inlet/hotspot error from measured or design uncertainty | Algebraic / algebraic; fast failure model separate |
| Solid mass | $C_m\Delta T_{allow}/Q_{ref}$ and coupling time $C_m/G_{ma}$ | Conditional state / conditional state for flexibility |
| Dry CRAH/CDU/WSE | Dew-point margin, UA domain, flow and port-temperature errors; internal stored-energy error | Usually algebraic / algebraic |
| Pipe transport | $d/\Delta t$, step-response timing and net stored-energy error | Conditional / normally omit if justified |
| Hydronic headers | Port temperature/flow errors, $C\Delta T/(Q_{ref}\Delta t)$ | Conditional supply/return states / algebraic supply/return |
| Chiller heat balance | Internal accumulation and power heat-allocation fractions | Algebraic / algebraic; commitments separate |
| Chiller performance | Capacity, lift, PLR, curve domain and part-load power error | Map / map |
| Economizer | Coupled driving force, approach and pressure loss; full energy/flow feasibility | Algebraic map / algebraic map |
| Dry/wet thermal duty | Outlet/approach error and fan map domain; shared resources | Algebraic or conditional state / algebraic |
| Tower evaporation | Absolute/relative makeup and evaporation error over load, wet bulb, dry bulb, air flow; moisture balance | Psychrometric closure / same |
| Water level | $\lvert \Delta V \rvert/\int Mdt$ and level margins | Fixed if controlled / same |
| Solute | $V/F_{liq}$ vs forcing time; species concentration limit; initial/final solute inventory | Dynamic / dynamic |
| Fan/pump power | Head curve and efficiency domain; relative power error | Map / map |
| UPS losses | Low-load input/output loss residual, metering audit | Map / map |
| Setpoint/attained | Closed-loop tracking error and saturation; settling time vs forcing time | Saturated policy / same |
| TES/BESS | True usable temperature/energy reserve, energy conservation, terminal value | Dynamic / dynamic |
| Nonlinear aggregation | $\overline{f(v)}-f(\bar v)$, subinterval variability, peaks | Test / test |

## References

The following engineering references support the component model families and technology distinctions; they are not site-specific parameter datasets. The equations here are a consistent proposed abstraction, not a claim to reproduce each reference library's complete implementation. Use the actual equipment-specific conventions when importing a curve or model.

- **[R1] EnergyPlus 25.2, Engineering Reference — Chillers.** Electric:EIR capacity, temperature and part-load performance conventions; cycling and condenser models. <https://bigladdersoftware.com/epx/docs/25-2/engineering-reference/chillers.html>
- **[R2] EnergyPlus 25.1, Engineering Reference — Cooling Towers and Evaporative Fluid Coolers.** Wet tower models, dry fluid cooler effectiveness models, evaporation/drift/blowdown approaches. <https://bigladdersoftware.com/epx/docs/25-1/engineering-reference/cooling-towers-and-evaporative-fluid-coolers.html>
- **[R3] ASHRAE Handbook — Design and Application of Controls, Chapter 48.** Water-side economization and integrated series operation. <https://handbook.ashrae.org/handbooks/A23/IP/a23_ch48/a23_ch48_ip.aspx>
- **[R4] ASHRAE Handbook — Data Centers and Telecommunication Facilities, Chapter 20 (2019 SI).** Data center cooling and economizer architectures. <https://handbook.ashrae.org/handbooks/A19/SI/A19_Ch20/a19_ch20_si.aspx>
- **[R5] U.S. Department of Energy, Federal Energy Management Program — Best Management Practice #10: Cooling Tower Management.** Makeup, evaporation, drift, blowdown and cycles of concentration. <https://www.energy.gov/cmei/femp/best-management-practice-10-cooling-tower-management>
- **[R6] LBNL Modelica Buildings Library — Fluid.FixedResistances (v14.0.0).** Plug-flow piping, dynamic thermo-hydraulic transport and junction modeling. <https://simulationresearch.lbl.gov/modelica/releases/v14.0.0/help/Buildings_Fluid_FixedResistances.html>
- **[R7] ASHRAE AI Data Center technical resources — introduction and purpose. For equipment envelopes consult the applicable ASHRAE TC 9.9 Thermal Guidelines edition and vendor limits.** <https://www.ashrae.org/technical-resources/topics-and-initiatives/ai-data-center/introduction-and-purpose>; ASHRAE’s announcement of the fifth edition: <https://www.ashrae.org/news/ashraejournal/achieving-high-reliability-energy-efficiency-in-data-center-design-operations>
- **[R8] EnergyPlus 25.2 Engineering Reference, Chillers; EIR/ReformulatedEIR.** <https://bigladdersoftware.com/epx/docs/25-2/engineering-reference/chillers.html>; <https://bigladdersoftware.com/epx/docs/9-3/tips-and-tricks-using-energyplus/difference-between-eir-and-reformulated-eir.html>
- **[R9] Standards to consult for reporting/design/rating:** ISO/IEC 30134-2:2026 (PUE), ISO/IEC 30134-9:2022 (WUE; replacement draft, not published edition as of review), ASHRAE 90.4, AHRI 550/590 (chiller rating), CTI STD-201 (tower certification). Use applicable editions and boundaries; this document does not assert standards compliance or reproduce their requirements.
- **[R10] LBNL Modelica Buildings, Applications.DataCenters, integrated economizer example.** <https://simulationresearch.lbl.gov/modelica/releases/v14.0.0/help/Buildings_Applications_DataCenters_ChillerCooled_Examples.html>; liquid-cooled examples <https://simulationresearch.lbl.gov/modelica/releases/v14.0.0/help/Buildings_Applications_DataCenters_LiquidCooled_Examples.html>.
- **[R11] Further technical sources for calibration/verification (bibliographic leads; not independently audited here):** Braun, Klein and Mitchell (1989), effectiveness models for cooling towers and cooling coils; Kloppers and Kröger (2005), comparison of Merkel and Poppe approaches; SPECpower server measurements (not a substitute for thermal fan curves).
- **[R12] EnergyPlus 24.1, Engineering Reference — Zone Internal Gains (ElectricEquipment:ITE:AirCooled).** Inlet-temperature and load-dependent IT power, airflow and recirculation model. <https://bigladdersoftware.com/epx/docs/24-1/engineering-reference/zone-internal-gains.html>
- **[R13] EnergyPlus 25.2 Engineering Reference — Cooling Towers and Evaporative Fluid Coolers.** Merkel/effectiveness model and evaporation closures. <https://bigladdersoftware.com/epx/docs/25-2/engineering-reference/cooling-towers-and-evaporative-fluid-coolers.html>
- **[R14] Modelica Buildings Library v14.0.0 — CoolingTowers.** Merkel and dry cooler model families. <https://simulationresearch.lbl.gov/modelica/releases/v14.0.0/help/Buildings_Fluid_HeatExchangers_CoolingTowers.html>

