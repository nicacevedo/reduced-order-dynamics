"""Root finding and failure types shared by all components.

Moved unchanged from dc_plant.py (spec v6); the frozen reference results
depend on these exact tolerances and search rules.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

XTOL, RTOL = 1e-12, 1e-13


def _gl(n):
    x,w=np.polynomial.legendre.leggauss(n)
    return (x+1)*.5,w*.5


_GL32, _GL64 = _gl(32), _gl(64)


class Infeasible(ValueError):
    """No admissible solution on the modeled branches (not a global certificate)."""


class NumericalFailure(RuntimeError):
    """Root search, integration or conservation-audit failure."""


def _root(f, lo, hi, name):
    """A finite bracket is a numerical requirement, not proof of uniqueness."""
    if not lo <= hi:
        raise Infeasible(f"{name}: empty search interval")
    flo,fhi=f(lo),f(hi)
    if not (math.isfinite(flo) and math.isfinite(fhi)):
        raise Infeasible(f"{name}: unsupported bracket endpoints")
    if flo==0: return lo
    if fhi==0: return hi
    if np.signbit(flo)==np.signbit(fhi):
        raise Infeasible(f"{name}: no sign change on [{lo:.6g}, {hi:.6g}]")
    try:
        return brentq(f,lo,hi,xtol=XTOL,rtol=RTOL,maxiter=100)
    except Infeasible:
        raise
    except (ValueError,RuntimeError) as exc:
        raise NumericalFailure(f"{name}: {exc}") from exc


def _finite_search(f, lo, hi, name, *, residual_tol=1e-5, samples=25):
    """Search finite supported points; no artificial penalty across invalid states.

    Fast path: endpoints. Fallback: local scan plus finite-side boundary
    refinement. Finds a supported root or reports no bracket found; not a
    global root-count, monotonicity or infeasibility proof.
    """
    if not lo <= hi:
        raise Infeasible(f"{name}: empty search interval")
    cache={}
    def probe(x):
        x=float(x)
        if x not in cache:
            try:
                y=f(x)
                cache[x]=float(y) if y is not None and math.isfinite(y) else None
            except Infeasible:
                cache[x]=None
        return cache[x]
    def finite(x):
        y=probe(x)
        if y is None:
            raise Infeasible(f"{name}: unsupported point inside bracket")
        return y
    def try_pair(a,b):
        fa,fb=probe(a),probe(b)
        if fa is not None and abs(fa)<=residual_tol: return a
        if fb is not None and abs(fb)<=residual_tol: return b
        if fa is None or fb is None or np.signbit(fa)==np.signbit(fb): return None
        try:
            x=_root(finite,a,b,name)
        except Infeasible:
            return None
        return x if abs(finite(x))<=residual_tol else None
    root=try_pair(lo,hi)
    if root is not None: return root
    # Refine a domain boundary only from its finite side. This helps with
    # tower pinches; do not feed NaN/inf or a finite sentinel to Brent.
    for bad,good in ((lo,hi),(hi,lo)):
        if probe(bad) is None and probe(good) is not None:
            original=good
            for _ in range(18):
                mid=(bad+good)*.5
                if probe(mid) is None: bad=mid
                else:
                    good=mid
                    root=try_pair(min(good,original),max(good,original))
                    if root is not None: return root
            root=try_pair(min(good,original),max(good,original))
            if root is not None: return root
    for x in np.linspace(lo,hi,samples):
        probe(x)
    xs=sorted(cache)
    for a,b in zip(xs,xs[1:]):
        root=try_pair(a,b)
        if root is not None: return root
    raise Infeasible(f"{name}: no supported root found in [{lo:.6g}, {hi:.6g}]")


root = _root
finite_search = _finite_search
