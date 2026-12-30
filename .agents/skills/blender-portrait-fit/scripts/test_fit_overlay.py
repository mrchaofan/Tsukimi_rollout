"""Pixel-level checks on synthetic in-memory panels."""
import unittest

import numpy as np
from PIL import Image

from fit_overlay import fit_overlay


class OverlayTests(unittest.TestCase):
    def setUp(self):
        y, x = np.mgrid[:42, :60]
        self.pixels = np.stack([x, y, x+y], axis=-1).astype(np.uint8)
        self.image = Image.fromarray(self.pixels)
        self.uv = [(1, 7), (58, 7), (20, 32)]

    def test_panels_and_id_matching(self):
        frames = fit_overlay(self.image, self.uv, [(0, 1)],
                             {"a": (10, 20), "b": (45, 20)},
                             {"b": None, "a": (28, 20)})
        np.testing.assert_array_equal(self.image, self.pixels)
        np.testing.assert_array_equal(frames["original"], self.pixels)
        self.assertNotEqual(frames["overlay"].getpixel((20, 7)), self.image.getpixel((20, 7)))
        self.assertEqual(frames["review"].getpixel((20, 7)), self.image.getpixel((20, 7)))
        for panel in ("overlay", "review"):
            pixel = frames[panel].getpixel
            self.assertEqual(pixel((10, 16)), (22, 226, 237))   # reference
            self.assertEqual(pixel((28, 20)), (255, 133, 44))   # evaluated
            self.assertEqual(pixel((18, 20)), (255, 228, 90))   # discrepancy
            self.assertEqual(pixel((45, 20)), (255, 36, 80))    # missing
        panels = [np.asarray(frames[k]) for k in ("original", "overlay", "review")]
        np.testing.assert_array_equal(frames["strip"], np.hstack(panels))

    def test_fixed_crop_and_fractional_projection(self):
        frames = fit_overlay(self.image, self.uv, [(0, 1)], {"a": (12, 11)},
                             {"a": (17.25, 13.75)}, crop=(9, 5, 30, 24), zoom=4,
                             arcs={"arc": ([(12, 18), (19, 18)], [(12, 19), (19, 19)]),
                                   "lost": ([(22, 19), (24, 19), (26, 19)], None)})
        expected = self.pixels[5:24, 9:30].repeat(4, 0).repeat(4, 1)
        np.testing.assert_array_equal(frames["original"], expected)
        # The edge crosses the crop even though neither endpoint is inside.
        self.assertNotEqual(frames["overlay"].getpixel((20, 10)), tuple(expected[10, 20]))
        panel = np.asarray(frames["review"])
        y, x = np.where(np.all(panel[:45] == [255, 133, 44], axis=2))
        self.assertEqual((x.mean(), y.mean()), (35, 37))
        self.assertEqual(tuple(panel[54, 27]), (22, 226, 237))
        self.assertEqual(tuple(panel[58, 27]), (255, 133, 44))
        self.assertEqual(tuple(panel[58, 62]), (255, 36, 80))

    def test_invalid_overlay(self):
        for bad in (dict(edges=[(-1, 2)]), dict(edges=[(0, 3)]), dict(zoom=0),
                    dict(crop=(-1, 0, 2, 2)), dict(evaluated={"other": None}),
                    dict(arcs={"gap": ([(0, 0)], None)})):
            args = dict(image=self.image, uv=self.uv, edges=[], reference={}, evaluated={})
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fit_overlay(**dict(args, **bad))


if __name__ == "__main__":
    unittest.main()
