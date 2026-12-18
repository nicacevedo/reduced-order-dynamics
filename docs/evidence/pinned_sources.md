# Pinned revisions and documents (step 0)

Frozen 2026-12-18. Claims in `claims_register.md` cite these exact revisions.
Data files are pinned separately by SHA-256 in `data/external/MANIFEST.csv`
(written by the fetch and import scripts) and described in `data/source_register.csv`.

## Code

| Item | Revision | Note |
|---|---|---|
| ROD v6 baseline | `main` @ `d9e69106b8d6e7ca9d3b3c405739de9ad4d3a1e2` | Spec v6, 10 MW synthetic reference plant. Frozen as the regression configuration (`tests/test_reference.py`, `docs/reference_check.txt`). |
| ROD phase-1 branch | `phase1-tower-validation` @ `65717282147583fd2fca027fa1551fcd8a426419` | Tower validation harness and data register, before the component extraction. |
| `pue_wue` | `work-2026-12-11` @ `5ebcc18ff779d2dbc905b9659ef863627b1043dc` | 10 untracked paths at freeze, including `cooling_fidelity/`, `ResearchRegistry/2026-12-14/` (OR01) and the R2/R3 deck builds. Untracked results cannot be reproduced from git. |

Blobs of the `pue_wue` files that the claims depend on (at the commit above):

| File | Blob |
|---|---|
| `PUE/SPECpower_full_suite_bundle/cooling_sim.py` (P/W/C reference chain) | `c2dfb04b5bc52be1da418ed8eb09b2fea862093d` |
| `PUE/SPECpower_full_suite_bundle/refine_water_validation.py` (Braun W0) | `b3caf79fe9e2eba18e8f4086e752cc583ca55420` |
| `PUE/SPECpower_full_suite_bundle/Reference_sensitivity/q4_days.csv` | `9d792f25a564a9eabdc6d443ea5ee01ece058456` |
| `independent_reference_audit/cooling_validation/README.md` (CV06 Almería replay) | `4366ab4ae2e5c9fa618118f9dd25ce7255c5d0fe` |
| `independent_reference_audit/chiller_gate4/benchmark.py` (167 catalog pairs) | `873abceded17f56fd48bd620efcf42669804fdb1` |

## Documents reviewed (local copies, not redistributed)

| Document | SHA-256 |
|---|---|
| J-WAFS group meeting deck, 14 Dec (134 pages), `JWAFS_group_meeting_Final (1).pdf` | `c43db27c4b8857c6f4f74b967dfe22fe00e7e5994fe053a673c89071bafe133f` |
| Mini report 3, `Update (Mini report) (3).pdf` (24 pages) | `53dae85438b50d477440df38526d2cd2b14e6bd0263781265439ecb347fd17cb` |
| Mini report 4, `Update (Mini report) (4).pdf` (17 pages, superseded by report 3) | `3743a68efbd60df643b1ebb00b3c220473ff8dd16abce82d965179797439a527` |
| Workshop deck, 2 Dec, `JWAFS_workshop_12.2.26 (1).pptx` | `d83d52bd2f62000f28de5fc0df5fccff0086c43c6bbc94073c76939b001d12d0` |
| Research bank v11 checksum list, `data_center_research_v11/SHA256SUMS.txt` | `fd9386b48ed29b44b2f4ccdba4889c530acb14592566229f5b426d556daa1300` |
| Research bank v12 QA record, `data_center_research_v12/QA_v12.json` | `853c69929bee2c05277ff800fd69d48270284b2ba224ed02675f10f695aca132` |

## `pue_wue` experiments kept as historical comparison artifacts

Not ported. Cited by path at the commit above: the reference chain `cooling_sim.py`
(P3-W0-C3) and its question scripts (`reference_questions.py`, outputs in
`Reference_sensitivity/q*.csv`); the independent audit folders
(`independent_reference_audit/{cooling_validation,cooling_gates,cooling_gate3,chiller_gate4,phase1..5,solver_benchmark}`);
the untracked `cooling_fidelity/` and OR01 outsider-response results.
ROD re-implements an experiment only through its own components, and then
classifies each historical result as reproduced, changed, reversed or unsupported.
