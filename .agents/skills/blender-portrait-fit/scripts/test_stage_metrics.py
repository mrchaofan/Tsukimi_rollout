"""Synthetic raw evidence checks, independent of any Blender project."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from stage_metrics import Insufficient, measure


class MetricTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def save(self, name, data):
        file = self.root / name
        if isinstance(data, dict):
            np.savez(file, **data)
        else:
            Image.fromarray(data).save(file)
        return dict(path=name, sha256=sha256(file.read_bytes()).hexdigest())

    def test_anchor_zero_and_sign(self):
        spec = dict(kind="anchor", ref=[0, 0])
        error, details = measure(spec, [3, -4], self.root)
        self.assertEqual((error, details["delta_uv"]), (5, [3, -4]))
        for axis, expected in (("u", 3), ("v", -4), ([-1, 0], -3)):
            e, d = measure(dict(spec, axis=axis), [3, -4], self.root)
            self.assertEqual((e, d["residual"]), (abs(expected), expected))

    def test_signed_distance_and_mirror(self):
        for sign in (-1, 1):
            spec = dict(kind="distance", ref=[[0, 2], [sign, 2]])
            model = [[2 * sign, 2], [sign, 2]]
            self.assertEqual(measure(spec, model, self.root)[0], 0)
            e, d = measure(dict(spec, axis=[sign, 0]), model, self.root)
            self.assertEqual((e, d["residual"]), (2, -2))
        with self.assertRaises(ValueError):
            measure(dict(spec, axis=[1, 1]), model, self.root)

    def test_nullable_unused_axis_is_never_scored(self):
        for axis, ref, model in (("u", [0, None], [-2, 9]), ("v", [3, 0], [None, -2])):
            spec = dict(kind="anchor", ref=ref, axis=axis)
            e, d = measure(spec, model, self.root)
            self.assertEqual((e, d), (2, dict(axis=axis, residual=-2)))
            dspec = dict(kind="distance", ref=[ref, model], axis=axis)
            self.assertEqual(measure(dspec, [model, ref], self.root)[0], 4)
            for other in ("uv", [1, 0], "v" if axis == "u" else "u"):
                with self.assertRaises(ValueError):
                    measure(dict(spec, axis=other), model, self.root)
                with self.assertRaises(ValueError):
                    measure(dict(dspec, axis=other), [model, ref], self.root)
        for pt in ([0, False], [0, np.nan], [None, 3]):
            with self.assertRaises(ValueError):
                measure(dict(kind="anchor", ref=pt, axis="u"), [0, None], self.root)

    def test_section_keeps_locations_and_sign(self):
        spec = dict(kind="section", ref=[0, 1, 1, 0])
        e, d = measure(spec, [0, -3, 2, 0], self.root)
        self.assertEqual((e, d["worst_index"], d["residual"]), (4, 1, -4))
        for model in ([0, 0], [0, 1, False, 0], [0, 1, 1, np.inf]):
            with self.assertRaises(ValueError):
                measure(spec, model, self.root)

    def test_scalar_interval_and_numeric_types(self):
        for ref, val, expected in (([2, 4], 3, 0), ([2, 4], 0, 2), (0, 3, 3)):
            self.assertEqual(measure(dict(kind="scalar", ref=ref), val, self.root)[0], expected)
        for ref, val in (([2, 0], 0), (0, False), (True, 0), (0, None), (0, np.nan), (0, "1")):
            with self.assertRaises(ValueError):
                measure(dict(kind="scalar", ref=ref), val, self.root)

    def test_fixed_anchor_ends_changed_middle_and_bounds(self):
        spec = dict(kind="arc", ref=[[0, 0], [10, 0]], metric="max", tol=2, step=0.5)
        e, d = measure(spec, [[0, 0], [5, 6], [10, 0]], self.root)
        self.assertEqual(e, 6)
        self.assertEqual(d["bounds"], [6, 6])
        e, d = measure(dict(spec, metric="p95"), [[0, 0], [10, 2.12]], self.root)
        self.assertLess(e, 2)
        self.assertEqual(d["p95_status"], "NOT TESTED")
        self.assertGreater(d["bounds"][1], 2)
        with self.assertRaises(ValueError):
            measure(spec, [[0, 0], [True, 0]], self.root)

    def test_closed_seam_interval_and_cli(self):
        ref = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
        model = [[1, 0], [10, 0], [10, 10], [0, 10], [0, 1], [1, 0]]
        spec = dict(kind="arc", ref=ref, metric="max", tol=0.2, step=0.05, closed=True)
        _, result = measure(spec, model, self.root)
        a = result["ref_to_model"]
        lo, hi = a["longest_over_bounds_px"]
        # Each side of the seam has a linear ramp of slope 1/sqrt(2).
        actual = 2 * (1 - spec["tol"] * np.sqrt(2))
        self.assertLessEqual(lo, actual)
        self.assertGreaterEqual(hi, actual)
        self.assertAlmostEqual(a["longest_over_estimate_px"], actual, delta=spec["step"])
        spans = a["estimated_over_intervals_arclength_px"]
        self.assertEqual(len(spans), 1)
        self.assertGreater(spans[0][1], a["length_px"])
        _, opened = measure(dict(spec, closed=False), model, self.root)
        self.assertEqual(len(opened["ref_to_model"]["estimated_over_intervals_arclength_px"]), 2)
        data = self.root / "loop.json"
        data.write_text(json.dumps(dict(ref=ref, model=model)))
        cli = [sys.executable, "-B", str(Path(__file__).with_name("check_surface.py"))]
        out = subprocess.check_output(cli + ["arc", str(data), "--closed", "--step", ".05", "--tol", ".2"])
        self.assertEqual(json.loads(out)["ref_to_model"], a)

    def test_closed_degenerate_and_full_loop(self):
        ref = [[0, 0], [3, 0], [3, 4], [0, 0]]
        spec = dict(kind="arc", ref=ref, metric="max", tol=0.1, step=0.5, closed=True)
        for invalid in (ref[:-1], [[0, 0], [1, 0], [2, 0], [0, 0]], ref + ref[1:]):
            with self.assertRaises(ValueError):
                measure(spec, invalid, self.root)
        with self.assertRaises(ValueError):
            measure(dict(spec, closed=1), ref, self.root)
        for shift, expected in ((0, 0), (10, 12)):
            _, d = measure(spec, [[x + shift, y] for x, y in ref], self.root)
            for name in ("ref_to_model", "model_to_ref"):
                self.assertEqual(d[name]["longest_over_bounds_px"], [expected, expected])
                self.assertEqual(d[name]["longest_over_estimate_px"], expected)

    def test_mask_support_and_digest(self):
        ref = np.zeros((6, 7), np.uint8)
        ref[1:5, 1:5] = 255
        spec = dict(kind="mask", ref=self.save("ref.png", ref), min_ref_px=16,
                    valid=self.save("valid.png", np.full_like(ref, 255)))
        shifted = self.save("model.png", np.roll(ref, 1, axis=1))
        e, d = measure(spec, shifted, self.root)
        self.assertAlmostEqual(e, 0.4)
        self.assertEqual((d["extra"]["area_px"], d["missing"]["area_px"]), (4, 4))
        with self.assertRaises(Insufficient):
            measure(dict(spec, min_ref_px=17), shifted, self.root)
        self.save("model.png", ref * 0)
        with self.assertRaisesRegex(ValueError, "digest"):
            measure(spec, shifted, self.root)
        with self.assertRaisesRegex(ValueError, "outside"):
            measure(spec, dict(shifted, path="../model.png"), self.root)

    def test_empty_reference_does_not_pass_empty_or_full_model(self):
        zeros = np.zeros((6, 7), np.uint8)
        full = self.save("full.png", zeros + 255)
        spec = dict(kind="mask", ref=self.save("zero.png", zeros), valid=full, min_ref_px=1)
        for model in (spec["ref"], full):
            with self.assertRaises(Insufficient):
                measure(spec, model, self.root)

    def test_real_pair_direction_support_and_depth(self):
        a = np.random.default_rng(4).uniform(0.1, 0.7, (32, 64))
        b = np.zeros_like(a)
        b[:, :-4] = a[:, 4:] * 0.8 + 0.1
        roi = np.zeros_like(a, bool)
        roi[4:26, 12:48] = True
        k = np.array([[60., 0, 32], [0, 60, 16], [0, 0, 1]])
        t = np.eye(4)
        t[0, 3] = -1
        data = dict(A=a, B=b, roi=roi, roiB=roi, KA=k, KB=k, TBA=t)
        spec = dict(kind="pair", ref=self.save("ref.npz", data),
                    radius=2, std_min=0.01, z_tol=0.001, min_windows=30)
        z = np.full_like(a, 15.)
        model = self.save("model.npz", dict(ZA=z, ZB=z))
        e, d = measure(spec, model, self.root)
        self.assertLess(e, 1e-10)
        for key in ("A_to_B", "B_to_A"):
            self.assertEqual(d[key]["missing_centres"], 0)
        wrong = self.save("wrong.npz", dict(ZA=z * 2, ZB=z * 2))
        self.assertGreater(measure(spec, wrong, self.root)[0], 0.8)
        lost = self.save("lost.npz", dict(ZA=z, ZB=z * 0))
        with self.assertRaises(Insufficient) as cm:
            measure(spec, lost, self.root)
        self.assertEqual(cm.exception.details["A_to_B"]["mean_cost_with_missing"], 2)
        spec["ref"] = self.save("ref.npz", dict(data, roiB=np.zeros_like(roi)))
        with self.assertRaises(Insufficient) as cm:
            measure(spec, model, self.root)
        self.assertEqual(cm.exception.details["B_to_A"]["fixed_centres"], 0)
        self.assertGreater(cm.exception.details["A_to_B"]["usable_centres"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
