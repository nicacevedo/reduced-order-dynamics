# Component cards

One card per subsystem; the contract and the evidence states are defined in `docs/contract.md`.

| subsystem | card | code |
|---|---|---|
| IT load | it_load.md | rod/components/it_load.py, rod/inputs/load.py |
| air side | air_side.md | rod/components/air_side.py |
| CHW loop, pumps | chw_loop.md | rod/components/chw_loop.py, rod/components/pumps.py |
| chillers | chiller.md | rod/components/chiller.py |
| wet tower | tower.md | rod/components/tower.py |
| basin / chemistry | basin.md | rod/components/basin.py |
| electrical | electrical.md | rod/components/electrical.py |
| accounting | accounting.md | rod/accounting.py |

Plants: `rod/plants/skeleton.py` (thin swappable wet plant) and `dc_plant.py` (v6 reference, regression).
Benchmarks and inputs: `rod/benchmarks/almeria.py`, `rod/inputs/weather.py`.
