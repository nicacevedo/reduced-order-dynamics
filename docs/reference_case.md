# Synthetic reference plant: 10 MW contained-air plant

**Regression scope.** This is the original setpoint-attaining, positive-flow operating-point model. The v5 [F1 extension](implementation_plan.md) uses the same synthetic maps where applicable, with optional thermal states and supported attained-temperature branches. The old rejected coil command is not a global infeasibility certificate: the extension obtains an attained supply of about 26.62°C at the fully open valve for that same command, rather than claiming 24°C was achieved.

This is a **fully specified illustrative operating-point model**, not an equipment selection or calibrated facility. Its purpose is to give one square, reproducible reference for F1/F2. It is intentionally limited to normal positive-flow, setpoint-attaining operation, with identical parallel water-cooled chillers, a variable-primary CHW loop (no installed bypass in this reference), a single equivalent wet tower, regulated water level and dynamic chemistry. No WSE, dry branch, storage or ASE is installed in this instance; the component sections define their extensions. Time resolution is 1 h in the operating-point numerical check; quasi-steady thermal plant must pass the state-selection criteria in the [model specification](model.md) if re-used at finer steps. At unsupported commands this reference reports rejection rather than predicting failure temperature. A failed numerical search is not proof of physical infeasibility. The saturation rule is defined in the model specification's local-control section; the reference itself only tests the setpoint-attaining branch. All rates here are held representative values except the exact interval-integrated solute balance. All numerical coefficients are invented engineering-proxy values; no claim of vendor data or typicality is made.

## 1. Inputs, parameters and domain

At each interval the prescribed inputs are workload reference electrical power $P_0$, supply air/CHW/CW setpoints $T_{sa},T_{chws},T_{cws}$, active chiller count $N$, airflow ratio $r_a$, CW flow $\dot m_{cw}$, blowdown $B$, weather $T_{db},T_{wb},p$, room dew point $T_{dp,R}$ and makeup quality/temperature $c_M,T_M$. Initial state is $c_{C,0}$; remaining chiller commitments must be supplied if scheduling is optimized. Setpoints below are actual attained values in the feasible branch; local actuators solve for required flows/speed. The reference uses SI units (W, kg/s, m³/s, J, seconds, concentrations kg/m³); temperatures in °C in the stated numerical correlations.

| Input/parameter | Example | Domain/assumption in this proxy |
|---|---:|---|
| $P_0$ | 10 MW | 6–10 MW, temperature-independent workload reference at 24°C, service held fixed |
| $T_{sa},T_{chws},T_{cws}$ | 24, 12, 29°C | 20–26, 10–16, 20–34°C respectively; actual feasibility further constrained |
| $r_a$ | 1.05 | 0.95–1.2; ideal contained aisle, no extra leakage |
| $N$ | 3 | 1–3 identical 4 MW useful-capacity units; no off/cycling operation in reference domain |
| $\dot m_{cw}$ | 600 kg/s | 150–600 total; 150–250 kg/s per active machine |
| $T_{db},T_{wb},p$ | 32°C, 25°C, 101325 Pa | 15–38°C dry bulb; 10–30°C wet bulb, $T_{wb}\le T_{db}$; site pressure 101325 Pa for this example |
| Room dew point | 8°C | entering CHW $\ge T_{dp,R}+1$ K; no humidity sources or ventilation here |
| $c_{p,a},\rho_a,c_{p,w},\rho_w$ | 1006 J/(kg K), 1.2 kg/m³, 4180 J/(kg K), 1000 kg/m³ | constant representative properties |
| Server airflow and IT sensitivity | 830 kg/s at 10 MW, 24°C; 0.03/K airflow, reference server fan share 0.04, incremental leakage slope 0.001/K | synthetic airflow/cubic fan and incremental leakage proxy |
| CRAH fan reference | 0.5 MW at 871.5 kg/s | up to 1 MW, air flow 400–1100 kg/s subject also to the 1 MW cap; upstream of dry coil; all input heats air |
| Coil $UA_{ref}$ | 0.70 MW/K | 75% air resistance, 25% water; exponents 0.65, 0.8; water flow 100–600 kg/s; counterflow approximation |
| CHW pump | $\Delta p_0=250$ kPa, $K_h=1.1\times10^6$ Pa/(m³/s)², $\eta=0.8$ | maximum head 700 kPa and electric 0.6 MW; 80% input reaches fluid; no bypass |
| CW pump | 200 kPa, $\eta=0.8$ | constant head proxy; electric cap 0.2 MW; 80% enters liquid |
| Chiller power map | $COP_{ref}=6.5$, reference lift 28 K, PLR coefficient 0.3 | useful PLR 0.25–1, lift 10–40 K, condenser leaving 20–42°C, CHW per-unit flow 100–220 kg/s; condenser min inlet 20°C; capacity fixed only inside declared map domain |
| Tower thermal/air map | $K_aA_{ref}=1800$ kg dry air/s, speed exponent 0.8, water-flow exponent 0.2, $\dot m_{da,ref}=800$ kg/s, $P_{tf,ref}=150$ kW | coupled finite-airflow enthalpy-potential integral, fan speed 0.2–1, positive rejection, no fan-off mode here |
| Water inventory / quality | $V=150$ m³, $c_M=0.1$ kg/m³, $c_{C,0}=0.4$ kg/m³ | whole open loop; $0\le c_C\le0.5$ kg/m³, conservative tracer |
| Water controls | $B=5$ m³/h, $T_M=20$°C, $d_{drift}=10^{-5}$ | $0\le B\le10$ m³/h, $0\le M\le40$ m³/h; $L=0$, no pretreatment; liquid losses at $T_{cws}$ |
| Electrical distribution | $a_0=100$ kW, $a_1=0.02$, $a_2=3\times10^{-9}$ W⁻¹ | energized distribution chain serving only IT, losses exterior to modeled cooling loop; 0.1 MW exterior auxiliary; facility service cap 16 MW |
| Thermal inventory for time-scale checks | CHW 100 m³, CW 150 m³ | not retained in this coarse steady thermal branch; no dispatchable thermal storage |

The counterflow coil is a synthetic equivalent HX; the tower uses an effective enthalpy-potential integral with a finite airflow, an approximate operating line and saturated exit. These parameters are not vendor ratings or a full Merkel/Poppe simulation. The chiller map’s synthetic PLR penalty is not evidence about optimal staging. Convert all listed water rates from m³/h to m³/s by dividing by 3600 before substituting in the equations. The pump heat allocation, chiller power destination, and tower fan outlet location are explicit. Distribution and auxiliary heat, motor heat not entering fluids, and tower fan electrical dissipation are assumed to reach the exterior outside the modeled thermal/air CVs; if these loads are indoors, their cooling must be added. The IT meter is downstream of distribution and includes server fans.

## 2. Independent equations and solution order

The following variables constitute the square positive-flow reference. Mass flow is denoted by $\dot m$ (kg/s). Setpoints and $N$ are inputs, not unknowns. $c=c_{C,k}$ is a known boundary state. The 39 scalar equations below define the 39 unknowns; auxiliary definitions (e.g., $s_{IT}$, properties, and driving-potential functions) are substituted inline and do not add unknowns. Inequalities are feasibility tests. If a root is not feasible within its declared range, reject the command.

**A. IT (3 unknowns).**

$$
 P^{IT}=P_0[1+0.04(s_{IT}^3-1)+0.001(T_{in}-24)],\qquad
 \dot m_{IT}=830(P_0/10^7)s_{IT},\quad Q^{IT}=P^{IT},\quad s_{IT}=1+0.03(T_{in}-24).
$$

Use this synthetic fan/leakage sensitivity only within $20\le T_{in}\le27$°C and positive flow. It represents incremental server fan/leakage power already inside IT load, not a separate facility load. If a measured server map is available, use it instead.

**B. Air distribution (8 unknowns).**

$$
 \dot m_a=r_a \dot m_{IT},\quad \dot m_{rec}=[\dot m_{IT}-\dot m_a]_+,\quad \dot m_{byp}=[\dot m_a-\dot m_{IT}]_+,
$$
$$
 \dot m_{IT}T_{in}=(\dot m_{IT}-\dot m_{rec})T_{sa}+\dot m_{rec}T_{ex},\quad
 T_{ex}=T_{in}+Q^{IT}/(\dot m_{IT}c_{p,a}),
$$
$$
 T_{ra}=[(\dot m_{IT}-\dot m_{rec})T_{ex}+\dot m_{byp}T_{sa}]/\dot m_a,
$$
$$
 P_{fa}=5\times10^5(\dot m_a/871.5)^3,\quad T_{coil,in}=T_{ra}+P_{fa}/(\dot m_a c_{p,a}).
$$

A/B solve jointly for $T_{in}$ if recirculation; in bypass $T_{in}=T_{sa}$. For the ideal recirculation branch, solve $T_{in}-T_{sa}=(1-r_a)Q^{IT}(T_{in})/[r_a\dot m_{IT}(T_{in})c_{p,a}]$ on the inlet-temperature domain. Reject if there is no admissible root; check monotonicity/regularity or report ambiguity for other maps. The cubic map is a local synthetic sensitivity, not a measured IT curve. All additional hall heat is zero in the reference. Check inlet temperature and flow constraints.

**C. CRAH valve and water port (3 unknowns).**

$$
 Q_{coil}=\dot m_a c_{p,a}(T_{coil,in}-T_{sa}),\quad
 Q_{coil}=\epsilon_{cf}(UA,C^f_{min},C^f_{max})C^f_{min}(T_{coil,in}-T_{chws}),
$$
$$
 UA=\frac{7\times10^5}{0.75(\dot m_a/871.5)^{-0.65}+0.25(\dot m_{chw}/420)^{-0.8}},\qquad
 T_{coil,w,out}=T_{chws}+Q_{coil}/(\dot m_{chw}c_{p,w}).
$$

$C^f_a=\dot m_a c_{p,a}$, $C^f_w=\dot m_{chw}c_{p,w}$; counterflow effectiveness in the model specification's HX appendix, with equal capacity-rate limit. $UA,C^f,\epsilon$ are inline derived expressions, not extra independent unknowns. Solve for smallest feasible positive $\dot m_{chw}$ on the valve's monotone branch; enforce flow and dew-point caps. The thermal duty equals $Q^{IT}+P_{fa}$ by conservation.

**D. CHW pumping and return header (3 unknowns).**

$$
 P_{p,chw}=\frac{(\dot m_{chw}/\rho_w)[250000+1.1\times10^6(\dot m_{chw}/\rho_w)^2]}{0.8},\quad
 H_{chw}=0.8P_{p,chw},\quad T_{chwr}=T_{coil,w,out}+H_{chw}/(\dot m_{chw}c_{p,w}).
$$

Pump heat is placed after the coil before the evaporator. Pressure and electrical caps apply. This explicit header is not a mean loop temperature.

**E. Chiller and condenser (5 unknowns).**

$$
 Q_{ch}=\dot m_{chw}c_{p,w}(T_{chwr}-T_{chws}),\quad p_l=Q_{ch}/(4\times10^6N),
$$
$$
 P_{ch}=\frac{Q_{ch}}{6.5}\frac{(T_{cond,out}+3)-(T_{chws}-3)}{28}[1+0.3(p_l-0.9)^2],
$$
$$
 Q_{cond}=Q_{ch}+P_{ch},\quad T_{cond,out}=T_{cws}+Q_{cond}/(\dot m_{cw}c_{p,w}).
$$

This synthetic **lift-dependent** power map is not an EnergyPlus coefficient set; constant 3 K refrigerant-to-fluid approaches are illustrative. It is algebraically closed in the leaving-condenser temperature and approximates VSD sensitivity; never extrapolate. For imported equipment replace capacity and power jointly (model §5.2), retain actual flow/staging/lift limits. All compressor electricity is assumed to reach condenser. The useful cooling service must be maintained and PLR/flow per active machine within the table.

**F. CW pumping and tower load (4 unknowns).**

$$
 P_{p,cw}=(\dot m_{cw}/\rho_w)200000/0.8,\quad H_{cw}=0.8P_{p,cw},\quad
 Q_{rej}=Q_{cond}+H_{cw},\quad T_{cwr}=T_{cws}+Q_{rej}/(\dot m_{cw}c_{p,w}).
$$

Pump heat is downstream of condenser and upstream of tower. CW supply is chiller entering temperature.

**G. Tower fan and thermal capacity (3 unknowns; coupled to H).** Use the same dry-air mass flow in the thermal and water closures. Let $\xi\in[0,1]$ run from the cold-water/air-inlet end to the hot-water/air-outlet end. Set $Q_a=\dot m_{da}(h_s(T_{out})-h_{in})$ from H, $h_s(T)=h(T,\omega_s(T))$, and approximate the operating line by

$$
 T_w(\xi)=T_{cws}+\xi(T_{cwr}-T_{cws}),\qquad
 h_a(\xi)=h_{in}+\xi Q_a/\dot m_{da},\qquad
 \mathcal D(\xi)=h_s(T_w(\xi))-h_a(\xi).
$$

$$
 K_aA=1800s_t^{0.8}(\dot m_{cw}/600)^{0.2}
 =Q_a\int_0^1\frac{d\xi}{\mathcal D(\xi)},\quad
 \dot m_{da}=800s_t,\quad P_{tf}=150000s_t^3.\tag{R-G}
$$

Require $Q_a>0$, $\min_{0\le\xi\le1}\mathcal D(\xi)>0$, and $0.2\le s_t\le1$. Check the interior minimum (including endpoints) before integration. This is a **Merkel-type effective conductance** proxy, not a literal constant-water-flow Merkel integral: it uses the air duty including makeup/discharge corrections and a linear bulk operating line rather than solving the local evaporating-water flow, temperature and enthalpy fields. Its finite airflow limits attainable heat transfer, and its global balances are closed by H; local pinch and saturation are model-domain checks, not a full second-law or vendor certification. A rated Merkel/Poppe model or joint thermal–airflow map is preferred for design. The fan lies downstream of the measured saturated exit. The reference rejects a demand outside the continuous fan range, rather than simulating cycling or natural convection.

**H. Moist-air and water closure (7 unknowns).** Use the following illustrative saturation correlation within this normal liquid-water temperature domain ($0<T<50$°C), with SI enthalpy reference at 0°C:

$$
 p_{sat}(T)=610.94\exp[17.625T/(T+243.04)],\quad
 \omega_s(T)=0.62198p_{sat}/(p-p_{sat}),\quad
 h(T,\omega)=1006T+\omega(2501000+1860T),\quad h_l(T)=4180T.
$$

Use a thermodynamic wet-bulb approximation for $\omega_{in}$ and inlet enthalpy:

$$
 \omega_{in}=\frac{h(T_{wb},\omega_s(T_{wb}))-\omega_s(T_{wb})h_l(T_{wb})-1006T_{db}}{2501000+1860T_{db}-h_l(T_{wb})},\quad h_{in}=h(T_{db},\omega_{in}),
$$
$$
 D=10^{-5}\dot m_{cw}/\rho_w,\quad F_{liq}=B+D,\quad M=E+F_{liq},
$$
$$
 \dot m_{da}[h(T_{out},\omega_s(T_{out}))-h_{in}]=Q_{rej}+\rho_w[Mh_l(T_M)-F_{liq}h_l(T_{cws})],\quad
 E=\dot m_{da}[\omega_s(T_{out})-\omega_{in}]/\rho_w.
$$

Solve these relations jointly with G for fan speed and saturated exit. For each trial speed, H gives outlet temperature and evaporation; G then provides a scalar conductance residual. Airflow is not an independent fitted evaporation input. Check $0\le\omega_{in}\le\omega_s(T_{db})$, $E\ge0$, outlet temperature/humidity plausible for the selected tower (for this proxy require $T_{wb}\le T_{out}\le T_{cwr}$), and makeup caps. This includes the liquid enthalpy correction from model §6.3; no constant latent fraction is imposed. Saturated exit is a proxy even when these checks pass.

**I. Chemistry (1 next-state unknown).** For positive $F_{liq}$,

$$
 c_{C,k+1}=c_{C,k}e^{-F_{liq}\Delta t/V}+(c_M M/F_{liq})(1-e^{-F_{liq}\Delta t/V}).
$$

For zero $F_{liq}$ use model §6.4. Check both endpoint concentration caps (monotone held-input solution). For integrated discharge mass use $V(c_{C,k}-c_{C,k+1})+\Delta t c_M M$, not a separately approximated concentration-times-flow. $Z=Vc_C$ and CoC are derived, not independent states.

**J. Electrical accounting (2 unknowns).**

$$
 P_{dist}=10^5+0.02P^{IT}+3\times10^{-9}(P^{IT})^2,
$$
$$
 P_{grid}=P^{IT}+P_{dist}+P_{fa}+P_{p,chw}+P_{p,cw}+P_{ch}+P_{tf}+10^5.
$$

**Equation/unknown audit:** A 3, B 8, C 3, D 3, E 5, F 4, G 3, H 7, I 1, J 2 = **39 scalar definitions/equations for 39 unknowns** (38 algebraic quantities plus one next concentration). Inline server airflow factor, UA, capacity rates, saturation properties, air duty, driving-potential profile, CoC and reporting ratios are derived. This count applies to the positive-flow active branch with fixed inputs, not to other architectures or modes; structural squareness does not prove independence globally. The supplied verification solves bracketed scalar equations; global uniqueness or DAE regularity is not proven. Check local rank/conditioning when extending this model. Solution order A/B → C → D → E → F → G/H jointly → I/J. There are implicit loops in A/B, E and H and a scalar valve root in C; G/H form a nested scalar solve (fan speed and outlet temperature). The bracket scan is an implementation choice; it is not a proof that all possible roots are found. A rejected command means this reference solver did not obtain an admissible root; it is not a global infeasibility certificate. If tower outlet setpoint is unattainable and actual $T_{cws}$ becomes an unknown, E/F/G form an additional coupled loop. A general saturated version replaces each setpoint equality with the relevant maximum/minimum actuator active branch, solves actual temperatures and checks safety. Off operation with zero IT/flow and freeze/cycling modes requires explicit off-state maps; this narrow reference does not invent them. For scheduling, F2 uses only the feasible domain; it may not command a saturated point outside the validated envelope.

## 3. Numerical tests and residuals

The accompanying `verify_dc_reference.py` uses SciPy bracketed scalar solves, quadrature and an interior driving-potential check. Run `python verify_dc_reference.py` (NumPy and SciPy required). The equation residual audit uses full precision rather than rounded displayed values. Three feasible operating points and one rejected command are tested. All cases start with the same concentration; they are independent one-hour experiments. The solver now accepts boundary concentration, duration and makeup concentration explicitly for chronological replay. The [reference tests](../tests/test_reference.py) compare a held 60-minute case divided into 5, 30 and 60-minute intervals, including chemistry carryover. This consistency test is not evidence that the algebraic thermal model resolves five-minute transients.

| Input varied from design | Design | Recirculation | Cool part load | Infeasible command |
|---|---:|---:|---:|---:|
| Workload reference, MW | 10 | 10 | 6.5 | 10 |
| CRAH/server airflow ratio | 1.05 | 0.95 | 1.05 | 1.05 |
| CHW supply, °C | 12 | 12 | 13 | 16 |
| CW supply, °C | 29 | 29 | 24 | 29 |
| Active chillers | 3 | 3 | 2 | 3 |
| CW flow, kg/s | 600 | 600 | 400 | 600 |
| Outdoor dry/wet bulb, °C | 32/25 | 32/25 | 20/14 | 32/25 |
| Result | feasible | feasible | feasible | rejected: no coil root bracketed in 100–600 kg/s |

| Quantity | Design | Recirculation | Cool part load |
|---|---:|---:|---:|
| IT power, MW | 10 | 10.02897 | 6.5 |
| Server airflow, kg/s | 830 | 845.4531 | 539.5 |
| CRAH airflow, kg/s | 871.5 | 803.1804 | 566.475 |
| Server inlet, °C | 24 | 24.6206 | 24 |
| Server exhaust, °C | 35.97633 | 36.41209 | 35.97633 |
| CRAH return, °C | 35.40603 | 36.41209 | 35.40603 |
| Coil entering air, °C | 35.97633 | 36.89649 | 35.64699 |
| Coil duty, MW | 10.5 | 10.42035 | 6.637313 |
| CHW flow, kg/s | 435.8026 | 442.2036 | 230.6282 |
| CHW return, °C | 17.87378 | 17.74873 | 19.9588 |
| CHW pump electricity, MW | 0.2499961 | 0.2570853 | 0.08893839 |
| CHW pump heat, MW | 0.1999969 | 0.2056682 | 0.07115071 |
| Chiller useful duty, MW | 10.7 | 10.62602 | 6.708463 |
| Chiller PLR | 0.8916664 | 0.8855019 | 0.8385579 |
| Chiller electricity, MW | 1.641535 | 1.628223 | 0.7928808 |
| CW pump electricity, MW | 0.15 | 0.15 | 0.1 |
| CW pump heat, MW | 0.12 | 0.12 | 0.08 |
| Condenser outlet, °C | 33.92087 | 33.88606 | 28.48645 |
| Tower entering liquid, °C | 33.96871 | 33.93391 | 28.5343 |
| Tower liquid duty, MW | 12.46153 | 12.37425 | 7.581344 |
| Tower air enthalpy gain, MW | 12.8249 | 12.73493 | 7.772936 |
| Fan speed | 0.4457561 | 0.4440634 | 0.2101427 |
| Tower fan power, MW | 0.01328566 | 0.01313488 | 0.001391984 |
| Dry-air flow, kg/s | 356.6049 | 355.2507 | 168.1142 |
| Inlet humidity ratio, kg/kg | 0.01705988 | 0.01705988 | 0.007471877 |
| Saturated air outlet, °C | 32.23303 | 32.21291 | 27.08616 |
| Minimum enthalpy potential, kJ/kg dry air | 10.43927 | 10.33773 | 6.852651 |
| Evaporation, m³/h | 17.90708 | 17.79176 | 9.253272 |
| Drift, m³/h | 0.0216 | 0.0216 | 0.0144 |
| Blowdown, m³/h | 5 | 5 | 5 |
| Makeup, m³/h | 22.92868 | 22.81336 | 14.26767 |
| Concentration after 1 h, kg/m³ | 0.4018635 | 0.4017879 | 0.3962039 |
| Distribution loss, MW | 0.6 | 0.6023198 | 0.35675 |
| Facility electrical power, MW | 13.25482 | 13.17112 | 8.077274 |
| PUE | 1.325482 | 1.313308 | 1.242657 |
| Withdrawal, L/IT kWh | 2.292868 | 2.274746 | 2.195027 |
| Effective latent ratio (approx.) | 0.968458 | 0.9690272 | 0.8266256 |

**Residual audit.** Maximum absolute scaled equation residual (39 equations) by block; scales are fixed SI magnitudes in the script. Root tolerances: absolute $10^{-10}$ (fan speed $10^{-12}$), relative $10^{-13}$; acceptance threshold $10^{-9}$ scaled. Three separately recomputed aggregate thermal balances, level bookkeeping and integrated solute balance are also tested (K1–K5). Many assignments reproduce their defining expressions by construction; residuals primarily certify numerical consistency of root solves and balance accounting, not independent equipment physics. K4 repeats the fixed-level identity; K5 compares inventory change with the time-integrated discharge. Maximum scaled residual across the three cases is $3.42\times10^{-12}$ (acceptance $10^{-9}$). These are numerical consistency tests, not validation against external equipment data.

| Block | Design | Recirculation | Cool part load |
|---|---:|---:|---:|
| A | 0.000e+00 | 0.000e+00 | 0.000e+00 |
| B | 0.000e+00 | 3.638e-16 | 0.000e+00 |
| C | 0.000e+00 | 3.725e-16 | 2.794e-16 |
| D | 0.000e+00 | 0.000e+00 | 0.000e+00 |
| E | 0.000e+00 | 0.000e+00 | 0.000e+00 |
| F | 0.000e+00 | 0.000e+00 | 0.000e+00 |
| G | 4.138e-14 | 3.978e-13 | 7.623e-14 |
| H | 3.412e-12 | 3.418e-12 | 3.165e-13 |
| I | 0.000e+00 | 0.000e+00 | 0.000e+00 |
| J | 0.000e+00 | 0.000e+00 | 0.000e+00 |
| K | 1.863e-16 | 9.313e-16 | 2.794e-16 |

**Interpretation.** At design, net air enthalpy gain is 12.8249 MW versus 12.4615 MW liquid-loop rejection; their difference (0.3634 MW, 2.92% of liquid duty) is the retained makeup/discharge enthalpy correction at the 0°C liquid reference. The effective latent ratio is about 0.968 using $h_{fg}(T_{out})\approx 2501000-2320T_{out}$ J/kg (consistent with the chosen moist-air and liquid enthalpy correlations). It is not constrained to one: in hot, dry conditions air may cool sensibly and supply part of the energy for evaporation. Unlike an imposed latent fraction, the ratio is a consequence of the modeled outlet and airflow. Concentration changes because blowdown is not the equilibrium flow. Recirculation raises inlet temperature and server fan electricity while reducing CRAH airflow; the energy effects depend on both. The deliberately unsupported coil command is rejected, not treated as a successful setpoint. The design PUE excludes cooling of exterior-assigned distribution/motor/auxiliary losses; if those losses occur in conditioned space, PUE and heat rejection must include that burden. The synthetic chiller map and tower conductance are not evidence of optimal equipment staging or actual water performance.


