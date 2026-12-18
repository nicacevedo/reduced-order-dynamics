# Data center reduced-order dynamics

A physical, topology-configurable energy–water model for evaluation, simulation, estimation and operational optimization on a chosen decision grid. **Current specification: v5.**

## Start here

- [Model specification](docs/model.md) — general dynamics, subsystem relationships, constraints and physical derivations.
- [Synthetic reference case](docs/reference_case.md) — original closed 10 MW setpoint-attaining chiller/wet-tower regression.
- [Implementation and optimization plan](docs/implementation_plan.md) — coupled positive-flow F1 and finite-point MILP with exact held-flow chemistry.
- [Revision 5 assessment](docs/revision_notes_v5.md), [revision 4 audit](docs/revision_notes_v4.md), [revision 3 notes](docs/revision_notes_v3.md) — review dispositions and limitations.

Decision interval and physical time constants are independent. Retain physical inventories when they materially affect constraints or predictions; use actual installed topology and attainable local-control outputs.

## Reproduce the checks

Python 3.12 tested; NumPy and SciPy required. The dynamics module itself uses the standard library.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python verify_dc_reference.py
python -m examples.dt_study
```

- [rom_dynamics.py](rom_dynamics.py): standalone dynamics, transport, inventories and chemistry operators.
- [verify_dc_reference.py](verify_dc_reference.py): original synthetic steady thermal plant and exact held chemistry.
- [dc_plant.py](dc_plant.py): supported attained-control operating points.
- [dc_simulator.py](dc_simulator.py): chronological integration of optional header/solid states, tracer, timers and resource meters.
- [Verification record](docs/verification.txt): 23 tests.
- [Reference numerical results](docs/reference_check.txt) and [dynamic step study](docs/dt_study.txt): operating-point and thermal-transient comparisons.

**Scope:** Synthetic positive-flow baseline only. Off/free-convection/cycling, full hybrid plant, distributed pipe integration, annual validation and an implemented optimizer are outstanding. Tracking deviation does not automatically imply hard constraint violation; all map validity and resource limits must be checked. Numerical consistency is not site performance validation.
