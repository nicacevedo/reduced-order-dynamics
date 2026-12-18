"""Conservative reduced-order operators (SI; no equipment calibration).

Inputs are held on each interval unless the function explicitly accepts segments.
State update and interval mean are distinct. No external dependencies.
"""
from math import exp, expm1, floor, fsum, isfinite, inf


def _finite(*values):
    if not all(isfinite(v) for v in values):
        raise ValueError("nonfinite input")


def _dt(dt):
    _finite(dt)
    if dt <= 0:
        raise ValueError("dt must be positive")


def _decay(x):
    """Return 1-exp(-x), (1-exp(-x))/x and its complement, stably."""
    if x == 0:
        return 0.0, 1.0, 0.0
    if x < 1e-4:
        complement = x * (0.5 + x * (-1/6 + x * (1/24 - x/120)))
        return -expm1(-x), 1 - complement, complement
    p = -expm1(-x)
    b = p / x
    return p, b, 1 - b


def lag_step(state, target, tau, dt):
    """Exact endpoint and mean for tau*r' + r = target; tau>0."""
    _finite(state, target, tau)
    _dt(dt)
    if tau <= 0:
        raise ValueError("positive lag time required")
    p, _, c = _decay(dt/tau)
    return state + p*(target-state), state + c*(target-state)


def thermal_step(T, C, G, Tin, net_heat, dt):
    """Exact endpoint/mean of C*T' = G*(Tin-T)+net_heat.

    net_heat [W] is signed. T and Tin use the same reference.
    Exact for held C,G,Tin,net_heat, not a mutually varying upstream state.
    """
    _finite(T, C, G, Tin, net_heat)
    _dt(dt)
    if C <= 0 or G < 0:
        raise ValueError("C>0 and G>=0 required")
    if G == 0:
        delta = dt*net_heat/C
        return T+delta, T+delta/2
    x = G*dt/C
    p, b, c = _decay(x)
    # Avoid forming net_heat/G for small G; use the finite zero-flow limit.
    r = (c/x if x >= 1e-4 else 0.5 + x*(-1/6 + x*(1/24-x/120)))
    return T+p*(Tin-T)+dt*net_heat/C*b, T+c*(Tin-T)+dt*net_heat/C*r


def inventory_lag_step(S, v, tau, dt):
    """Exact pending-energy endpoint and mean release [W].

    S [J], v [W], tau [s]. An infinite tau retains all incoming heat.
    A zero-storage algebraic transition must be separately accounted for.
    """
    _finite(S, v)
    _dt(dt)
    if tau == inf:
        return S+dt*v, 0.0
    _finite(tau)
    if tau <= 0:
        raise ValueError("positive release time required")
    x = dt/tau
    p, b, c = _decay(x)
    nxt = exp(-x)*S + dt*b*v
    mean = (p/dt)*S + c*v
    return nxt, mean


def delay_weights(delay, dt):
    """Weights for the exact interval mean of constant delay + held inputs."""
    _finite(delay)
    _dt(dt)
    if delay < 0:
        raise ValueError("causal delay required")
    ratio = delay/dt
    n = floor(ratio)
    alpha = ratio-n
    return (0.0,)*n + ((1.0-alpha, alpha) if alpha else (1.0,))


def _kernel(weights, history):
    weights, history = tuple(weights), tuple(history)
    _finite(*weights, *history)
    if not weights or any(w < 0 for w in weights) or abs(fsum(weights)-1)>1e-12:
        raise ValueError("nonnegative normalized finite weights required")
    if len(history) != len(weights)-1:
        raise ValueError("history must contain exactly J past inputs, newest first")
    return weights, history


def pending_energy(weights, history, dt):
    """Exact pending energy [J] of a finite discrete heat kernel (eq. 8)."""
    _dt(dt)
    weights, history = _kernel(weights, history)
    return dt*fsum(w*fsum(history[:j]) for j,w in enumerate(weights) if j)


def fir_step(weights, history, v, dt):
    """Return updated newest-first history, average output, pending energy."""
    _dt(dt)
    _finite(v)
    weights, history = _kernel(weights, history)
    inlet = (v,)+history
    mean = fsum(a*b for a,b in zip(weights, inlet))
    new = inlet[:-1]
    return new, mean, pending_energy(weights,new,dt)


def fopdt_step(r, v_older, v_newer, alpha, tau, dt, gain=1.0):
    """Exact fractional-delay + lag for two held segments (Appendix A.7).

    alpha is the fraction of the interval for the older delayed inlet.
    For d/dt=n+alpha, older=v[k-n-1], newer=v[k-n].
    """
    _dt(dt)
    _finite(r,v_older,v_newer,alpha,tau,gain)
    if not 0 <= alpha <= 1 or tau <= 0:
        raise ValueError("alpha in [0,1] and tau>0 required")
    integral = 0.0
    for fraction, value in ((alpha,v_older),(1-alpha,v_newer)):
        if fraction:
            length = fraction*dt
            r, mean = lag_step(r,gain*value,tau,length)
            integral += length*mean
    return r, integral/dt


def solute_step(c, V, c_makeup, M, F, dt):
    """Exact concentration endpoint, mean and discharged solute mass [kg].

    V>0 constant, M,F [m3/s], c,c_makeup [kg/m3], conservative solute,
    held rates; level balance M=E+F is enforced by the caller.
    """
    _finite(c,V,c_makeup,M,F)
    _dt(dt)
    if V <= 0 or min(c,c_makeup,M,F) < 0:
        raise ValueError("positive volume and nonnegative concentrations/flows required")
    nxt, mean = thermal_step(c,V,F,0.0,c_makeup*M,dt)
    return nxt, mean, F*dt*mean


class PlugFlowPipe:
    """Lossless fixed-volume nonreversing ideal pipe.

    Parcels contain (m3, referenced volumetric enthalpy [J/m3]) ordered
    oldest-at-outlet first. No wall dynamics, losses, reversal or dispersion.
    With constant density use volumetric enthalpy rho*(h-h_ref).
    """
    def __init__(self, volume, initial_h):
        _finite(volume,initial_h)
        if volume <= 0:
            raise ValueError("positive filled volume required")
        self.volume = volume
        self.parcels = [(volume,initial_h)]

    @property
    def energy(self):
        return fsum(v*h for v,h in self.parcels)

    def step(self, flow, inlet_h, dt):
        """Return mean outlet referenced heat flux [W], new inventory [J]."""
        _finite(flow,inlet_h)
        _dt(dt)
        if flow < 0:
            raise ValueError("reverse flow not supported")
        moved = flow*dt
        _finite(moved)
        if moved == 0:
            return 0.0,self.energy
        if moved >= self.volume:
            out = self.energy + (moved-self.volume)*inlet_h
            self.parcels = [(self.volume,inlet_h)]
            return out/dt,self.energy
        remaining = moved
        out = 0.0
        keep = []
        for v,h in self.parcels:
            take = min(remaining,v)
            out += take*h
            remaining -= take
            if v>take:
                keep.append((v-take,h))
        if keep and keep[-1][1] == inlet_h:
            keep[-1] = (keep[-1][0]+moved,inlet_h)
        else:
            keep.append((moved,inlet_h))
        self.parcels = keep
        return out/dt,self.energy
