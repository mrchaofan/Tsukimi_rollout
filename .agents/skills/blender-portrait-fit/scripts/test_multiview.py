"""Synthetic camera geometry, independent of any particular mesh or portrait."""
import json
import unittest

import numpy as np

from multiview import propose_point


def observation(name, degrees, point, sigma=1.0):
    sin, cos = np.sin(np.deg2rad(degrees)), np.cos(np.deg2rad(degrees))
    matrix = np.array([[2*cos, 0, -2*sin, 17], [0, -2, 0, 29]])
    return dict(id=name, matrix=matrix, sigma=sigma, uv=(matrix @ np.r_[point, 1]).tolist())


class MultiviewTests(unittest.TestCase):
    def setUp(self):
        self.point, self.prior = [8, -2, 7], [33, 9, -15]
        self.a = observation("a", 0, self.point)
        self.b = observation("b", 90, self.point)

    def test_full_rank_independent_of_prior_and_order(self):
        r = propose_point([self.a, self.b], self.prior)
        self.assertEqual((r["status"], r["rank"], r["redundancy"]), ("ESTIMATE", 3, 1))
        np.testing.assert_allclose(r["xyz"], self.point)
        self.assertEqual(r, propose_point([self.b, self.a], [0, 0, 0]))
        json.dumps(r, allow_nan=False)

    def test_oblique_retains_only_unobservable_prior(self):
        view = observation("tilted", 43, self.point)
        r = propose_point([view], self.prior)
        self.assertEqual((r["status"], r["rank"]), ("PARTIAL", 2))
        p, x = np.array(r["projector"]), np.array(r["xyz"])
        np.testing.assert_allclose(p @ p, p, atol=1e-12)
        np.testing.assert_allclose(p @ (x-self.point), 0, atol=1e-12)
        np.testing.assert_allclose((np.eye(3)-p) @ (x-self.prior), 0, atol=1e-12)

    def test_nearly_parallel_does_not_create_depth(self):
        b = observation("b", .01, self.point)
        r = propose_point([self.a, b], self.prior)
        self.assertEqual((r["status"], r["rank"]), ("PARTIAL", 2))
        self.assertLess(r["singular_values"][-1], r["cutoff"])
        self.assertAlmostEqual(r["xyz"][2], self.prior[2], places=2)

    def test_missing_and_zero_are_different(self):
        r = propose_point([dict(self.a, uv=[0, None])], self.prior)
        self.assertEqual(r["rank"], 1)
        np.testing.assert_allclose(r["xyz"], [-8.5, *self.prior[1:]])
        self.assertIsNone(r["residual_px"]["a"][1])
        empty = propose_point([dict(self.a, uv=[None, None])], self.prior)
        self.assertEqual(empty["status"], "INSUFFICIENT")
        self.assertEqual(empty["xyz"], self.prior)
        np.testing.assert_array_equal(empty["projector"], np.zeros((3, 3)))

    def test_conflicting_measurements_cannot_self_validate(self):
        b = dict(self.b, uv=[3, 53], sigma=2)
        r = propose_point([self.a, b], self.prior)
        self.assertEqual((r["status"], r["rank"]), ("CONFLICT", 3))
        self.assertEqual([c["axis"] for c in r["conflicts"]], ["v", "v"])
        self.assertAlmostEqual(r["residual_px"]["a"][1], 4)
        self.assertAlmostEqual(r["residual_px"]["b"][1], -16)

    def test_reject_invalid_observations(self):
        for bad in [dict(self.b, id="a"), dict(self.b, sigma=0), dict(self.b, sigma=True),
                    dict(self.b, uv=[None, np.nan]), dict(self.b, matrix=np.zeros((2, 4)))]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                propose_point([self.a, bad], self.prior)
