"""Small transparent accounting and estimation diagnostics, not fitted models."""
import math
import numpy as np
from dc_simulator import run, summarize


def compare_policies(initial, baseline, alternative, params, **kwargs):
    """Paired deterministic policy comparison, same physical forcing and state.

    Identical input rows include workload-reference power, not measured useful
    work. Terminal differences are disclosed, not converted into claimed savings.
    """
    baseline,alternative=tuple(baseline),tuple(alternative)
    if not baseline or len(baseline)!=len(alternative) or any(
        a.inputs!=b.inputs or a.dt!=b.dt for a,b in zip(baseline,alternative)):
        raise ValueError("paired policies require identical nonempty forcing and time grid")
    r0=run(initial,baseline,params,**kwargs);r1=run(initial,alternative,params,**kwargs)
    m0,m1=summarize(r0),summarize(r1)
    for m, rs, rows in ((m0,r0,baseline),(m1,r1,alternative)):
        m["max_row_mean_kW"]=max(r.totals["pg"]/row.dt/1000. for r,row in zip(rs,rows))
    return {"baseline":m0,"alternative":m1,
            "difference":{k:m1[k]-m0[k] for k in m0 if m0[k] is not None and m1[k] is not None},
            "baseline_terminal":r0[-1].state,"alternative_terminal":r1[-1].state,
            "baseline_sampled_inlet_max_C":max(r.sampled_inlet_max_C for r in r0),
            "alternative_sampled_inlet_max_C":max(r.sampled_inlet_max_C for r in r1),
            "baseline_flags":tuple(sorted({f for r in r0 for f in r.flags})),
            "alternative_flags":tuple(sorted({f for r in r1 for f in r.flags}))}


def heat_meter_uncertainty(flow, cp, t_return, t_supply, covariance):
    """Q [W] and first-order standard uncertainty [W]; full 4x4 covariance.

    Variable order: kg/s, J/(kg K), deg C, deg C. Include covariance; no
    assumption of independent sensors, no relative division at zero duty.
    """
    x=np.array([flow,cp,t_return,t_supply],dtype=float)
    cov=np.asarray(covariance,dtype=float)
    if not np.isfinite(x).all() or flow<0 or cp<=0 or cov.shape!=(4,4) or not np.isfinite(cov).all():
        raise ValueError("invalid heat-meter inputs/covariance")
    if not np.allclose(cov,cov.T,rtol=1e-12,atol=1e-12) or np.linalg.eigvalsh(cov).min() < -1e-12:
        raise ValueError("covariance must be symmetric positive semidefinite")
    d=t_return-t_supply
    g=np.array([cp*d,flow*d,flow*cp,-flow*cp])
    return flow*cp*d, math.sqrt(max(0.,g@cov@g))


def reconcile_linear(observed, covariance, A, b):
    """Gaussian/weighted LS equality reconciliation A y=b, SPD covariance.

    Returns reconciled observations, their conditional covariance and raw
    residual. Uses independent constraints (full row rank); never hides bias.
    No inequality constraints, missing-channel inference or nonlinear fitting.
    """
    y,R,A,b=map(lambda x:np.asarray(x,dtype=float),(observed,covariance,A,b))
    if y.ndim!=1 or R.shape!=(len(y),len(y)) or A.ndim!=2 or A.shape[1]!=len(y) or b.shape!=(A.shape[0],) or not all(np.isfinite(x).all() for x in (y,R,A,b)):
        raise ValueError("inconsistent dimensions or nonfinite data")
    if not np.allclose(R,R.T,rtol=1e-12,atol=1e-12):
        raise ValueError("covariance not symmetric")
    try:
        np.linalg.cholesky(R)
        C=A@R@A.T
        np.linalg.cholesky(C)
        if np.linalg.matrix_rank(A)!=len(b): raise np.linalg.LinAlgError()
        raw=A@y-b
        gain=np.linalg.solve(C,A@R).T
    except np.linalg.LinAlgError as exc:
        raise ValueError("SPD covariance and independent balances required") from exc
    new=y-gain@raw
    post=R-gain@A@R
    return new,(post+post.T)*.5,raw
