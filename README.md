# Data center reduced-order dynamics

A physical, topology-configurable energy–water model for evaluation, simulation, estimation and operational optimization on a chosen decision grid. **Current specification: v4.**

## Start here

- [Model specification](docs/model.md) — general dynamics, all subsystem relationships and limits, physical derivations and assumptions.
- [Synthetic reference case](docs/reference_case.md) — closed 10 MW air-cooled IT, water-cooled chiller and wet tower model, explicit parameters and results.
- [Implementation and optimization plan](docs/implementation_plan.md) — first chronological simulator and finite-point MILP with exact switching chemistry.
- [Revision 4 audit](docs/revision_notes_v4.md) and [historical revision 3 notes](docs/revision_notes_v3.md) — decisions, corrections and remaining limits.

The default is algebraic fast equipment with physical slow states. Decision interval and physical dynamics are separate. Model wet/dry and chiller/economizer branches only where installed and coupled by actual temperatures, flows and controls.

## Reproduce the checks

Python 3.12 tested; NumPy and SciPy are required for the plant and independent numerical tests. The dynamics module itself uses the standard library.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python verify_dc_reference.py
```

- [rom_dynamics.py](rom_dynamics.py): dynamics, transport, inventories and chemistry operators.
- [verify_dc_reference.py](verify_dc_reference.py): synthetic steady thermal plant with dynamic chemistry.
- [Verification record](docs/verification.txt): 14 tests passed locally.
- [Reference numerical results](docs/reference_check.txt): three solved points, one rejected command; max scaled residual approximately 3.42e-12.

**Scope:** executable checks establish numerical consistency for stated reduced equations and reference cases, not field validation, a full hybrid simulator or a solved optimization problem. All synthetic plant coefficients must be replaced or justified for site-specific work. No universal accuracy or performance claim is made.
