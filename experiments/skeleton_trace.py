"""Skeleton wet plant: intermediate trace at the design hour and an option table.

python -m experiments.skeleton_trace > docs/results/skeleton_trace.txt

1. Full component-by-component trace (inputs, outputs, balances, status) for
   WT1-sat + CH1 and WT2-poppe + CH1 at 10 MW IT, 35/24 C, 101,325 Pa.
2. Every tower x chiller option at four weather points: design, hot-dry,
   hot-humid and cold-high-altitude.
3. The v6 reference plant (dc_plant.plant_point, default commands, fixed CW
   setpoint 29 C) beside the skeleton run at the same fixed setpoint, so the
   difference isolates the air side, CHW hydraulics and tower law.
"""
from __future__ import annotations

import math

import dc_plant as dp
from rod.plants.skeleton import CHILLERS, TOWERS, Options, SkeletonParams, SkeletonPlant

POINTS = (("design 35/24 sea level", 35.0, 24.0, 101325.0),
          ("hot-dry 41/21 Phoenix", 41.0, 21.0, 97300.0),
          ("hot-humid 33/28 Houston", 33.0, 28.0, 101300.0),
          ("cold 0/-2 Golden", 0.0, -2.0, 82200.0))


def max_balance(res):
    return max((abs(v) for e in res.trace for v in e.balances.values()), default=math.nan)


def row(label, res):
    v = res.values
    if not v:
        note = next((e.note for e in res.trace if e.status != "ok"), "")
        return f"  {label:22s} {res.status:11s} {note}"
    flags = "; ".join(lim for e in res.trace for lim in e.limits)
    return (f"  {label:22s} {res.status:11s} PUE {v['pue']:.4f}  Tcws {v['t_cws']:5.2f}  fan {v['fan_s']:5.3f}  "
            f"chiller {v['chiller'] / 1e6:5.3f} MW  evap/rej {v['evap_per_kwh_rej']:5.3f}  "
            f"WUE cons {v['wue_consumption']:5.3f} wd {v['wue_withdrawal']:5.3f} L/kWh_IT  "
            f"|bal| {max_balance(res):.1e} W  {flags}")


def main():
    print(__doc__.split("\n\n")[0])
    print("=" * 78)
    for opt in (Options("WT1-sat", "CH1"), Options("WT2-poppe", "CH1")):
        plant = SkeletonPlant(opt)
        print(f"\n1. Trace {opt.label()} (tower k = {plant.k:.4f}; rating {plant.R.q / 1e6:.1f} MW, range "
              f"{plant.R.range_k:.2f} K, approach {plant.R.approach} K at {plant.R.tdb}/{plant.R.twb} C, "
              f"L/G {plant.R.l_over_g:.3f})")
        print(plant.solve(10e6, 35.0, 24.0, 101325.0).trace.text())

    print("\n2. Options x weather (10 MW IT; CW setpoint max(twb + 4, 20) C; WUE = L per kWh of IT energy)")
    for label, tdb, twb, p in POINTS:
        print(f" {label}")
        for tw in TOWERS:
            for ch in CHILLERS:
                print(row(f"{tw}+{ch}", SkeletonPlant(Options(tw, ch)).solve(10e6, tdb, twb, p)))

    print("\n3. v6 reference plant vs skeleton at the same fixed CW setpoint (29 C), 10 MW")
    P = dp.Params()
    fixed = SkeletonParams(t_cws_fixed=29.0)
    for label, tdb, twb, p in POINTS:
        inp = dp.Inputs(p_it=10e6, tdb=tdb, twb=twb, p_atm=p)
        try:
            r = dp.plant_point(inp, dp.Commands(), P)
            flags = dp.check_point(r, inp, dp.Commands(), P)
            v6 = (f"PUE {r['pg'] / r['pit']:.4f}  Tcws {r['t_cw_supply']:5.2f}  fan {r['tower']['s']:5.3f}  "
                  f"WUE cons {(r['e'] + r['d']) * 3.6e6 / (r['pit'] / 1e3):5.3f}  flags {len(flags)}")
        except dp.Infeasible as exc:
            v6 = f"unsupported: {exc}"
        print(f" {label}\n  {'v6 reference':22s} {v6}")
        for tw in ("WT1-sat", "WT2-poppe"):
            print(row(f"skeleton {tw}+CH1", SkeletonPlant(Options(tw, "CH1"), fixed).solve(10e6, tdb, twb, p)))


if __name__ == "__main__":
    main()
