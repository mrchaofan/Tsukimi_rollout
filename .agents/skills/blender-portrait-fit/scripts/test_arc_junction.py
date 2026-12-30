"""Numerical tests on artificial 2D lines and arcs."""
import unittest

import numpy as np

from arc_junction import estimate_junction


class ArcJunctionTests(unittest.TestCase):
    def setUp(self):
        self.hit = np.array([12.4, 20.3])
        self.t = np.linspace(12, 1, 16)[:, None]
        self.a = self.hit + self.t * [-1, -0.4]
        self.b = self.hit + self.t * [-1, 0.35]

    def fit(self, a, b, **kw):
        return estimate_junction(a, b, **{"visible": True, "max_gap_px": 3, **kw})

    def test_exact_and_rotated(self):
        for rotation in (np.eye(2), np.array([[0.8, 0.6], [-0.6, 0.8]])):
            result = self.fit(self.b @ rotation, self.a @ rotation)
            self.assertEqual(result["status"], "MEASURED")
            np.testing.assert_allclose(result["uv"], self.hit @ rotation, atol=1e-9)
        joined = self.fit(np.vstack([self.a, self.hit]), np.vstack([self.b, self.hit]),
                          max_gap_px=0)
        self.assertEqual(joined["status"], "MEASURED")

    def test_noise_and_interior_outlier(self):
        rng = np.random.default_rng(15)
        a = self.a + rng.normal(0, 0.06, self.a.shape)
        b = self.b + rng.normal(0, 0.06, self.b.shape)
        a[8] += [3, -4]
        result = self.fit(a, b)
        self.assertEqual(result["status"], "MEASURED")
        np.testing.assert_allclose(result["uv"], self.hit, atol=0.25)

    def test_rejections(self):
        bent = self.a.copy()
        bent[:, 1] += 0.025 * self.t[:, 0]**2
        for status, a, b, kw in (
            ("OCCLUDED", self.a, self.b, dict(visible=False)),
            ("SHORT_SUPPORT", self.a[-4:], self.b, {}),
            ("SHORT_SUPPORT", self.a[-5:], self.b, {}),
            ("NEAR_PARALLEL", self.a, self.hit + self.t * [-1, -0.37], {}),
            ("TOO_FAR", self.a, self.b, dict(max_gap_px=0.4)),
            ("TOO_FAR", self.a[:-6], self.b[:-6], dict(max_gap_px=30)),
            ("WRONG_DIRECTION", self.a + [2, 0.8], self.b, {}),
            ("UNSTABLE", bent, self.b, {}),
        ):
            with self.subTest(status=status):
                result = self.fit(a, b, **kw)
                self.assertEqual(result["status"], status)
                self.assertIsNone(result["uv"])


if __name__ == "__main__":
    unittest.main()
