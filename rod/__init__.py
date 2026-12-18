"""ROD: reduced-order data-center energy-water model library.

Layout (one file per subsystem; each function returns its intermediate
quantities so every step can be inspected):

  rod.core          properties (psychrometrics, water), numerics, trace
  rod.components    it_load, air_side, chw_loop, chiller, pumps, tower,
                    basin, electrical
  rod.plants        skeleton (thin swappable wet plant)
  rod.benchmarks    almeria (common wet-tower benchmark)
  rod.accounting    resource accounting and upstream (grid) water

The frozen 10 MW synthetic reference plant (spec v6) is composed in
dc_plant.py from these components and is the regression configuration.
Conventions: SI units, temperatures in deg C, liquid enthalpy referenced to
liquid water at 0 deg C, power and heat in W, water in m3/s unless named.
"""
