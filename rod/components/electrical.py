"""Electrical distribution and facility power.

Boundary: utility meter to equipment terminals. Ports: IT and mechanical
loads in; distribution loss (heat to electrical rooms, not to the chilled
water) and facility power out.

Options
  E0  v6 quadratic loss on IT power: a0 + a1 P_IT + a2 P_IT^2 (distribution_loss)
  E1  topology-specific UPS/PDU/transformer losses and heat destinations
      (not implemented)
"""
from __future__ import annotations


def distribution_loss(p_it, a0, a1, a2):
    return a0 + a1 * p_it + a2 * p_it ** 2


def facility_power(**loads):
    """Sum of named electrical loads [W]; names are kept in the trace."""
    return sum(loads.values())
