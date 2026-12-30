"""Synthetic landmarks, unrelated to any character, source image or mesh."""
import json
import unittest

import numpy as np

from landmark_search import arc_samples, find_candidate, match_point


class LandmarkTests(unittest.TestCase):
    def setUp(self):
        self.p = np.array([[0.,0.,-5.], [0.,0.,4.], [4.,0.,4.], [6.,2.,4.]])
        self.visible = np.ones(4, bool)
        self.search = dict(allowed=self.visible, penalty=np.zeros(4))
        self.front = self.view("front", 0)
        self.side = self.view("side", np.pi/2)

    def view(self, name, a):
        m = np.array([[np.cos(a), 0., np.sin(a), 0.], [0., -1., 0., 0.]])
        return dict(id=name, feature_key="eye.L.outer.lid", uv=[4*np.sin(a), 0.],
                    matrix=m, sigma=.1, spread=.2, visible=self.visible)

    def test_layer_visibility_and_band_are_hard_constraints(self):
        f = dict(self.front, visible=[False, True, True, True])
        self.assertEqual(find_candidate(self.p, [f], **self.search)["index"], 1)
        f = dict(self.front, visible=[True, True, True, False])
        out = find_candidate(self.p, [f], allowed=[False, True, True, True],
                             penalty=[0, 1, 0, 0])
        self.assertEqual((out["eligible"], out["index"]), (2, 1))
        self.assertFalse(out["candidates"][0]["error_px"]["front"])
        for mask, status in (([False]*4, "NO_SUPPORT"), ([False]*3+[True], "OUT_OF_RANGE"),
                             ([False,True,False,False], "REVIEW")):
            r = find_candidate(self.p, [dict(f, visible=mask)], **self.search)
            self.assertEqual(r["status"], status)
            self.assertIsNone(r["index"])

    def test_numbering_and_view_order(self):
        for perm in (np.arange(4), np.array([1, 3, 2, 0])):
            for views in ([self.side, self.front], [self.front, self.side]):
                r = find_candidate(self.p[perm], views, **self.search)
                self.assertEqual(perm[r["index"]], 1)
                self.assertGreater(r["gap"], 1)
            r = find_candidate(self.p[perm], [self.front], **self.search)
            self.assertEqual((r["status"], r["index"], r["gap"]), ("AMBIGUOUS", None, 0.))
            json.dumps(r, allow_nan=False)

    def test_oblique_missing_component_cannot_be_copied_from_prior(self):
        q = self.view("oblique", np.pi/4)
        t = dict(q, uv=np.array(q["uv"])+.02)
        r = match_point(self.p, [q], perturbations=[[t]], **self.search)
        self.assertEqual(r["status"], "PARTIAL")
        self.assertEqual(r["axis_targets"][::2], [None, None])
        self.assertAlmostEqual(r["axis_targets"][1], 0.)
        r = match_point(self.p, [dict(q, uv=[q["uv"][0], None])],
                        perturbations=[[dict(t, uv=[t["uv"][0], None])]], **self.search)
        self.assertEqual(r["axis_targets"], [None]*3)

    def test_real_prior_and_near_parallel_conflicts(self):
        def rows(depth):
            return [dict(self.view(name, a), visible=[True, True], spread=3.,
                         uv=[depth*np.sin(a), 0.]) for name, a in (("a",0.), ("b",.02))]
        p = [[0., 0., 100.], [15., 0., 100.]]
        search = dict(allowed=[True]*2, penalty=[0., 0.])
        self.assertEqual(find_candidate(p, rows(100.), **search)["status"], "PROPOSED")
        bad = match_point(p, rows(0.), perturbations=[rows(1.)], **search)
        self.assertEqual(bad["status"], "CONFLICT")
        self.assertIsNone(bad["index"])
        p = [[0., 0., 40.], [15., 0., 40.]]
        r = match_point(p, rows(20.), perturbations=[rows(15.)], **search)
        self.assertEqual(r["scans"][1]["status"], "CONFLICT")
        self.assertEqual(r["status"], "UNSTABLE")
        self.assertIsNone(r["axis_targets"])

    def test_no_support_weak_gap_and_unstable_match(self):
        def obs(u):
            return dict(self.front, uv=[u, None], spread=.6, visible=[False, True, True, True])
        for uv, status in ((None, "INSUFFICIENT"), (1.99, "AMBIGUOUS"), (100, "OUT_OF_RANGE")):
            r = find_candidate(self.p, [obs(uv)], **self.search)
            self.assertEqual(r["status"], status)
            self.assertIsNone(r["index"])
        for u in (4., .15):
            r = match_point(self.p, [obs(0.)], perturbations=[[obs(u)]],
                            max_shift=[.1, .1, .1], **self.search)
            self.assertEqual(r["status"], "UNSTABLE")
            self.assertIsNone(r["axis_targets"])
        r = match_point(self.p, [obs(0.)], perturbations=[[obs(.05)]], **self.search)
        self.assertEqual(r["axis_targets"], [0., None, None])
        json.dumps(r, allow_nan=False)

    def test_invalid_trials(self):
        rows = [self.front, self.side]
        for trials in ([], [rows], [[self.front]],
                       [[self.front, dict(self.side, feature_key="eye.R.outer.lid")]],
                       [[self.front, dict(self.side, uv=[None,0.])]],
                       [[self.front, dict(self.side, visible=[1]*4)]]):
            with self.assertRaises(ValueError):
                match_point(self.p, rows, perturbations=trials, **self.search)
        for f in (dict(self.front, spread=-1), dict(self.front, sigma=0)):
            with self.assertRaises(ValueError):
                find_candidate(self.p, [f], **self.search)

    def test_adaptive_sampling(self):
        x = np.arange(21)
        straight = np.c_[x, x*0]
        cusp = np.c_[x, abs(x-7)]
        self.assertEqual(arc_samples(straight, tolerance_px=.4, max_step_px=5),
                         [0,5,10,15,20])
        self.assertEqual(arc_samples(cusp, tolerance_px=.4, max_step_px=40), [0,7,20])
        self.assertEqual(arc_samples(cusp, tolerance_px=12, max_step_px=40), [0,20])
        with self.assertRaises(ValueError):
            arc_samples(straight[::10], tolerance_px=1, max_step_px=5)


if __name__ == "__main__":
    unittest.main()
