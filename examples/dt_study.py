"""One-hour synthetic step after a consistent initial equilibrium.

Same physical forcing on all grids; compare integration consistency and
dynamic-vs-algebraic discrepancy, not optimization decision opportunity.
Run from repo root: python -m examples.dt_study
"""
from dataclasses import replace
from dc_plant import Params,Inputs,Commands
from dc_simulator import Unit,Interval,initial_state,run,summarize


def study():
    i=Inputs(1e7,32,25); c=Commands()
    new_i=replace(i,p_it=9e6,tdb=31,twb=24)
    new_c=replace(c,tsa=25.)
    units=tuple(Unit(True,3600.) for _ in range(3))
    dynamic=Params(v_chw_supply=50,v_chw_return=50,v_cw_supply=75,v_cw_return=75,
                   c_solid=1e8,g_solid=1e5,chw_min_flow_bypass=True)
    algebraic=Params(chw_min_flow_bypass=True)
    print("Synthetic step (10 -> 9 MW reference, TSA 24 -> 25 C, weather 32/25 -> 31/24 C)")
    print("mode,dt_min,facility_kWh,makeup_m3,c_end_kg_m3,CHW_return_C,solid_C,max_scaled_balance,sampled_peak_IT_inlet_C")
    for mode,p,grids in (("dynamic",dynamic,(300,900,1800,3600)),("algebraic",algebraic,(300,900,1800,3600))):
        x=initial_state(i,c,p,concentration=.4,units=units)
        for dt in grids:
            rs=run(x,[Interval(new_i,new_c,float(dt))]*int(3600/dt),p,max_step_s=300,rtol=1e-6)
            m=summarize(rs);end=rs[-1].state
            tr=end.chw[1] if end.chw is not None else rs[-1].end_point["t_chw_return"]
            solid=end.solid if end.solid is not None else float('nan')
            residual=max(max(r.scaled_residuals.values()) for r in rs)
            peak=max(r.sampled_inlet_max_C for r in rs)
            print(f"{mode},{dt//60},{m['facility_kWh']:.9f},{m['makeup_m3']:.9f},{end.concentration:.9f},"
                  f"{tr:.9f},{solid:.9f},{residual:.3e},{peak:.6f}")

if __name__=="__main__":
    study()
