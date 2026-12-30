"""Synthetic profiles only."""
import unittest

import numpy as np

from image_edges import refine_edge


class ImageEdgeTests(unittest.TestCase):
    def setUp(self):
        self.y, self.x = np.mgrid[:40, :48]
        self.step = (self.x >= 25).astype(np.uint8) * 255

    def check_rejected(self, result, status):
        self.assertEqual(result["status"], status)
        for key in ("uv", "offset_px", "delta_px"):
            self.assertIsNone(result[key])

    def test_signs_and_subpixel_location(self):
        for direction in (1, -1):
            r = refine_edge(self.step, (22.25, 12), (direction*3, 0),
                            radius=5, polarity=direction)
            self.assertEqual(r["status"], "MEASURED")
            self.assertAlmostEqual(r["offset_px"], direction*2.25, places=5)
            np.testing.assert_allclose(r["uv"], (24.5, 12))
            np.testing.assert_allclose(r["delta_px"], (2.25, 0))
            self.assertEqual(len(r["diagnostics"]["scales"]), 2)
        self.check_rejected(refine_edge(self.step, (22, 12), (1, 0), radius=5,
                                        polarity=-1), "POLARITY_MISMATCH")

    def test_oblique_antialiased_step(self):
        gray = 0.5 - 0.4*np.tanh((0.6*self.x + 0.8*self.y - 27.35) / 1.25)
        r = refine_edge(gray, (20, 17), (3, 4), radius=5, polarity=-1)
        self.assertEqual(r["status"], "MEASURED")
        self.assertAlmostEqual(r["offset_px"], 1.75, delta=0.12)

    def test_rejections(self):
        def measure(a, **kw):
            return refine_edge(a, (22, 12), (1, 0), radius=6, polarity=1, **kw)
        self.check_rejected(measure(self.step / 5100), "LOW_CONTRAST")
        self.check_rejected(measure(self.step[:, :30]), "OUT_OF_BOUNDS")
        valid = np.ones_like(self.step, bool)
        valid[12, 23] = False
        self.check_rejected(measure(self.step, valid=valid), "OCCLUDED")
        for sign in (1, -1):
            gray = 0.45*(self.x >= 20) + sign*0.45*(self.x >= 25)
            self.check_rejected(measure(gray), "AMBIGUOUS")


if __name__ == "__main__":
    unittest.main()
