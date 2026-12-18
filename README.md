# Data center reduced-order dynamics

A physical, topology-configurable energy–water model for evaluation, simulation, estimation and operational optimization on a chosen decision grid. **Current specification: v6.**

## Start here

- [Model specification](docs/model.md) — general dynamics, subsystem relationships, constraints and physical derivations.
- [Synthetic reference case](docs/reference_case.md) — original closed 10 MW setpoint-attaining chiller/wet-tower regression.
- [Implementation and optimization plan](docs/implementation_plan.md) — coupled positive-flow F1 and implemented restricted finite-point MILP with exact held-flow chemistry.
- [Research protocol](docs/research_protocol.md) — resolution selection, estimation, paired comparisons and validation.
- [Sources and datasets](docs/sources.md), [data registry](data/README.md) — checked reference families, synthetic parameters and input provenance.
- **Evidence:** [tower validation vs Almeria pilot](docs/tower_validation.txt), [ESIF heat/energy/peak profile](docs/esif_profile.txt), [data acquisition status](docs/data_acquisition.md). Fetch data with `python scripts/fetch_external_data.py` (needs `requirements-data.txt`).
- [Revision 6 assessment](docs/revision_notes_v6.md) — disposition of the independent 47-section review.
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
python -m examples.catalog_study
python -m examples.parameter_registry
# external evidence (optional)
python -m pip install -r requirements-data.txt
python scripts/fetch_external_data.py
python -m examples.almeria_tower
python -m examples.esif_profile
```

- [rom_dynamics.py](rom_dynamics.py): standalone dynamics, transport, inventories and chemistry operators.
- [verify_dc_reference.py](verify_dc_reference.py): original synthetic steady thermal plant and exact held chemistry.
- [dc_plant.py](dc_plant.py): supported attained-control operating points.
- [dc_simulator.py](dc_simulator.py): chronological integration of optional header/solid states, tracer, timers and resource meters.
- [dc_validation.py](dc_validation.py): measurement adapters, per-point instrument uncertainty, prescribed-fan tower replay and scoring.
- [dc_catalog.py](dc_catalog.py): fixed-staging joint-point MILP and F1 replay; [dc_analysis.py](dc_analysis.py): paired comparisons and measurement diagnostics.
- [Verification record](docs/verification.txt): automated tests.
- [Catalog study](docs/catalog_study.txt): synthetic schedule, algebraic and retained-state replay.
- [Reference numerical results](docs/reference_check.txt) and [dynamic step study](docs/dt_study.txt): operating-point and thermal-transient comparisons.

**Scope:** Synthetic positive-flow baseline only. Off/free-convection/cycling, full hybrid plant, distributed pipe integration, annual/external validation, variable commitment optimization and thermal/storage scheduling are outstanding. Tracking deviation does not automatically imply hard constraint violation; all map validity and resource limits must be checked. Numerical consistency is not site performance validation.
