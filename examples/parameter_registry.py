"""Generate default F1 parameter provenance from the actual dataclass.
No equipment coefficients here are empirical ratings. Output is CSV stdout.
"""
from dataclasses import fields
import csv,sys
from dc_plant import Params,CA,CW,RHO

UNITS={}
def add(unit, names):
    for n in names.split():
        if n in UNITS: raise ValueError(n)
        UNITS[n]=unit
add("W","p_it_ref p_fan_ref p_fan_max p_max_chw q_unit p_max_cw p_tower_fan_ref a0 p_aux p_service_max")
add("kg/s","m_it_ref m_a_ref m_a_min m_a_max m_w_ref m_coil_min m_coil_max m_evap_min_unit m_evap_max_unit m_cw_unit_min m_cw_unit_max m_cw_ref m_da_ref tower_m_min tower_m_max")
add("degC","t_in_ref t_in_min t_in_max t_cond_out_min t_cond_out_max t_cond_in_min")
add("K","dew_margin lift_ref approach_evap approach_cond lift_min lift_max")
add("1/K","leak_slope flow_slope")
add("W/K","ua_coil g_solid")
add("Pa","dp0_chw dp_max_chw dp_cw")
add("Pa/(m3/s)^2","kh_chw")
add("s","min_on_s min_off_s")
add("m3","volume v_chw_supply v_chw_return v_cw_supply v_cw_return")
add("m3/s","b_max m_max")
add("kg/m3","c_max")
add("J/K","c_solid")
add("kg/s","ka_ref")
add("1/W","a2")
add("1","fan_share ua_air_share n_air n_water eta_chw heat_frac_chw cop_ref plr_coef plr_opt plr_min eta_cw heat_frac_cw ka_speed_exp ka_flow_exp s_min tower_bypass_max drift_frac a1")
add("count","n_units")
add("bool","chw_min_flow_bypass")

def records():
    p=Params()
    assert set(UNITS)=={f.name for f in fields(p)}, set(UNITS)^{f.name for f in fields(p)}
    for f in fields(p):
        n=f.name;v=getattr(p,n)
        if n in ("v_chw_supply","v_chw_return","v_cw_supply","v_cw_return","c_solid","g_solid"):
            typ="optional inventory disabled by default";src="docs/implementation_plan.md"
        elif n in ("min_on_s","min_off_s","chw_min_flow_bypass","tower_bypass_max"):
            typ="synthetic topology/control assumption";src="docs/implementation_plan.md"
        else:
            typ="synthetic engineering assumption";src="docs/reference_case.md"
        yield [n,v,UNITS[n],typ,src,"not measured or calibrated","not quantified","declared map/topology; no extrapolation"]
    for n,v,u in (("CA",CA,"J/(kg K)"),("CW",CW,"J/(kg K)"),("RHO",RHO,"kg/m3")):
        yield [n,v,u,"constant-property approximation","dc_plant.py; docs/model.md Appendix A",
               "engineering proxy; not site fit","not quantified","sensible constant-property domain"]

def main():
    w=csv.writer(sys.stdout,lineterminator="\n")
    w.writerow(["identifier","value","unit","source_class","repo_source","calibration","uncertainty","validity"])
    w.writerows(records())

if __name__=="__main__": main()
