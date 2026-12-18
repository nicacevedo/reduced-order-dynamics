"""Backward-compatible name for the Almeria adapter (moved to rod/benchmarks/almeria.py)."""
from rod.benchmarks.almeria import *  # noqa: F401,F403
from rod.benchmarks.almeria import (EXTERNAL, ALMERIA_DIR, P_ALMERIA, TowerObs,  # noqa: F401
                                    load_almeria, airflow_published, TowerSite,
                                    saturated_exit_evaporation, implied_airflow, predict, score)
from rod.core.properties import h_fg, twb_from_rh  # noqa: F401
