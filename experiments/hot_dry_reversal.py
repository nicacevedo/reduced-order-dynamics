"""Hot-dry water reversal: is "+3 C -> 1.80 to 1.71 L/kWh" physics or a closure artefact?

python -m experiments.hot_dry_reversal > docs/results/hot_dry_reversal.txt

Claim checked (pue_wue mini report 3, p. 21): on the synthetic hot-dry day,
+3 C on the weather lowers tower water per kWh of rejected heat from 1.80 to
1.71 L/kWh. "Water" there is W0 Braun evaporation (cooling_sim.py V_cons), not
makeup, so the ratio to all-latent evaporation (~1.48 L/kWh) is ~1.2: air
sensible cooling must supply part of the latent heat.

Setting (pue_wue cooling_sim W0): tower rated at approach 4 K, range 5 K,
L/G 1.25, 1600 kW at tdb 35 / twb 24 C, 101325 Pa; fan holds
T_out = max(twb + 4, 18) within [0.15, 1] of design airflow; water flow
follows load, so the range stays 5 K. Hot-dry day: tdb = 33 + 8 cos,
twb = 19 + 2 cos (peak 15 h).

Every closure (WT1-sat, WT1-braun, WT2-poppe) is calibrated to the same
rating with the same conductance law KaA = k m_da^0.6 m_w^0.4 (Braun's
NTU = c (m_w/m_a)^0.4). Exact air-side identity used for the explanation:
  evaporation x hfg0 = Q_air + S,  S = sensible heat given up by the air,
so  f0 = latent / Q = (Q_air + S) / Q  and  S ~ m_da cp (tdb - t_air_out).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

from rod.components import tower as T
from rod.core.properties import CW, EPS, HFG0, RHO, inlet_air, p_sat, twb_from_rh, twb_from_w

P = 101325.0
H = np.arange(24)
TDB_DAY = 33 + 8 * np.cos(2 * np.pi * (H - 15) / 24)
TWB_DAY = 19 + 2 * np.cos(2 * np.pi * (H - 15) / 24)
Q_DES, RNG, APP, LG, TDB_D, TWB_D = 1.6e6, 5.0, 4.0, 1.25, 35.0, 24.0
M_W_DES = Q_DES / (CW * RNG)
G_DES = M_W_DES / LG
S_MIN, TW_MIN = 0.15, 18.0
MODELS = ("WT1-sat", "WT1-braun", "WT2-poppe")
PUE_WUE = Path.home() / "Documents/Github/pue_wue/PUE/SPECpower_full_suite_bundle"


R = T.TowerRating(q=Q_DES, range_k=RNG, approach=APP, tdb=TDB_D, twb=TWB_D, l_over_g=LG, p=P,
                  s_min=S_MIN)


def calibrate(model):
    """k in KaA = k m_da^0.6 m_w^0.4 so that the closure meets the rating exactly."""
    return T.rate(model, R)


def solve_hour(model, k, tdb, twb, load, *, m_da_fixed=None):
    """Setpoint control (rod.components.tower.tower_setpoint) or a frozen airflow."""
    m_w = load * M_W_DES
    q = m_w * CW * RNG
    if m_da_fixed is None:
        r = T.tower_setpoint(model, k, R, q, m_w, max(twb + APP, TW_MIN), tdb, twb, P)
    else:
        w_in, h_in = inlet_air(tdb, twb, P)
        t_out = T.outlet_at_airflow(model, k, R, q, m_w, m_da_fixed, twb, w_in, h_in, P)
        r = dict(T.outlet_state(model, t_out + RNG, t_out, m_w, m_da_fixed, w_in, h_in, P),
                 m_da=m_da_fixed, t_out=t_out, status="ok")
    return dict(m_da=r["m_da"], m_w=m_w, q=q, t_out=r["t_out"], evap=r["e"] * RHO, q_air=r["q_air"],
                t_air=r["t_air_out"], tdb=tdb, twb=twb, status=r["status"])


def day_summary(rows):
    q = sum(r["q"] for r in rows)
    evap = sum(r["evap"] for r in rows)
    lat = sum(r["evap"] * HFG0 for r in rows)
    q_air = sum(r["q_air"] for r in rows)
    sens = lat - q_air
    w = np.array([r["q"] for r in rows])
    return dict(L_per_kWh=evap / (q / 3.6e6) if q else math.nan,
                f0=lat / q, sens=sens / q, qair=q_air / q,
                g_over_l=float(np.average([r["m_da"] / r["m_w"] for r in rows], weights=w)),
                dt_air=float(np.average([r["tdb"] - r["t_air"] for r in rows], weights=w)),
                t_out=float(np.average([r["t_out"] for r in rows], weights=w)),
                limited=sum(r["status"] != "ok" for r in rows))


def rh_of(tdb, twb):
    w, _ = inlet_air(tdb, twb, P)
    pv = w * P / (EPS + w)
    return pv / p_sat(tdb)


def scenarios():
    base = list(zip(TDB_DAY, TWB_DAY))
    same_w = []
    same_rh = []
    for tdb, twb in base:
        w, _ = inlet_air(tdb, twb, P)
        same_w.append((tdb + 3, twb_from_w(tdb + 3, w, P)))
        same_rh.append((tdb + 3, twb_from_rh(tdb + 3, rh_of(tdb, twb), P)))
    return {
        "base hot-dry day": base,
        "+3 K on tdb and twb (pue_wue)": [(a + 3, b + 3) for a, b in base],
        "+3 K tdb, same humidity ratio": same_w,
        "+3 K tdb, same relative humidity": same_rh,
        "+3 K twb only (tdb fixed)": [(a, b + 3) for a, b in base],
    }


def run_pue_wue_braun(sc, load):
    """pue_wue's own braun_hour on the same hours (independent code path)."""
    if not PUE_WUE.exists():
        return None
    import types
    try:
        import matplotlib  # noqa: F401
    except ImportError:   # plotting is imported but unused by braun_hour/calibrate
        mpl = types.ModuleType("matplotlib")
        mpl.use = lambda *a, **k: None
        sys.modules["matplotlib"] = mpl
        sys.modules["matplotlib.pyplot"] = types.ModuleType("matplotlib.pyplot")
    sys.path.insert(0, str(PUE_WUE))
    try:
        import refine_water_validation as rw
    except Exception as exc:  # noqa: BLE001
        return f"unavailable ({type(exc).__name__}: {exc})"
    finally:
        sys.path.pop(0)
    cal = rw.calibrate(1.25)
    q = load * rw.CAP
    out = {}
    for name, hours in sc.items():
        e = [rw.braun_hour(q, tdb, min(twb, tdb - 0.1), 1.25, "setpoint", cal,
                           setpoint=max(twb + 4.0, 18.0), flow_frac=load)[0] for tdb, twb in hours]
        out[name] = sum(e) / (q * len(hours))
    return out


def main():
    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    ks = {m: calibrate(m) for m in MODELS}
    print("calibration k (dimensionless; KaA = k m_da^0.6 m_w^0.4, so k = Braun's c) at the rating:")
    print("  " + "  ".join(f"{m} {k:.4f}" for m, k in ks.items())
          + "   (pue_wue canonical c = 1.3084)")
    sc = scenarios()
    tdb, twb = TDB_DAY, TWB_DAY
    print(f"hot-dry day: tdb {tdb.min():.1f}-{tdb.max():.1f} C, twb {twb.min():.1f}-{twb.max():.1f} C, "
          f"RH {min(rh_of(a, b) for a, b in zip(tdb, twb)):.2f}-{max(rh_of(a, b) for a, b in zip(tdb, twb)):.2f}")
    all_latent = np.mean([1 / (HFG0 - 2370 * (twb_ + APP)) * 3.6e6 for twb_ in TWB_DAY])  # L/kWh at hfg(T_out)
    print(f"all-latent evaporation Q/h_fg(T_out) on the base day: {all_latent:.3f} L/kWh")

    for load in (1.0, 0.6):
        print(f"\nLoad {load:.0%} of rating (water flow {load:.0%}, range 5 K); setpoint control")
        print(f"  {'scenario':34s} {'model':10s} {'L/kWh':>6s} {'f0':>6s} {'S/Q':>6s} {'Qair/Q':>6s} "
              f"{'G/L':>6s} {'tdb-ta':>6s} {'T_out':>6s} lim")
        base = {}
        for name, hours in sc.items():
            for m in MODELS:
                rows = [solve_hour(m, ks[m], a, b, load) for a, b in hours]
                s = day_summary(rows)
                if name.startswith("base"):
                    base[m] = (s, rows)
                d = "" if name.startswith("base") else f"  ({100 * (s['L_per_kWh'] / base[m][0]['L_per_kWh'] - 1):+.1f}%)"
                print(f"  {name:34s} {m:10s} {s['L_per_kWh']:6.3f} {s['f0']:6.3f} {s['sens']:6.3f} {s['qair']:6.3f} "
                      f"{s['g_over_l']:6.3f} {s['dt_air']:6.2f} {s['t_out']:6.2f} {s['limited']:3d}{d}")
        print("  decisive test: +3 K on tdb and twb with each hour's airflow FROZEN at its base value")
        for m in MODELS:
            rows = [solve_hour(m, ks[m], a + 3, b + 3, load, m_da_fixed=r["m_da"])
                    for (a, b), r in zip(sc["base hot-dry day"], base[m][1])]
            s = day_summary(rows)
            print(f"  {'+3 K both, base airflow':34s} {m:10s} {s['L_per_kWh']:6.3f} {s['f0']:6.3f} {s['sens']:6.3f} "
                  f"{s['qair']:6.3f} {s['g_over_l']:6.3f} {s['dt_air']:6.2f} {s['t_out']:6.2f} {s['limited']:3d}"
                  f"  ({100 * (s['L_per_kWh'] / base[m][0]['L_per_kWh'] - 1):+.1f}%)")
        ref = run_pue_wue_braun(sc, load)
        if isinstance(ref, dict):
            print("  pue_wue braun_hour (its own code, same hours): "
                  + "; ".join(f"{k} {v:.3f}" for k, v in ref.items()))
        elif ref:
            print(f"  pue_wue braun_hour: {ref}")

    print("\nColumns: L/kWh = evaporation per kWh of circulating-water duty Q; f0 = evaporation x hfg0 / Q;")
    print("S/Q = sensible heat given up by the air / Q; Qair/Q = air enthalpy rise / Q (Braun neglects the")
    print("enthalpy of the evaporated water, sat-exit and Poppe keep it); G/L = dry air / water (duty-weighted);")
    print("tdb-ta = air cooling across the tower [K]; lim = hours where the setpoint was not held.")


if __name__ == "__main__":
    main()
