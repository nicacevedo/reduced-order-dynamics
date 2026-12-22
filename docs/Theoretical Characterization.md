# Theoretical characterization of data center electricity and water consumption

Companion to [[About Methodology, Objectives, and Scope]] (the research framework). This document develops the first research problem, **characterization**: what can be established mathematically about data center electricity and water consumption, under which assumptions, and why. Notation ($a$, $M$, $\theta$, $\eta_{loc}$, $\xi_t$, $u_t$, $d_t$, $y_t$, $\pi_a$) follows the framework, §1.

> [!note] Scope
> - Mathematical characterization only: no numerical implementation, parameter estimation or operational optimization. Parameters and inputs may stay symbolic, and time continuous.
> - Each result states its architecture, model $M$, assumptions, operating domain and the class of inputs it needs (e.g., constant, step, periodic, bounded). Temporal resolutions, horizons and numerical scenarios are introduced only when a specific question needs them.
> - Comparisons between decisions assume equivalent computational service, stated as a condition of each result.
> - A property proved for a model is not automatically a property of the physical system or of real operations; that link is validation (framework, Stage IV). Using an extremization to derive a bound does not assume that operators optimize.
> - Results follow one structure: definitions → assumptions → relationship or proposition → proof → physical interpretation → limitations.
> - **Status:** §1–4 are working foundations; §5.1 points to [[IT Subsystem]] (workload and device power drafted; server thermal and fan results in draft); §5.6, §6 and §7 contain initial conditional results, mostly general identities so far (standard deductions under stated assumptions, not claims of novelty).
> - **Conventions:** $P$ electrical power, $Q$ heat rate, $E$ energy, $E_{st}$ stored energy, $\dot W$ water mass rate, $W$ cumulative water mass (convert to volume with density when needed).

## 1. Architecture

### 1.1. Elements of an architecture

The architecture $a$ fixes **what exists, how it is connected, and what can vary**; a model $M$ then turns it into the equations $f_a$, $g_a$. Numerical values are split: physical ones (sizes, curves, efficiencies, limits) belong to $\theta$, local-controller settings to $\eta_{loc}$, and approximation choices to $M$.

|     | Element of $a$                                    | What it defines in the model                                                                                                                                                                                                                                                                                                                                                                                                        |
| --- | ------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | **Boundary**                                      | What is modeled inside that boundary, what enters as $d_t$, and what is counted in $y_t$                                                                                                                                                                                                                                                                                                                                            |
| 2   | **Inputs**                                        | External variables that affect the system but are not decided by its operators (e.g., IT workload, outdoor dry-bulb and wet-bulb temperatures), hence $\mathcal D_a$                                                                                                                                                                                                                                                                |
| 3   | **Outputs / metering**                            | Where electricity and water (intake, evaporation, drift, blowdown) are measured                                                                                                                                                                                                                                                                                                                                                     |
| 4   | **Components and types**                          | The physical type of each unit (e.g., centrifugal vs. screw chiller, open vs. closed tower), which sets the form of its equations                                                                                                                                                                                                                                                                                                                                         |
| 5   | **Topology**                                      | Fluid circuits (air, chilled water, condenser water), series/parallel and mixing points, heat-exchanger couplings, electrical tree                                                                                                                                                                                                                                                                                                  |
| 6   | **Number of units and redundancy**                | How many units of each type there are, including spares (e.g., 3 chillers where 2 cover the full load). This sets which on/off combinations are possible                                                                                                                                                                                                                                                                            |
| 7   | **Adjustable settings** (manipulated variables)   | The equipment settings that can be changed during operation (by a person or a controller), including: <br>fan and pump speeds, valve positions, chiller capacity, bypasses. Everything else is fixed by the design                                                                                                                                                                                                                  |
| 8   | **Who adjusts each setting** (control allocation) | For each setting: either (1) a built-in local controller adjusts it automatically to hold a target (e.g., a fan speeding up to hold a pressure), so its response (with settings $\eta_{loc}$) is included in $f_a$; or (2) it is an operating decision (e.g., the target itself, or how many chillers run), so it is in $\mathcal U_a$                                                                                                                      |
| 9   | **Operating modes** (regimes)                     | The discrete configurations the plant can be in (which equipment and flow paths are active), and what switches between them: (1) an operating decision (e.g., chillers on, economizer mode), or (2) the physics and local controllers (e.g., a valve fully open, a chiller cycling below its minimum load). Follows from elements 4–8; listed because it makes $f_a$ piecewise (hybrid), which creates the thresholds studied in the framework (§3) |
| 10  | **Possible states**                               | Energy and mass storages (thermal masses, water volumes, tanks), plus controller states and equipment status, hence $\Xi_a$                                                                                                                                                                                                                                                                                                                                               |
| 11  | **Constraint types**                              | Which limits exist (e.g., server inlet temperature, minimum flows), and their values are stored in $\theta$                                                                                                                                                                                                                                                                                                                         |

**Steps to define $a$:**

1. Fix the boundary.
2. List the inputs crossing it; this defines $\mathcal D_a$.
3. List the outputs $y_t$ and where they are measured.
4. List the components and their types.
5. Connect them: fluid circuits, heat-exchanger couplings, electrical tree.
6. Set the number of units and the redundancy.
7. List the adjustable settings.
8. Decide who adjusts each setting: a local controller or an operating decision; this defines $\mathcal U_a$.
9. Enumerate the operating modes and what switches between them.
10. Identify the storages; this defines $\Xi_a$.
11. List the constraint types.
12. Assign every remaining number: physical ones to $\theta$, local-controller settings to $\eta_{loc}$.

### 1.2. Reference architecture $a_1$

First analysis: wet cooling only. By element (§1.1):

| #   | Element                     | $a_1$                                                                                                                                                                                                                                                                                                                                                                                       |
| --- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | **Boundary**                | IT, electrical distribution, data-hall air, chilled-water plant, condenser-water plant; on-site electricity and water only                                                                                                                                                                                                                                                                  |
| 2   | **Inputs** $d_t$            | IT workload, $T_{db}$, $T_{wb}$, makeup-water quality                                                                                                                                                                                                                                                                                                                                                             |
| 3   | **Outputs** $y_t$           | Facility electricity at the MV meter; water intake, evaporation, drift, blowdown; computational service                                                                                                                                                                                                                                                                                                            |
| 4   | **Components and types**    | **Air side:** hot-aisle containment (HAC) on a slab floor; perimeter draw-through CRAHs (fan downstream of the chilled-water coil), variable-speed fans; servers with firmware-controlled fans and temperature-dependent leakage power<br>**Plant:** water-cooled variable-speed centrifugal chillers; plate heat exchanger (waterside economizer); open induced-draft cooling tower, variable-speed fans; variable-speed chilled-water pumps; constant-speed condenser pumps<br>**Electrical:** outdoor MV/LV transformer; double-conversion UPS; 415/240 V overhead busway; rack power supplies inside the server model; one fixed auxiliary load (generator parasitics, lighting, offices) |
| 5   | **Topology**                | **Air:** cold room → servers → hot aisle → ceiling return plenum → CRAHs → cold room, plus bypass and recirculation paths<br>**Chilled water:** primary-only, variable flow; economizer heat exchanger in series with the chillers on the return<br>**Condenser water:** common supply and return headers linking chillers, tower cells and the economizer heat exchanger (through a valve)<br>**Electrical:** MV meter → transformer → UPS (2N, A/B feeds) → busway → racks. On UPS: IT, CRAH fans, chilled-water pumps; chillers and tower on generator-backed power without UPS<br>**Loss heat:** busway → hall air; UPS room → chilled water (via CRAHs); transformer → outdoors (not cooled) |
| 6   | **Number of units and redundancy** | CRAHs: N+1 identical, all running; chillers: 3 (2+1), each 50% of design load; tower cells: 3 (2+1), each 50% of design rejection; chilled-water pumps: 3 (2+1); condenser pumps: 3 (2+1), one per chiller on plus one for the heat exchanger whenever the economizer runs (a design choice; with $n_{ch}=2$ and the economizer on, all 3 run and none is on standby); UPS: 2N (each side carries about half the load in normal operation)                                                    |
| 7–8 | **Local loops** (in $f_a$)  | Each loop drives the actual value toward its setpoint (they differ during transients and at saturation): CRAH valve → $T_{sa}$; CRAH fans → $\Delta P_c$; chiller compressors → $T_{chws}$; tower fans → $T_{cws}$ (in full economizer, with no chiller on, they hold the heat-exchanger chilled-water outlet at $T_{chws}^{sp}$ instead; an $a_1$ design choice, so $T_{cws}^{sp}$ is inactive in that mode and the realized $T_{cws}$ follows from the coupled system); chilled-water pumps → loop pressure difference; condenser pumps follow $n_{ch}$ and $m$; makeup valve → basin level; blowdown valve → tower-water conductivity (setpoint corresponds to $N_{CoC}$); server fans → component temperatures                                                                                                                                                  |
| 7–8 | **Decisions** $\mathcal U_a$ | **Continuous setpoints:** supply-air temperature $T_{sa}^{sp}$ (at CRAH discharge, fan heat included); pressure difference across containment $\Delta P_c^{sp}>0$; chilled-water supply $T_{chws}^{sp}$; condenser-water supply $T_{cws}^{sp}$ (tower approach)<br>**Discrete:** economizer mode $m\in\{\text{off},\text{partial},\text{full}\}$; chillers on $n_{ch}\in\{0,1,2,3\}$; cells on $n_{cell}\in\{1,2,3\}$<br>**Fixed for now:** chilled-water pump pressure-difference setpoint, UPS mode; workload stays in $d_t$ |
| 9   | **Operating modes**         | **By decision:** full economizer ($n_{ch}=0$), or {partial economizer, chiller only} × $n_{ch}\in\{1,2,3\}$; each × $n_{cell}\in\{1,2,3\}$<br>**Automatic:** CRAH valve fully open ($T_{sa}$ no longer held); tower fans at full speed ($T_{cws}$ no longer held); chiller cycling below its minimum part load; economizer unable to meet the load as $T_{wb}$ rises (physics; switching it off is a decision)<br>The realized configuration can lag the command (start-up delays, minimum on/off times) |
| 10  | **Possible states**         | No dedicated storage (tank). Thermal capacitances: room air, hot-aisle and plenum air, chilled-water and condenser-water inventories, tower basin (water and dissolved-solids concentration), heat exchangers, coils and piping, IT equipment, thermally coupled building mass; controller states (e.g., integrators); equipment status and switching history                                                                                                                                                                                                             |
| 11  | **Constraints**             | Server inlet temperature (ASHRAE class); total CRAH airflow ≥ total server airflow (operating requirement for $\Delta P_c>0$; does not by itself prevent hot spots); $T_{sa}\ge T_{chws}+$ coil approach and $T_{cws}\ge T_{wb}+$ tower approach (steady state; approaches depend on operating conditions); condenser pumps on $=n_{ch}+\mathbb 1[m\neq\text{off}]\le3$ (so 3 chillers and partial economizer are incompatible; counts alone do not guarantee hydraulic or thermal feasibility); economizer feasibility (depends on $T_{cws}$); chiller minimum flows and part-load limits; minimum water flow per tower cell; condenser-water bounds; chiller, tower and UPS (per side) capacities                     |

> [!note] Modeling notes on $a_1$
> - **Containment type is not only leakage fractions:** it also changes the allocation of thermal capacitances, airflow resistances and, possibly, the control strategy. Other containment types can reuse the same lumped topology with those quantities changed, within the limits of a lumped representation.
> - **Room air is a small storage:** e.g., $4{,}000\ \mathrm{m^3}$ gives $C_{air}=\rho V c_p\approx4.8$ MJ/K; at 2 MW with no cooling, $dT/dt\approx0.42$ K/s ($\approx25$ K/min). The main storages are the chilled-water inventory, the IT equipment and the *thermally coupled* building mass; their usable share depends on heat-transfer coupling and on the duration of the disturbance.
> - **But not negligible a priori:** its air residence time $\tau_{air}=V_{air}/\dot V_{air}$ is $\approx36$ s in the same example (assuming a 15 K air temperature rise across the servers): a characteristic time scale under simplified assumptions, not the full thermal response time. Air states are kept in the general model; a quasi-steady approximation is a later model reduction, justified only by time-scale separation.
> - **Lumped CRAHs (a choice of $M$):** reasonable when the units are identical, in parallel, with the same setpoints and similar inlet conditions; HAC helps but does not guarantee uniform supply air. A unit failure or uneven rack loads need a multi-unit or multi-zone model, not necessarily a spatially resolved (CFD) one.
> - **Consistent boundaries:** supply-air temperature includes CRAH fan heat (not added again); plenum and duct heat exchange with the structure is signed (gain or loss).

## 2. Site balances and bounds

Conservation always holds; the forms below hold for the boundary of $a_1$ (§1.2) under the stated assumptions:

- **Electricity** (normal grid-connected operation: no battery charging or discharging, no on-site generation):
$$ P_{fac}=P_{IT}+P^{elec}_{loss}+P_{cool}+P_{aux}, \qquad P_{cool}=P_{CRAH\,fans}+P_{ch}+P_{chw\,pumps}+P_{cw\,pumps}+P_{tower\,fans} $$
- **Energy:** all electricity bought ends as heat, rejected by the tower, exchanged with outdoor air ($Q_{amb}$, signed: transformer, envelope and plant-room losses or gains), or stored (neglecting the small enthalpy of makeup and blowdown water):
$$ P_{fac}=Q_{tower}+Q_{amb}+\frac{dE_{st}}{dt} $$
	Over a horizon $H$: $E_{fac}(H)=\int_0^H Q_{tower}\,dt+\int_0^H Q_{amb}\,dt+\Delta E_{st}$. Strategies must be compared with the same initial and terminal states, or with the terminal difference valued explicitly; including $\Delta E_{st}$ alone is not enough, since stored cold has no one-to-one electricity value. Otherwise a strategy can look cheaper only by postponing heat rejection (depleting stored cold).
- **Water** (mass rates, $\dot W$; cumulative amounts $W$, §7; neglecting leakage, overflow, other uses and rainfall): on-site losses to the atmosphere are $\dot W_{evap}+\dot W_{drift}$; discharge is $\dot W_{bd}$ (consumptive use also depends on where the discharge goes):
$$ \dot W_{in}=\dot W_{evap}+\dot W_{drift}+\dot W_{bd}+\frac{dM_w}{dt} $$
	Withdrawal does not follow from heat alone: blowdown also depends on water quality. At steady state with cycles of concentration $N_{CoC}$ (mass rates; steady dissolved-solids balance, no dissolved solids leaving with evaporation, no other water losses; derivation in HR1, §5.6), $\dot W_{bd}=\dot W_{evap}/(N_{CoC}-1)-\dot W_{drift}$ ($M_w$: total water inventory, mainly the basin).
- **First bounds and references (Level 0):**
	- $\dot W_{evap}/Q_{tower}\approx1/h_{fg}\approx1.5$ kg (≈ L) per kWh rejected if all heat leaves as latent heat; less when part leaves as sensible heat, more when hot, dry air also heats the water.
	- $T_{cws}\ge T_{wb}$ (steady state, entering-air wet-bulb; may not hold instantaneously during weather transients).
	- Sustained full economizer: with tower approach $A_{tower}=T_{cws}-T_{wb}$ and heat-exchanger cold-end approach $A_{HX}=T_{chws}-T_{cws}$, tracking $T_{chws}^{sp}$ requires $T_{wb}+A_{tower}+A_{HX}\le T_{chws}^{sp}$. Necessary, not sufficient (capacity and hydraulics must also hold). With actual approaches it is an identity; it becomes a predictive exclusion condition only with independently established lower bounds on the attainable approaches.

## 3. Subsystems of $a_1$ and their interfaces

Each subsystem is defined by what goes in and what comes out, so it can be studied on its own with its inputs held fixed. Interface quantities are exchanged quantities, not necessarily independently assignable inputs: when subsystems are coupled, compatibility must be enforced.

| Subsystem          | $a_1$ equipment                                | Inputs                                                                                                                                  | Outputs                                                                                                                                         |
| ------------------ | ---------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| IT                 | Servers (fans, leakage)                        | Workload and service requirements, actual server inlet temperature $T_{in}$, local server pressure difference $p$                                                                                             | Delivered computational service, $P_{IT}$, heat, server airflow, exhaust temperature                                                            |
| Electrical         | Transformer, UPS, busway                       | $P_{IT}$, cooling and auxiliary loads                                                                                                   | Losses by location (hall, UPS room, outdoors), $P_{fac}$                                                                                        |
| Heat collection    | Room, containment, CRAHs                       | IT heat and airflow, busway loss heat, $T_{sa}^{sp}$, $\Delta P_c^{sp}$, chilled-water supply temperature                               | $T_{in}$, local server pressure difference $p$, CRAH fan power, chilled-water return temperature and flow                                                                             |
| Heat transport     | Chilled-water and condenser-water loops, pumps | Heat flows, equipment on/off                                                                                                            | Water temperatures, flows, pressures and transport delays; pump power and pump heat                                                             |
| Mechanical cooling | Chillers, economizer heat exchanger            | Chilled-water return temperature and flow, condenser-water supply temperature and flow, $T_{chws}^{sp}$, $m$, $n_{ch}$                  | Chilled-water supply temperature, $P_{ch}$, chiller condenser heat ($\approx$ evaporator heat $+\,P_{ch}$ at steady state), heat-exchanger heat |
| Heat rejection     | Tower cells                                    | Entering-water temperature and flow, $T_{cws}^{sp}$ (inactive in full economizer), $T_{db}$, $T_{wb}$, $n_{cell}$, makeup-water quality | Leaving-water temperature, fan power, $\dot W_{evap}$, $\dot W_{drift}$, $\dot W_{bd}$, $\dot W_{in}$                                           |

$a_1$ has no separate storage subsystem: its thermal capacitances sit inside the subsystems above (§1.2, element 10).

## 4. Couplings

When subsystems are connected, effects propagate through:
- **IT ↔ heat collection:** inlet temperature and local pressure → server airflow, component temperature, fan and leakage power → $P_{IT}$, heat and airflow delivered to the room and CRAHs (§5.1).
- **Mechanical cooling ↔ heat rejection:** chiller power → condenser heat → $T_{cws}$ → chiller efficiency: an algebraic coupling in steady-state models, a dynamic feedback when storage, transport delays and controller responses are kept.
- **Pumps and fans → their own loops:** their shaft power becomes heat in the air or water they move; motor losses go to the fluid or the surrounding room depending on the motor configuration and component boundary.
- **Electrical → heat collection:** busway losses → hall air; UPS-room losses → chilled water.
- **Economizer share:** depends on $T_{cws}$ and the chilled-water return temperature.

## 5. Subsystem characterization

Each subsystem is characterized on its own, with its interface inputs prescribed (§3): first steady state, then dynamics. Subsystems follow the heat path, starting with IT, whose response to inlet temperature and pressure enters every facility-level sensitivity to the air-side setpoints; its physical model is reusable across air-cooled architectures, but its interface conditions, and hence its responses, depend on the coupled architecture. Coupled properties are in §6. Labels: IT = IT equipment, HR = heat rejection, C = coupled system.

### 5.1. IT equipment

Developed in [[IT Subsystem]], along its own chain of sub-boundaries: workload and service (IT-A), device power (IT-B), server electrical power (IT-C), device thermal behaviour (IT-D), airflow and fans (IT-E), coupled server steady state (IT-F), dynamics (IT-G) and aggregation to the hall (IT-H).

**Interface with the rest of $a_1$:** inputs from heat collection are each server's actual inlet temperature $T_{in,i}$ and local pressure difference $p_i$ (equal to $\Delta P_c$ only if pressure is uniform); outputs are $P_{IT}$ (to electrical), heat $Q_{IT,air}$, airflow $\dot m_{IT}$ and exhaust temperature (to heat collection), and delivered service. Air-cooled servers use no water directly; their effect on water use is indirect.

### 5.2. Electrical infrastructure

*To develop:* transformer, UPS and busway losses as functions of load ($P_{loss}^{elec}(P_{IT},\dots)$), their location (hall, UPS room, outdoors) and their sensitivity to $P_{IT}$.

### 5.3. Heat collection

*To develop:* CRAH coil and fan relationships; containment pressure, bypass and recirculation; $T_{in}$ as a function of $T_{sa}$; air-side storage.

### 5.4. Heat transport

*To develop:* pump and pipe-network relationships; transport delays; water-side storage.

### 5.5. Mechanical cooling

*To develop:* chiller power vs. load and temperature lift; capacity and minimum part load; economizer heat-exchanger effectiveness and feasible region.

### 5.6. Heat rejection

#### Proposition HR1 — Withdrawal and cycles of concentration

**Assumptions:** steady water and dissolved-solids inventories; well-mixed tower water at concentration $c_w$; makeup concentration $c_{in}>0$; no dissolved solids in evaporation; drift and blowdown at $c_w$; no other solute sources or sinks; $N=c_w/c_{in}>1$, with nonnegative blowdown.

**Derivation:** the water and solute balances are $\dot W_{in}=\dot W_{evap}+\dot W_{drift}+\dot W_{bd}$ and $c_{in}\dot W_{in}=c_w(\dot W_{drift}+\dot W_{bd})$, so $\dot W_{in}=N(\dot W_{in}-\dot W_{evap})$:
$$ \dot W_{in}=\frac{N}{N-1}\dot W_{evap},\qquad \dot W_{bd}=\frac{\dot W_{evap}}{N-1}-\dot W_{drift}. $$
For fixed $\dot W_{evap}>0$:
$$ \frac{\partial\dot W_{in}}{\partial N}=-\frac{\dot W_{evap}}{(N-1)^2}<0,\qquad \frac{\partial^2\dot W_{in}}{\partial N^2}=\frac{2\dot W_{evap}}{(N-1)^3}>0. $$

**Interpretation:** raising $N$ reduces withdrawal with diminishing returns; at fixed $N$, withdrawal is proportional to evaporation, and drift displaces blowdown, not makeup.
**Limitations:** requires $\dot W_{drift}\le\dot W_{evap}/(N-1)$; water-chemistry limits and any effect of $N$ on heat transfer are outside the result; not a recommendation to maximize $N$.

**Corollary HR1.1 — Lower bound on withdrawal.** If, in addition, water chemistry limits $1<N\le N_{max}$ and $\dot W_{bd}\ge0$, then, since $\dot W_{bd}+\dot W_{drift}=\dot W_{evap}/(N-1)$,
$$ \dot W_{in}\ge\dot W_{evap}+\max\left\{\dot W_{drift},\ \frac{\dot W_{evap}}{N_{max}-1}\right\}, $$
attained with $\dot W_{bd}=\max\{0,\ \dot W_{evap}/(N_{max}-1)-\dot W_{drift}\}$. Blowdown is needed only when $\dot W_{drift}<\dot W_{evap}/(N_{max}-1)$; otherwise drift alone holds $N$ below $N_{max}$ (possible in principle; its practical relevance depends on actual drift rates).

#### Proposition HR2 — Decomposition of withdrawal sensitivity

**Definition:** the evaporative intensity $r=\dot W_{evap}/Q_{tower}$, for $Q_{tower}>0$: a quantity to characterize, not a constant. It is near $1/h_{fg}$ when heat leaves as latent heat, lower with sensible heat rejection, and can exceed $1/h_{fg}$ when hot, dry air heats the water.

**Result:** under the assumptions of HR1, $\dot W_{in}=\frac{N}{N-1}\,r\,Q_{tower}$, and for a differentiable scalar decision $u$:
$$ \frac{d\dot W_{in}}{du}=\frac{N}{N-1}\left(r\frac{dQ_{tower}}{du}+Q_{tower}\frac{dr}{du}\right)-\frac{r\,Q_{tower}}{(N-1)^2}\frac{dN}{du}. $$
At fixed $N$, withdrawal decreases at first order if and only if $\dfrac{1}{r}\dfrac{dr}{du}<-\dfrac{1}{Q_{tower}}\dfrac{dQ_{tower}}{du}$.

**Interpretation:** three mechanisms: heat rejected, water per unit of heat rejected, and water management. Less rejected heat need not mean less water if $r$ rises enough, and conversely. Electricity enters only through $Q_{tower}$ (which includes cooling and IT electricity).
**Limitations:** a product-rule identity, not a physical finding: its content depends on deriving $r=r(Q_{tower},d,u;\theta)$ from tower heat and mass transfer, which is the next subsystem problem.

*To develop:* $r=r(Q_{tower},d,u;\theta)$ and the tower approach from heat and mass transfer; fan power vs. $n_{cell}$ and approach; tower dynamics (basin, dissolved solids).

## 6. Coupled system

### 6.1. Steady state

For fixed $a$, $M$, $\theta$, $\eta_{loc}$ and operating regime, write the steady state implicitly as
$$ F(z,u,d)=0,\qquad y=G(z,u,d), $$
where $z$ collects the equilibrium variables. The admissible equilibria are the solutions that also satisfy all constraints. A zero time derivative does not by itself give a unique function $y(u,d)$: existence and uniqueness (or a selection rule) must be established.

#### Proposition C1 — Local coupled sensitivity

**Assumptions:** $F$ continuously differentiable with as many independent equations as equilibrium variables; at an admissible equilibrium $F_z$ is nonsingular; a scalar decision perturbation that keeps the regime and feasibility, with $d$, parameters and service held fixed; $G$ differentiable.

**Result:** by the implicit function theorem, a unique local differentiable equilibrium branch exists, and
$$ F_z\frac{dz}{du}+F_u=0\quad\Rightarrow\quad \frac{dy}{du}=G_u-G_zF_z^{-1}F_u. $$

**Interpretation:** $G_u$ is the direct effect at fixed equilibrium variables; $-G_zF_z^{-1}F_u$ is the effect induced through the coupled equations. This formalizes the local vs. system-wide distinction (framework §3.1).
**Limitations:** relative to the chosen variables and $M$; no global uniqueness, stability or sign; differentiability may fail at saturation or mode changes (use one-sided or directional analysis there).

#### Proposition C2 — Supply-air setpoint and facility electricity

**Assumptions:** a differentiable admissible equilibrium branch in $u=T_{sa}^{sp}$, with external inputs, architecture and equivalent service fixed; $P_{aux}$ constant.

**Result:** from the electricity balance (§2),
$$ \frac{dP_{fac}}{du}=\frac{dP_{IT}}{du}+\frac{dP_{cool}}{du}+\frac{dP^{elec}_{loss}}{du}, $$
so facility electricity decreases at first order if and only if
$$ -\frac{dP_{cool}}{du}>\frac{d\left(P_{IT}+P^{elec}_{loss}\right)}{du}. $$

**Interpretation:** an accounting sign condition. The research content is deriving the signs and magnitudes of each term from server, cooling and distribution relationships, including local control and regime changes.
Under $M_{IT,0}$, $dP_{IT}/du\ge0$ if inlet temperatures do not fall as $u$ rises and the pressure term is not negative (chain rule in [[IT Subsystem]], draft summary); HAC alone does not imply this. The cooling and electrical terms remain to be derived.
**Limitations:** first order only (a zero derivative needs higher-order analysis); no universal sign is implied.

#### Proposition C3 — Chiller–tower feedback and separability

**Setting:** chiller-only regime of $a_1$ at steady state, with $n_{ch}$, $n_{cell}$, condenser flow, $T_{chws}$ and the evaporator load $Q$ fixed. Chiller power $P_{ch}=p(T_c)$, where $T_c$ is the condenser-water supply temperature; tower: $T_c=\mathcal T(q,b)$, with $b$ the wet-bulb temperature; rejected heat $q=Q+Q_0+p(T_c)$, where $Q_0$ (pump heat) is held fixed. $p$ and $\mathcal T$ are continuously differentiable.

**Applicability:** the feedback exists only if $T_c$ responds to $q$. In $a_1$ the tower fans hold $T_c$ at $T_{cws}^{sp}$, so locally $\mathcal T_q=0$; the loop is active when the fans saturate (all at maximum speed) or run at fixed speed.

**Result:** with $\mathcal R(q)=q-Q-Q_0-p(\mathcal T(q,b))$ and the coupling coefficient $\gamma=p_{T_c}\mathcal T_q$, $\mathcal R'(q)=1-\gamma$.
- *Uniqueness:* if $\gamma<1$ on an admissible interval of $q$, $\mathcal R$ is strictly increasing there, so there is at most one equilibrium in it; if $\mathcal R$ also changes sign over the interval, exactly one.
- *Sensitivity:* on that branch, implicit differentiation gives
$$ \frac{dP_{ch}}{db}=\frac{p_{T_c}\mathcal T_b}{1-\gamma}. $$

**Interpretation:** $p_{T_c}\mathcal T_b$ is the direct (uncoupled) effect of weather on chiller power; the feedback scales it by $1/(1-\gamma)$, a relative difference of $\gamma/(1-\gamma)$. Hence $\gamma$ is a checkable **separability condition**: if $\gamma\ll1$, the chiller and tower can be analyzed one after the other, with relative sensitivity error about $\gamma$. $\gamma$ is expected to be small, since chiller power is a fraction of the load of order $1/\text{COP}$; this must be verified with the chiller and tower relationships.
**Limitations:** steady state only; says nothing about dynamic stability; reaching $\gamma=1$ would mean loss of local regularity, not necessarily instability; with $T_c$ held at its setpoint, the temperature feedback vanishes locally, but tower fan power and water use still respond to $q$.

### 6.2. Dynamics

**Open questions:** stability of coupled equilibria, time scales, transient propagation, path dependence, switching and trajectory feasibility, using input classes (constant, step, bounded, periodic) only as each result requires.

### 6.3. Open questions

For each subsystem and for the coupled system: existence, uniqueness, admissibility, sensitivities, monotonicity, curvature, bounds, separability and thresholds; conditions under which a sign reverses, or a component-level improvement worsens facility-level consumption.

## 7. Joint electricity–water and economic characterization

Let $W_{site}$ and $W_{grid}$ be cumulative consumptive water use within compatible, nonoverlapping boundaries, $W_{total}=W_{site}+W_{grid}$. If grid water use responds differentiably to grid power with marginal intensity $\mu_w(t)$, a small perturbation gives
$$ \Delta W_{total}\approx\Delta W_{site}+\int_0^H\mu_w(t)\,\Delta P_{grid}(t)\,dt. $$
An on-site reduction lowers total consumption at first order only if the avoided site consumption exceeds the added indirect consumption. $\mu_w$ requires an explicit grid and marginal-response assumption; no universal sign follows.

For a cost rate $C_{op}=c_eP_{fac}+c_w\dot W_b$ with fixed prices and billable water rate $\dot W_b$, on a differentiable branch
$$ \frac{dC_{op}}{du}=c_e\frac{dP_{fac}}{du}+c_w\frac{d\dot W_b}{du}. $$
For a decision that raises power and lowers billable water, cost falls at first order when $c_w\left(-\frac{d\dot W_b}{du}\right)>c_e\frac{dP_{fac}}{du}$: a conditional break-even, not an assumption about operator objectives.

## 8. Order of analysis

1. Close the site balances and bounds (§2).
2. Derive subsystem relationships and their admissible domains, with interface conditions prescribed (§3).
3. Characterize each subsystem along the heat path, steady state then dynamics (§5): IT first, then heat collection, electrical, transport, mechanical cooling (chiller power vs. temperature lift) and heat rejection ($r$ and approach).
4. Couple the subsystems along the heat path (IT → collection → transport → cooling → rejection), close the couplings (§4) and check the site balances again; test separability conditions (e.g., C3).
5. Characterize the coupled steady state and dynamics (§6), then joint resource and economic implications (§7).

The steps are iterative. For each result, record the assumptions used, derivation, interpretation, limitations and open questions; establish literature provenance before claiming novelty.
