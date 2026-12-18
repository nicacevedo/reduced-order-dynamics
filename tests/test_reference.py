"""Regression of the narrow synthetic reference, not external plant validation."""
import unittest
from dataclasses import replace
from verify_dc_reference import CASES, C0, TOL, Infeasible, solve

class ReferenceTests(unittest.TestCase):
    def test_operating_points(self):
        for name in ('design','recirculation','cool_part_load'):
            with self.subTest(case=name):
                out,rows=solve(CASES[name])
                self.assertEqual(len(rows),44) # 39 equations + 5 balance checks
                self.assertLess(max(row[2] for row in rows),TOL)
                self.assertGreater(out["pg"],out["pit"])
                self.assertAlmostEqual(out["makeup"],out["e"]+out["drift"]+out["b"],places=9)

    def test_rejected_coil_command(self):
        with self.assertRaisesRegex(Infeasible,"CRAH coil"):
            solve(CASES["infeasible"])

    def test_held_chemistry_at_three_time_steps(self):
        # Same 60-minute weather, service and controls; thermal model algebraic.
        expected,_=solve(CASES["design"],concentration=C0,dt=3600.)
        for dt in (300.,1800.,3600.):
            c=C0; energy=0.; water=0.
            for _ in range(int(3600/dt)):
                out,_=solve(CASES["design"],concentration=c,dt=dt)
                c=out["c1"]
                energy+=out["pg"]*dt
                water+=out["makeup"]*dt/3600.
            self.assertAlmostEqual(c,expected["c1"],places=12)
            self.assertAlmostEqual(energy/(3600*expected["pg"]),1,places=12)
            self.assertAlmostEqual(water,expected["makeup"],places=9)

    def test_initial_chemistry_range(self):
        with self.assertRaisesRegex(Infeasible,"initial chemistry"):
            solve(CASES["design"],concentration=.6)

if __name__ == "__main__":
    unittest.main(verbosity=2)
