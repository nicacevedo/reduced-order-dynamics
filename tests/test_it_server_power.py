"""Checks of IT-C (docs/IT Subsystem.md, C.1-C.6) against direct computation.

Self-contained: the full device (IT-B.0/B.2) and electrical (C.0) model is
computed directly and compared with the reduced forms stated in IT-C.
Random coefficients; no hardware data.
"""
import unittest
import numpy as np


def make_server(rng, J=4, kappa=(0.6, 0.0, -0.4), lin_extra=0):
    """Random server: device types with curvatures `kappa`; affine losses."""
    kappa = np.array(list(kappa) + [0.0] * lin_extra)
    H = len(kappa)
    s = dict(
        sig=rng.random((H, J)) + 0.1,            # sigma_h, rows
        kap=kappa,
        dP=rng.uniform(40, 200, H),              # Delta P_h
        P0=rng.uniform(5, 60, H),
        n=rng.integers(1, 4, H).astype(float),   # active units
        Poff=rng.uniform(0, 5, H),
        d0vr=rng.uniform(0, 3, H), d1vr=rng.uniform(0, .1, H),
        d0ps=12.0, d1ps=0.06, d2ps=0.0, Nps=1, Pbase=40.0, Pfan=25.0,
    )
    s["N"] = s["n"] + 1
    return s


def P_DC(s, x):
    q = s["sig"] @ x
    u = q / s["n"]
    Ph = (s["n"] * (s["P0"] + s["dP"] * ((1 - s["kap"]) * u + s["kap"] * u**2))
          + (s["N"] - s["n"]) * s["Poff"])
    return s["Pbase"] + s["Pfan"] + np.sum(Ph + s["d0vr"] + s["d1vr"] * Ph)


def P_IT(s, x):
    """C.0 with N_ps equal active supplies, per-supply quadratic loss."""
    P = P_DC(s, x)
    N = s["Nps"]
    return P + N * s["d0ps"] + s["d1ps"] * P + s["d2ps"] * P**2 / N


def reduced(s):
    """C.1-C.2: (A, b, K)."""
    w = (1 + s["d1ps"]) * (1 + s["d1vr"])
    wf = 1 + s["d1ps"]
    F = s["d0ps"] + (1 + s["d1ps"]) * (s["Pbase"] + s["d0vr"].sum())
    A = F + wf * s["Pfan"] + np.sum(w * (s["n"] * s["P0"] + (s["N"] - s["n"]) * s["Poff"]))
    b1 = (1 - s["kap"]) * s["dP"]
    b2 = s["kap"] * s["dP"]
    b = (w * b1) @ s["sig"]
    K = sum(w[h] * b2[h] / s["n"][h] * np.outer(s["sig"][h], s["sig"][h])
            for h in range(len(w)))
    return A, b, K


def rank(M, tol=1e-9):
    return int(np.linalg.matrix_rank(M, tol=tol * max(1.0, np.abs(M).max())))


class ReducedForm(unittest.TestCase):
    def test_quadratic_form_matches_full_model(self):
        rng = np.random.default_rng(1)
        for kap in [(0.6, 0.0, -0.4), (0.0, 0.0), (0.8, 0.5), (-0.7, -0.2)]:
            s = make_server(rng, kappa=kap)
            A, b, K = reduced(s)
            for _ in range(20):
                x = rng.random(4) * 3
                self.assertAlmostEqual(P_IT(s, x), A + b @ x + x @ K @ x, delta=1e-9)

    def test_constant_efficiency_special_case(self):
        rng = np.random.default_rng(2)
        s = make_server(rng)
        s["d0ps"] = 0.0
        s["d0vr"][:] = 0.0
        eta_ps = 1 / (1 + s["d1ps"])
        eta_vr = 1 / (1 + s["d1vr"])
        w = (1 + s["d1ps"]) * (1 + s["d1vr"])
        np.testing.assert_allclose(w, 1 / (eta_ps * eta_vr))

    def test_cancellation_gives_separable_power(self):
        # two devices with opposite curvature, same demand vector, tuned to cancel
        rng = np.random.default_rng(3)
        s = make_server(rng, J=3, kappa=(0.5, -0.5))
        s["sig"][1] = s["sig"][0]
        s["n"][:] = 1.0
        s["d1vr"][:] = 0.05
        s["dP"][1] = s["dP"][0]
        _, _, K = reduced(s)
        np.testing.assert_allclose(K, 0, atol=1e-9)


class SufficientInformation(unittest.TestCase):
    def test_rank_and_interpretable_basis(self):
        # J=5, two curved + two linear device types, independent sigma_h
        rng = np.random.default_rng(4)
        s = make_server(rng, J=5, kappa=(0.6, -0.4), lin_extra=2)
        A, b, K = reduced(s)
        r = rank(np.column_stack([b, K]))
        self.assertEqual(r, 2 + 1)                          # |C| + 1
        w = (1 + s["d1ps"]) * (1 + s["d1vr"])
        bL = sum(w[h] * s["dP"][h] * s["sig"][h] for h in (2, 3))
        U = np.column_stack([s["sig"][0], s["sig"][1], bL])
        self.assertEqual(rank(np.column_stack([U, b, K])), r)  # S = span(basis)

    def test_power_depends_only_on_aggregates(self):
        rng = np.random.default_rng(5)
        s = make_server(rng, J=5, kappa=(0.6,), lin_extra=2)
        A, b, K = reduced(s)
        U, sv, _ = np.linalg.svd(np.column_stack([b, K]))
        U = U[:, : int((sv > 1e-9 * sv[0]).sum())]
        x = rng.random(5)
        d = rng.standard_normal(5)
        d -= U @ (U.T @ d)                                  # move orthogonal to S
        self.assertAlmostEqual(P_IT(s, x), P_IT(s, x + 0.1 * d), delta=1e-9)

    def test_degenerate_linear_and_constant(self):
        rng = np.random.default_rng(6)
        s = make_server(rng, kappa=(0.0, 0.0))
        _, b, K = reduced(s)
        self.assertEqual(rank(np.column_stack([b, K])), 1)  # K=0, b!=0
        s["dP"][:] = 0.0
        _, b, K = reduced(s)
        self.assertTrue(np.allclose(b, 0) and np.allclose(K, 0))  # r = 0

    def test_added_class_can_raise_rank_by_two(self):
        # C1, C2 curved with opposite curvature and equal old demand (cancel); L linear.
        c = np.array([1.0, -1.0]); dC = np.array([1.0, 1.0]); dL = 1.0
        def rank_bK(sC1, sC2, sL):
            K = c[0] * np.outer(sC1, sC1) + c[1] * np.outer(sC2, sC2)
            b = dC[0] * sC1 + dC[1] * sC2 + dL * sL
            return rank(np.column_stack([b, K]))
        old = rank_bK(np.array([1., 0]), np.array([1., 0]), np.array([0., 1]))
        new = rank_bK(np.array([1., 0, 1]), np.array([1., 0, 0]), np.array([0., 1, 0]))
        self.assertEqual((old, new), (1, 3))

    def test_supply_nonlinearity_keeps_information(self):
        rng = np.random.default_rng(7)
        s = make_server(rng, J=5, kappa=(0.6,), lin_extra=2)
        s["d2ps"] = 2e-5
        _, b, K = reduced(s)
        U, sv, _ = np.linalg.svd(np.column_stack([b, K]))
        U = U[:, : int((sv > 1e-9 * sv[0]).sum())]
        x = rng.random(5)
        d = rng.standard_normal(5)
        d -= U @ (U.T @ d)
        self.assertAlmostEqual(P_IT(s, x), P_IT(s, x + 0.1 * d), delta=1e-8)
        # and the form is no longer quadratic (nonzero 4th difference along a curved direction)
        e = s["sig"][0] / np.linalg.norm(s["sig"][0])
        f = [P_IT(s, x + t * e) for t in range(5)]
        self.assertGreater(abs(f[4] - 4 * f[3] + 6 * f[2] - 4 * f[1] + f[0]), 1e-9)


class EnergyAndSupplies(unittest.TestCase):
    def test_covariance_identity(self):
        rng = np.random.default_rng(8)
        s = make_server(rng)
        A, b, K = reduced(s)
        X = rng.random((500, 4))
        lhs = np.mean([P_IT(s, x) for x in X])
        rhs = P_IT(s, X.mean(0)) + np.trace(K @ np.cov(X.T, bias=True))
        self.assertAlmostEqual(lhs, rhs, delta=1e-8)

    def test_supply_staging_and_active_standby(self):
        d0, d1, d2, dsb = 5.0, 0.02, 1e-4, 1.0
        L = lambda P, N, M: N * d0 + M * dsb + d1 * P + d2 * P**2 / N
        for P in (300.0, 900.0, 2000.0):
            for N, M in ((1, 1), (2, 2), (2, 1), (3, 2)):
                staged = L(P, N + 1, M - 1) - L(P, N, M)
                self.assertAlmostEqual(staged, d0 - dsb - d2 * P**2 / (N * (N + 1)))
                share = L(P, N + M, 0) - L(P, N, M)
                self.assertEqual(share < 0, d2 * P**2 > (d0 - dsb) * N * (N + M))

    def test_cap_root_convex_and_concave(self):
        for A, b, k in ((10.0, 1.0, 0.2), (10.0, 1.0, -0.1), (10.0, 1.0, 0.0)):
            xmax = 4.0
            self.assertTrue(all(b + 2 * k * x > 0 for x in np.linspace(0, xmax, 50)))
            Pcap = A + 0.5 * (b * xmax + k * xmax**2)        # between A and P(xmax)
            xc = (Pcap - A) / b if k == 0 else (-b + np.sqrt(b**2 + 4 * k * (Pcap - A))) / (2 * k)
            self.assertTrue(0 < xc < xmax)
            self.assertAlmostEqual(A + b * xc + k * xc**2, Pcap)


if __name__ == "__main__":
    unittest.main()
