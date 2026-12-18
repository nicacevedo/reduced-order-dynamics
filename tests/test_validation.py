import unittest
from dataclasses import replace

import numpy as np

import dc_plant as dp
import dc_validation as V


class FixedFanTests(unittest.TestCase):
    def test_fixed_fan_reproduces_target_fan_solution(self):
        P = dp.Params()
        inp = dp.Inputs(p_it=1e7, tdb=30.0, twb=22.0)
        f = 5.0 / 3600 + P.drift_frac * 600.0 / dp.RHO
        tw = dp.tower_control(35.0, 600.0, 29.0, 5.0 / 3600, inp, P)
        self.assertEqual(tw["branch"], "nominal")
        r = dp.tower_fixed_fan(35.0, 600.0, tw["s"], f, inp, P)
        self.assertAlmostEqual(r["t_out"], 29.0, places=6)
        self.assertAlmostEqual(r["e"], tw["e"], delta=1e-9)

    def test_more_fan_cools_more(self):
        P = dp.Params()
        inp = dp.Inputs(p_it=1e7, tdb=30.0, twb=22.0)
        lo = dp.tower_fixed_fan(35.0, 600.0, 0.4, 0.0, inp, P)["t_out"]
        hi = dp.tower_fixed_fan(35.0, 600.0, 0.9, 0.0, inp, P)["t_out"]
        self.assertLess(hi, lo)

    def test_tower_flow_domain_is_a_parameter(self):
        P = replace(dp.Params(), tower_m_min=0.5, tower_m_max=10.0, m_cw_ref=5.0,
                    m_da_ref=5.0, ka_ref=7.0)
        inp = dp.Inputs(p_it=0.0, tdb=25.0, twb=18.0, p_atm=95000.0)
        r = dp.tower_fixed_fan(38.0, 4.0, 0.5, 0.0, inp, P)
        self.assertTrue(inp.twb < r["t_out"] < 38.0)
        with self.assertRaises(dp.Infeasible):
            dp.tower_fixed_fan(38.0, 4.0, 0.5, 0.0, inp, dp.Params())


class HarnessTests(unittest.TestCase):
    def test_wet_bulb_round_trip(self):
        for tdb, rh, p in ((25.0, 0.3, 95461.0), (35.0, 0.1, 101325.0), (10.0, 0.9, 82000.0)):
            twb = V.twb_from_rh(tdb, rh, p)
            w, _ = dp.inlet_air(tdb, twb, p)
            ps = dp.p_sat(tdb)
            self.assertAlmostEqual(w, 0.62198 * rh * ps / (p - rh * ps), delta=1e-9)
        self.assertAlmostEqual(V.twb_from_rh(20.0, 1.0, 101325.0), 20.0, delta=1e-6)

    def test_score(self):
        s = V.score([1.0, 3.0], [2.0, 2.0], [0.5, 1.0])
        self.assertEqual((s["bias"], s["mae"], s["within_u"]), (0.0, 1.0, 0.5))

    def test_published_airflow_reading(self):
        hz = [V.airflow_published(f, "hz") for f in (25, 50, 75, 100)]
        self.assertTrue(all(a < b for a, b in zip(hz, hz[1:])))
        pct = [V.airflow_published(f, "pct") for f in (60, 100)]
        self.assertGreater(pct[0], pct[1])  # non-physical reading


@unittest.skipUnless((V.ALMERIA_DIR / "Exp1.nc").exists(), "Almeria data not fetched")
class AlmeriaDataTests(unittest.TestCase):
    def test_load_and_uncalibrated_evaporation(self):
        import warnings
        warnings.filterwarnings("ignore", message=".*valid_range.*")
        obs = V.load_almeria()
        self.assertEqual(len(obs), 165)
        site = V.TowerSite()
        pe = np.array([(lambda r: r["e"] + r["drift"])(V.saturated_exit_evaporation(o, site))
                       for o in obs])
        me = np.array([o.lost for o in obs])
        mape = 100 * np.mean(np.abs(pe / me - 1))
        self.assertLess(mape, 6.0)   # record: 4.68% (docs/tower_validation.txt)


if __name__ == "__main__":
    unittest.main()
