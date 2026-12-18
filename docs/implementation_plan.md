# Implementation plan: from specification to simulation and optimization

**Status:** design contract, not an implemented optimizer. The initial runnable plant is the positive-flow air-cooled-IT / water-cooled-chiller / wet-tower reference in [reference_case.md](reference_case.md). The physical model is defined in [model.md](model.md).

## 1. Establish a closed forward model (F1)

Use the supplied reference as the first instance, not as a site-calibrated plant. Explicitly separate fixed data, commands, disturbances, state and solved outputs.

| Category | Initial reference |
|---|---|
| State | Tower tracer concentration, plus prior mode/commitments if switching modeled |
| Commands | CRAH supply, CHW supply, CW supply, CRAH/server airflow ratio, chiller count, CW flow and blowdown; select only physically attainable values |
| Inputs | IT workload reference power, dry/wet bulb, pressure, makeup quality/temp, availability; tariffs for optimization only |
| Internal variables | Actual server inlet, air and fluid temperatures, coil flow, duties, chiller/pump/fan power, tower airflow, evaporation and makeup |
| Constants | Explicit reference parameter table; synthetic maps; no invented site data |

For a chronological input table, each row describes held conditions on one interval. Start at a known concentration and mode; solve the thermal/water operating point, advance concentration, pass the new state to the next step, accumulate meter totals, and distinguish domain rejection from numerical failure. There is no passive room/pipe thermal state in this coarse initial example. Run 5/30/60-min comparisons on identical physical signals, beginning with the supplied held-input regression. Introduce time-varying load/weather and setpoints next; further thermal dynamics are justified by error/constraint analysis, not added automatically.

For each later architecture: define fluid/thermal graph and installed modes; replace/add component map(s); enforce shared ports, flow, temperature and resource caps; add physical inventories only where necessary; test each feasible mode and transitions. In particular, add a dry branch and a WSE separately before testing all concurrent operations. Do not use the initial tower model as if it had dry or WSE capability.

## 2. First operational optimization (F2): finite operating-point MILP

The simplest defensible optimization restricts hourly or multi-minute choices to a finite set of F1-solved operating points, not arbitrary fractions of heat. For interval $k$, generate candidate commands under given forecast $w_k$. Reject unsupported points or report solver failures; record the remaining finite set $\mathcal J_k$ with joint outputs $(P_{kj}, P^{IT}_{kj}, M_{kj}, E_{kj}, F_{kj}, B_{kj}, T_{in,kj}, N_{kj}, u_{kj})$ and the actual modes, flows, temperatures and reserves. Here $F=B+D+L$ is liquid loss. All points use the same workload/service requirement for that interval; no temperature-dependent IT adjustment may reduce service. Include blowdown in the command catalog because makeup and air heat balances may depend on it.

The narrow reference assumes its thermal/water operating point is independent of solute concentration within the allowed tracer domain. Concentration evolves but does not influence UA or availability until capped. If this assumption fails in an extended plant, the point set must have valid state-conditioned domain constraints or the exact coupled map.

**Variables.** One binary $\delta_{kj}$ per feasible point, continuous concentration $c_k$ and disaggregated $\chi_{kj}$; optionally prior individual-unit commitments, startup and peak. The sole point selected each interval satisfies

$$
\sum_{j\in\mathcal J_k}\delta_{kj}=1,\quad \delta_{kj}\in\{0,1\},\qquad
v_k=\sum_j\delta_{kj}v_{kj}
$$

for all joint outputs/commands $v$. Empty candidate set is a failed schedule domain, not permission to curtail service.

**Exact chemistry at constant volume.** Let $s_{kj}=F_{kj}\Delta t/V$, $a_{kj}=e^{-s_{kj}}$, $b_{kj}=c_{M,k}M_{kj}\Delta t\phi(s_{kj})/V$, where $\phi(0)=1$, $\phi(s)=(1-e^{-s})/s$. All are known coefficients, even at zero liquid discharge.

$$
\begin{aligned}
c_0&=\hat c_0,\quad c_{min}\le c_k\le c_{max}\quad (0\le k\le N),\\
c_{min}\delta_{kj}&\le\chi_{kj}\le c_{max}\delta_{kj},\quad
c_k=\sum_j\chi_{kj},\quad
c_{k+1}=\sum_j(a_{kj}\chi_{kj}+b_{kj}\delta_{kj}).
\end{aligned}
$$

Exactly one selected point means its disaggregated state equals $c_k$; other states are zero. Thus this is the exact exponential held-flow update (relative to the point catalog), not a chemistry linearization. Monotonicity makes endpoint limits sufficient for each held segment. Apply source/makeup/discharge limits to actual point data; include state-dependent bounds if needed.

**Example objective**, pending research/tariff choices:

$$
\min \sum_{k,j}\Delta t\,\delta_{kj}[p^e_k P_{kj}+p^w_k M_{kj}+p^d_k B_{kj}]+J_{peak}+J_{switch}+J_{terminal}.
$$

Here $p^e$ is currency/J, $p^w,p^d$ currency/m³; B is billed discharge only if applicable. For an initial energy-only experiment set other terms to zero while retaining all physical water/chemistry constraints; for a water-energy tradeoff sweep chosen weights, report actual electricity/withdrawal/discharge separately. No arbitrary weighting or site tariff is assumed. Add any real mode transition, unit-level commitment, ramp, redundancy and minimum runtime restrictions (model §7.3). For a first run with fixed staging, they can be eliminated only if no switching occurs. For an actual repeatable-cycle comparison require periodic concentration and any retained inventories/history or carry terminal obligation/value; do not force periodicity for nonperiodic cases. With no terminal chemistry accounting, an optimizer can shift blowdown beyond horizon.

**Replay.** Run the actual selected commands through F1, carry the initial state, validate all point domains and constraints and compare objective/resource integrals with MILP values. Catalog optimality is only relative to sampled commands and forecast; it is not a continuous global optimum. Refine candidate coverage if needed. Later interpolation across points is not automatically feasible: use only validated locally connected cells, conservative margins and original model replay. For variable flow and retained thermal states add physically conserved state transitions (model §3); do not interpolate a flow-dependent transport history without proof.

## 3. Evidence and acceptance gates

| Gate | Current status / next work |
|---|---|
| Algebraic normal plant | Three solved synthetic cases + one rejected; 39 equations, five additional balance checks. |
| Dynamics primitives | Analytic/independent numerical checks for fixed lag, scalar thermal state, variable release time, fractional delay, finite FIR, FOPDT, variable-flow parcel pipe, chemistry and discretization. |
| Chronological baseline | Matched held-input one-hour chemistry/resource results at 5, 30 and 60 min; not a thermal transient benchmark. |
| General simulation | Develop chronological input/output API, explicit off and saturated-control branches, coupled integration for dynamic loops, hybrid/WSE instances and test envelopes. |
| Optimization | Build finite catalog and MILP, specify actual service/availability/commitments, tariffs and terminal policies; check solver results against enumerated small instances and F1 replay. |
| External validation | Select actual equipment and site data or validated detailed reference; compare constraints, transient heat transfer, temperature, electricity and water over representative scenarios. |

Acceptance tolerances for predictive accuracy, safety margins, actual equipment ratings, representative weather/workload and objective weights are research decisions. Establish them before claiming real-world performance. All synthetic coefficients are transparently provisional.
