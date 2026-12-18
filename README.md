# Data center reduced-order dynamics

A physical, topology-configurable energy–water model for evaluation, simulation, estimation and operational optimization on a chosen decision grid. **Current specification: v6.**

## Start here

- [Model specification](docs/model.md) — general dynamics, subsystem relationships, constraints and physical derivations.
- [Synthetic reference case](docs/reference_case.md) — original closed 10 MW setpoint-attaining chiller/wet-tower regression.
- [Implementation and optimization plan](docs/implementation_plan.md) — coupled positive-flow F1 and implemented restricted finite-point MILP with exact held-flow chemistry.
- [Research protocol](docs/research_protocol.md) — resolution selection, estimation, paired comparisons and validation.
- [Sources and datasets](docs/sources.md), [data registry](data/README.md) — checked reference families, synthetic parameters and input provenance.
- **Library layout (one file per subsystem):** `rod/` — `core` (properties, numerics, trace), `components` (it_load, air_side, chw_loop, pumps, chiller, tower, basin, electrical), `plants/skeleton.py` (thin swappable wet plant with a per-component trace), `inputs` (weather, load), `benchmarks/almeria.py`, `accounting.py`. [Component contract](docs/contract.md) and [component cards](docs/components/README.md) (equations, validity, tests, evidence state per option).
- **Results:** [results dashboard](docs/results/dashboard.html) (one page: system, devices, mappings, inputs, annual aggregates and peaks, tower evidence, pilot domain, decision tests, information and transfer; deck figures with data in [docs/results/figures](docs/results/figures/README.md); open locally or via raw HTML preview);
  - [common wet-tower benchmark](docs/results/tower_benchmark.txt) (5 tower options, 4 tests, reproduction of pue_wue's Braun replay);
  - [hot-dry water reversal](docs/results/hot_dry_reversal.txt);
  - [skeleton trace](docs/results/skeleton_trace.txt);
  - [annual coverage in 3 climates](docs/results/skeleton_coverage.txt);
  - [v6 bit-for-bit parity](docs/results/v6_parity.txt);
  - [claims register](docs/evidence/claims_register.md) and [pinned sources](docs/evidence/pinned_sources.md).
- **Earlier evidence:** [tower validation vs Almeria pilot](docs/tower_validation.txt), [ESIF heat/energy/peak profile](docs/esif_profile.txt), [data acquisition status](docs/data_acquisition.md). Fetch data with `python scripts/fetch_external_data.py` (needs `requirements-data.txt`).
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
# rod library experiments (write docs/results/)
python -m experiments.v6_parity          # rod-composed reference == frozen v6 code
python -m experiments.tower_benchmark    # ~15 min
python -m experiments.hot_dry_reversal
python -m experiments.skeleton_trace
python -m experiments.skeleton_coverage  # ~15 min, parallel; per-hour rows to data/derived/
python -m experiments.decision_tests --grid   # ~4 min, parallel: R1 plant grid (18 days x 5 models)
python -m experiments.decision_tests          # seconds: audit, price vs cap, matrix, margins, repair
python -m experiments.pilot_information       # ~2 min: Almería tower, 0/1/2 campaigns held out
python -m experiments.calibration_transfer    # seconds: Houston-matched model used elsewhere
python -m experiments.lever_tests --grid      # ~1 min: 60 days, fast tower models, IT shift 0-30%
python -m experiments.lever_tests             # ~4 min (--quick: ~30 s): lever, fixed caps, information by decisions
python -m experiments.figures                 # deck figures F1-F20 -> docs/results/figures/
python -m experiments.dashboard          # docs/results/dashboard.html (needs the runs above)
```

- [rom_dynamics.py](rom_dynamics.py): standalone dynamics, transport, inventories and chemistry operators.
- [verify_dc_reference.py](verify_dc_reference.py): original synthetic steady thermal plant and exact held chemistry.
- [rod/](rod/__init__.py): component library (see layout above); [dc_plant.py](dc_plant.py) composes the v6 reference plant from it and keeps every v6 name importable.
- [dc_plant.py](dc_plant.py): supported attained-control operating points.
- [dc_simulator.py](dc_simulator.py): chronological integration of optional header/solid states, tracer, timers and resource meters.
- [dc_validation.py](dc_validation.py): compatibility shim for `rod/benchmarks/almeria.py` (measurement adapter, instrument uncertainty, the four common tower tests and scoring).
- [dc_catalog.py](dc_catalog.py): fixed-staging joint-point MILP and F1 replay; [dc_analysis.py](dc_analysis.py): paired comparisons and measurement diagnostics.
- [Verification record](docs/verification.txt): automated tests.
- [Catalog study](docs/catalog_study.txt): synthetic schedule, algebraic and retained-state replay.
- [Reference numerical results](docs/reference_check.txt) and [dynamic step study](docs/dt_study.txt): operating-point and thermal-transient comparisons.

**Scope:** Synthetic positive-flow baseline plus a thin skeleton wet plant (fixed-COP or v6 chiller map; four tower closures calibrated to one rating) run over full years in three measured climates. Only the tower closures are validated against measurements (one pilot tower). Off/free-convection/cycling, full hybrid plant, distributed pipe integration, annual/external validation, variable commitment optimization and thermal/storage scheduling are outstanding. Tracking deviation does not automatically imply hard constraint violation; all map validity and resource limits must be checked. Numerical consistency is not site performance validation.
