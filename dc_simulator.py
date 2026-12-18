"""Chronological F1 replay for the narrow synthetic plant.

States are physical header temperatures, optional solid temperature, tracer
concentration and unit commitment history. Each interval holds the supplied
inputs/commands; the local plant is reevaluated as states evolve. No off-mode,
failure survival, hybrid, humidity dynamics or distributed pipe model is implied.
"""
from dataclasses import dataclass, replace
import math
import numpy as np
from scipy.integrate import solve_ivp
from dc_plant import CA, CW, RHO, Params, Inputs, Commands, plant_point, check_point, Infeasible, NumericalFailure
from rom_dynamics import solute_step


@dataclass(frozen=True)
class Unit:
    on: bool
    elapsed_s: float  # time in current status before next decision
    def __post_init__(self):
        if not isinstance(self.on,bool) or not math.isfinite(self.elapsed_s) or self.elapsed_s<0:
            raise ValueError("unit status and finite nonnegative elapsed time required")


@dataclass(frozen=True)
class State:
    concentration: float
    units: tuple[Unit,...]
    chw: tuple[float,float] | None = None
    cw: tuple[float,float] | None = None
    solid: float | None = None


@dataclass(frozen=True)
class Interval:
    inputs: Inputs
    commands: Commands
    dt: float


@dataclass(frozen=True)
class Result:
    state: State
    totals: dict  # powers/duties integrated to J, water to m3, tracer flux to kg
    balances: dict  # signed residuals [J, m3, kg]
    scaled_residuals: dict
    flags: tuple[str,...]
    start_point: dict
    end_point: dict
    sampled_inlet_max_C: float
    sampled_concentration_max: float


def commitment(units, requested, P):
    """Choose eligible units at the decision boundary; deterministic oldest first.

    Age refers to current commanded status, not compressor duty-cycle fraction.
    Equipment availability and startup ramps are separate extensions.
    """
    if len(units)!=P.n_units or int(requested)!=requested or not 1<=requested<=P.n_units:
        raise ValueError("invalid commitment state or requested positive staging")
    previous=sum(u.on for u in units)
    new=list(units)
    need=int(requested)-previous
    if need>0:
        eligible=sorted((j for j,u in enumerate(units) if not u.on and u.elapsed_s>=P.min_off_s),
                        key=lambda j:(-units[j].elapsed_s,j))
        for j in eligible[:need]: new[j]=Unit(True,0.)
    elif need<0:
        eligible=sorted((j for j,u in enumerate(units) if u.on and u.elapsed_s>=P.min_on_s),
                        key=lambda j:(-units[j].elapsed_s,j))
        for j in eligible[:-need]: new[j]=Unit(False,0.)
    attained=sum(u.on for u in new)
    if attained==0:
        raise Infeasible("all chillers off; off plant is outside F1 scope")
    return tuple(new),attained,attained!=requested


def initial_state(inp,cmd,P,*,concentration,units):
    """Initialize retained temperatures at a supported algebraic operating point.

    Unit statuses/ages and concentration must be supplied from prehistory.
    A solid at steady state has temperature equal to hot return air.
    """
    if len(units)!=P.n_units or sum(u.on for u in units)!=cmd.n_on:
        raise ValueError("initial unit state must match initial staging")
    if not math.isfinite(concentration) or not 0<=concentration<=P.c_max:
        raise ValueError("initial concentration outside limits")
    q=plant_point(inp,cmd,P)
    caps=[name for name,_,_ in check_point(q,inp,cmd,P) if not name.startswith("track:")]
    if caps: raise Infeasible("initial operating-point limits: "+", ".join(caps))
    return State(concentration,tuple(units),
                 (q["t_chw_supply"],q["t_chw_return"]) if P.v_chw_supply else None,
                 (q["t_cw_supply"],q["t_cwr"]) if P.v_cw_supply else None,
                 q["tra"] if P.c_solid else None)


def blowdown_command(*, concentration, target, makeup_concentration, evaporation,
                     drift, volume, response_s, maximum):
    """Illustrative sampled conductivity feedback [m3/s], with clipping.

    Uses a *known/forecast* evaporation estimate, not future measured evaporation.
    Feedforward from steady-state balance at target plus proportional feedback.
    This policy cannot guarantee chemistry constraints under forecast error/caps.
    """
    vals=(concentration,target,makeup_concentration,evaporation,drift,volume,response_s,maximum)
    if not all(math.isfinite(v) for v in vals) or not (
        concentration>=0 and target>makeup_concentration>=0 and evaporation>=0 and drift>=0
        and volume>0 and response_s>0 and maximum>=0):
        raise ValueError("invalid blowdown policy inputs")
    # V(c-target)/response has units kg/s; divide by target-makeup for m3/s.
    demand=(makeup_concentration*evaporation+volume*(concentration-target)/response_s)/(target-makeup_concentration)-drift
    return min(max(demand,0.),maximum)


_POWER_KEYS=("pg","pit","pfa","pchw","pcw","pch","ptf","pd","q_solid","qcoil",
             "qch","qcond","hchw","hcw","q_tower","air_gain","liquid_correction",
             "tower_port","chw_supply_flux","chw_return_flux","cw_supply_flux","cw_return_flux")
_WATER_KEYS=("m","e","f","b","d")
_SOLUTE_KEYS=("solute_in","solute_out")
_KEYS=_POWER_KEYS+_WATER_KEYS+_SOLUTE_KEYS
_SCALE=np.array([1e7]*len(_POWER_KEYS)+[.01]*len(_WATER_KEYS)+[.001]*len(_SOLUTE_KEYS))


def _fluxes(q,inp,c):
    """Use physical port fluxes, not differences of integrated temperatures."""
    f={key:q[key] for key in _POWER_KEYS if key in q}
    tw=q["tower"]; cs,cr=q["t_cw_supply"],q["t_tower_in"]
    s,r=q["t_chw_supply"],q["t_chw_return"]
    f.update(air_gain=tw["q_a"],liquid_correction=RHO*CW*(q["m"]*inp.t_makeup-q["f"]*tw["t_mix"]),
             tower_port=tw["q_w"],
             chw_supply_flux=q["mp"]*CW*(q["t_evap_out"]-s),
             chw_return_flux=q["mc"]*CW*(q["tco"]-r)+q["mb"]*CW*(s-r)+q["hchw"],
             cw_supply_flux=q["m_cw"]*CW*(tw["t_mix"]-cs),
             cw_return_flux=q["m_cw"]*CW*(q["t_cwr"]-cr),
             solute_in=inp.c_makeup*q["m"],solute_out=c*q["f"])
    f.update({key:q[key] for key in _WATER_KEYS})
    return f


def _audit(before,after,total,P,dt):
    def energy(b,a,vol):
        return RHO*CW*vol*(a-b)
    if before.chw is None: dcs=dcr=0.
    else:
        dcs=energy(before.chw[0],after.chw[0],P.v_chw_supply)
        dcr=energy(before.chw[1],after.chw[1],P.v_chw_return)
    if before.cw is None: dws=dwr=0.
    else:
        dws=energy(before.cw[0],after.cw[0],P.v_cw_supply)
        dwr=energy(before.cw[1],after.cw[1],P.v_cw_return)
    dm=0. if before.solid is None else P.c_solid*(after.solid-before.solid)
    f=total
    checks={
        "air":f["pit"]+f["pfa"]-f["q_solid"]-f["qcoil"],
        "chw_supply":dcs-f["chw_supply_flux"],
        "chw_return":dcr-f["chw_return_flux"],
        "chw":dcs+dcr-(f["qcoil"]+f["hchw"]-f["qch"]),
        "cw_supply":dws-f["cw_supply_flux"],
        "cw_return":dwr-f["cw_return_flux"],
        "cw":dws+dwr-(f["qcond"]+f["hcw"]-f["q_tower"]),
        "solid":dm-f["q_solid"],
        "chiller":f["qcond"]-f["qch"]-f["pch"],
        "tower_ports":f["q_tower"]-f["tower_port"],
        "tower_air":f["q_tower"]+f["liquid_correction"]-f["air_gain"],
        "thermal_total":dcs+dcr+dws+dwr+dm-(f["pit"]+f["pfa"]+f["hchw"]+f["pch"]+f["hcw"]-f["q_tower"]),
        "water":f["m"]-f["e"]-f["f"],
        "solute":P.volume*(after.concentration-before.concentration)-(f["solute_in"]-f["solute_out"]),
    }
    scales={k:1e7*dt for k in checks}
    scales["water"]=.01*dt
    scales["solute"]=max(P.volume*P.c_max,.001*dt)
    scaled={k:abs(v)/scales[k] for k,v in checks.items()}
    if max(scaled.values())>1e-6 or not all(math.isfinite(v) for v in scaled.values()):
        raise NumericalFailure(f"interval conservation audit failed: {scaled}")
    return checks,scaled


def step(state,interval,P,*,strict=True,max_step_s=180.,rtol=1e-7):
    """Advance one held interval; Radau integrates coupled inventories and meters.

    strict rejects hard cap violations at sampled trajectory states. Tracking
    deviations are reported, not necessarily violations. No claim of certified
    continuous-time extrema: refine internal sampling and validate margins.
    """
    inp,cmd,dt=interval.inputs,interval.commands,interval.dt
    if not (math.isfinite(dt) and dt>0 and math.isfinite(max_step_s) and max_step_s>0 and 0<rtol<1):
        raise ValueError("positive finite duration, internal step and tolerance required")
    if not (0<=state.concentration<=P.c_max):
        raise Infeasible("initial concentration outside limit")
    if ((state.chw is not None)!=bool(P.v_chw_supply) or
        (state.cw is not None)!=bool(P.v_cw_supply) or
        (state.solid is not None)!=bool(P.c_solid)):
        raise ValueError("state inventory topology differs from parameters")
    units,n,clipped=commitment(state.units,cmd.n_on,P)
    final_units=tuple(Unit(u.on,u.elapsed_s+dt) for u in units)
    flags=set()
    if clipped: flags.add("track:commitment")
    # Encode using actual retained states; no zero-capacitance differential states.
    vals=[state.concentration]
    if state.chw is not None: vals.extend(state.chw)
    if state.cw is not None: vals.extend(state.cw)
    if state.solid is not None: vals.append(state.solid)
    dim=len(vals)
    def unpack(y,final=False):
        i=1; ch=cw=None; sm=None
        if state.chw is not None: ch=tuple(y[i:i+2]);i+=2
        if state.cw is not None: cw=tuple(y[i:i+2]);i+=2
        if state.solid is not None: sm=float(y[i])
        return State(float(y[0]),final_units if final else units,ch,cw,sm)
    def point(x):
        return plant_point(inp,cmd,P,n=n,chw=x.chw,cw=x.cw,t_solid=x.solid)
    def inspect(x,q):
        caps=[]
        for name,_,_ in check_point(q,inp,cmd,P):
            flags.add(name)
            if not name.startswith("track:"): caps.append(name)
        if not 0<=x.concentration<=P.c_max:
            caps.append("chemistry");flags.add("chemistry")
        if strict and caps: raise Infeasible("sampled operating limits: "+", ".join(caps))
    start=point(state);inspect(state,start)
    samples=[]
    if dim==1:  # original exact held, algebraic thermal branch
        f=_fluxes(start,inp,state.concentration)
        cnew,_,removed=solute_step(state.concentration,P.volume,inp.c_makeup,start["m"],start["f"],dt)
        total={key:f[key]*dt for key in _KEYS}
        total["solute_out"]=removed
        after=unpack([cnew],True);end=start
        samples=[(state,start),(after,end)]
    else:
        def rhs(t,y):
            x=unpack(y)
            q=point(x);f=_fluxes(q,inp,x.concentration)
            ds=[(f["solute_in"]-f["solute_out"])/P.volume]
            if x.chw is not None:
                ds.extend([f["chw_supply_flux"]/(RHO*CW*P.v_chw_supply),
                           f["chw_return_flux"]/(RHO*CW*P.v_chw_return)])
            if x.cw is not None:
                ds.extend([f["cw_supply_flux"]/(RHO*CW*P.v_cw_supply),
                           f["cw_return_flux"]/(RHO*CW*P.v_cw_return)])
            if x.solid is not None: ds.append(f["q_solid"]/P.c_solid)
            return np.r_[ds,np.array([f[key] for key in _KEYS])/_SCALE]
        try:
            sol=solve_ivp(rhs,(0,dt),np.r_[vals,np.zeros(len(_KEYS))],
                        method="Radau",dense_output=True,rtol=rtol,atol=rtol*.1,
                        max_step=min(dt,max_step_s))
        except Infeasible as exc:
            # May be a nonlinear solver trial, not actual trajectory failure.
            raise NumericalFailure(f"internal integration left supported map or trial branch: {exc}") from exc
        if not sol.success:
            raise NumericalFailure(sol.message)
        after=unpack(sol.y[:dim,-1],True)
        total=dict(zip(_KEYS,sol.y[dim:,-1]*_SCALE))
        end=point(after)
        # Sample all accepted step boundaries and midpoints of the dense output.
        ts=np.sort(np.r_[sol.t,(sol.t[:-1]+sol.t[1:])*.5])
        for t,y in zip(ts,sol.sol(ts).T):
            x=unpack(y)
            q=start if t==0 else end if t==dt else point(x)
            samples.append((x,q))
    for x,q in samples: inspect(x,q)
    balances,scaled=_audit(state,after,total,P,dt)
    return Result(after,total,balances,scaled,tuple(sorted(flags)),start,end,
                  max(q["tin"] for _,q in samples),max(x.concentration for x,_ in samples))


def run(initial,intervals,P,**kwargs):
    """Sequential replay. A rejected interval raises with index and no fabricated continuation."""
    state=initial; results=[]
    for k,interval in enumerate(intervals):
        try: result=step(state,interval,P,**kwargs)
        except (Infeasible,NumericalFailure) as exc:
            raise type(exc)(f"interval {k}: {exc}") from exc
        results.append(result);state=result.state
    return tuple(results)


def summarize(results):
    """Sum interval meter totals, then calculate ratios of totals."""
    total={k:math.fsum(r.totals[k] for r in results) for k in _KEYS}
    return {"facility_kWh":total["pg"]/3.6e6,"IT_kWh":total["pit"]/3.6e6,
            "makeup_m3":total["m"],"evaporation_m3":total["e"],"blowdown_m3":total["b"],
            "drift_m3":total["d"],"liquid_loss_m3":total["f"],
            "PUE":total["pg"]/total["pit"] if total["pit"]>0 else None,
            "WUE_withdrawal_L_per_IT_kWh":total["m"]*3.6e9/total["pit"] if total["pit"]>0 else None}
