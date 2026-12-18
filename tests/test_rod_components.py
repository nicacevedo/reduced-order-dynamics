"""Component-level tests for the rod package (one class per subsystem)."""
import math
import unittest

from rod.accounting import decompose, net_water_change, site_water
from rod.components import tower as T
from rod.components.basin import wc0_fixed_coc
from rod.components.chiller import EIR_RECORDS, _biquad, ch0_fixed_cop, ch2_eir, load_eir_records
from rod.core.numerics import Infeasible
from rod.core.properties import (CW, h_sat, inlet_air, p_sat, t_sat_from_h, twb_from_dewpoint,
                                 twb_from_rh, twb_from_w)
from rod.core.trace import Trace


def _air(tdb=30.0, twb=21.0, p=101325.0):
    w, h = inlet_air(tdb, twb, p)
    return w, h, p


class PropertyTests(unittest.TestCase):
    def test_wet_bulb_inversions_round_trip(self):
        p = 95000.0
        for tdb, twb in ((5.0, 2.0), (25.0, 18.0), (41.0, 21.0)):
            w, _ = inlet_air(tdb, twb, p)
            self.assertAlmostEqual(twb_from_w(tdb, w, p), twb, places=6)
            pv = w * p / (0.62198 + w)
            self.assertAlmostEqual(twb_from_rh(tdb, pv / p_sat(tdb), p), twb, places=6)
            tdp = 243.04 * math.log(pv / 610.94) / (17.625 - math.log(pv / 610.94))
            self.assertAlmostEqual(twb_from_dewpoint(tdb, tdp, p), twb, places=5)

    def test_saturation_inverse_at_altitude(self):
        # regression: the bracket must stay below boiling at the site pressure
        for p in (101325.0, 82200.0, 70000.0):
            for t in (-10.0, 20.0, 45.0):
                self.assertAlmostEqual(t_sat_from_h(h_sat(t, p), p), t, places=8)


class TowerTests(unittest.TestCase):
    def setUp(self):
        self.w, self.h, self.p = _air()
        self.m_w, self.m_da, self.t_in, self.t_out = 5.0, 4.0, 34.0, 27.0

    def test_braun_duty_ntu_round_trip(self):
        ntu = T.braun_ntu_from_duty(self.t_in, self.t_out, self.m_w, self.m_da, self.h, self.p)
        q, _ = T.braun_capacity(self.t_in, self.t_out, self.m_w, self.m_da, ntu, self.h, self.p)
        self.assertAlmostEqual(q / (self.m_w * CW * (self.t_in - self.t_out)), 1.0, places=12)
        t = T.braun_outlet(self.t_in, self.m_w, self.m_da, ntu, self.h, self.p, 15.0)
        self.assertAlmostEqual(t, self.t_out, places=8)

    def test_poppe_conservation_and_convergence(self):
        r = T.poppe_integrate(self.t_in, self.t_out, self.m_w, self.m_da, self.w, self.h, self.p)
        q = self.m_w * CW * (self.t_in - self.t_out)
        self.assertTrue(r["valid"].item())
        self.assertLess(abs(r["energy_residual"].item()) / q, 1e-5)
        # water: inlet - outlet flow equals vapour picked up by the air
        self.assertAlmostEqual(self.m_w - r["m_w_out"].item(), self.m_da * (r["w_out"].item() - self.w), places=12)
        fine = T.poppe_integrate(self.t_in, self.t_out, self.m_w, self.m_da, self.w, self.h, self.p, n_steps=160)
        self.assertLess(abs(r["ka_required"].item() / fine["ka_required"].item() - 1), 1e-4)
        self.assertLess(abs(r["e"].item() / fine["e"].item() - 1), 2e-3)

    def test_poppe_outlet_inverts_integrate(self):
        ka = T.poppe_integrate(self.t_in, self.t_out, self.m_w, self.m_da, self.w, self.h, self.p)["ka_required"]
        t = T.poppe_outlet(self.t_in, self.m_w, self.m_da, ka, self.w, self.h, self.p, 15.0)
        self.assertAlmostEqual(float(t[0]), self.t_out, places=8)

    def test_sat_exit_energy_balance(self):
        q = self.m_w * CW * (self.t_in - self.t_out)
        r = T.sat_exit_evaporation(q, self.m_da, self.w, self.h, self.p, t_makeup=0.0)
        self.assertAlmostEqual(self.m_da * (h_sat(r["t_air_out"], self.p) - self.h) / q, 1.0, places=9)

    def test_rating_and_setpoint_reproduce_design(self):
        R = T.TowerRating()
        for opt in T.CLOSURES:
            k = T.rate(opt, R)
            r = T.tower_setpoint(opt, k, R, R.q, R.m_w, R.twb + R.approach, R.tdb, R.twb, R.p)
            self.assertEqual(r["status"], "ok")
            self.assertAlmostEqual(r["m_da"] / R.m_da, 1.0, places=6)
            w_in, h_in = inlet_air(R.tdb, R.twb, R.p)
            t = T.outlet_at_airflow(opt, k, R, R.q, R.m_w, R.m_da, R.twb, w_in, h_in, R.p)
            self.assertAlmostEqual(t, R.twb + R.approach, places=6)

    def test_braun_reproduces_pue_wue_canonical_coefficient(self):
        # pue_wue refine_water_validation.calibrate(1.25) gives c = 1.3084 with its
        # own psychrometrics; the common rating with Braun's law gives k = c
        self.assertAlmostEqual(T.rate("WT1-braun", T.TowerRating()), 1.3084, delta=0.005)

    def test_setpoint_limits_are_reported(self):
        R = T.TowerRating()
        k = T.rate("WT1-braun", R)
        r = T.tower_setpoint("WT1-braun", k, R, R.q, R.m_w, R.twb + 1.0, R.tdb, R.twb, R.p)
        self.assertEqual(r["status"], "limited")
        self.assertGreater(r["t_out"], R.twb + 1.0)


class ChillerTests(unittest.TestCase):
    def test_ch0_energy_and_capacity(self):
        r = ch0_fixed_cop(6e6, 6.0, 12e6)
        self.assertAlmostEqual(r["q_cond"] - 6e6 - r["p"], 0.0)
        with self.assertRaises(Infeasible):
            ch0_fixed_cop(13e6, 6.0, 12e6)

    @unittest.skipUnless(EIR_RECORDS.exists(), "modelica_chiller_eir_records not fetched")
    def test_ch2_records_reproduce_rated_cop(self):
        import csv
        with EIR_RECORDS.open(encoding="utf-8-sig") as f:
            ref = {r["source_id"]: (float(r["T_evap_ref_C"]), float(r["T_cond_ref_C"])) for r in csv.DictReader(f)}
        for k, rec in load_eir_records().items():
            te, tc = ref[k]
            cap = _biquad(rec.cap, te, tc)
            r = ch2_eir(rec.q_ref * cap, te, tc, rec, rec.q_ref, 1)
            self.assertEqual(r["limits"], ())
            self.assertLess(abs(r["cop"] / rec.cop_ref - 1), 0.05, k)       # curve normalization
            self.assertAlmostEqual(r["q_cond"] - rec.q_ref * cap - r["p"], 0.0, places=6)

    @unittest.skipUnless(EIR_RECORDS.exists(), "modelica_chiller_eir_records not fetched")
    def test_ch2_flags_extrapolation_and_stages(self):
        rec = load_eir_records()["C3-006"]
        r = ch2_eir(10e6, 12.0, 32.0, rec, 4e6, 3)
        self.assertEqual(r["n_on"], 3)
        self.assertTrue(any("condenser entering" in lim for lim in r["limits"]))
        self.assertEqual(ch2_eir(3e6, 12.0, 24.0, rec, 4e6, 3)["n_on"], 1)
        with self.assertRaises(Infeasible):
            ch2_eir(20e6, 12.0, 24.0, rec, 4e6, 3)


class BasinTests(unittest.TestCase):
    def test_wc0_balances(self):
        e, d, coc = 0.01, 1e-5, 4.0
        r = wc0_fixed_coc(e, d, coc)
        self.assertAlmostEqual(r["makeup"], e * coc / (coc - 1), places=15)
        self.assertAlmostEqual(r["makeup"] - e - d - r["blowdown"], 0.0, places=15)
        self.assertAlmostEqual(r["makeup"] - coc * (r["blowdown"] + d), 0.0, places=15)
        self.assertFalse(r["limited"])

    def test_wc0_drift_above_allowance_is_limited(self):
        r = wc0_fixed_coc(1e-4, 1e-4, 4.0)
        self.assertTrue(r["limited"])
        self.assertEqual(r["blowdown"], 0.0)
        self.assertAlmostEqual(r["coc"], 2.0)


class AccountingTests(unittest.TestCase):
    def test_net_water_example_from_proposal(self):
        # proposal example: 65 kWh more electricity avoids 1.0 m3 of evaporation
        # at CoC 4; grid factors 0.24 (consumption) and 36.6 (withdrawal) L/kWh
        r = net_water_change(65.0, 1.0, 4.0, 0.24, 36.6)
        self.assertAlmostEqual(r["net_consumption"], -0.9844, places=4)
        self.assertAlmostEqual(r["net_withdrawal"], 1.0457, places=4)
        self.assertAlmostEqual(r["breakeven_consumption_L_per_kWh"], 15.385, places=3)
        self.assertAlmostEqual(r["breakeven_withdrawal_L_per_kWh"], 20.513, places=3)

    def test_site_water(self):
        r = site_water(3.0, 0.1, 1.0)
        self.assertEqual((r["withdrawal"], r["consumption"], r["discharge"]), (4.1, 3.1, 1.0))

    def test_decompose_orders_sum_to_total(self):
        d = decompose(10.0, 7.0, 5.0, 8.0)
        self.assertAlmostEqual(d["physical_A"] + d["decision_A"], d["total"])
        self.assertAlmostEqual(d["physical_B"] + d["decision_B"], d["total"])
        self.assertAlmostEqual(d["physical_mean"] + d["decision_mean"], d["total"])


class TraceTests(unittest.TestCase):
    def test_worst_status_and_rows(self):
        tr = Trace()
        tr.add("a", "X", {"x": 1}, {"y": 2}, balances={"e": 0.0})
        tr.add("b", "Y", {}, {}, status="limited")
        self.assertEqual(tr.status, "limited")
        tr.add("c", "Z", {}, {}, status="failed")
        self.assertEqual(tr.status, "failed")
        self.assertIn(("a", "X", "balance", "e", 0.0), tr.rows())
        with self.assertRaises(ValueError):
            tr.add("d", "W", {}, {}, status="maybe")


if __name__ == "__main__":
    unittest.main()
