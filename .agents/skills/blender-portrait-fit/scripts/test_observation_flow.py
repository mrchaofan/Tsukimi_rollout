"""End-to-end checks from synthetic pixel intensities to observable targets."""
import unittest

import numpy as np

from arc_junction import estimate_junction
from image_edges import refine_edge
from landmark_search import match_point


class ObservationFlowTests(unittest.TestCase):
    front = [[2, 0, 0, 70], [0, -2, 0, 60]]
    side = [[0, 0, 2, 70], [0, -2, 0, 60]]

    @staticmethod
    def wedge(u, v):
        y, x = np.mgrid[:120, :120]
        return 0.5 + 0.4*np.tanh((0.65*(u-x) - np.abs(y-v))/1.2)

    def observe(self, gray, name, matrix):
        # Identical rough marks for every image. Only measured pixels can
        # move the recovered corner away from the nominal (70, 60).
        arcs = []
        for sign in (-1, 1):
            arc = []
            for t in np.linspace(49, 11, 21):
                seed = (70-t, 60+sign*0.65*t)
                edge = refine_edge(gray, seed, (0.65, sign), radius=4, polarity=-1)
                self.assertEqual(edge["status"], "MEASURED")
                arc.append(edge["uv"])
            arcs.append(arc)
        corner = estimate_junction(*arcs, visible=True, max_gap_px=17)
        self.assertEqual(corner["status"], "MEASURED")
        return dict(id=name, feature_key="wedge.tip", matrix=matrix,
                    uv=corner["uv"], sigma=0.2, spread=1.3)

    @staticmethod
    def match(vertices, views):
        visible = np.ones(len(vertices), bool)
        rows = [dict(view, visible=visible) for view in views]
        trials = [[dict(r, uv=np.asarray(r["uv"]) + [s, -s]) for r in rows]
                  for s in (-0.15, 0.15)]
        return match_point(vertices, rows, perturbations=trials, allowed=visible,
                           penalty=np.zeros(len(vertices)))

    def test_moving_pixels_change_targets_under_fixed_camera_and_marks(self):
        cage = [(x, y, 3) for y in (-6, 0, 6) for x in (-6, 0, 6)]
        targets = []
        for u, v in [(70.62, 59.43), (72.47, 60.69)]:
            row = self.observe(self.wedge(u, v), "front", self.front)
            result = self.match(cage, [row])
            self.assertEqual(result["status"], "PARTIAL")
            self.assertEqual(cage[result["index"]], (0, 0, 3))
            self.assertIsNone(result["axis_targets"][2])
            targets.append(np.array(result["axis_targets"][:2]))
            np.testing.assert_allclose(targets[-1], [(u-70)/2, (60-v)/2], atol=0.06)
        np.testing.assert_allclose(targets[1]-targets[0], [0.925, -0.63], atol=0.06)

    def test_depth_tie_requires_independent_pixels(self):
        cage = [(0, 0, -6), (0, 0, 1), (6, 6, 1)]
        front = self.observe(self.wedge(70.62, 59.43), "front", self.front)
        self.assertEqual(self.match(cage, [front])["status"], "AMBIGUOUS")
        side = self.observe(self.wedge(71.8, 59.43), "side", self.side)
        result = self.match(cage, [front, side])
        self.assertEqual(result["status"], "ESTIMATE")
        self.assertEqual(cage[result["index"]], (0, 0, 1))
        np.testing.assert_allclose(result["axis_targets"], [0.31, 0.285, 0.9], atol=0.06)


if __name__ == "__main__":
    unittest.main()
