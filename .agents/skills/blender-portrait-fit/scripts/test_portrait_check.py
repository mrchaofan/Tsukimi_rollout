"""Independent diagnostics on synthetic points, camera and curves."""
import unittest

import numpy as np

from portrait_check import curve_offset, relative_positions, reproject


class PortraitCheckTests(unittest.TestCase):
    def test_measurements_by_name(self):
        obs = {"inner": [0, 1], "outer": [5, 4], "far": None}
        pairs = {"eye": ("outer", "inner"), "across": ("far", "inner")}
        expected = {"eye": [5., 3.], "across": None}
        self.assertEqual(relative_positions(obs, pairs), expected)
        translated = {k: None if p is None else np.array(p) + 9 for k, p in obs.items()}
        self.assertEqual(relative_positions(translated, pairs), expected)
        del obs["inner"]
        with self.assertRaises(ValueError):
            relative_positions(obs, pairs)

    def test_exact_control_can_miss_annotation(self):
        camera = [[2, 0, 0, 5], [0, 0, -2, 9]]
        obs = [dict(id="lid", uv=[8, 9]), dict(id="far", uv=[0, 4])]
        control = [3, 1, 2]
        result = reproject(camera, obs, {"lid": control, "far": None})
        self.assertEqual(result["lid"]["delta_px"], [3, -4])
        self.assertEqual(result["lid"]["error_px"], 5)
        self.assertEqual(result["far"]["status"], "MISSING")
        self.assertIsNone(result["far"]["error_px"])
        with self.assertRaises(ValueError):
            reproject(camera, obs, {"lid": control})

    def test_brow_offsets_on_common_domain(self):
        first = [[0, 2], [2, 6], [5, 3]]
        second = [[1, 4], [3, 4], [4, 5]]
        np.testing.assert_allclose(curve_offset([1, 2, 4], first, second), [0, 2, -1])
        for x in (0, 5):
            with self.assertRaises(ValueError):
                curve_offset([x], first, second)


if __name__ == "__main__":
    unittest.main()
