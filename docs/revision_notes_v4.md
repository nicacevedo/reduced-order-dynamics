# Revision 4 — audit and decisions

**Decision:** use v4 as the active specification. It preserves the physical architecture and Appendix A/B derivations of v3 while making the minimum modeling choices and optimization path explicit. The detailed numerical reference is separated into its own document; prior reviewer decisions are retained in [the historical v3 record](revision_notes_v3.md).

| Finding in v3 | Disposition in v4 |
|---|---|
| Abstract discrete $G$ depended only on earlier states, although right-end implicit state closure was recommended. | Use the general interval residual in Eq. (3) with both endpoints; explicit state-transition form is a special solvable case. |
| The key dynamics appeared in different locations, obscuring selection. | Organize around four operators; explicit rule against arbitrary IT-to-rejection delay where cooling decisions are optimized. Retain exact mean versus endpoint distinction and energy conventions. |
| FIR history initialization was described but not explicit. | Derive finite-kernel pending energy (8); verify against pulse-tail and history conservation. |
| Variable flow demands more than selecting a different lag. | Preserve fixed-volume parcel enthalpy and current flow; provide a simple lossless parcel implementation with stagnation and flush tests. Keep mixed-volume model for tractable optimization. |
| Fixed-level chemistry is exact under held inputs but the previous proposed MILP approximation was unnecessarily complex for discrete catalog points. | Derive exact disaggregated-state MILP for discrete held $M,F,c_M$, including zero liquid discharge. Continuous-control solute approximations remain conditional. |
| The reference verified steady thermal points, not the user’s main reduced-order dynamics. | Add reusable tested operators and analytic/IVP/quad comparisons, including 5/30/60-min FOPDT with identical physical delay and lag. |
| Reference hard-coded initial concentration and 1h interval. | Pass boundary concentration, dt and makeup concentration explicitly; test repeated chronological chemistry and resource totals at three decision grids. Report integrated solute mass and level checks. |
| Numerical no-bracket rejection was potentially read as globally proved infeasibility. | Describe root search and scope honestly; skip unsupported low-airflow outlet brackets while scanning; residual failure is distinct from domain/root-search rejection. Neither comprehensive envelope nor uniqueness is proven. |
| Reference had a redundant use of the word independent for structural equation count. | State 39 scalar definitions/equations, not proof of global independence. Actual bracket solutions and residuals reported. |
| Repetition and terminology drift impaired reading. | Rewrite main specification; move example and result tables to dedicated reference document, retain physical derivations/mapping in the master, keep reviewer history out of main narrative. |

## What was not changed

The corrected synthetic power/water operating points, finite-airflow tower closure, heat destinations, dry/wet and integrated/exclusive topology distinctions, actual duty/power map conventions, exact first-order/fractional-delay formulas, TES hot-energy sign and intersample endpoint caveat remain valid within their stated assumptions. Source model families were checked against EnergyPlus 25.2 chiller documentation, 25.1 tower documentation, ASHRAE controls guidance, DOE FEMP tower-water guidance and the LBNL Modelica Buildings 14.0.0 transport references. Inherited bibliographic leads are not a complete source/standard audit.

## Verification and limitations

The local suite has 14 passing tests; see [verification.txt](verification.txt). The reference retains three normal solved operating points and one known unsupported coil command, maximum scaled residual about $3.42\times10^{-12}$; see [reference_check.txt](reference_check.txt). The numerical tests prove neither plant predictive accuracy nor whole-architecture feasibility. No actual measured site data, vendor selections, validated hybrid or off-mode implementation, full optimization solver, or detailed thermal/transient benchmark has been provided. Declare these explicitly in any subsequent result. The active specification is a research-ready foundation and a testable starting instance, not a claim of 100% correctness for all sites and technologies.
