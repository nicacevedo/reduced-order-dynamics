"""Skeleton plant: conservation (E2), option swapping, status reporting, v6 parity."""
import unittest

from rod.components.chiller import EIR_RECORDS
from rod.plants.skeleton import CHILLERS, TOWERS, Options, SkeletonParams, SkeletonPlant

WEATHER = ((35.0, 24.0, 101325.0), (41.0, 21.0, 97300.0), (33.0, 28.0, 101300.0), (5.0, 2.0, 82200.0))


class SkeletonTests(unittest.TestCase):
    def test_conservation_every_option(self):
        for tw in ("WT0", "WT1-sat", "WT1-braun"):      # Poppe covered in the design test (slower)
            for ch in CHILLERS:
                if ch == "CH2" and not EIR_RECORDS.exists():
                    continue
                plant = SkeletonPlant(Options(tw, ch))
                for tdb, twb, p in WEATHER:
                    res = plant.solve(8e6, tdb, twb, p)
                    allowed = ("ok", "limited", "unsupported") if ch == "CH2" else ("ok", "limited")
                    self.assertIn(res.status, allowed, (tw, ch, tdb, res.trace.text()))
                    self.assertTrue(res.values, (tw, ch, tdb))   # CH2 extrapolations still report values
                    v = res.values
                    for e in res.trace:
                        for name, b in e.balances.items():
                            self.assertLess(abs(b), 1e-6 * v["p_facility"], (tw, ch, e.subsystem, name))
                    self.assertAlmostEqual(v["makeup"] - v["e"] - v["drift"] - v["blowdown"], 0.0, places=12)

    def test_design_hour_all_towers_hold_setpoint(self):
        for tw in TOWERS:
            res = SkeletonPlant(Options(tw, "CH1")).solve(10e6, 35.0, 24.0, 101325.0)
            self.assertEqual(res.status, "ok")
            self.assertAlmostEqual(res.values["t_cws"], 28.0, places=9)
            self.assertGreater(res.values["pue"], 1.0)

    def test_limited_hour_closes_cw_loop(self):
        res = SkeletonPlant(Options("WT1-sat", "CH1")).solve(10e6, 41.0, 21.0, 97300.0)
        self.assertEqual(res.status, "limited")
        tower = next(e for e in res.trace if e.subsystem == "tower")
        self.assertGreater(tower.outputs["t_out"], 25.0)
        self.assertLess(abs(tower.balances["cw_loop_temperature"]), 1e-8)

    def test_unsupported_is_reported_not_raised(self):
        plant = SkeletonPlant(Options("WT1-sat", "CH1"))
        res = plant.solve(3e6, -5.0, -7.0, 82200.0)      # part load, cold: overcools below CH1 floor
        self.assertEqual(res.status, "unsupported")
        self.assertEqual(res.values, {})

    def test_fixed_setpoint_option(self):
        res = SkeletonPlant(Options("WT1-sat", "CH1"), SkeletonParams(t_cws_fixed=29.0)).solve(
            10e6, 35.0, 24.0, 101325.0)
        self.assertAlmostEqual(res.values["t_cws"], 29.0, places=9)


if __name__ == "__main__":
    unittest.main()
