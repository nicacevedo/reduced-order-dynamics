
---
**Some context:**

1. **Dynamics:** We did not have anything representing the correct dynamics of the system. We were assuming that everything happened as a steady/quasi-steady process or just instantaneously 
	- This was exactly Saurabh's concern in some of the meetings (timing of decisions).
	- ⚠️ E.g.: change workload at $t \Longrightarrow$ heat rejection decided in same $t$ .
2. **Optimization assumption:** We are trying to model and simulate this problem as an optimization problem (central planner), when we don't even know if they optimize anywhere, if each subsystem optimized independently (some do in subparts of the DC), or maybe mixes of that, or just central planner decides (hyper-scale DC seem to at least have a coordinator).
	- ⚠️ We are trying to understand a system with optimized-based ideas, when that could not even match any behavior at all. 
	- E.g.: We could have just random behavior, different heuristics or policies in different parts of it, a hierarchy-based optimization, central planner, etc. 
3. **Objectives & research questions:** (at least for me) I don't think there is a clear and well-defined: main research question, sub-research questions, main objective(s), methodology, nor scope.

---

# Re-definiton

**First, some clarifications:** 

1. I still think we should keep most of what we have:
	- A **physics-informed, and data-informed, multi-scale approach for understanding and modeling (and eventually optimizing) data center electricity and water consumption.**
2. Still have the same 3 levels of understanding and modeling, but maybe now we should explicitely define 3 different research problems or 3 different main research questions:
	- **1st - Characterization:** How does a data center behave under given architectures, operating conditions, external inputs, and internal decisions?
		- What are the relationships? Sensitivities? etc.
	- **2nd - Representation:** What is the minimum information and mathematical complexity necessary to reproduce its relevant behavior and consequences?   
		- How much can we simplify, verify, and reproduce the main insights, conclusions, behaviors of the 1st part, with the minimum sufficient amount of information? 
			- Note: without optimizing the operations: so, not with our 2-stage modeling define in the last meeting.
	- **3rd - Optimization:** Given that understanding, how should a data center be operated under different objectives, constraints, inputs, and architectures?
	    - ⚠️ Starting with optimization has unjustified assumptions about physical relationships, operational policies, objectives and system interactions of the real data centers.

> [!question] Central research question
> **What physical, architectural, operational, environmental and economic factors govern the electricity and water consumption of data centers, and what is the minimum information and mathematical complexity necessary to preserve their decision-relevant behavior?**

**Current focus:** Problem 1, Stages I–II: deriving conditional mathematical properties under explicit physical assumptions, before numerical implementation, parameter estimation or optimization (developed in [[Theoretical Characterization]]).

---
## **1. Characterization:** the fundamental mathematical framework

- **My point:** We don't really need to know what data center operators exactly do or optimize to characterize (in math) the physical consequences of their decisions, architectures, inputs, etc.
- **Assumption 1:** Initially, we can just assume perfect information (the researcher's, not necessarily the operator's) about the: architecture, parameters, local-controller settings, initial states, external inputs and (prescribed) feasible decisions. 
	- The subsequent states should be obtainable from the physical model itself.

For a given data center (architecture $a$, §1.1) and a chosen model $M$ of it, consider the general dynamic representation (strictly $f_{a,M}$, $g_{a,M}$; $M$ and $\eta_{loc}$ are dropped from the notation when fixed):
$$ \begin{aligned} \dot{\xi}_t &= f_a(\xi_t,u_t,d_t;\theta,\eta_{loc})\\ y_t &= g_a(\xi_t,u_t,d_t;\theta,\eta_{loc}) \end{aligned} $$
Subject to: (1) physical, (2) operational and (3) computational "service" constraints.

In general the model is hybrid and differential-algebraic (instantaneous balances and equipment curves, plus discrete operating modes); the form above is the special case with algebraic variables eliminated and the mode fixed.

| Notation | Definition                                            | Interpretation                                                                                          |
| -------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| $a$      | Architecture and system configuration                 | What exists, how it is connected, and what can vary: equipment, topology, decisions available, possible states |
| $\theta$ | Equipment characteristics and physical **parameters** | The specific values of the architecture: curves, efficiencies, caps., ratings, sizes, etc.              |
| $\eta_{loc}$ | Local-controller **settings**                    | Gains, limits and logic of the local loops included in $f_a$ (not physical parameters)                   |
| $\xi_t$  | Physical and operational **states**                   | Physical, equipment and controller states                                                                         |
| $u_t$    | Operational **decisions and control inputs**          | The current control values                                                                              |
| $d_t$    | **External inputs**                                   | Weather and computational demand                                                                        |
| $y_t$    | **Relevant outputs**                                  | Electricity, water, computational service                                                               |

Separately, an operating policy of the DC would map the states and inputs:
$$u_t=\pi_a(\xi_t,d_t;\eta)\:, \quad \text{with} \;\xi_t \in \Xi_a,\; d_t \in \mathcal D_a,\; \text{and} \; u_t \in \mathcal U_a(\xi_t,d_t;\theta) $$
where $\pi_a$ defines the policy class for that architecture, and $\eta$ characterizes the actual policy inside that class. $\mathcal U_a$ checks only instantaneous admissibility: a decision sequence is feasible only if the resulting trajectory satisfies all constraints over the horizon (e.g., switching a chiller off may be admissible now and violate the server inlet limit minutes later). More generally, a policy may act on measured or estimated states, past observations and decisions, and forecasts, not on the true $\xi_t$.
> [!note] Policy notation
> - $\pi_a$: the policy class, i.e., the form of the control rule (e.g., fixed setpoints, outdoor-temperature reset, MPC).
> - $\eta$: the parameters of the actual policy within that class (e.g., setpoint values, reset slope, MPC horizon and weights). Free in general; if the policy is tuned to the equipment, $\eta=\eta(\hat\theta)$.
> 	- $\hat\theta$: the operator's estimate of $\theta$. Policies (e.g., MPC) can only use $\hat\theta$; the true $\theta$ enters only through the plant ($f_a$, $g_a$) and the feasible set $\mathcal U_a(\xi_t,d_t;\theta)$.

> [!important] Key point
> In this initial step or research goal, we can characterize the system's response to prescribed decisions without assuming a particular supervisory policy $\pi_a$ or objective function, provided the physical relationships and the local control behavior ($\eta_{loc}$) are specified.

#### 1.1. Architecture and model

The architecture $a$ fixes **what exists, how it is connected, and what can vary**; a model $M$ then turns it into the equations $f_a$, $g_a$. Numerical values are split: physical ones (sizes, curves, efficiencies, limits) belong to $\theta$, local-controller settings to $\eta_{loc}$, and approximation choices to $M$.

> [!note] Architecture vs. model fidelity
> Note that the fidelity of the model (steady-state vs. dynamic, lumped vs. distributed, aggregated vs. unit-by-unit) is **not** part of $a$. It is a separate choice of model $M$ for a given $a$: $a$ lists the states that *can* exist, $M$ decides which ones are kept.
> **Principle:** the general framework should be comprehensive; individual models should be parsimonious.

![[Pasted image 20261220191100.png |400]]

The detailed definition of $a$, the reference architecture $a_1$, its site balances, subsystem interfaces and couplings are developed in [[Theoretical Characterization]].

## **2. Combine top-down decomposition with bottom-up characterization**

I would not start by modeling every component in full detail. I would first set the clear system boundaries and the energy and water balances that must always hold, and then map the main physical flows and relationships.

The exact equipment, connections and feedback loops depend on the architecture.

The main subsystems, and what to characterize in each, are:

| Subsystem                 | What to characterize                                      |
| ------------------------- | --------------------------------------------------------- |
| IT equipment              | Computation, electricity, temperature and heat generation |
| Electrical infrastructure | Loading, conversion efficiency and losses                 |
| Heat collection           | Heat transfer, temperatures and cooling media             |
| Heat transport            | Flow, pressure, heat transfer and auxiliary power         |
| Mechanical cooling        | Thermal load, temperature lift and efficiency             |
| Heat rejection            | Thermal load, weather, electricity and water              |
| Storage                   | Energy accumulation, losses and temporal flexibility      |

- **Note:** Heat collection and heat rejection are treated as separate design choices: the same collection method (e.g., liquid cooling) can be paired with very different rejection methods (e.g., cooling towers or dry coolers), and rejection largely determines on-site water use.

Each subsystem could be first studied on its own, with its inputs held fixed, and then connected to the others to see how effects propagate.

**The right level of detail depends on what matters physically and for decisions, not on the smallest possible component.**

## **3. Establish a systematic theoretical characterization**

For each relevant subsystem, and subsequently for interconnected subsystems, I would investigate the following mathematical properties:

| Property     | Fundamental research question                                                                                                                         |
| ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Sensitivity  | Which variables materially affect consumption, and by how much? ($\frac{dy(x)}{dx}$)                                                                  |
| Monotonicity | Under what conditions does consumption increase or decrease? $(x \uparrow )\rightarrow (y(x)\uparrow) \text{ or } (y(x)\downarrow) \text{ or } none)$ |
| Curvature    | Are marginal effects increasing or diminishing? $\frac{d^2y(x)}{dx^2}$                                                                                |
| Separability | Which relationships can be analyzed independently?                                                                                                    |
| Coupling     | How do effects propagate across subsystems?                                                                                                           |
| Bounds       | What are the physically attainable limits?                                                                                                            |
| Thresholds   | When and why do operating regimes change?                                                                                                             |
| Dynamics     | How do history, delays and present decisions affect future consumption?                                                                               |
| Dominance    | When does one alternative consume less of both resources?                                                                                             |
| Trade-offs   | When do electricity and water consumption compete?                                                                                                    |
These properties should be derived conditionally, with explicit assumptions, rather than imposed universally.

#### **3.1 Partial versus system-wide effects**

- **Idea:** One decision may have different effects at (1) the component and (2) system levels. 
	- Like the example of the feasibility failing in water subsystem from better prediction in power, in the JWAF-S presentation. 
	 - Or increasing a cooling temperature set-point may reduce chiller electricity consumption while increasing server fan consumption and chip leakage.

We focus on 2 different sensitivities then, local and global:
$$\frac{\partial P_i}{\partial u} \qquad\text{from}\qquad \frac{dP_{\mathrm{total}}}{du}$$
The latter incorporates the changes induced by the responses in other subsystems of the DC, under specified coupling and control assumptions.

#### **3.2 Operating regimes and dynamics**

**Operating regimes:** The characterization should be done accounting for the different operating regimes that the DC can have. 
- Including mechanical cooling, economizer operation, wet or dry heat rejection, equipment staging and capacity constraints.
- **Note:** Properties may hold or change within one regime but fail or reverse in another.

**Dynamics:** Should be introduced wherever thermal inertia, storage, workload fluctuations, equipment switching or other temporal effects **materially influence the quantities of interest**.
- Steady-state and quasi-steady-state representations should be tested or confirmed, before introducing unnecessary dynamic complexity.

## **4. Make the joint electricity–water relationship a central research object**

The research should characterize not only electricity and water consumption individually but also their interdependence.

This requires consistent distinctions between:

- Power and energy.
    
- Water withdrawal and consumptive use.
    
- Direct on-site and indirect electricity-related water consumption.
    
- Absolute consumption and consumption per unit of useful computation.
    
- Physical resource consumption, financial costs and environmental impacts.
    

For example, total operational water consumption can be represented as:

$$ W_{\mathrm{total}}=W_{\mathrm{site}}+W_{\mathrm{grid}} $$

For a sufficiently small operational change:

$$ \Delta W_{\mathrm{total}} \approx \Delta W_{\mathrm{site}} + \int_0^H \mu_w(t)\Delta P_{\mathrm{grid}}(t)\,dt $$

where $\mu_w(t)$ represents marginal grid water consumption intensity (conditions in [[Theoretical Characterization]], §7).

This establishes a fundamental condition for determining whether reducing on-site water consumption through additional electricity use actually reduces total water consumption.

The existence, direction and magnitude of such trade-offs should be research findings, not assumptions.

### **Quantities of interest**

|Category|Outputs|
|---|---|
|Instantaneous|Power and water consumption or withdrawal rates|
|Cumulative|Total energy and water|
|Service-normalized|Energy and water per unit of useful computation|
|Computational service|Throughput, latency and completed workloads|
|Reporting metrics|PUE, WUE|

Comparisons should preserve equivalent computational service and relevant reliability requirements.

> [!warning] PUE and WUE
> PUE and WUE should remain reporting metrics rather than substitutes for the fundamental quantities. Improving PUE does not necessarily reduce total electricity consumption.

## **5. Introduce economic characterization without optimization**

Economic conclusions can be derived without assuming what operators optimize.

For a simplified resource-related operating cost rate:

$$ C=c_eP+c_w\dot W_b $$

where $\dot W_b$ is the relevant billable water rate, its marginal response to a decision $u$ is:

$$ \frac{dC}{du} = c_e\frac{dP}{du} + c_w\frac{d\dot W_b}{du} $$

This allows us to characterize marginal costs, break-even prices, resource substitution, economic thresholds and conditional dominance.

More comprehensive tariff structures, wastewater charges, demand charges and performance-related costs can subsequently be incorporated.

> [!important] Key point
> **We are characterizing the economic consequences of decisions, not assuming that operators minimize these costs.**

## **6. Use theoretical findings to guide principled model reduction**

Rather than developing one maximally detailed model and then simplifying it, I would establish a hierarchy of model complexity.

|Level|Representation|
|---|---|
|0|Conservation laws and fundamental physical bounds|
|1|Aggregate steady-state relationships|
|2|Architecture- and regime-dependent relationships|
|3|Detailed coupled subsystem models|
|4|Dynamic, interconnected full-system models|

The levels are indicative, not strictly successive: spatial aggregation, component detail and dynamics can be refined independently.

Begin by testing the simplest physically admissible representation and introduce complexity where necessary.

Model reduction should be informed by analytical and global sensitivity analysis, dimensional analysis, timescale separation, approximation error bounds and parameter identifiability.

For a reference model $M$ and reduced model $\widehat M$, a fundamental objective is to establish whether:

$$ \sup_{z\in\mathcal D} \left\|y_M(z)-y_{\widehat M}(z)\right\|_w \leq\varepsilon $$

over a specified operating domain $\mathcal D$ and approximation tolerance $\varepsilon$, with $\|\cdot\|_w$ a norm scaled per output (outputs have different units).

However, the reduced model should preserve not only consumption estimates but also relevant sensitivities:

$$ \left| \frac{dP_M}{du} - \frac{dP_{\widehat M}}{du} \right| $$

and equivalently for water consumption, alongside physical constraints, operating regimes, thresholds and trade-offs.

> [!warning] Accuracy is not enough
> A model that accurately predicts consumption but fails to preserve its physical relationships, sensitivities, feasibility conditions or operating regimes may be unsuitable for characterization, comparison or decision-making.

Furthermore, distinguish theoretical relevance from empirical identifiability. Knowing which parameters govern physical behavior does not imply that those parameters can be estimated from available observations.

> [!question] Model reduction question
> **What representation is sufficient, for which purpose, under which conditions, and within what tolerance?**

Different applications may require different representations.

## **7. The complete research framework**

I would organize the research into five iterative stages: Stages I–II address Problem 1 (characterization), Stage III Problem 2 (representation), Stage V Problem 3 (optimization); Stage IV validates all three.

**Stage I — Structural characterization**

Establish system boundaries, conservation laws, physical flows, architectural dimensions, fundamental bounds and the simplest admissible models.

**Stage II — Theoretical characterization**

Selectively analyze subsystems and coupled systems under perfect information. Derive conditional mathematical properties, sensitivities, bounds, dynamics, resource interactions and economic implications.

**Stage III — Principled model reduction**

Identify dominant mechanisms, sufficient information, necessary complexity, identifiable parameters and approximation guarantees.

**Stage IV — Numerical and empirical validation**

Test theoretical findings, conduct numerical experiments, validate reference and reduced models against independent observations, quantify errors and construct tractable full-system representations.

**Stage V — Decision-making and optimization**

Investigate alternative objectives, operational policies, heuristics, control strategies and optimization problems under different information and operational assumptions.

These stages are iterative rather than strictly sequential. Numerical and empirical investigations should inform theoretical development and model reduction from the beginning. A property proved for a model is not automatically a property of the physical system or of real operations: Stage IV makes that link.

Existing detailed physical models and simulation frameworks should be leveraged wherever appropriate rather than reconstructed unnecessarily. They should serve as reference models subject to empirical validation, not as unquestionable ground truth.

## **8. Where I would start**

I would begin with the system-wide energy and water balances, followed by a reference architecture and the simplest representation of its consumption (developed in [[Theoretical Characterization]]).

Subsequently, I would prioritize understanding IT electricity and heat generation, heat rejection, heat transport and their interactions.

A manageable initial research problem is the steady-state (memoryless) representation:

$$ \begin{aligned} P_{\mathrm{cool}}&=\phi_a(Q,d,u;\theta)\\ \dot W_{\mathrm{cool}}&=\psi_a(Q,d,u;\theta) \end{aligned} $$

where $Q$ is the thermal load, $d$ represents environmental conditions, and $u$ represents feasible operational decisions. These maps come from the steady-state equations of the cooling subsystem alone, with $Q$ and its other interface quantities prescribed (in general an implicit algebraic system); their existence, uniqueness and admissibility must be established, not assumed. Once the subsystem is connected to the rest of the data center, $Q$ and the other interface quantities become endogenous.

This provides a starting point for deriving physical properties, sensitivities, operating regimes, electricity–water trade-offs and reduced-order representations before progressively integrating additional subsystems and architectures.

## **9. Central research question and contribution**

(Stated with the three research problems, at the top.)

The potential scientific contribution is threefold:

- **Characterization:** Establish what governs electricity and water consumption, individually and jointly.
- **Structural understanding:** Derive which mathematical properties hold, under what conditions, and why (including counterexamples where they fail).
- **Representation sufficiency:** Establish what information and complexity are necessary to preserve those properties for different applications.

The novelty of these contributions must ultimately be established through a comprehensive literature review.

## **Final assessment**

I would retain your original research vision but refine its guiding principle.

The objective should not be to develop the most detailed possible model of a data center. It should be to develop **the most fundamental and comprehensive understanding of the mechanisms governing its electricity and water consumption, at whatever level of detail is necessary to establish reliable conclusions.**

Perfect information is a useful theoretical assumption. Maximum modeling complexity is not a desirable research objective.

The guiding methodology should therefore be:

Physical understanding

Mathematical characterization

Principled simplification

Numerical and empirical validation

Tractable full-system representation

Decision-making and optimization

This makes theoretical understanding and model sufficiency valuable scientific contributions in themselves, while establishing a defensible foundation for eventual full-system modeling and optimization without prematurely assuming what data center operators optimize or how they make decisions.



---

