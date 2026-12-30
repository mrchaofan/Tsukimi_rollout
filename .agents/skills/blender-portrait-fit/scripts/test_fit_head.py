"""Synthetic cage and partial landmark tests. No Blender or model assets needed."""
import unittest

import numpy as np

from fit_head import initial_trials, tps_candidate, vertex_map


class HeadFitTests(unittest.TestCase):
    def setUp(self):
        self.source = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1],
                                [1, 1, 1], [1, 1, 0], [.2, .3, .4]], dtype=float)
        self.prior = self.source * [2, -3, 4] + [5, 7, 9]

    def test_patch_uses_original_ids_and_excludes_hidden_layer(self):
        uv = np.array([[0, 0], [9, 0], [1, 0], [1, 1]], dtype=float)
        patch = vertex_map(uv, [(0, 2), (1, 3)], [0, 2, 3], width=300, height=300)
        self.assertNotEqual(patch.getpixel((150, 30)), patch.getpixel((0, 0)))
        self.assertEqual(patch.getpixel((150, 150)), patch.getpixel((0, 0)))
        with self.assertRaises(ValueError):
            vertex_map(uv, [], [])

    def test_affine_partial_axes_and_zero_target(self):
        expected = self.prior.copy()
        x, y, z = self.source.T
        expected[:, 0] += 2*x - y + z - 5
        expected[:, 2] += x + 3*y - 2*z
        # X and Z have different support. X at vertex 0 is a real zero.
        targets = {i: [float(a) if i < 4 else None, None, float(c) if i else None]
                   for i, (a, _, c) in enumerate(expected[:5])}
        fitted = tps_candidate(self.source, self.prior, targets, smoothing=3)
        np.testing.assert_allclose(fitted, expected, atol=1e-10)
        np.testing.assert_array_equal(fitted[:, 1], self.prior[:, 1])

    def test_nonlinear_interpolation_smoothing_and_protection(self):
        source, prior = self.source.copy(), self.prior.copy()
        targets = {i: p.tolist() for i, p in enumerate(prior[:5])}
        targets[4][1] += 2
        exact = tps_candidate(self.source, self.prior, targets, smoothing=0)
        np.testing.assert_allclose(exact[:5], list(targets.values()), atol=1e-10)
        smooth = tps_candidate(self.source, self.prior, targets, smoothing=3)
        self.assertLess(smooth[4, 1], exact[4, 1])
        mask = np.array([1., 1., 1., 1., 0., .5, .75])
        local = tps_candidate(self.source, self.prior, targets, smoothing=3, mask=mask)
        np.testing.assert_array_equal(local[4], prior[4])
        np.testing.assert_allclose(local, prior + mask[:, None]*(smooth-prior))
        np.testing.assert_array_equal(self.source, source)
        np.testing.assert_array_equal(self.prior, prior)

    def test_initial_trials_are_independent_and_defer_only_bad_axes(self):
        targets = {i: [self.prior[i, 0]+1, 0 if i < 3 else None, None]
                   for i in range(5)}
        targets[4][0] += 3
        before = self.prior.copy()
        seq = initial_trials(self.source, self.prior, targets, strengths=[6, 0])
        baseline, info = next(seq)
        self.assertIsNone(info["smoothing_mm2"])
        self.assertEqual(info["deferred_axes"], {"y":"insufficient 3D span", "z":"unobserved"})
        self.assertEqual(info["control_error"]["x"]["worst_index"], 4)
        baseline[:] = 0
        self.prior[:] = 5
        smooth, info = next(seq)
        self.assertGreater(info["control_error"]["x"]["maximum"], 0)
        np.testing.assert_allclose(smooth[:, 1:], before[:, 1:])
        smooth[:] += 10
        exact, info = next(seq)
        self.assertLess(info["control_error"]["x"]["maximum"], 1e-10)
        np.testing.assert_allclose(exact[:, 1:], before[:, 1:])
        self.assertEqual(list(seq), [])

    def test_no_3d_support_keeps_baseline_only(self):
        for targets in ({}, {0:[1, None, None]}):
            seq = list(initial_trials(self.source, self.prior, targets, strengths=[1, 2]))
            self.assertEqual(len(seq), 1)
            np.testing.assert_equal(seq[0][0], self.prior)
        with self.assertRaises(ValueError):
            list(initial_trials(self.source, self.prior, {}, strengths=[3, 3]))

    def test_invalid_inputs(self):
        good = [0, 1, 2, 3]
        for ids, smoothing in [([0, 1, 2], 0), ([0, 1, 2, 5], 1),  # coplanar
                               ([0, 1, 2, 3, -1], 1), ([0, 1, 2, 3, 7], 1),
                               (good, -1), (good, np.nan)]:
            with self.subTest(ids=ids, smoothing=smoothing), self.assertRaises(ValueError):
                targets = {i: [1., None, None] for i in ids}
                tps_candidate(self.source, self.prior, targets, smoothing=smoothing)


if __name__ == "__main__":
    unittest.main()
