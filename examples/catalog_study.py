"""Reproducible synthetic finite-catalog scheduling and F1 replay.
Run from repository root: python -m examples.catalog_study.
"""
from pathlib import Path
import csv
from dataclasses import replace
from itertools import product
from dc_plant import Inputs, Commands, Params
from dc_simulator import Unit, Interval, initial_state, summarize, run
from dc_catalog import Stage, build_candidates, solve_catalog, replay
from dc_analysis import compare_policies


def main():
    p=Params(chw_min_flow_bypass=True)
    dynamic=replace(p,v_chw_supply=50.,v_chw_return=50.,v_cw_supply=75.,v_cw_return=75.,
                    c_solid=1e8,g_solid=1e5)
    base=Commands()
    i0=Inputs(1e7,32,25)
    units=tuple(Unit(True,3600.) for _ in range(3))
    x0=initial_state(i0,base,p,concentration=.4,units=units)
    xd=initial_state(i0,base,dynamic,concentration=.4,units=units)
    stages=[];baseline=[]
    with (Path(__file__).resolve().parents[1]/"data/synthetic_schedule.csv").open() as f:
        t=0.
        for r in csv.DictReader(f):
            r={k:float(v) for k,v in r.items()}
            assert r["start_s"]==t
            dt=r["duration_s"];t+=dt
            inp=Inputs(r["p_it_W"],r["tdb_C"],r["twb_C"])
            commands=[replace(base,tsa=tsa,tcws=tcws,blowdown=b/3600.)
                      for tsa,tcws,b in product((24.,25.),(28.,29.),(3.,5.,7.))]
            candidates,rejected=build_candidates(inp,commands,p)
            print(f"stage {len(stages)}: {len(candidates)} accepted / {len(commands)}; rejected={rejected}")
            stages.append(Stage(inp,dt,candidates,r["electricity_per_kWh"],r["makeup_per_m3"],r["blowdown_per_m3"]))
            baseline.append(Interval(inp,base,dt))
    # Compare with baseline terminal chemistry (no more dissolved solids).
    # This does not enforce equal terminal thermal inventory.
    target=run(x0,baseline,p)[-1].state.concentration
    sol=solve_catalog(stages,p,c0=x0.concentration,terminal_max=target)
    print(f"finite catalog optimum cost={sol.cost:.6f}, gap={sol.mip_gap}, target c_end<={target:.9f}")
    for k,(r,c) in enumerate(zip(sol.intervals,sol.concentration[1:])):
        print(f"stage {k}: {r.commands}; c_end={c:.9f}")
    for name,param,state in (("algebraic",p,x0),("dynamic",dynamic,xd)):
        rs=replay(sol,state,param,max_step_s=300,rtol=1e-6)
        m=summarize(rs)
        cost=sum(r.totals["pg"]/3.6e6*s.electricity_per_kWh+r.totals["m"]*s.makeup_per_m3+
                 r.totals["b"]*s.blowdown_per_m3 for s,r in zip(stages,rs))
        comp=compare_policies(state,baseline,sol.intervals,param,max_step_s=300,rtol=1e-6)
        print(f"{name} replay: cost={cost:.6f}; totals={m}; c_end={rs[-1].state.concentration:.9f}; "
              f"schedule terminal target met={rs[-1].state.concentration<=target+1e-7}")
        print(f"{name} baseline: {comp['baseline']}")
        print(f"{name} paired difference (alternative - baseline): {comp['difference']}")
        print(f"{name} terminal states: baseline={comp['baseline_terminal']}; alternative={comp['alternative_terminal']}")
        print(f"{name} sampled inlet maxima (baseline, alternative): "
              f"{comp['baseline_sampled_inlet_max_C']:.6f}, {comp['alternative_sampled_inlet_max_C']:.6f}; "
              f"flags={comp['alternative_flags']}")
        assert all(max(r.scaled_residuals.values())<1e-6 for r in rs)
        if name=="algebraic":
            assert abs(cost-sol.cost)<1e-6 and abs(rs[-1].state.concentration-sol.concentration[-1])<1e-8
    print("Synthetic restricted catalog only; no site data, no certified intersample bounds, no dynamic optimality claim.")

if __name__=="__main__":
    main()
