"""Open recirculating water circuit: makeup, blowdown, drift and a conservative tracer.

Boundary: tower basin plus circulating water. Ports: evaporation and drift
(from the tower), blowdown (controlled discharge), makeup (withdrawal).
Conservation: dV/dt = M - E - B - D - L;  d(Vc)/dt = c_M M - c (B + D + L) + R_c.

Options
  WC0  fixed cycles of concentration at steady level (wc0_fixed_coc):
       M = E CoC/(CoC-1) when drift and blowdown are the only liquid losses
  WC1  dynamic conservative tracer at regulated level (solute_step, exact for
       held flows; blowdown_command feedback) - unchanged from v6
  WC2  dynamic level with blowdown controller and constituent limits (not
       implemented)
"""
from __future__ import annotations

import math

from rom_dynamics import solute_step  # noqa: F401  (WC1 exact held-flow update)


def wc0_fixed_coc(e, drift, coc):
    """WC0 steady water balance for evaporation e and drift [m3/s] at cycles coc.

    Tracer balance c_M M = coc c_M (B + D) gives B + D = M/coc, so
    M = e coc/(coc - 1) and B = M/coc - D. If drift alone exceeds M/coc the
    commanded cycles are not attainable: B is clipped to 0 and the attained
    cycles are returned (status 'limited').
    """
    if not (e >= 0 and drift >= 0 and coc > 1):
        raise ValueError("invalid evaporation, drift or cycles")
    m = e * coc / (coc - 1.0)
    b = m / coc - drift
    if b >= 0:
        return dict(makeup=m, blowdown=b, drift=drift, coc=coc, limited=False)
    m = e + drift
    return dict(makeup=m, blowdown=0.0, drift=drift, coc=m / drift if drift > 0 else math.inf,
                limited=True)


def blowdown_command(*, concentration, target, makeup_concentration, evaporation,
                     drift, volume, response_s, maximum):
    """Illustrative sampled conductivity feedback [m3/s], with clipping.

    Uses a *known/forecast* evaporation estimate, not future measured evaporation.
    Feedforward from steady-state balance at target plus proportional feedback.
    This policy cannot guarantee chemistry constraints under forecast error/caps.
    (Moved unchanged from dc_simulator.py.)
    """
    vals=(concentration,target,makeup_concentration,evaporation,drift,volume,response_s,maximum)
    if not all(math.isfinite(v) for v in vals) or not (
        concentration>=0 and target>makeup_concentration>=0 and evaporation>=0 and drift>=0
        and volume>0 and response_s>0 and maximum>=0):
        raise ValueError("invalid blowdown policy inputs")
    # V(c-target)/response has units kg/s; divide by target-makeup for m3/s.
    demand=(makeup_concentration*evaporation+volume*(concentration-target)/response_s)/(target-makeup_concentration)-drift
    return min(max(demand,0.),maximum)
