"""Restricted joint steady-point scheduling for the synthetic F1 plant.

Fixed positive staging, fixed level, independent tracer, held forcing. The
MILP is exact for the finite catalog, not for the continuous or dynamic plant.
All monetary coefficients are explicitly per kWh or per m3. Replay is required.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix
from dc_plant import Params, Inputs, Commands, plant_point, check_point, Infeasible, NumericalFailure
from dc_simulator import Interval, run
from rom_dynamics import solute_step


@dataclass(frozen=True)
class Candidate:
    command: Commands
    power_W: float
    makeup_m3_s: float
    evap_m3_s: float
    liquid_m3_s: float
    tracking: tuple[str, ...] = ()


@dataclass(frozen=True)
class Stage:
    inputs: Inputs
    dt_s: float
    candidates: tuple[Candidate, ...]
    electricity_per_kWh: float
    makeup_per_m3: float = 0.
    blowdown_per_m3: float = 0.


@dataclass(frozen=True)
class Schedule:
    indices: tuple[int, ...]
    concentration: tuple[float, ...]
    intervals: tuple[Interval, ...]
    cost: float
    facility_kWh: float
    makeup_m3: float
    evaporation_m3: float
    max_interval_kW: float
    mip_gap: float | None
    terminal_min: float
    terminal_max: float
    water_max_m3: float | None
    peak_max_kW: float | None


def build_candidates(inp, commands, p, *, allow_tracking=False):
    """Return joint feasible candidates and explicit rejected-point records.

    An unreachable root/trial is not proof of infeasibility. Do not claim the
    finite list covers all achievable operating points.
    """
    points, rejected = [], []
    for j, cmd in enumerate(commands):
        try:
            q = plant_point(inp, cmd, p)
            flags = check_point(q, inp, cmd, p)
        except (Infeasible, NumericalFailure) as exc:
            rejected.append((j, type(exc).__name__, str(exc)))
            continue
        hard = [name for name, _, _ in flags if not name.startswith("track:")]
        tracking = tuple(name for name, _, _ in flags if name.startswith("track:"))
        if hard or (tracking and not allow_tracking):
            rejected.append((j, "screen", ", ".join(hard or tracking)))
            continue
        points.append(Candidate(cmd, q["pg"], q["m"], q["e"], q["f"], tracking))
    return tuple(points), tuple(rejected)


def _validate(stages, p, c0, terminal_min, terminal_max, water_max, peak_max):
    if not stages or not math.isfinite(c0) or not 0 <= c0 <= p.c_max:
        raise ValueError("nonempty horizon and valid initial concentration required")
    if not 0 <= terminal_min <= terminal_max <= p.c_max:
        raise ValueError("invalid terminal concentration range")
    for cap in (water_max, peak_max):
        if cap is not None and (not math.isfinite(cap) or cap < 0):
            raise ValueError("invalid resource cap")
    if any(not s.candidates for s in stages):
        raise Infeasible("empty screened catalog; not proof of physical infeasibility")
    counts = {c.command.n_on for s in stages for c in s.candidates}
    if len(counts) != 1 or not all(int(n) == n and 1 <= n <= p.n_units for n in counts):
        raise ValueError("fixed positive staging required; commitment not modeled in MILP")
    for s in stages:
        data = (s.dt_s, s.inputs.c_makeup, s.electricity_per_kWh, s.makeup_per_m3, s.blowdown_per_m3)
        if not all(math.isfinite(x) and x >= 0 for x in data) or s.dt_s <= 0:
            raise ValueError("positive duration and finite nonnegative concentrations/prices required")
        for c in s.candidates:
            data = (c.power_W, c.makeup_m3_s, c.evap_m3_s, c.liquid_m3_s, c.command.blowdown)
            if not all(math.isfinite(x) and x >= 0 for x in data):
                raise ValueError("invalid catalog rates")
            if (not math.isclose(c.makeup_m3_s, c.evap_m3_s+c.liquid_m3_s, abs_tol=1e-10)
                or c.command.blowdown > c.liquid_m3_s+1e-10
                or c.command.blowdown > p.b_max+1e-10 or c.makeup_m3_s > p.m_max+1e-10):
                raise ValueError("inconsistent water balance or map limit")


def solve_catalog(stages, p: Params, *, c0, terminal_min=0., terminal_max=None,
                  water_max_m3=None, peak_max_kW=None):
    """Minimize energy/makeup/blowdown cost with exact held-flow tracer links.

    Uses disaggregated concentration products, binary point selection, endpoint
    constraints (sufficient for monotone held chemistry), optional horizon water
    and per-stage average power caps. No thermal, startup or storage constraints.
    Only solver-reported optima accepted, then independently reconstruct and audit.
    """
    stages = tuple(stages)
    terminal_max = p.c_max if terminal_max is None else terminal_max
    _validate(stages, p, c0, terminal_min, terminal_max, water_max_m3, peak_max_kW)
    K = len(stages)
    counts = [len(s.candidates) for s in stages]
    edges = np.r_[0, np.cumsum(counts)]
    N = int(edges[-1])
    # Variables delta[N], chi[N], c[K+1]. Chi in kg/m3.
    num = 2*N + K+1
    obj = np.zeros(num)
    lb = np.zeros(num); ub = np.r_[np.ones(N), np.full(N+K+1,p.c_max)]
    lb[2*N] = ub[2*N] = c0
    lb[-1], ub[-1] = terminal_min, terminal_max
    rows = []
    def row(coeff, lo, hi):
        rows.append((coeff,lo,hi))
    water = {}
    for k,s in enumerate(stages):
        ids = range(int(edges[k]),int(edges[k+1]))
        row({j:1. for j in ids},1.,1.)
        row({**{N+j:1. for j in ids},2*N+k:-1.},0.,0.)
        transition = {2*N+k+1:1.}
        for j,c in zip(ids,s.candidates):
            # Stable b from exact standalone held-flow map applied at c=0.
            a = math.exp(-c.liquid_m3_s*s.dt_s/p.volume)
            b,_,_ = solute_step(0.,p.volume,s.inputs.c_makeup,c.makeup_m3_s,c.liquid_m3_s,s.dt_s)
            transition[j],transition[N+j] = -b,-a
            row({N+j:1., j:-p.c_max},-np.inf,0.)
            ek = c.power_W*s.dt_s/3.6e6
            wk = c.makeup_m3_s*s.dt_s
            water[j] = wk
            obj[j] = ek*s.electricity_per_kWh+wk*s.makeup_per_m3+c.command.blowdown*s.dt_s*s.blowdown_per_m3
            if peak_max_kW is not None and c.power_W/1000. > peak_max_kW+1e-9:
                ub[j] = 0.
        row(transition,0.,0.)
    if water_max_m3 is not None:
        row(water,-np.inf,water_max_m3)
    A = lil_matrix((len(rows),num)); lower=[]; upper=[]
    for i,(d,l,h) in enumerate(rows):
        for j,v in d.items(): A[i,j]=v
        lower.append(l); upper.append(h)
    opt=milp(obj,integrality=np.r_[np.ones(N),np.zeros(num-N)],bounds=Bounds(lb,ub),
             constraints=LinearConstraint(A.tocsc(),lower,upper),options={"mip_rel_gap":0.})
    if opt.status == 2:
        raise Infeasible("finite catalog MILP infeasible; not continuous plant infeasibility")
    if not opt.success or opt.x is None:
        raise NumericalFailure(f"catalog solver: {opt.message}")
    chosen=[]; intervals=[]; cs=[c0]; cost=energy=makeup=evap=peak=0.
    for k,s in enumerate(stages):
        bits=opt.x[edges[k]:edges[k+1]]
        idx=int(np.argmax(bits))
        if abs(bits[idx]-1)>1e-5 or abs(bits.sum()-1)>1e-5 or np.max(np.abs(bits-np.round(bits)))>1e-5:
            raise NumericalFailure("nonintegral catalog solution")
        c=s.candidates[idx]; chosen.append(idx);intervals.append(Interval(s.inputs,c.command,s.dt_s))
        cn,_,_=solute_step(cs[-1],p.volume,s.inputs.c_makeup,c.makeup_m3_s,c.liquid_m3_s,s.dt_s)
        cs.append(cn)
        ek=c.power_W*s.dt_s/3.6e6;wk=c.makeup_m3_s*s.dt_s
        cost+=ek*s.electricity_per_kWh+wk*s.makeup_per_m3+c.command.blowdown*s.dt_s*s.blowdown_per_m3
        energy+=ek;makeup+=wk;evap+=c.evap_m3_s*s.dt_s;peak=max(peak,c.power_W/1000.)
    if (min(cs)<-1e-7 or max(cs)>p.c_max+1e-7
        or not terminal_min-1e-7<=cs[-1]<=terminal_max+1e-7
        or max(abs(a-b) for a,b in zip(cs,opt.x[2*N:]))>1e-7
        or (water_max_m3 is not None and makeup>water_max_m3+1e-6)
        or (peak_max_kW is not None and peak>peak_max_kW+1e-6)
        or not math.isclose(cost,opt.fun,rel_tol=1e-7,abs_tol=1e-6)):
        raise NumericalFailure("reconstructed solution violates catalog constraints/objective")
    return Schedule(tuple(chosen),tuple(cs),tuple(intervals),cost,energy,makeup,evap,peak,
                    getattr(opt,"mip_gap",None),terminal_min,terminal_max,water_max_m3,peak_max_kW)


def replay_limits(schedule, results):
    """Check the scheduler's horizon constraints on actual replayed totals.

    Reports violations explicitly rather than equating sampled plant feasibility
    with feasibility of terminal/resource obligations. Peak uses row mean.
    """
    if len(results)!=len(schedule.intervals):
        raise ValueError("complete replay required")
    end=results[-1].state.concentration
    makeup=math.fsum(r.totals["m"] for r in results)
    peak=max(r.totals["pg"]/i.dt/1000. for r,i in zip(results,schedule.intervals))
    violated=[]
    if not schedule.terminal_min-1e-7<=end<=schedule.terminal_max+1e-7:
        violated.append("terminal_concentration")
    if schedule.water_max_m3 is not None and makeup>schedule.water_max_m3+1e-6:
        violated.append("horizon_makeup")
    if schedule.peak_max_kW is not None and peak>schedule.peak_max_kW+1e-6:
        violated.append("row_mean_power")
    return tuple(violated)


def replay(schedule, initial, p, *, enforce_horizon=True, **kwargs):
    """Replay on algebraic or retained-state F1; no claim replay must pass."""
    if not math.isclose(schedule.concentration[0],initial.concentration,abs_tol=1e-12):
        raise ValueError("replay initial concentration differs from scheduler")
    if sum(u.on for u in initial.units) != schedule.intervals[0].commands.n_on:
        raise ValueError("initial staging must match fixed catalog stage")
    results=run(initial,schedule.intervals,p,**kwargs)
    violated=replay_limits(schedule,results)
    if enforce_horizon and violated:
        raise Infeasible("replay violates schedule horizon constraints: "+", ".join(violated))
    return results
