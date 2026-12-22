# IT subsystem

From computational work to device power, then server power, heat and airflow, and the hall. Facility notation ($a$, $\theta$, $\eta_{loc}$, $T_{in}$, $P_{IT}$) follows [[About Methodology, Objectives, and Scope]] and [[Theoretical Characterization]].

> [!note] Scope and status
> - **Focus:** the consequences of potentially controllable settings (frequency limits, power caps, power-state policy, active devices, allocation, batching, deferral) for power, delivered service and feasibility. Internal variables and mechanisms are developed only as far as these consequences need. Sensitivities to external inputs and parameters are kept when they determine *when* a consequence changes (e.g., whether a cap binds, cross-derivatives with $T_{in}$).
> - No assumption that operators use these settings or optimize anything: results state what follows *if* a setting is admissible and applied.
> - Mathematical characterization only: definitions, models with stated assumptions, conditional results; no hardware values. Total sensitivities through internal variables follow the implicit-function form (C1 in [[Theoretical Characterization]]).
> - **Status:** IT-A to IT-C drafted; IT-D to IT-H outlined. Results are standard unless stated.

## 0. Chain of sub-boundaries and variable roles

Each part takes the previous part's outputs as given inputs. Temperature enters at IT-D.

| Part | Boundary | Inputs | Outputs | Held fixed |
| --- | --- | --- | --- | --- |
| **IT-A** Workload and service | Work offered to the IT equipment | Arrivals, service requirements, allocation | $x_j(t)$, $B_j(t)$, $\boldsymbol\ell_h(t)$ | – |
| **IT-B** Device power | One device | $\boldsymbol\ell_h(t)$, $\mathbf c_h(t)$ | $o_h(t)$, $P_h(t)$, $L_{jh}$ | Device temperature |
| **IT-C** Server electrical power, energy and heat | One server, from AC input | $P_h(t)$, $P_{fan,s}(t)$, workload $\mathbf x(t)$ | $P_{DC,s}(t)$, $P_{IT,s}(t)$, $E_{IT,s}(t)$, $\dot Q_{IT,s}$; electrical feasibility | Temperatures, airflow, supply configuration |
| **IT-D** Device thermal behaviour | Device and heat sink | Device power, local air temperature and airflow | Device temperature, temperature-dependent power | Airflow |
| **IT-E** Server airflow and fans | Server air path | Pressure difference, fan speed, fan control | Airflow, fan power | – |
| **IT-F** Coupled server steady state | One server | Workload, settings, $T_{in}$, pressure $p$ | Regimes, feasibility, $P_s$, heat, airflow, $T_{out}$ | – |
| **IT-G** Dynamics | One server | Time-varying inputs | Thermal and power transients | – |
| **IT-H** Aggregation | All IT equipment in the hall | Server relationships, allocation, $T_{in,i}$, $p_i$ | $P_{IT}$, heat, $\dot m_{IT}$, $T_{out}$, service | – |

Facility interface (IT-H): inputs $T_{in,i}$, $p_i$; outputs $P_{IT}$, heat, airflow, exhaust temperature, delivered service.

| Role | IT examples | Treatment |
| --- | --- | --- |
| **Commanded settings** $\mathbf c(t)$ (candidate decisions) | per device $\mathbf c_h(t)$: frequency limits, power cap, power-state policy, on/off; across devices: allocation, batching, deferral | primary: consequences characterized |
| **External inputs** | $\lambda_j(t)$ and its temporal structure; workload type; $T_{in}$, $p$ (set by cooling, so only indirectly controllable) | conditions under which consequences change |
| **Internal variables** | realized operating point $o_h(t)$, $x_j(t)$, $B_j(t)$, $\boldsymbol\ell_h(t)$, $\mathbf u_h(t)$, $P_h(t)$, device temperature | mechanisms |
| **Parameters** | capacities as functions of $o_h$, energies per event, background powers, voltage–frequency curves, thermal resistances | shape the relationships |

**Commanded vs. realized.** A setting is a command or a limit; the realized operating point $o_h(t)$ (frequency, voltage, power state actually in effect) is set by local control (governors, firmware; $\eta_{loc}$) within $\mathbf c_h(t)$, and depends on load and, from IT-D, on temperature. A setting adjustable by firmware is not necessarily available to supervisory control.

## IT-A. Workload and service

### A.1. Work, throughput and backlog

| Symbol | Meaning | Units |
| --- | --- | --- |
| $j$ | Work class (inference requests of one model, a training job, web transactions) | – |
| $\lambda_j(t)$ | Offered work rate, in application units (requests, tokens, samples) | work/s |
| $x_j(t)$ | Throughput: rate of completed work | work/s |
| $A_j(t)$, $X_j(t)$ | Cumulative offered and completed work since $t=0$ | work |
| $B_j(t)$ | Backlog | work |
| $\mathbf R_j$ | Service requirements (deadline, latency percentile, reliability) | – |

Lower case: rates; upper case: cumulative amounts and stocks.

$$ \frac{dB_j(t)}{dt}=\lambda_j(t)-x_j(t),\qquad B_j(t)=B_j(0)+A_j(t)-X_j(t),\qquad B_j(t),\,x_j(t)\ge0. $$

- $\lambda_j(t)$ is an input; $x_j(t)$ is not. Work-conserving service gives $x_j(t)=L_j(t)$ while $B_j(t)>0$ and $x_j(t)=\min\{\lambda_j(t),L_j(t)\}$ while $B_j(t)=0$, with $L_j(t)$ the attainable capacity for class $j$ (A.3). Deferral makes $x_j(t)$ a setting within the same bounds.
- **Service equivalence.** Two settings are service-equivalent over $[0,H]$ if they deliver the same $X_j(H)\ \forall j$ and both satisfy $\mathbf R_j$ (at steady state: the same $x_j$). Energy and power comparisons between settings are made only between service-equivalent settings, or report the service difference.
- Work is counted in application units; FLOPs and bytes are device activity.
- Rates suffice for dynamics and power; cumulative amounts are needed for bursty arrivals, deadlines and energy over a horizon. When idle states act, the temporal structure of $\lambda_j(t)$ matters, not only its mean (B.3).

### A.2. From work to device load

| Symbol | Meaning | Units |
| --- | --- | --- |
| $h$ | Device (hardware): CPU, GPU, memory, NIC, drive | – |
| $\boldsymbol\alpha_{jh}$ | Consumption vector: activity on $h$ per unit of class-$j$ work | events/work |
| $\boldsymbol\ell_h(t)$ | Load of $h$: rate of each activity | events/s |

Vectors have one component per activity of $h$ with its own capacity or energy cost (FLOPs at a precision, DRAM activations, bytes, packets, I/O operations), named when needed ($\ell_h^{\text{byte}}$). Inequalities are component-wise; $\oslash$ is component-wise division.

$$ \boldsymbol\ell_h(t)=\sum_j\boldsymbol\alpha_{jh}\,x_j(t), $$
a fluid approximation, valid over time scales long relative to one unit of work.

- **Settings act here through allocation and batching:** they decide which devices serve class $j$ and change $\boldsymbol\alpha_{jh}$ (batching amortizes weight reads; parallelization adds communication). Otherwise $\boldsymbol\alpha_{jh}$ is set by software and hardware and treated as time-invariant; when a setting changes it, write $\boldsymbol\alpha_{jh}(t)$.
- $\boldsymbol\alpha_{jh}\oslash\mathbf L_h$ (time of each resource per unit of work) is the service demand of queueing-network analysis.
- $\boldsymbol\ell_h(t)$ is measured by hardware counters; $\boldsymbol\alpha_{jh}$ must be inferred.

### A.3. Capacity, utilization and throughput bounds

| Symbol                                                          | Meaning                                                                                                       | Units    |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | -------- |
| $o_h(t)$                                                        | Realized operating point of $h$: frequency, voltage and power-state policy in effect, within $\mathbf c_h(t)$ | –        |
| $\mathbf L_h(o_h(t))$                                           | Capacity of $h$ for each activity                                                                             | events/s |
| $\mathbf u_h(t)=\boldsymbol\ell_h(t)\oslash\mathbf L_h(o_h(t))$ | Utilization of each activity                                                                                  | –        |

- **Resource feasibility:** $\sum_j\boldsymbol\alpha_{jh}\,x_j(t)\le\mathbf L_h(o_h(t))\ \ \forall h$. Necessary, not sufficient: attainable throughput can be lower.
- **Bottleneck (one class, generalized roofline):** $x_j(t)\le L_j(t)\le\bar L_j(t)=\min_h\min\big(\mathbf L_h(o_h(t))\oslash\boldsymbol\alpha_{jh}\big)$. For a processor and its memory, $\bar L_j$ is the roofline bound (Williams, Waterman & Patterson, 2009).
- Utilization always names an activity; $h$ is saturated when $\max\mathbf u_h(t)=1$. Operating-system CPU utilization (time not idle) and GPU utilization counters (time a kernel is active; to verify per tool) are not $\mathbf u_h(t)$.
- In standard queueing models latency rises steeply as utilization approaches 1 (e.g., $1/(L-\lambda)$ for M/M/1), so $\mathbf R_j$ keeps admissible utilization below 1.

## IT-B. Device power

**Symbols.** $\uparrow$ increases, $\downarrow$ decreases, $\text{—}$ unchanged, $\pm$ sign not determined; $\Rightarrow$ implies, $\Leftrightarrow$ if and only if, $\forall$ for all, $\land$ and, $\lor$ or. "$\uparrow y\Rightarrow z\downarrow$": raising $y$, all else fixed, lowers $z$.

### B.0. Power model

One device, one work class, one activity that drives power (indices $h$, $j$ dropped until B.2). The device is active; other power states are in B.3.

$$ P(u)=P_0+\Delta P\,g(u),\qquad g(u)=(1-\kappa)u+\kappa u^2,\qquad \Delta P=P_{full}-P_0, $$
$$ u=\frac{\alpha x}{L},\qquad 0\le u\le u_{max}\le1,\qquad P_{full}\ge P_0\ge0,\qquad \kappa\in[-1,1]. $$

| Symbol | Meaning | Example (GPU) |
| --- | --- | --- |
| $P_0$ | active-idle power | W |
| $P_{full}$ | power at $u=1$; extrapolated if $u_{max}<1$ | W |
| $\kappa$ | curvature: where along the load range power rises | – |
| $x$ | accepted workload: rate of completed work | requests/s |
| $\alpha$ | activity per unit of work | FLOP/request |
| $L$ | reference activity capacity of the device | FLOP/s |
| $u$ | utilization: activity rate / capacity | – |
| $u_{max}$ | highest attainable $u$; $<1$ if another resource binds first (A.3) | – |

Three power-curve parameters ($P_0,P_{full},\kappa$) and two workload-to-utilization parameters ($\alpha,L$).

- **One shape parameter covers linear, convex and concave curves:** $\kappa=0$ linear; $\kappa>0$ convex; $\kappa<0$ concave; $\Delta P=0$ constant ($\kappa$ then has no meaning). The family is exactly the set of quadratics on $[0,1]$ that never decrease: $\beta_0=P_0$, $\beta_1=(1-\kappa)\Delta P$, $\beta_2=\kappa\Delta P$, and $\kappa\in[-1,1]\Leftrightarrow\beta_1\ge0\land\beta_1+2\beta_2\ge0$.
- **$\kappa$ moves the power increase towards high or low load:** marginal power is $\Delta P(1-\kappa)$ at $u=0$ and $\Delta P(1+\kappa)$ at $u=1$; the average is $\Delta P$.
- **$u$ is not a utilization counter.** Operating-system CPU utilization and GPU utilization (fraction of time a kernel runs) are not $u$ (A.3); equal counter values can come with very different power.
- **$P$ depends on $x$ only through $u$:** $\dfrac{dP}{dx}=P'(u)\dfrac{\alpha}{L}$. Heavier work = slower device at a fixed curve: $(2\alpha,L)\equiv(\alpha,L/2)$.

### B.1. Mathematical properties

$$ P'(u)=\Delta P\,(1-\kappa+2\kappa u)\ge0,\qquad P''(u)=2\kappa\Delta P,\qquad \frac{dP}{dx}=\frac{\alpha}{L}P'(u),\qquad \frac{d^2P}{dx^2}=\Big(\frac{\alpha}{L}\Big)^2P''(u). $$

- **Curvature decides whether extra work gets more or less expensive as the device fills up:** $\kappa>0\Rightarrow(\uparrow x\Rightarrow dP/dx\uparrow)$; $\ \kappa<0\Rightarrow(\uparrow x\Rightarrow dP/dx\downarrow)$; $\ \kappa=0\Rightarrow dP/dx=\Delta P\,\alpha/L\ \forall x$.

**Parameter sensitivities** (fixed $x$, $\alpha$, $L$):

| Raised | In words | $\partial P/\partial\,\cdot$ | $\partial P'/\partial\,\cdot$ |
| --- | --- | --- | --- |
| $P_0$ | higher idle power | $1-g(u)\in[0,1]$ | $-g'(u)\le0$ |
| $P_{full}$ | higher full-load power | $g(u)\in[0,1]$ | $g'(u)\ge0$ |
| $\kappa$ | more convex | $-\Delta P\,u(1-u)\le0$ | $\Delta P(2u-1)$ |

- **With both endpoints fixed, a more convex curve uses less power at every intermediate load, and shifts the marginal cost to high load:** $\uparrow\kappa\Rightarrow P\downarrow\ \forall u\in(0,1)$; $\ \uparrow\kappa\Rightarrow P'\uparrow$ for $u>\tfrac12$, $P'\downarrow$ for $u<\tfrac12$.
- **Heavier work or a slower device raises power; its effect on the next unit's cost depends on curvature:** $\dfrac{\partial P}{\partial\alpha}=\dfrac{x}{L}P'\ge0$, $\ \dfrac{\partial P}{\partial L}=-\dfrac{u}{L}P'\le0$; $\ \dfrac{\partial}{\partial\alpha}\dfrac{dP}{dx}=\dfrac{\Delta P}{L}(1-\kappa+4\kappa u)$: $\ \kappa\ge0\Rightarrow\uparrow$; $\ \kappa<0\Rightarrow\uparrow\Leftrightarrow u<\dfrac{1-\kappa}{4\lvert\kappa\rvert}$.

**Energy per unit of work** $P/x=\dfrac{\alpha}{L}\dfrac{P(u)}{u}$:
$$ \frac{d}{dx}\frac{P}{x}=\frac{uP'-P}{x^2}=\frac{\kappa\Delta P\,u^2-P_0}{x^2},\qquad u^*=\arg\min_{0<u\le u_{max}}\frac{P}{x}=\begin{cases}\min\Big\{u_{max},\sqrt{\dfrac{P_0}{\kappa\Delta P}}\Big\}, & \kappa\Delta P>0\\[4pt] u_{max}, & \kappa\Delta P\le0\end{cases}\qquad(P_0>0). $$
- **Idle power is spread over more work as load rises; only a convex curve can make a lower load more efficient:** with $u_{max}=1$, the best load is below full $\Leftrightarrow\kappa\Delta P>P_0$; then $\min P/x=\dfrac{\alpha}{L}\big(\Delta P(1-\kappa)+2\sqrt{P_0\kappa\Delta P}\big)$.
- **The best utilization depends only on the power curve; heavier work or a slower device only changes how much workload that is:** interior $u^*$: $\uparrow P_0\Rightarrow u^*\uparrow$; $\uparrow\kappa\lor\uparrow\Delta P\Rightarrow u^*\downarrow$; $\alpha$, $L$: $u^*$ —, $\ x^*=u^*L/\alpha$.

### B.2. Several classes and devices

Device type $h$: $N_h$ identical units, each following B.0. Class $j$: $\alpha_j$ in a common activity unit (e.g., FLOP), $x_j$ accepted by type $h$; $L$: capacity of one unit. Unused units draw $P_{off}\le P_0$ ($0$ if off, $P_{sleep}$ if asleep, $P_0$ if active idle; B.3).

**Shared units:** all classes split equally over $n\le N_h$ active units.
$$ u=\frac{1}{nL}\sum_j\alpha_jx_j,\qquad P_h=n\,P(u)+(N_h-n)\,P_{off}, $$
$$ \frac{\partial P_h}{\partial x_j}=\frac{\alpha_j}{L}\Delta P(1-\kappa+2\kappa u),\qquad \frac{\partial^2P_h}{\partial x_j\,\partial x_k}=2\kappa\Delta P\frac{\alpha_j\alpha_k}{nL^2},\qquad \frac{\partial P_h}{\partial n}=P-uP'-P_{off}=P_0-P_{off}-\kappa\Delta P\,u^2. $$
- **The cost of a class's work depends on everything running on the device:** $\partial P_h/\partial x_j$ is B.1's $dP/dx$ at the **total** $u$; heavier classes cost proportionally more: $\dfrac{\partial P_h/\partial x_j}{\partial P_h/\partial x_k}=\dfrac{\alpha_j}{\alpha_k}$.
- **Convex: more of one class makes every class's next unit of work cost more power; concave: less; linear: no effect. More units weaken the effect:** $\operatorname{sign}\partial^2P_h/\partial x_j\partial x_k=\operatorname{sign}\kappa$; $\ \lvert\partial^2P_h/\partial x_j\partial x_k\rvert\propto1/n$. This interaction is in marginal power only; competition for capacity is separate (B.3).
- **How many units to run.** $n$ is an integer; the exact change from one more unit, at equal service and with $q/(n+1)\le u_{max}$, is
$$ \Delta_nP_h=P_h(n+1)-P_h(n)=P_0-P_{off}-\frac{\kappa\Delta P\,q^2}{n(n+1)},\qquad q=\sum_j\frac{\alpha_jx_j}{L}=nu. $$
  **Every active unit adds idle power; only a convex curve and a busy device can make an extra unit pay:** $\kappa\le0\Rightarrow\Delta_nP_h\ge0\Rightarrow$ run as few units as capacity and $\mathbf R_j$ allow; $\ \kappa>0$: adding a unit lowers power $\Leftrightarrow\kappa\Delta P\,q^2>(P_0-P_{off})\,n(n+1)$.
- **How to split load at fixed $n$:** $\kappa>0\Rightarrow$ equal split minimizes $P_h$; $\kappa<0\Rightarrow$ filling some units first does; $\kappa=0\Rightarrow$ the split does not matter.
- **Assumptions:** no interference ($\partial\alpha_j/\partial x_k=0$); equal split.

**Dedicated units — separate groups do not interact:** class $j$ gets $n_j$ units, $u_j=\alpha_jx_j/(n_jL)$, $P_h=\sum_jn_jP(u_j)+(N_h-\sum_jn_j)P_{off}$ $\Rightarrow$ $\partial^2P_h/\partial x_j\partial x_k=0\ \forall j\ne k$; classes interact only through $N_h$, and each group is B.0–B.1.

### B.3. Operating settings and constraints

**A setting changes the curve and the work-to-utilization conversion together.** For a setting $v$ (frequency, cap, batching, allocation) at fixed $x$:
$$ \frac{dP}{dv}=(1-g)\frac{dP_0}{dv}+g\,\frac{dP_{full}}{dv}-\Delta P\,u(1-u)\frac{d\kappa}{dv}+P'(u)\,u\Big(\frac{\alpha'}{\alpha}-\frac{L'}{L}\Big). $$
The isolated partials of B.1 do not give the sign of such a decision; the terms can offset. How settings change $(P_0,P_{full},\kappa,\alpha,L)$ is the main open question.

- **Governors move the operating point with load:** the measured slope is $dP/dx=\partial P/\partial x+(\partial P/\partial o)(\partial o/\partial x)$; part of a fitted $\kappa$ can come from the second term.
- **A setting at fixed throughput** ($\kappa=0$, energy per unit of work $\varepsilon(v)=\Delta P(v)\,\alpha(v)/L(v)$): $P=P_0(v)+\varepsilon(v)\,x$. Two settings use equal power at $x^*=-\Delta P_0/\Delta\varepsilon$; on either side a different setting is better.

**Capacity:** $x\le x_{max}$, $u\le u_{max}$ (A.3). Beyond $x_{max}$, more offered work adds backlog, not throughput.

**Power cap — a constraint, not part of the curve:** $P(u)\le P_{cap}$. At a fixed curve with $\Delta P>0$ it limits utilization to
$$ u_{cap}=\begin{cases}\dfrac{P_{cap}-P_0}{\Delta P}, & \kappa=0\\[4pt] \dfrac{-(1-\kappa)+\sqrt{(1-\kappa)^2+4\kappa(P_{cap}-P_0)/\Delta P}}{2\kappa}, & \kappa\ne0\end{cases},\qquad x_{cap}=\frac{u_{cap}L}{\alpha}. $$
- **The cap must lie between idle and attainable full power to matter:** $P_{cap}<P_0\Rightarrow$ the device cannot run; $P_{cap}\ge P(u_{max})\Rightarrow$ cap inactive.
- **The cap limits workload; excess demand waits:** $\lambda>x_{cap}\Rightarrow x=x_{cap}$, $P=P_{cap}$, $dB/dt=\lambda-x_{cap}>0$.
- **A higher cap, a faster device or lighter work admits more workload; one extra watt buys more work where marginal power is low** (requires $P'(u_{cap})>0$; with $\Delta P=0$ the cap admits every load or none): $\dfrac{\partial x_{cap}}{\partial P_{cap}}=\dfrac{L}{\alpha P'(u_{cap})}>0$, $\ \dfrac{\partial x_{cap}}{\partial\alpha}=-\dfrac{x_{cap}}{\alpha}$, $\ \dfrac{\partial x_{cap}}{\partial L}=\dfrac{x_{cap}}{L}$.
- **Classes share the cap:** shared units $\Rightarrow\sum_j\alpha_jx_j\le nLu_{cap}$; one unit of class $k$ displaces $\alpha_k/\alpha_j$ units of class $j$; dedicated units $\Rightarrow$ no displacement.
- **Real caps act through frequency,** which changes $L$ and the curve. Regimes: inactive; binding with service kept (power at the cap, throughput unchanged; requires $\partial P/\partial f\big|_x>0$); binding with service reduced (backlog grows).

**Power states — separate from the curve:**
$$ P=\begin{cases}P_{off}, & \text{off}\\ P_{sleep}, & \text{sleep}\\ P(u), & \text{active}\end{cases} $$
- **Sleeping pays only for long enough idle periods:** from active idle, sleep saves energy only for idle periods longer than $\tau_{be}=E_{tr}/(P_0-P_{sleep})$ ($E_{tr}$: energy of the transition). Energy then depends on the distribution of idle periods, not only on mean load, so batching and deferral can change energy at equal service. Wake-up latency must respect $\mathbf R_j$.
- **Race-to-idle:** work $W$ done in an interval $\Delta t$ at operating point $i$ (throughput $x_i$, power $P_i$), resting at $P_r$ otherwise: $E_i=P_r\Delta t+W(P_i-P_r)/x_i+E_{tr,i}$. What matters is energy per unit of work above resting power.

### B.4. Limitations and extensions

- **Plateaus.** An extended power plateau may reflect saturation of power-driving activities, changes in operating conditions, local control or limitations of the chosen utilization variable. The model does not represent it explicitly ($\kappa=-1$ gives zero marginal power only at $u=1$).
- **Piecewise refinement**, only if thresholds change a conclusion: $z=\min\{1,\max\{0,(u-u_0)/(u_1-u_0)\}\}$, $P=P_0+\Delta P\big[(1-\kappa)z+\kappa z^2\big]$; $u_0=0$, $u_1=1$ recovers B.0. An empirical fitting form, not device physics.
- **Several activities:** $P=\mathcal P(\mathbf u)$, $\mathbf u=\boldsymbol\ell\oslash\mathbf L$ (A.3). The additive form $P_0+\sum_k\Delta P_kg_k(u_k)$ is an approximation: it sets $\partial^2P/\partial u_k\partial u_l=0$, excluding interactions through shared voltage and frequency.
- **Temperature** (leakage, fans): IT-D.
- **Evidence:** reported in-sample fits favor a single quadratic over linear and piecewise forms for SPECpower server curves (to verify); no out-of-sample or sensitivity validation yet.

Activities by device (for $\mathbf u$):

| Device | Load $\boldsymbol\ell_h$ | Capacity $\mathbf L_h(o_h)$ | Background power | Energy per event | Main nonlinearities |
| --- | --- | --- | --- | --- | --- |
| **CPU** | instructions, cycles, cache misses | cores × frequency × IPC | uncore, static, C-states | $\propto CV^2$ | governor, boost, C-states, memory stalls |
| **GPU / accelerator** | operations by unit and precision, on-chip traffic, HBM bytes | peak rates, HBM and interconnect bandwidth | static, clocks, idle states | $\sum_bC_ba_bV_b^2$ per cycle ($a_b$: switching activity of block $b$) | roofline regime, power cap, batching |
| **Memory (DRAM, HBM)** | activations, reads, writes | channel bandwidth | by state (active, power-down, self-refresh), refresh | activate–precharge, read/write, I/O | row-buffer hit rate, power-down residency, refresh at high temperature |
| **Network** | bytes, packets | link rate | link and SerDes, nearly constant | small, per packet and byte | low-power idle (IEEE 802.3az) |
| **HDD** | operations, bytes, seeks | IOPS, bandwidth | spindle, electronics | seek, transfer | access pattern, spin-down |
| **SSD** | reads, writes, erases | IOPS, bandwidth | controller, idle states | read, program, erase | write amplification, read/write mix |

Forms are standard; values are hardware-specific and come from measurements or data sheets.

#### Open questions (IT-A, IT-B)

- How settings change $(P_0,P_{full},\kappa,\alpha,L)$ and $u_{max}$ for the hardware and work classes of interest.
- Which settings are exposed to supervisory control on the hardware of interest (frequency limits, caps, power-state policy, batching), and how local control maps them to $o_h(t)$.
- $\boldsymbol\alpha_{jh}$ vs. allocation and batching for the classes of interest.
- Voltage–frequency curves; idle states, transition energies and latencies per device.
- Mapping accelerator utilization counters to $\mathbf u_h$.
- Multi-class interference (shared caches, memory bandwidth).

**Literature (to check before citing):** Fan, Weber & Barroso (2007); Barroso & Hölzle (2007); Williams, Waterman & Patterson (2009), Roofline; Li et al. (2009), McPAT; Leng et al. (2013), GPUWattch; Kandiah et al. (2021), AccelWattch; Micron, DDR power technical note; IEEE 802.3az.

## IT-C. Server electrical power, energy and heat

From device power to the power, energy and heat of one server, and to the workload information they require. **Boundary:** one server $s$, at its power inlet; losses in its power supplies and voltage regulators are IT power; nothing upstream of the inlet is included; $P_{IT}=\sum_sP_{IT,s}$ (IT-H). Device quantities (IT-B) and the completed workload $\mathbf x=(x_1,\dots,x_J)$ refer to server $s$; its coefficients ($F$, $w_h$, $A$, $\mathbf b$, $K$) carry $s$ only when servers are compared (IT-H). Temperatures and airflow are held fixed (IT-D, IT-E). IT-C is an accounting layer, not a step solved before IT-D: IT-C, IT-D and IT-E are solved together in IT-F.

**Status.** Results are exact for the stated models unless marked otherwise; no coefficient is validated yet. Checks: `tests/test_it_server_power.py`.

### C.0. Electrical accounting

$$ P_{DC,s}=P_{base,s}+P_{fan,s}+\sum_h\big[P_h+\mathcal L_{vr,h}(P_h)\big],\qquad P_{IT,s}=\mathcal H(P_{DC,s})=P_{DC,s}+\mathcal L_{ps}(P_{DC,s}). $$

| Symbol | Meaning |
| --- | --- |
| $P_h$ | power of all units of device type $h$ at its electrical boundary (IT-B) |
| $\mathcal L_{vr,h}\ge0$ | voltage-regulator losses not already in $P_h$ ($0$ if $P_h$ includes them, e.g., GPU board power) |
| $P_{base,s}$ | remaining loads, not overlapping $P_h$: motherboard, chipset, BMC, devices not modeled |
| $P_{fan,s}$ | the server's internal fans (IT-E); room cooling units are facility equipment |
| $P_{DC,s}$ | total output of the server's supplies |
| $\mathcal L_{ps}\ge0$; $\mathcal H$ | supply losses; supply input as a function of output |
| $P_{IT,s}$ | server input power at the supply inlets |

- **The balance is exact for this topology; approximation enters only through the loss functions,** which depend on supply configuration, input voltage and temperature (held fixed).
- **Loss models, nested:** none; proportional $\delta_1P$ (constant efficiency $\eta=1/(1+\delta_1)$); affine $\delta_0+\delta_1P$ (efficiency rises with load); quadratic $+\delta_2P^2$ with $\delta_2>0$ (efficiency peaks at $P=\sqrt{\delta_0/\delta_2}$, then falls); measured curve. Use the simplest that does not change a conclusion.
- **Marginal and average efficiency differ.** One more output watt costs $\mathcal H'(P)=\dfrac1\eta-\dfrac{P\eta'}{\eta^2}$ input watts; with affine losses $\mathcal H'=1+\delta_1$, whereas $\eta(P)=\dfrac{P}{\delta_0+(1+\delta_1)P}$.

### C.1. Reduced electrical model

With affine losses and nonnegative coefficients, $\mathcal L_{vr,h}=\delta_{0,vr,h}+\delta_{1,vr,h}P_h$ and $\mathcal L_{ps}=\delta_{0,ps}+\delta_{1,ps}P_{DC,s}$, C.0 reduces exactly to
$$ P_{IT,s}=F+\sum_hw_hP_h+w_fP_{fan,s}, $$
$$ F=\delta_{0,ps}+(1+\delta_{1,ps})\Big(P_{base,s}+\sum_h\delta_{0,vr,h}\Big),\qquad w_h=(1+\delta_{1,ps})(1+\delta_{1,vr,h})\ge1,\qquad w_f=1+\delta_{1,ps}\ge1. $$
$F$ is the fixed base load and fixed conversion loss; $w_h$, $w_f$ are input watts per device or fan watt. Constant efficiency is the case $\delta_0=0$: $w_h=1/(\eta_{ps}\eta_{vr,h})$, $w_f=1/\eta_{ps}$, $F=P_{base,s}/\eta_{ps}$.

- **The coefficients belong to one configuration.** A setting $v$ that changes it (supplies, active equipment) acts through all of them:
$$ \frac{dP_{IT,s}}{dv}=\frac{dF}{dv}+\sum_h\Big(P_h\frac{dw_h}{dv}+w_h\frac{dP_h}{dv}\Big)+P_{fan,s}\frac{dw_f}{dv}+w_f\frac{dP_{fan,s}}{dv}. $$
- **Fixed losses cannot be separated from server input power alone.** $\delta_{0,ps}$, $\delta_{0,vr,h}$, $P_{base,s}$ and device idle powers enter only through $F$ (and $A$, C.2). Prediction needs only the sum; separating its parts needs component measurements or configuration changes.

### C.2. Workload to server power

**Assumptions of C.2:** IT-B.0 for each device type; B.2 shared units with equal split; fixed allocation ($\boldsymbol\alpha_{jh}$), active units $n_h$ and operating modes; no interference; affine losses (C.1); fixed fan power (fixed fan speed and pressure; fails under fan control, IT-E, IT-F); temperatures at the IT-B reference.

Each device type sees the workload through its **demand vector** and **load**:
$$ \sigma_{jh}=\frac{\alpha_{jh}}{L_h},\qquad \boldsymbol\sigma_h=(\sigma_{1h},\dots,\sigma_{Jh})^\top,\qquad q_h=\boldsymbol\sigma_h^\top\mathbf x=n_hu_h. $$
B.2 gives $P_h=n_hP_{0,h}+(N_h-n_h)P_{off,h}+\beta_{1,h}q_h+\beta_{2,h}q_h^2/n_h$, with $\beta_{1,h}=(1-\kappa_h)\Delta P_h$ and $\beta_{2,h}=\kappa_h\Delta P_h$ (B.0). Substituting into C.1:
$$ \boxed{P_{IT,s}(\mathbf x)=A+\mathbf b^\top\mathbf x+\mathbf x^\top K\mathbf x} $$
$$ A=F+w_fP_{fan,s}+\sum_hw_h\big[n_hP_{0,h}+(N_h-n_h)P_{off,h}\big],\qquad \mathbf b=\sum_hw_h\beta_{1,h}\boldsymbol\sigma_h,\qquad K=\sum_h\frac{w_h\beta_{2,h}}{n_h}\boldsymbol\sigma_h\boldsymbol\sigma_h^\top, $$
$$ \nabla P_{IT,s}=\mathbf b+2K\mathbf x,\qquad \nabla^2P_{IT,s}=2K. $$
$A$ (W) is the power at zero workload in this configuration; $b_j$ (J/work) the energy of the first unit of class-$j$ work; $K_{jk}$ (W/(work/s)²) how class $k$ changes the marginal cost of class $j$.

- **The marginal cost of a class depends on the whole mix, through every device it uses.**
- **Classes interact only through shared curved devices:** $K_{jk}=\sum_h(w_h\beta_{2,h}/n_h)\sigma_{jh}\sigma_{kh}$. Power is separable across classes $\Leftrightarrow K_{jk}=0\ \forall j\ne k$ (disjoint devices, linear devices, or cancellation). Dedicated units (B.2) make $K$ diagonal.
- **Curvature:** all $\kappa_h\ge0\Rightarrow K\succeq0$ (convex); all $\kappa_h\le0\Rightarrow K\preceq0$ (concave); mixed signs can make $K$ indefinite.
- **Server overhead raises the most efficient load.** With one class, $P_{IT,s}=A+bx+kx^2$ and energy per unit of work $A/x+b+kx$ is minimized at $x^*=\min\{x_{max},\sqrt{A/k}\}$ if $k>0$, at $x_{max}$ otherwise. $x^*$ grows with $A$, which collects every idle power, base load, fixed loss and fan. With one curved device type, $A\ge w_hn_hP_{0,h}$, so the server optimum lies above the device optimum of B.1. For a general curve, interior optima satisfy $xP'(x)=P(x)$ and need not be unique.
- **In this model curvature is global, which real curves need not be.** One $\kappa_h$ fixes the sign of a device's curvature at every load; measured curves can change sign (convex while frequency ramps up, concave or flat near a power limit). For device-additive power with general curves $g_h$ (C.3),
$$ \nabla^2P(\mathbf x)=\sum_hg_h''(q_h)\,\boldsymbol\sigma_h\boldsymbol\sigma_h^\top, $$
so power is convex (concave) on a region where every $g_h''\ge0$ ($\le0$) over the loads reached. **Every result that depends on a curvature sign** (convexity, split rules, convexity of the cap set, the effect of variability) **is a statement about such a region.**
- **Outside the assumptions the form changes:** fill-first allocation gives a piecewise quadratic; changing $n_h$, modes or allocation changes $(A,\mathbf b,K)$; fan control makes $P_{fan,s}$ depend on $\mathbf x$.
- Comparisons between settings use service-equivalent settings (A.1).

### C.3. Workload information

How many numbers about the workload are needed to know server power, and which ones? The answer depends on where marginal power can point, not on how many workload classes there are.

**Visible and invisible directions.** A direction $\mathbf d$ is a change of workload mix. It is **invisible** to a quantity $Y(\mathbf x)$ if moving along it never changes $Y$; at each point $Y$ changes at the rate $\nabla Y(\mathbf x)^\top\mathbf d$. On an open convex workload domain $\mathcal X$, the invisible directions are exactly those orthogonal to the **sufficient subspace**
$$ S(Y)=\operatorname{span}\{\nabla Y(\mathbf x):\mathbf x\in\mathcal X\}. $$

**Proposition IT-C1 (minimum workload information).** Let $Y$ be differentiable on an open convex $\mathcal X$ (continuous and piecewise differentiable also works, with gradients taken where they exist).
1. **Sufficiency:** for a basis $U$ of $S(Y)$, $Y$ depends on $\mathbf x$ only through $\mathbf z=U^\top\mathbf x$.
2. **Minimality:** if $Y(\mathbf x)=f(V^\top\mathbf x)$ on $\mathcal X$ for *any* function $f$, then $S(Y)\subseteq\operatorname{range}V$. At least $\dim S(Y)$ linear aggregates are needed.

**Proof.** (1) If $U^\top\mathbf x=U^\top\mathbf x'$, then $\mathbf x'-\mathbf x\perp S(Y)$; the segment between them lies in $\mathcal X$, and $Y$ has zero derivative along it. (2) Directions in $\ker V^\top$ leave the aggregates, hence $Y$, unchanged near each $\mathbf x$; so $\nabla Y(\mathbf x)\perp\ker V^\top$, i.e., $\nabla Y(\mathbf x)\in\operatorname{range}V$.

Convexity is used only in (1), to keep the segment inside $\mathcal X$; it suffices that workloads with equal aggregates form connected sets. **No downstream model, however flexible, recovers a direction its aggregates have discarded.**

**Corollary IT-C1.1 (quadratic power).** Under the assumptions of C.2,
$$ S=S(P_{IT,s})=\operatorname{span}\{\mathbf b\}+\operatorname{range}K=\operatorname{range}[\mathbf b\ \ K],\qquad r=\operatorname{rank}[\mathbf b\ \ K], $$
and, with $U$ orthonormal, $P_{IT,s}=A+\tilde{\mathbf b}^\top\mathbf z+\mathbf z^\top\tilde K\mathbf z$, $\tilde{\mathbf b}=U^\top\mathbf b$, $\tilde K=U^\top KU$.
*Proof.* For $\mathbf x_0\in\mathcal X$ and small $t$, $\nabla P(\mathbf x_0+t\mathbf v)-\nabla P(\mathbf x_0)=2tK\mathbf v$, so $\operatorname{range}K\subseteq S$; then $\mathbf b=\nabla P(\mathbf x_0)-2K\mathbf x_0\in S$. Every gradient is a combination of the two.
$\mathbf b$ is the direction that matters for the first unit of work; $\operatorname{range}K$ holds the directions along which marginal cost changes.

**Corollary IT-C1.2 (device-additive power: the physical reading).** Assume
- **S1** fixed linear work-to-load maps, $q_h=\boldsymbol\sigma_h^\top\mathbf x$;
- **S2** additive device power, $P_{IT,s}=A+\sum_hg_h(q_h)$, with continuous, piecewise-differentiable $g_h$ of any shape;
- **S3** quasi-static rates: current rates determine power.

Let $\mathcal N$ be the device types whose $g_h$ is non-affine over the loads reached on $\mathcal X$, and $\mathcal A$ the power-relevant ones that are affine there, with slopes $s_h$ and $\mathbf b_{\mathcal A}=\sum_{h\in\mathcal A}s_h\boldsymbol\sigma_h$. Then
$$ S\subseteq\operatorname{span}\{\boldsymbol\sigma_h\}_{h\in\mathcal N}+\operatorname{span}\{\mathbf b_{\mathcal A}\},\qquad r\le\min\{J,\ \lvert\mathcal N\rvert+1\}. $$
If $\{\boldsymbol\sigma_h\}_{h\in\mathcal N\cup\mathcal A}$ are linearly independent, equality holds: $r=\lvert\mathcal N\rvert+\mathbb 1\{\mathbf b_{\mathcal A}\ne0\}$, and a minimal set of aggregates is $q_h$ for each $h\in\mathcal N$ plus one energy-weighted load $z_{\mathcal A}=\sum_{h\in\mathcal A}s_hq_h$.
*Proof.* $\nabla P=\sum_hg_h'(q_h)\boldsymbol\sigma_h$; affine devices contribute the constant $\mathbf b_{\mathcal A}$. With independence, $q_h$ can be varied alone, and $g_h'$ changes somewhere along the loads reached for $h\in\mathcal N$, which isolates $\boldsymbol\sigma_h$.
Under C.2, $\mathcal N=\{h:\kappa_h\Delta P_h\ne0\}$ and $s_h=w_h\Delta P_h$.

- **Information is set by non-affinity, not by workload diversity or curvature sign.** Each device whose power is not a straight line over its operating range needs its own load; all straight-line devices together need one energy-weighted load. Fifty classes on a server with two non-affine devices need at most three numbers. Convex, concave, S-shaped or plateaued: only "affine or not" matters.
- **Total work, FLOPs or average utilization are generally the wrong aggregates.** If every device is affine, $r=1$ and the exact aggregate is energy-weighted work $\mathbf b^\top\mathbf x=\sum_jb_jx_j$ ($r=0$ if $\mathbf b=0$); total work is exact only if all $b_j$ are equal.
- **With dependent demand vectors** (more device types than classes), $r=\operatorname{rank}[\mathbf b\ K]$ still holds, but a minimal basis need not correspond to individual devices.
- **Several activities per device** (extension of B.4): if a device's power depends on several activity loads, each independent power-driving activity plays the role of a device.

**Example.** Three classes (web, inference, batch) and three devices, with unit slopes for the two linear devices:

| | web | inference | batch | shape |
| --- | --- | --- | --- | --- |
| $\boldsymbol\sigma_{CPU}$ | 1.0 | 0.2 | 0.5 | linear |
| $\boldsymbol\sigma_{GPU}$ | 0 | 1.0 | 0.8 | curved |
| $\boldsymbol\sigma_{mem}$ | 0.3 | 0.6 | 0.2 | linear |

$S=\operatorname{span}\{\boldsymbol\sigma_{GPU},\ \boldsymbol\sigma_{CPU}+\boldsymbol\sigma_{mem}\}$, so $r=2<J=3$: GPU load and combined CPU and memory load determine power. The direction $\mathbf d=(0.06,1.04,-1.3)$ is invisible: it changes neither aggregate, so power is unchanged. Yet it moves $0.38$ units of load from CPU to memory. **Power is blind to this shift; a memory near capacity is not.**

**What changes $r$.**

| Change | Effect on $r$ |
| --- | --- |
| A device becomes non-affine (new operating range, nonlinear regulator loss) | $+0$ or $+1$ |
| Opposite curvatures cancel on a shared direction | can decrease |
| Dedicated instead of shared units | $K$ diagonal: each class with curved units needs its own aggregate. **Allocation changes the information needed** |
| A workload class is added | $+0$, $+1$ or $+2$ (one new row and column of $[\mathbf b\ K]$). $+2$ occurs, e.g., when the new class breaks a cancellation: **a new class can reveal structure the old mix concealed** |
| Strictly increasing supply map $\mathcal H$ | unchanged (C.4) |

**Beyond S1 to S3.** Proposition IT-C1 needs none of S1 to S3; Corollary IT-C1.2 needs all three.

| Mechanism | Breaks | Consequence |
| --- | --- | --- |
| S-shaped curves, plateaus, governor steps, per-device DVFS, fill-first allocation | none (shape only) | IT-C1.2 holds; the quadratic does not |
| Shared control domains (package power limit, shared voltage and frequency, node cap) | S2 | $S\subseteq\operatorname{span}\{\boldsymbol\sigma_h\}$ still, but affine devices may no longer merge |
| Leakage and cross-heating (IT-D); fan control tracking the hottest component (IT-E) | S2 | same; with thermal storage or hysteresis, S3 fails too |
| Interference; load-dependent batching | S1 | gradients rotate with $\mathbf x$, so fixed linear aggregates can fail; device loads remain sufficient as nonlinear functions of $\mathbf x$ |
| Idle states, race-to-idle, bursty arrivals | S3 | timing matters, not only rates |

**Information for other quantities.**
- **Several outputs:** $S(Y_1,\dots,Y_m)=\sum_kS(Y_k)$.
- **Feasibility:** the device loads suffice to evaluate the capacity constraints $q_h\le n_hu_{max,h}$; the minimum is spanned by the $\boldsymbol\sigma_h$ of the nonredundant ones. Power and capacity together are determined by $\operatorname{span}\{\boldsymbol\sigma_h\}_h\supseteq S$. **An aggregate sufficient for power need not decide whether the workload can be served** (example above).
- **Temperature** (conditional on a multi-component IT-D model, not yet established): if temperatures depend on individual device powers through a thermal map that distinguishes them, affine devices cannot be merged, and $S_{th}\supseteq\operatorname{span}\{\boldsymbol\sigma_h\}_{h\in\mathcal N\cup\mathcal A}\supseteq S$.

**Exact versus practical.** Exact equality on an open set also preserves gradients and Hessians; approximation does not in general (within polynomials of fixed degree on a fixed domain, power error bounds derivative error, with constants that grow as the domain narrows). And the exact rank is fragile: any curvature, however small, adds a direction, and measured devices are never exactly affine. The useful object is a **numerical rank**: normalize each class by a representative scale, sample gradients over the operating region $\mathcal R$, count the singular values above a tolerance, and validate the reduced model on other workloads against separate tolerances for power, marginal power and, where it matters, curvature:
$$ \sup_{\mathcal R}\lvert P-\hat P\rvert\le\varepsilon_P,\qquad \sup_{\mathcal R}\lVert\nabla P-\nabla\hat P\rVert\le\varepsilon_g,\qquad \sup_{\mathcal R}\lVert\nabla^2P-\nabla^2\hat P\rVert\le\varepsilon_H. $$
The numerical rank depends on scaling, region and tolerances; it is not a hardware constant. Proposition IT-C1 gives the minimum; the numerical rank decides whether it is useful.

### C.4. Conversion losses: what carries through

For a workload or setting $v$ and any differentiable $\mathcal H$ (C.0):
$$ \frac{dP_{IT,s}}{dv}=\mathcal H'\frac{dP_{DC,s}}{dv},\qquad \frac{d^2P_{IT,s}}{dv^2}=\mathcal H'\frac{d^2P_{DC,s}}{dv^2}+\mathcal H''\Big(\frac{dP_{DC,s}}{dv}\Big)^2,\qquad \nabla P_{IT,s}=\mathcal H'\,\nabla P_{DC,s}. $$

| Property of $P_{DC,s}$ carried to $P_{IT,s}$ | Condition |
| --- | --- |
| sign of a sensitivity | $\mathcal H'>0$ |
| ranking of alternatives on one server and supply configuration | $\mathcal H$ strictly increasing |
| convexity / concavity | $\mathcal H'>0$ and $\mathcal H''\ge0$ / $\mathcal H''\le0$ |
| exact quadratic form (C.2) | $\mathcal H$ affine |
| workload information: $S(P_{IT,s})\subseteq S(P_{DC,s})$ | any $\mathcal H$; equality if $\mathcal H$ strictly increasing |

- **Ranking alternatives on one server needs no supply model;** absolute power, marginal magnitudes, curvature and comparisons across supply configurations do.
- **Supply losses can change the form, not the information.** With $\delta_2\ne0$, $P_{IT,s}$ contains $(\delta_2/N)P_{DC,s}^2$, quartic in $\mathbf x$ when $K\ne0$: C.2 is no longer exact, but the aggregates of C.3 still suffice. A nondecreasing map with flat stretches can lose information.
- **This applies to the supply map only, because it acts after aggregation.** Regulator losses act per device, before aggregation: affine ones enter through $w_h$; nonlinear ones can make an affine device non-affine, adding a direction (C.3), and can reverse rankings when alternatives move power between devices with different regulators.

**Supply configuration: the structure of B.2 again.** $N$ identical active supplies share output $P$ equally, each delivering $y=P/N$ with loss $\delta_0+\delta_1y+\delta_2y^2$; $M$ standby supplies draw $\delta_{sb}$ each:
$$ \mathcal L_{N,M}(P)=N\delta_0+M\delta_{sb}+\delta_1P+\frac{\delta_2P^2}{N}. $$
- **Staging** (one standby supply made active): $\Delta_N\mathcal L=\delta_0-\delta_{sb}-\dfrac{\delta_2P^2}{N(N+1)}$, the form of $\Delta_nP_h$ in B.2 ($P_0-P_{off}\leftrightarrow\delta_0-\delta_{sb}$, $\kappa\Delta P\leftrightarrow\delta_2$, $q\leftrightarrow P$). It lowers losses $\Leftrightarrow\delta_2P^2>(\delta_0-\delta_{sb})N(N+1)$.
- **Load sharing at fixed $N$:** $\delta_2>0\Rightarrow$ the equal split minimizes losses; $\delta_2<0\Rightarrow$ loading fewer supplies does (the B.2 split rule).
- **Active/standby** ($N$ active, $M$ standby; 2N is $M=N$): activating all and sharing lowers losses $\Leftrightarrow\delta_2P^2>(\delta_0-\delta_{sb})N(N+M)$. A load threshold, qualitatively consistent with ITU-T L.1241 §7.1.3, where active/standby is released above a load rate; not a validation of its value.
- **Configuration changes the coefficients:** changing $N$ changes the constant loss by $\delta_0-\delta_{sb}$ per supply and the coefficient of $P_{DC,s}^2$ to $\delta_2/N$. If $P_{DC,s}$ is affine in $\mathbf x$, this adds a rank-one term along $\mathbf b$ to $K$ ($r$ unchanged); otherwise it changes the quartic form.
- **Assumptions:** identical supplies; equal sharing within the active set; fixed $P$; no transition losses; quadratic loss valid over the load range.

**Active device units (B.2) and supplies share one mechanism:** a fixed cost per active element against convex sharing of the load.

### C.5. Electrical feasibility

$$ P_{DC,s}\le P_{DC,max},\qquad P_{IT,s}\le P_{IT,cap}, $$
plus per-rail limits. $P_{DC,max}$ is the capacity of the active supplies; with redundancy, the capacity left after the specified failure (e.g., $N$ of $N+1$). $P_{IT,cap}$ applies when a server cap is set.
- **Under the assumptions of C.2 the cap admits** $\mathcal X_{cap}=\{\mathbf x:A+\mathbf b^\top\mathbf x+\mathbf x^\top K\mathbf x\le P_{IT,cap}\}$: convex if $K\succeq0$, not in general otherwise; empty if $P_{IT,cap}<A$.
- **One class,** $P=A+bx+kx^2$ on $[0,x_{max}]$: $P_{IT,cap}<A\Rightarrow$ infeasible; $P_{IT,cap}\ge P(x_{max})\Rightarrow$ cap inactive; otherwise, if $b+2kx>0$ on $(0,x_{max})$, the cap is $x\le x_{cap}$ with the unique root
$$ x_{cap}=\begin{cases}\dfrac{P_{IT,cap}-A}{b}, & k=0\\[4pt]\dfrac{-b+\sqrt{b^2+4k(P_{IT,cap}-A)}}{2k}, & k\ne0\ (\text{convex or concave}).\end{cases} $$
- **The cap limits completed work, not offered work.** Offered demand beyond it becomes backlog (A.1, B.3): power is flat in offered demand once the cap binds, but its dependence on completed work is unchanged.
- **The feasible workload is the intersection** with IT-A capacity and service requirements and device caps (B.3). Electrical limits depend on $\mathbf x$ only through $S$; together with capacity, through $\operatorname{span}\{\boldsymbol\sigma_h\}_h$ (C.3).
- **A binding limit does not by itself determine the response** (frequency, allocation, backlog): local control, B.3 regimes and IT-F.

### C.6. Energy and variability

$$ E_{IT,s}(t)=\int_t^{t+\Delta t}P_{IT,s}(\tau)\,d\tau. $$
Under the assumptions of C.2, with coefficients fixed over the interval and power following workload without delay, exactly
$$ \frac{E_{IT,s}(t)}{\Delta t}=P_{IT,s}(\bar{\mathbf x})+\operatorname{tr}(K\Sigma_x), $$
with $\bar{\mathbf x}$, $\Sigma_x$ the mean and covariance of $\mathbf x(\tau)$ over the interval.
- **At equal completed work, schedules differ in energy only through $\operatorname{tr}(K\Sigma_x)$,** since equal $\Delta X_j(t)\ \forall j$ fixes $\bar{\mathbf x}=\Delta\mathbf X/\Delta t$:
  - $K\succeq0$ (convex): variability costs energy; smoothing (deferral) saves it;
  - $K\preceq0$ (concave): concentrating work saves energy;
  - $K=0$ (linear): timing does not matter, $E_{IT,s}=A\,\Delta t+\sum_jb_j\Delta X_j(t)$;
  - $K$ indefinite: it depends on which classes vary together.
- **For arbitrary variability, mean workload determines energy $\Leftrightarrow K=0$;** for a given schedule it suffices when $\operatorname{tr}(K\Sigma_x)=0$. Mean and covariance always suffice here.
- **For general curves the sign survives, exactly, region by region.** By Jensen's inequality, if power is convex on the convex hull of the workloads visited, variability cannot lower average power at a fixed mean; if concave, it cannot raise it. The magnitude is approximately $\tfrac12\operatorname{tr}(\nabla^2P(\bar{\mathbf x})\Sigma_x)$ while curvature changes little over that hull.
- **Not covered:** power states, changing $n_h$ or frequency, transitions (B.3), thermal and fan dynamics (IT-G); each can reverse the sign.
- Across servers with identical coefficients in one regime, the same identity holds with the cross-server covariance (IT-H); differing coefficients add further terms.

### C.7. Power to heat

At steady state, for the server as a control volume, neglecting energy leaving as work or signals:
$$ \dot Q_{IT,s}=P_{IT,s}. $$
- **No separate workload-to-heat model is needed:** every sensitivity in C.2 to C.6 is also a total-heat sensitivity, $\partial\dot Q_{IT,s}/\partial x_j=\partial P_{IT,s}/\partial x_j$.
- **Conservation fixes the total heat, not where it goes:** $\dot Q_{air}+\dot Q_{liquid}+\dot Q_{other}=P_{IT,s}$. Air-cooled, steady flow, constant $c_p$, no other heat paths: $P_{IT,s}=\dot mc_p(T_{out}-T_{in})$. Location and split: IT-D, IT-F.
- **In transients heat lags power** through stored energy (IT-G).

### C.8. Open questions

- Which coefficients are identifiable from server measurements: $(A,\mathbf b,K)$, supply and regulator losses.
- How much of the sufficient information is measurable with hardware counters (A.2), and the numerical rank of real servers across configurations.
- Whether the reduced form stays accurate as allocation, power states, fan control and temperature change; which settings change $F$, $w_h$ and the supply configuration.
- $P_h$ and the location of losses stay separate for IT-D.

**Literature** (roles differ; none validates the quadratic workload model): ITU-T L.1241 (09/2023), server PSU architectures (N, 2N, N+M), load sharing, active/standby; 80 PLUS generalized test protocol, PSU efficiency at specified load points; SPEC SERT, server-level power and performance, not PSU-specific.

## IT-D to IT-H (to develop; draft material below)

- **IT-D:** device temperature vs. power and airflow; leakage–temperature feedback; validity of IT-B.
- **IT-E:** fan maps, pressure, fan power, fan control.
- **IT-F:** coupled regimes, thresholds, feasibility, sensitivities to $T_{in}$ and $p$.
- **IT-G:** thermal time constants, heat-release lag, power-state and governor dynamics.
- **IT-H:** aggregation to the hall; workload distribution; heterogeneity; facility interface.

> [!warning] Draft material
> The following was written before the chain above. It covers IT-D to IT-H for a scalar, fixed-computing-mode server model ($M_{IT,0}$), takes the workload side as a single utilization $U$ with $P_{dyn}=P_{dyn,0}+\beta U$, and uses its own labels (IT1–IT5, E1–E6) and section numbers. It must be revised to use IT-A and IT-B before it is relied on.


#### 5.1.1. Notation, assumptions and equations

| Symbol                               | Meaning                                                                                                                             | Units  | Role                        |
| ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------- | ------ | --------------------------- |
| $\lambda$, $\mu(f)$, $X$             | Offered work rate; service capacity at frequency $f$; delivered throughput                                                          | work/s | input; relationship; output |
| $U$                                  | Processor utilization (processor-bound model)                                                                                       | –      | derived                     |
| $f$, $V$                             | Clock frequency and supply voltage (computing mode)                                                                                 | Hz, V  | local control               |
| $T_{in}$                             | Actual server inlet air temperature (not a CRAH setpoint)                                                                           | °C     | interface input             |
| $p$                                  | Actual pressure at server inlet minus outlet; equals $\Delta P_c$ only if pressure is uniform in each space; $p>0$ assists the fans | Pa     | interface input             |
| $T_j$                                | Temperature of the thermally limiting component                                                                                     | °C     | state                       |
| $T_j^{sp}$, $T_{j,max}$              | Fan-control target; maximum admissible component temperature                                                                        | °C     | $\eta_{loc}$; $\theta$      |
| $\omega\in[\omega_{min},1]$          | Fan speed, fraction of maximum                                                                                                      | –      | local control               |
| $\dot m=M_f(\omega,p)$               | Server air mass flow (fan map)                                                                                                      | kg/s   | interface output            |
| $\dot m_{min}(p)$, $\dot m_{max}(p)$ | $M_f(\omega_{min},p)$, $M_f(1,p)$                                                                                                   | kg/s   | derived                     |
| $P_{dyn}(U)$                         | Temperature-independent power of the limiting component, $\beta=\partial P_{dyn}/\partial U>0$                                      | W      | relationship                |
| $P_{leak}(T_j)$                      | Leakage power of the limiting component                                                                                             | W      | relationship                |
| $P_{cmp}=P_{dyn}+P_{leak}$           | Power of the limiting component                                                                                                     | W      | derived                     |
| $\varphi(\dot m,p)$                  | Fan power needed to move $\dot m$ at pressure $p$                                                                                   | W      | relationship                |
| $P_0$; $P_{up}\le P_0$               | Other server power (constant, including power-supply losses); part of it dissipated upstream of the limiting component              | W      | parameters                  |
| $R_{th}(\dot m)$                     | Component-to-local-air thermal resistance                                                                                           | K/W    | relationship                |
| $C_j$                                | Heat capacity of the component and heat sink                                                                                        | J/K    | parameter                   |
| $T_{out}$                            | Mixed exhaust air temperature                                                                                                       | °C     | interface output            |

$\dot m$ here is server airflow, not the economizer mode $m$ of §1.2.

**Assumptions** ($M_{IT,0}$):
- **A1 (lumped):** one limiting component, the same throughout; its air is preheated by a fixed $P_{up}$; fan heat upstream of it and variable conversion losses are excluded (E2 relaxes this). Neglects, e.g., memory refresh power rising at high temperature.
- **A2 (air):** uniform inlet conditions; constant $\rho$ and $c_p$ (E3 relaxes this); forward flow. Inlet environmental limits (e.g., ASHRAE class, humidity) are separate constraints.
- **A3 (heat):** at steady state, all of $P_s$ leaves as heat in the exhaust air: $Q_{air}=P_s$ (neglects heat through the chassis, radiation and changes in the air's mechanical energy).
- **A4 (fans):** on a regular branch, $\partial M_f/\partial\omega>0$ and $\partial M_f/\partial p\ge0$; $\varphi$ is $C^2$ with $\varphi_{\dot m}>0$, $\varphi_{\dot m\dot m}\ge0$, $\varphi_p\le0$ (derivatives at fixed $\dot m$).
- **A5 (thermal resistance):** $R_{th}$ is $C^2$, positive, strictly decreasing and convex (e.g., $R_0+r_1\dot m^{-n}$, $n>0$, from a convective coefficient $h_c\propto\dot m^{\,n}$).
- **A6 (leakage):** $P_{leak}\ge0$ is $C^2$, nondecreasing and convex in $T_j$ (approximately exponential for subthreshold leakage; a local model, not a universal law).
- **A7 (fan control, idealized):** at intermediate speed the fans hold $T_j=T_j^{sp}<T_{j,max}$; at minimum speed $T_j\le T_j^{sp}$; at maximum speed $T_j\ge T_j^{sp}$. Real firmware is often table-based, multi-sensor or hysteretic (E1).
- **A8 (computing mode):** $f$, $V$ fixed: boost disabled or pinned, no power cap; $P_{dyn}=U\alpha C_{sw}V^2f$ plus idle power, so $\beta=\alpha C_{sw}V^2f$ (CMOS switching power: activity $\alpha$, switched capacitance $C_{sw}$). With opportunistic boost, $f$ rises with thermal and power headroom and power and throughput change together (E4).

**Steady-state equations:**
$$ \begin{aligned} P_s&=P_{dyn}(U)+P_{leak}(T_j)+\varphi(\dot m,p)+P_0\\ T_j&=T_{in}+G(\dot m,T_j,U),\qquad G=\frac{P_{up}}{\dot m c_p}+R_{th}(\dot m)\,P_{cmp}\\ T_{out}&=T_{in}+\frac{P_s}{\dot m c_p} \end{aligned} $$
Two quantities govern all sensitivities:
$$ D=1-\frac{\partial G}{\partial T_j}=1-R_{th}P_{leak}'=1-\gamma_{IT},\qquad \chi=-\frac{\partial G}{\partial\dot m}=\frac{P_{up}}{\dot m^2c_p}-R_{th}'P_{cmp}>0. $$
$D$ is the leakage-feedback regularity margin; $\chi$ is the cooling effectiveness of additional airflow. At fixed $T_j$ and $\omega$, $P_s$ is affine in $U$; the empirical model $P_s=P_{idle}+(P_{peak}-P_{idle})U$ (Fan, Weber & Barroso, 2007) is this special case, not a general property.

**Fan example.** System loss $\Delta p=\zeta\rho v^2$ with $v=\dot m/\rho$, fan head $\zeta\rho v^2-p$, constant fan efficiency $\eta_f$:
$$ \varphi(\dot m,p)=\frac{\dot m}{\rho\,\eta_f}\left(\frac{\zeta\dot m^2}{\rho}-p\right), $$
increasing and convex in $\dot m$ while the fan head is positive, with $\varphi_p=-\dot m/(\rho\eta_f)<0$; at $p=0$ it reduces to the affinity law $\varphi\propto\dot m^3$. It does not apply to stopped fans, reverse flow or negative head.

**Regimes** (fixed $U$, $p$):

| Regime | Fans | $T_j$ | Marginal power mechanism |
| --- | --- | --- | --- |
| R1 | minimum speed | $\le T_j^{sp}$, floating | leakage |
| R2 | controlling | $=T_j^{sp}$ | fans |
| R3 | maximum speed | between $T_j^{sp}$ and $T_{j,max}$, floating | leakage |
| R4 | – | no admissible equilibrium in this computing mode | requires a mode, throttling or protection model (E4) |

#### 5.1.2. Proposition IT1 — Fixed airflow: equilibrium and comparative statics

**Assumptions:** A1–A6, A8; $\dot m$ and $p$ fixed (R1, R3, or any fixed fan speed).

**Equilibrium:** $T_j$ solves $\Phi(T_j)=T_j-T_{in}-G(\dot m,T_j,U)=0$, with $\Phi'=D$ and $\Phi(T_{in})<0$. If $T_{in}<T_{j,max}$ and $D>0$ on $[T_{in},T_{j,max}]$, an admissible equilibrium exists if and only if $\Phi(T_{j,max})\ge0$, and it is unique.

**First order:** $D\,dT_j=dT_{in}-\chi\,d\dot m+R_{th}\beta\,dU+\dfrac{dP_{up}}{\dot m c_p}$, so at fixed $\dot m$:
$$ \frac{\partial T_j}{\partial T_{in}}=\frac1D,\quad \frac{\partial T_j}{\partial U}=\frac{R_{th}\beta}{D},\quad \frac{\partial P_s}{\partial T_{in}}=\frac{P_{leak}'}{D},\quad \frac{\partial P_s}{\partial U}=\frac{\beta}{D},\quad \frac{\partial T_j}{\partial P_{up}}=\frac{1}{\dot m c_pD}. $$

**Second order** (affine $P_{dyn}$):
$$ \nabla^2_{(T_{in},U)}P_s=\frac{P_{leak}''}{D^3}\begin{bmatrix}1&R_{th}\beta\\ R_{th}\beta&(R_{th}\beta)^2\end{bmatrix}\succeq0. $$
$P_s$ is jointly convex in inlet temperature and utilization on any convex region where $D>0$, and the mixed derivative is nonnegative: the marginal power of workload grows with inlet temperature, and vice versa.

**Airflow trade-off** (fixed $T_{in}$, $U$, $p$):
$$ \frac{\partial T_j}{\partial\dot m}=-\frac{\chi}{D},\qquad \frac{\partial P_s}{\partial\dot m}=\underbrace{\varphi_{\dot m}}_{\text{fan}}-\underbrace{\frac{P_{leak}'\chi}{D}}_{\text{avoided leakage}},\qquad \frac{\partial^2P_s}{\partial\dot m^2}=\varphi_{\dot m\dot m}+P_{leak}''\Big(\frac{\partial T_j}{\partial\dot m}\Big)^2+P_{leak}'\frac{\partial^2T_j}{\partial\dot m^2}\ge0, $$
with $\partial^2T_j/\partial\dot m^2=(G_{\dot m\dot m}+2G_{\dot mT}T_{j,\dot m}+G_{TT}T_{j,\dot m}^2)/D\ge0$ (each term is nonnegative under A5–A6).

**Proof:** $\Phi$ is strictly increasing; intermediate value theorem; implicit differentiation, using $D+R_{th}P_{leak}'=1$.
**Interpretation:** leakage amplifies the effect of inlet temperature *and* workload by $1/D$; what matters is the temperature derivative of leakage, not its share of power. More airflow lowers server power if and only if $\varphi_{\dot m}<P_{leak}'\chi/D$; if $P_s$ is strictly convex in $\dot m$ (e.g., $\varphi_{\dot m\dot m}>0$), there is at most one interior power-minimizing airflow (convexity alone allows an interval of minimizers) (a physical property; it does not imply that firmware finds it). Leakage makes server power convex in utilization even when switching power is linear, which the affine utilization model omits. The trade-off is documented experimentally (e.g., Zapater et al., 2013); novelty is not claimed.
**Limitations:** fixed airflow; single node; fixed computing mode.

**Corollary IT1.1 — Leakage fold.** Since $P_{leak}$ is convex, $\Phi$ is concave. For $P_{leak}=L_re^{k_L(T_j-T_r)}$ at fixed $\dot m$, $U$, $\Phi$ is maximal at
$$ T_f=T_r+\frac{1}{k_L}\ln\frac{1}{k_LR_{th}L_r},\qquad \text{where } D=0, $$
and there are two roots, one or none as $T_{in}$ is below, at or above $T_{in,f}=T_f-P_{up}/(\dot m c_p)-R_{th}P_{dyn}-1/k_L$. The lower root has $D>0$, the upper $D<0$. A real server may throttle or shut down before this point; it is a possible equilibrium-loss mechanism, not evidence that it occurs. If $0\le R_{th}P_{leak}'\le\bar\gamma<1$ on a domain, leakage amplifies temperature sensitivities by at most $1/(1-\bar\gamma)$.

#### 5.1.3. Proposition IT2 — Fan control (R2)

**Assumptions:** A1–A8; the required airflow lies strictly between $\dot m_{min}(p)$ and $\dot m_{max}(p)$.

**Result:** $T_j=T_j^{sp}$ and $G(\dot m,T_j^{sp},U)=T_j^{sp}-T_{in}$, which has exactly one solution since $G$ is strictly decreasing in $\dot m$. Then
$$ \chi\,d\dot m=dT_{in}+R_{th}\beta\,dU-D\,dT_j^{sp}+\frac{dP_{up}}{\dot m c_p},\qquad \frac{\partial\dot m}{\partial p}=0, $$
$$ \frac{\partial P_s}{\partial T_{in}}=\frac{\varphi_{\dot m}}{\chi}>0,\quad \frac{\partial P_s}{\partial U}=\beta\Big(1+\frac{\varphi_{\dot m}R_{th}}{\chi}\Big)>0,\quad \frac{\partial P_s}{\partial p}=\varphi_p\le0,\quad \frac{\partial P_s}{\partial T_j^{sp}}=P_{leak}'-\frac{\varphi_{\dot m}D}{\chi}. $$
**Curvature:** $\dfrac{\partial^2\dot m}{\partial T_{in}^2}=\dfrac{G_{\dot m\dot m}}{\chi^3}\ge0$ and $\dfrac{\partial^2P_s}{\partial T_{in}^2}=\dfrac{\varphi_{\dot m\dot m}}{\chi^2}+\dfrac{\varphi_{\dot m}G_{\dot m\dot m}}{\chi^3}\ge0$: airflow and power are increasing and convex in $T_{in}$. In utilization, $\dfrac{\partial^2\dot m}{\partial U^2}=\dfrac{G_{\dot m\dot m}\dot m_U^2+2G_{\dot mU}\dot m_U}{\chi}$ with $G_{\dot mU}=R_{th}'\beta<0$: no general sign.

**Exhaust temperature:**
$$ \frac{d}{dT_{in}}\Big(\frac{P_s}{\dot m c_p}\Big)=\frac{\dot m\varphi_{\dot m}-P_s}{\dot m^2c_p\chi}. $$
The exhaust temperature rise falls if and only if $\dot m\varphi_{\dot m}<P_s$; with $\varphi\propto\dot m^3$, if and only if $P_{fan}/P_s<1/3$ (exact only for that representation).

**Interpretation:** in R2, inlet temperature and workload raise power through the fans; leakage is held fixed. Two workload mechanisms differ by regime: $\beta/D$ at fixed airflow (leakage), $\beta(1+\varphi_{\dot m}R_{th}/\chi)$ under fan control (fans); neither is generally larger. Pressure assistance lowers server fan power without changing the required airflow; the corresponding CRAH work must be counted before a facility conclusion. A higher component target trades fan power against leakage, with no general sign; it is a local controller setting, not an operator decision in $a_1$.
**Limitations:** idealized control (A7); fixed mode (A8); constant density.

**Corollary IT2.1 — Closed form.** If $R_{th}=R_0+r_1/\dot m$ and $P_{cmp}^*=P_{dyn}(U)+P_{leak}(T_j^{sp})$, with $Z=T_j^{sp}-T_{in}-R_0P_{cmp}^*>0$:
$$ \dot m=\frac{P_{up}/c_p+r_1P_{cmp}^*}{Z},\qquad \frac{\partial^2\dot m}{\partial U^2}=\frac{2R_0\beta}{Z}\frac{\partial\dot m}{\partial U}\ge0,\qquad \frac{\partial^2\dot m}{\partial T_{in}\partial U}=\frac{r_1\beta+2R_0\beta\dot m}{Z^2}>0. $$
On this branch $P_s$ is convex in $T_{in}$ and in $U$ separately, with a positive mixed derivative (joint convexity is not established). Valid only while the target is attainable ($Z\to0$ needs unbounded airflow).
*Counterexample:* with $P_{up}=0$, $R_{th}=R_a-b\dot m$ ($b>0$, positive on a restricted interval; A5 holds with $R_{th}''=0$) and affine increasing $\varphi$, $\dot m=[R_a-(T_j^{sp}-T_{in})/P_{cmp}^*]/b$ is concave in $U$ and $\partial^2\dot m/\partial T_{in}\partial U<0$. So workload convexity in R2 is not general.

#### 5.1.4. Proposition IT3 — Regime structure and thermal feasibility

**Assumptions:** A1–A8; $D>0$ for all $T_j\le T_{j,max}$ and $\dot m\in[\dot m_{min},\dot m_{max}]$; $T_j^{sp}<T_{j,max}$.

**Result:** with
$$ T^{(1)}=T_j^{sp}-G(\dot m_{min},T_j^{sp},U),\quad T^{(2)}=T_j^{sp}-G(\dot m_{max},T_j^{sp},U),\quad T^{(3)}=T_{j,max}-G(\dot m_{max},T_{j,max},U): $$
1. $T^{(1)}<T^{(2)}<T^{(3)}$; R1: $T_{in}<T^{(1)}$; R2: $T^{(1)}\le T_{in}\le T^{(2)}$; R3: $T^{(2)}<T_{in}\le T^{(3)}$; R4: $T_{in}>T^{(3)}$.
2. For every $T_{in}\le T^{(3)}$ (and all other constraints satisfied) the equilibrium is unique; it is continuous across the boundaries.
3. $\dfrac{\partial T^{(k)}}{\partial U}=-R_{th}\beta<0$, $\dfrac{\partial T^{(k)}}{\partial P_{up}}=-\dfrac{1}{\dot m c_p}<0$, $\dfrac{\partial T^{(k)}}{\partial p}=\chi\dfrac{\partial\dot m_{min/max}}{\partial p}\ge0$ (at the corresponding airflow); $\partial T^{(1)}/\partial T_j^{sp}=D(\dot m_{min},T_j^{sp})>0$.
4. Thermally admissible utilization (affine $P_{dyn}=P_{dyn,0}+\beta U$):
$$ U\le U_{th}(T_{in},p)=\frac{1}{\beta}\left[\frac{T_{j,max}-T_{in}-P_{up}/(\dot m_{max}c_p)}{R_{th}(\dot m_{max})}-P_{dyn,0}-P_{leak}(T_{j,max})\right], $$
an affine boundary in $(T_{in},U)$; intersect with $0\le U<1$ and all other constraints. If $U_{th}<0$, even idle operation is inadmissible in this mode.
5. Over R1–R3, $P_s(T_{in})$ is continuous and nondecreasing (strictly if $P_{leak}'>0$) and convex within each regime. With one-sided slopes $S_{leak}=P_{leak}'/D$ and $S_{fan}=\varphi_{\dot m}/\chi$ at the boundary point, it is convex across both boundaries if and only if $S_{leak}\le S_{fan}$ at $T^{(1)}$ (airflow $\dot m_{min}$) and $S_{fan}\le S_{leak}$ at $T^{(2)}$ (airflow $\dot m_{max}$). Neither condition is guaranteed: increasing server power can be nonconvex, with a lower marginal slope after the fans saturate.
6. At fixed fan speed (R1, R3), pressure acts through airflow:
$$ \frac{\partial T_j}{\partial p}=-\frac{\chi}{D}\frac{\partial\dot m}{\partial p}\le0,\qquad \frac{\partial P_s}{\partial p}=\varphi_p+\Big(\varphi_{\dot m}-\frac{P_{leak}'\chi}{D}\Big)\frac{\partial\dot m}{\partial p}, $$
whose sign is not determined; do not interchange it with the R2 derivative.
7. At fixed airflow, $\partial T_{out}/\partial T_{in}=1+P_{leak}'/(\dot m c_pD)\ge1$.
8. In R1–R3, $X=\lambda$: equal throughput, not necessarily equal latency or reliability.

**Proof:** (1) $G$ decreases in $\dot m$; $T^{(3)}-T^{(2)}=\int_{T_j^{sp}}^{T_{j,max}}D\,dT_j>0$ at $\dot m_{max}$. (2) IT1 in R1 and R3, IT2 in R2; under A7 the equilibria coincide at the boundaries. (3)–(4) differentiate or rearrange the threshold expressions. (5) a continuous piecewise-convex function is convex if and only if its slope does not drop at the joints. (6)–(7) IT1.
**Interpretation:** the IT term of C2 is nonnegative under these assumptions, and regime-dependent; workload, upstream heat and containment pressure move the thresholds. If $D>0$ fails before $T_{j,max}$, use the actual roots: a fold (IT1.1) can remove the equilibrium before the nominal limit.

#### 5.1.5. Proposition IT4 — Dynamics and heat-release lag (fixed airflow)

**Model:** $C_j\dot T_j=P_{cmp}(T_j,U(t))-\dfrac{T_j-T_{loc}}{R_{th}}$, $T_{loc}=T_{in}+\dfrac{P_{up}}{\dot m c_p}$; heat to the air $Q_{air}=\dfrac{T_j-T_{loc}}{R_{th}}+\varphi+P_0$ (fans and other components quasi-static).
**Result:**
- (a) An equilibrium with $D>0$ is locally exponentially stable with $\tau_{IT}=C_jR_{th}/D$; $D<0$ is unstable; $D=0$ is inconclusive by linearization. If $D>0$ on an interval containing the unique equilibrium, trajectories starting in it converge to it. In IT1.1 the lower root is stable and the upper unstable.
- (b) $P_s-Q_{air}=C_j\dot T_j$. For small perturbations, $T_j$ responds to $T_{in}$, and $Q_{air}$ to $P_{dyn}$, as first-order lags with static gain $1/D$ and time constant $\tau_{IT}$ (matching IT1). A step in workload changes electrical power at once; heat reaches the air with a lag of order $\tau_{IT}$, while fan and other heat can respond promptly.

**Proof:** linearization gives $\delta\dot T_j=-\frac{D}{C_jR_{th}}\delta T_j+\frac{\delta T_{in}}{C_jR_{th}}+\frac{\delta P_{dyn}}{C_j}$; the right-hand side equals $-\Phi(T_j)/(C_jR_{th})$, positive below and negative above the root.
**Limitations:** one node; fixed airflow (with fans controlling, closed-loop dynamics depend on $\eta_{loc}$ and are not established); several time constants in real servers.

#### 5.1.6. Proposition IT5 — Aggregation to the hall

For servers $i=1,\dots,n$ with inputs $(U_i,T_{in,i},p_i)$:
$$ P_{IT}=\sum_iP_{s,i},\qquad Q_{IT,air}=P_{IT},\qquad \dot m_{IT}=\sum_i\dot m_i,\qquad T_{out,mix}=\frac{\sum_i\dot m_iT_{in,i}}{\dot m_{IT}}+\frac{P_{IT}}{\dot m_{IT}c_p}. $$
1. **Exact linear case:** identical $P_{idle}$, $\beta$, fixed $T_j$, $\omega$ and mode give $P_{IT}=nP_{idle}+\beta\sum_iU_i$; total utilization suffices only here.
2. **Heterogeneity gap:** for identical servers in one regime where $P_s$ is convex in $T_{in}$ (R2; or R1/R3 at common airflow), $\overline{P_s(T_{in,i})}\ge P_s(\bar T_{in})$, and in R2 also $\overline{\dot m_i}\ge\dot m(\bar T_{in})$. If $0\le c_-\le\partial^2P_s/\partial T_{in}^2\le c_+$ on that interval,
$$ \frac{c_-}{2}\operatorname{Var}(T_{in})\le\overline{P_s(T_{in,i})}-P_s(\bar T_{in})\le\frac{c_+}{2}\operatorname{Var}(T_{in}). $$
3. **Joint inputs:** at fixed airflow, $T_j$ depends on $T_{in}+R_{th}\beta U$, so the covariance of inlet temperature and utilization, not inlet variance alone, governs the leakage gap; to second order the gap is $\tfrac12\operatorname{tr}(\nabla^2P_s\,\mathrm{Cov})$.

**Proof:** sums; Jensen's inequality; Taylor's theorem with bounded curvature (first-order terms cancel after averaging).
**Interpretation:** a model driven by mean inlet temperature underestimates IT power and airflow; which totals, variances, covariances or regime fractions suffice is a representation question (Problem 2).
**Limitations:** across regime boundaries convexity can fail and the sign of the gap is open; means cannot certify each server's thermal feasibility.

#### 5.1.7. Extensions: where $M_{IT,0}$ holds and where it fails

- **E1. Finite-gain or table-based fan control.** With an airflow law $\dot m=\mathcal F(T_j,T_{in},U,p)$ on a smooth branch, $D_c=D+\chi\mathcal F_{T_j}$ and
$$ \frac{\partial P_s}{\partial T_{in}}=\frac{P_{leak}'(1-\chi\mathcal F_{T_{in}})+\varphi_{\dot m}(\mathcal F_{T_j}+D\mathcal F_{T_{in}})}{D_c}. $$
With pure feedback ($\mathcal F_{T_{in}}=0$, $\mathcal F_{T_j}\ge0$, $D>0$) the slope is a weighted average of the fixed-airflow slope $P_{leak}'/D$ and the fan-control slope $\varphi_{\dot m}/\chi$, with weights $D/D_c$ and $\chi\mathcal F_{T_j}/D_c$; it tends to the R2 slope as the static gain grows. With inlet feedforward, $\chi\mathcal F_{T_{in}}>1$ makes $T_j$ fall as $T_{in}$ rises, and the sign of the power slope is open. Table-based firmware can jump between equilibria; hysteresis needs controller state. No global continuity, convexity or uniqueness follows for arbitrary firmware.
- **E2. Other mechanisms.** For a general rise $G(\dot m,T_j,\kappa)$ and power $\mathcal P(\dot m,T_j,\kappa)$, with $\kappa$ any parameter (fan or power-supply preheat, voltage, hardware): $(1-G_{T_j})\,T_{j,\kappa}=T_{in,\kappa}+G_{\dot m}\dot m_\kappa+G_\kappa$ and $P_{s,\kappa}=\mathcal P_\kappa+\mathcal P_{T_j}T_{j,\kappa}+\mathcal P_{\dot m}\dot m_\kappa$; set $\dot m_\kappa=0$ at fixed airflow, use the fan map at fixed speed, or $T_{j,\kappa}=0$ under ideal control. Every added mechanism enters as an explicit derivative, and $D>0$, $\chi>0$ must be re-established.
- **E3. Air density.** $\rho\propto1/T_{abs}$ at fixed pressure. In the fan example at $p=0$, $\varphi\propto\dot m^3/\rho^2$, so at fixed mass flow $\partial\ln\varphi/\partial T_{abs}=2/T_{abs}$ (about 0.7 %/K): a direct increase in fan power with inlet temperature. At fixed speed, mass flow also falls; thermal resistance and fan efficiency may change too.
- **E4. Computing modes, DVFS, throttling.** For each mode $k$ (frequency, voltage, power cap, allocation), repeat IT1–IT3. The equal-service feasible modes are $\mathcal K_{eq}=\{k:\ \mu_k>\lambda$, service, thermal and electrical constraints hold$\}$; that a feasible mode exists does not mean the governor selects it. At fixed delivered work, $P_{dyn}(f)=\alpha C_{sw}\lambda V(f)^2f/\mu(f)$ and
$$ \frac{d\ln P_{dyn}}{d\ln f}=1+2\frac{d\ln V}{d\ln f}-\frac{d\ln\mu}{d\ln f}: $$
with $\mu\propto f$ and fixed $V$, switching power at fixed work does not depend on frequency, although it rises with $f$ at fixed utilization. Utilization, demand and delivered work are not interchangeable in derivatives. Throttling (R4) need not reduce throughput if capacity remains above demand; latency may still worsen. With throughput changing, compare energy per unit work $e=P_s/X$, which still does not guarantee equal quality of service.
- **E5. Power supplies.** Replace the constant loss in $P_0$ by $P_s=P_{dc}/\eta(P_{dc})$, with $H'=(\eta-P_{dc}\eta')/\eta^2$. Signs carry over if $H'>0$; convexity if, in addition, $P_{dc}\mapsto P_s$ is convex. If conversion losses preheat the limiting component, update $G$ as well.
- **E6. Several components.** $\mathbf T=T_{in}\mathbf 1+\mathbf b+\mathsf R[\mathbf P_{dyn}+\mathbf P_{leak}(\mathbf T)]$, with nonnegative thermal-resistance matrix $\mathsf R$ (including cross-heating) and $\mathsf J=\mathsf R\,\mathrm{diag}(P_{leak,i}')$. At a regular equilibrium $\mathbf T_\kappa=(I-\mathsf J)^{-1}[\dots]$; if the spectral radius of $\mathsf J$ is below 1, $(I-\mathsf J)^{-1}=\sum_k\mathsf J^k\ge0$, so nonnegative thermal perturbations raise every temperature: the matrix form of $1/D$. This is local; global existence and uniqueness need, e.g., a contraction on a temperature box. With multi-sensor fan control the active limit can change, creating kinks.

#### 5.1.8. Summary, interfaces and open questions

| Derivative (within a regime) | R1, R3: fixed fan speed | R2: fan control |
| --- | --- | --- |
| $\partial T_j/\partial T_{in}$ | $1/D$ | $0$ |
| $\partial\dot m/\partial T_{in}$ | $0$ | $1/\chi$ |
| $\partial P_s/\partial T_{in}$ | $P_{leak}'/D\ge0$ | $\varphi_{\dot m}/\chi>0$ |
| $\partial T_j/\partial U$ | $R_{th}\beta/D$ | $0$ |
| $\partial\dot m/\partial U$ | $0$ | $R_{th}\beta/\chi$ |
| $\partial P_s/\partial U$ | $\beta/D$ | $\beta(1+\varphi_{\dot m}R_{th}/\chi)$ |
| $\partial P_s/\partial p$ | sign open (IT3.6) | $\varphi_p\le0$ |
| Convexity of $P_s$ in $T_{in}$ | yes | yes |
| Convexity of $P_s$ in $U$ | yes (affine $P_{dyn}$) | not general (IT2.1) |
| Exhaust temperature rise vs. $T_{in}$ | nondecreasing | falls iff $\dot m\varphi_{\dot m}<P_s$ |

**Interfaces.** From heat collection: $T_{in,i}$, local $p_i$ (and density, humidity if retained). To electrical: $P_{IT}$. To heat collection: $\dot m_{IT}$, $Q_{IT,air}$ and $T_{out}$ (with storage in dynamics). To outputs: delivered service and feasibility. The server uses no water directly; its effect on water use is indirect and has no general sign. For C2, with $u=T_{sa}^{sp}$:
$$ \frac{dP_{IT}}{du}=\sum_i\Big[\frac{\partial P_{s,i}}{\partial T_{in,i}}\frac{dT_{in,i}}{du}+\frac{\partial P_{s,i}}{\partial p_i}\frac{dp_i}{du}\Big], $$
nonnegative if inlet temperatures do not fall as $u$ rises and the pressure term is not negative. HAC alone establishes neither; perfect supply tracking, no recirculation or heat pickup and fixed local pressure give $dT_{in,i}/du=1$, $dp_i/du=0$.

**Status.** For specified $P_{dyn}$, $P_{leak}$, $R_{th}$, $M_f$, $\varphi$, constants $P_{up}$, $P_0$, $c_p$, a fixed computing mode, ideal fan control and the conditions of IT3, the equilibrium is unique on its feasible domain and determines $(T_j,\dot m,P_s,Q_{air},T_{out},X)$, with its thresholds, sensitivities, curvature and aggregation properties. This closes $M_{IT,0}$, not IT equipment in general.

**Open:** constitutive laws and their validity domains for the chosen equipment class; firmware fan logic, DVFS governors and multi-component behavior (E1, E4, E6); latency; liquid-cooled IT (outside $a_1$). Next: heat collection (§5.3), deriving $T_{in,i}$, $p_i$, CRAH airflow and power, and recirculation from the IT interface.

**Literature anchors** (mechanisms; the deductions above follow from the stated equations): Fan, Weber & Barroso (2007), *Power Provisioning for a Warehouse-sized Computer*; Zapater et al. (2013), *Leakage and Temperature Aware Server Control for Improving Energy Efficiency in Data Centers* (DATE); ASHRAE Handbook—HVAC Applications, ch. *Data Centers and Telecommunication Facilities*; ASHRAE Handbook—HVAC Systems and Equipment, ch. *Fans*. Further sources (server inlet-temperature power measurements, server pressure-differential studies, PSU efficiency standards) to be verified before citing.


---


Hi! I agree. I am going to write the cleaned version in the Overleaf.

Sorry I just checked my Slack. The presentations and chats from last week were very insightful, and led me to lock in for hours to think properly and more deeply about some problems that the current approach has, and how to approach them.

It would be helpful to have your thoughts on this:

Less problematic: We are neglecting all the actual dynamics of the data center (steady-states and almost no losses). I think this covers Saurabh’s concern about the different time scales of the decisions (e.g., computing allocation v/s rejecting heat on wet v/s dry decisions). It also covers Dirk’s comment about internal storage  of energy in IT room (walls, air, etc.).  For example, in the energy dynamics: we were not considering any:
Energy storage: internal energy accumulation
Energy transport/transfer: heat transfer and work, and it’s timing and delays
Energy conversion: Energy added/removed through conversion, like electrical power dissipated as heat or heat extracted by cooling

The same is true for almost everything in the DC. E.g., computation also has different capacities, bandwidth, and latency for different devices and different hardware (storage/memory, communication and transfers between devices, request->computation).
Solution: This is not that hard to tackle. We can just model in a simplified way the effect of storage and transport (with some time delays for effect to be reflected in later steps of the DC chain), so we could basically continue doing exactly the same framework, but with these extra details in the model, or even ignore them for now if not critical (just assume steady dynamics).
More problematic: We’ve been tackling (for a while) this problem from the central planner and optimization perspective, in order to get the simulations and the tradeoffs between energy and water. The big problem is that here we are assuming that DC optimize all the systems together, when in reality they could be optimizing only for subsystems of the datacenter, or some parts of it may not be even optimizing at all. It is still a good academic exercise, but I think the problem here is that we cannot really get any ground truth or real signal from data centers since we never have “optimal” traces of what they do (nor for the whole DC, nor for the subparts of it). In order to get some real and reliable insights, and simulations, and conclusions, I think we should split the process in 3 stages (or even 3 research questions that are it’s own thing):
Economical/mathematical characterization: assume some architecture of the datacenter (this defines the physics, devices, and the chain of subparts of the DC), and use arbitrary inputs, efficiencies, curves, operating states, and potential “decisions” of each subpart of the DC. This is not assuming any optimal decisions/policy. Is just model this without any number, and get the economical/mathematical insights we can get from possible values/signs/sensitivities/caps/etc. for each of the possible scenarios of these arbitrary quantities.
The main question could be: “How does a data center behave under given architectures, operating conditions, external inputs, and internal decisions?”
The good thing is that if we establish this general/arbitrary modeling and conclusions, then we can test on the real datasets we have, if the properties and conclusions really hold.
Data center and information representation: Once we get properties, conditions, insights, and conclusion from the characterization, we probably can establish more easily, depending on the case, the different complexities and amount of information we need to get certain conclusions, insights, properties, and characterize what we actually need to get the most relevant ones for power/water or quantities that we are interested about.
The main question could be: “What is the minimum information and mathematical complexity necessary to reproduce its relevant behavior and consequences?”
Again, this could be potentially tested / verified with the data traces we have (they have different information, granularity, etc. → do our conclusions for that amount of information hold?)
Estimation/Simulations/Optimization: Given the conclusions and understanding from the a. and b., how could/should a data center be operated under different objectives, constraints, inputs, architectures, etc.?

None of this means dropping the useful framework, modeling, insights, or next steps we had in mind. It just goes back a bit to the more insightful and trackable form of the problem, so that we can have the appropriate insights, then the appropriate characterization of amount of info, and finally see what we can do with those conclusions.

I am very convinced about this perspective, so I’ve been working on defining this framework more properly and in detail; and also on getting insights from part a. (characterization), which serves 2 purposes right now: (1) get real insights that don’t need to assume a specific/exact data center information nor data estimations, to answer the question of this part, but also (2) have a proper check and characterization of the full chain of processes we have been modeling so far.

Again, it would be super helpful to get your insights on this!