"""Synthetic regressions for the skill utilities. No Blender scene or user photo needed."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np
from PIL import Image

from check_surface import arcs, demo, pair
from check_targets import audit
from mask import compare, load_mask


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.trace = dict(candidate="native", required=["front.x", "profile.arc", "far.u"],
                          plan=[dict(id="front.x", spec=dict(target=0, weight=1)),
                                dict(id="profile.arc", spec=dict(target="curve-v1", rule="max <= 2")),
                                dict(id="far.u", exclude="occluded in reference")])
        for source in ("measured", "used"):
            self.trace[source] = [
                dict(candidate="native", id="front.x", spec=dict(target=0, weight=1), value=0.),
                dict(candidate="native", id="profile.arc",
                     spec=dict(target="curve-v1", rule="max <= 2"), value=False)]

    def test_rejection_is_not_a_missing_decision(self):
        self.assertEqual(audit(**self.trace), [])
        self.trace["plan"][2]["exclude"] = " "
        self.assertTrue(audit(**self.trace))

    def test_equal_numbers_and_distinct_booleans(self):
        self.trace["used"][0]["spec"].update(target=-0.0, weight=1.0)
        self.assertEqual(audit(**self.trace), [])
        self.trace["used"][0]["spec"]["target"] = False
        self.assertTrue(audit(**self.trace))

    def test_unsupported_targets_and_valid_interval(self):
        for value in (False, None, " ", [], {}, [None, None], [2, 1], [-1, 2]):
            with self.subTest(value=value):
                for name in ("plan", "measured", "used"):
                    self.trace[name][0]["spec"]["target"] = value
                self.assertEqual(bool(audit(**self.trace)), value != [-1, 2])

    def test_duplicate_json_keys_in_cli(self):
        cli = [sys.executable, "-B", str(Path(__file__).with_name("check_targets.py"))]
        text = json.dumps(self.trace)
        good = subprocess.run(cli, input=text, capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        bad = text.replace('"value": 0.0', '"value": 7, "value": 0.0', 1)
        result = subprocess.run(cli, input=bad, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Duplicate JSON key", result.stderr)

    def test_missing_in_inventory_or_solver(self):
        for name, i in (("plan", 1), ("measured", 0), ("used", 1)):
            with self.subTest(name=name):
                rows = self.trace[name].copy()
                del rows[i]
                self.assertTrue(audit(**{**self.trace, name: rows}))

    def test_target_drift_and_stale_score(self):
        self.trace["measured"][0]["spec"]["target"] = 1
        self.trace["used"][1]["candidate"] = "previous"
        self.trace["used"][0]["value"] = 3
        self.assertEqual(len(audit(**self.trace)), 3)

    def test_repeated_id_ignored_weight_or_nonfinite_data(self):
        rows = self.trace["used"]
        rows.append(rows[0].copy())
        self.assertTrue(audit(**self.trace))
        rows.pop()
        rows[0]["value"] = float("nan")
        self.assertTrue(audit(**self.trace))
        rows[0]["value"] = 0
        for key in ("plan", "measured", "used"):
            self.trace[key][0]["spec"]["weight"] = 0
        self.assertTrue(audit(**self.trace))


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.ref = np.zeros((6, 7), np.uint8)
        self.ref[1:5, 1:5] = 255
        self.valid = np.full_like(self.ref, 255)
        self.old = np.roll(self.ref, 1, axis=1)

    def test_shift_and_restore(self):
        rgba, shifted = compare(self.ref, self.old, self.valid)
        self.assertAlmostEqual(shifted["iou"], 0.6)
        self.assertEqual(shifted["extra"]["area_px"], 4)
        self.assertEqual(shifted["missing"]["area_px"], 4)
        self.assertEqual(shifted["extra"]["box_xyxy"], [5, 1, 6, 5])
        self.assertEqual(rgba[2, 5].tolist(), [255, 0, 0, 255])
        self.assertEqual(rgba[2, 1].tolist(), [0, 0, 255, 255])
        _, restored = compare(self.ref, self.ref, self.valid, before=self.old)
        self.assertEqual(restored["removed_px"], 8)
        self.assertEqual(restored["retained_px"] + restored["new_px"], 0)

    def test_fractional_mass_and_sign_reversal(self):
        r, m, b = (np.array([row], np.uint8) for row in
                   ([80, 120, 140, 40], [90, 120, 100, 60], [60, 190, 80, 55]))
        _, out = compare(r, m, np.full_like(r, 255), threshold=15, before=b)
        self.assertAlmostEqual(out["retained_px"] * 255, 55)
        self.assertAlmostEqual(out["removed_px"] * 255, 110)
        self.assertAlmostEqual(out["new_px"] * 255, 15)
        self.assertAlmostEqual(out["extra"]["area_px"] * 255, 30)
        self.assertAlmostEqual(out["extra"]["largest_px"] * 255, 20)
        self.assertAlmostEqual(out["abs_error_px"] / out["union_px"], 1 - out["iou"])

    def test_diagonal_and_threshold(self):
        z = np.zeros((3, 3), np.uint8)
        m = np.diag(np.array([32, 80, 80], np.uint8))
        v = np.full_like(z, 255)
        _, a = compare(z, m, v)
        _, b = compare(z, m, v, threshold=32)
        self.assertEqual(a["extra"]["components"], 1)
        self.assertEqual(b["extra"]["box_xyxy"], [1, 1, 3, 3])
        self.assertEqual(a["abs_error_px"], b["abs_error_px"])

    def test_no_support(self):
        zero = np.zeros_like(self.ref)
        pic, result = compare(self.ref, self.old, zero)
        self.assertIsNone(result["iou"])
        self.assertFalse(pic.any())
        self.assertIsNone(compare(zero, zero, self.valid)[1]["iou"])

    def test_invalid_masks(self):
        for v in (self.valid / 255, self.valid // 255, self.valid[:, 1:]):
            with self.assertRaises(ValueError):
                compare(self.ref, self.old, v)
        for mode, options in [("RGB", {}), ("1", {}), ("L", {"transparency": 0})]:
            output = BytesIO()
            Image.new(mode, (3, 3)).save(output, format="PNG", **options)
            with self.assertRaises(ValueError):
                load_mask(output)
        output = BytesIO()
        Image.fromarray(self.ref).save(output, format="PNG")
        np.testing.assert_array_equal(load_mask(output), self.ref)


class ArcTests(unittest.TestCase):
    def test_midpoint_is_not_a_certificate(self):
        # Linear ramp in the backward direction has true q95 = 0.95 * 2.12.
        a = [[0, 0], [10, 0]]
        b = [[0, 0], [10, 2.12]]
        for step in (0.5, 0.25):
            result = arcs(a, b, 2, step)
            self.assertLess(result["p95_px"], 2)
            self.assertEqual(result["p95_status"], "NOT TESTED")
            self.assertEqual(result["max_status"], "FAIL")
        refined = arcs(a, b, 2, 0.01)
        lo, hi = refined["p95_bounds_px"]
        self.assertLessEqual(lo, 2.014)
        self.assertGreaterEqual(hi, 2.014)
        self.assertEqual(refined["p95_status"], "FAIL")

    def test_interval_encloses_analytic_solution(self):
        for slope in (0.05, 0.25, 0.95):
            ref = [[0, 0], [10, 0]]
            model = [[0, 0], [2, slope*2], [10, slope*10]]
            for step in (0.07, 0.5, 2):
                out = arcs(ref, model, 1, step)
                lo, hi = out["p95_bounds_px"]
                self.assertLessEqual(lo, 9.5 * slope + 1e-12)
                self.assertGreaterEqual(hi, 9.5 * slope - 1e-12)
                self.assertAlmostEqual(out["max_px"], 10 * slope)

    def test_bidirectional_and_narrow_peak(self):
        result = demo()
        self.assertEqual(result["curve_same_endpoints"]["max_status"], "FAIL")
        self.assertGreater(result["narrow_span_bounds_px"][1], 0)
        self.assertEqual(result["flat_texture"]["count_support"], "INSUFFICIENT")
        self.assertAlmostEqual(result["occluded"]["mean_cost_with_missing"], 2)

    def test_mapped_direction_and_reversal(self):
        records = {}
        a = [[0, 0], [5, 0], [5, 0], [10, 0]]
        b = [[10, 1], [0, 1]]
        result = arcs(a, b, 1, records=records)
        self.assertEqual(result["max_status"], "PASS")
        self.assertEqual(result["p95_status"], "PASS")
        for key in ("ref_to_model", "model_to_ref"):
            self.assertEqual(records[key].shape[1], 6)
            np.testing.assert_allclose(records[key][:, 5], 1)

    def test_invalid_polylines(self):
        for a in ([[0, 0]], [[1, 2], [1, 2]], [[0, np.nan], [0, 1]]):
            with self.assertRaises(ValueError):
                arcs(a, [[1, 2], [2, 3]], 1)


class PairTests(unittest.TestCase):
    def setUp(self):
        self.a = np.random.default_rng(5).uniform(0.1, 0.7, (80, 128))
        self.b = np.zeros_like(self.a)
        self.b[:, :-8] = self.a[:, 8:] * 0.8 + 0.1
        self.roi = np.zeros_like(self.a, bool)
        self.roi[10:70, 20:116] = True
        self.k = np.array([[120., 0, 64], [0, 120, 40], [0, 0, 1]])

    def check(self, z=1.2, hole=None, invalid=None, shift=True, roi=None):
        za = np.full_like(self.a, z)
        zb = za.copy()
        zb[:10, :] = 0
        if hole is not None:
            zb[hole] = 0
        if invalid is not None:
            which, v = invalid
            (za if which == 0 else zb)[20, 25] = v
        t = np.eye(4)
        if shift:
            t[0, 3] = -z/15
        return pair(self.a, self.b, za, zb, self.k, self.k, t,
                    self.roi if roi is None else roi,
                    radius=4, std_min=0.02, z_tol=0.001*z, min_windows=40)

    def test_identical_geometry_in_different_units(self):
        metres, m = self.check()
        mm, other = self.check(z=1200.)
        for tag in ("fixed", "usable"):
            np.testing.assert_array_equal(m[tag], other[tag])
        self.assertEqual(metres["usable_centres"], 4576)
        self.assertEqual(metres["missing_centres"], 0)
        self.assertAlmostEqual(metres["mean_cost_with_missing"], mm["mean_cost_with_missing"])
        self.assertLess(mm["mean_cost_with_missing"], 1e-9)

    def test_both_views_prefer_the_true_depth_to_either_perturbation(self):
        for a, b, translation in [(self.a, self.b, -.08), (self.b, self.a, .08)]:
            pose = np.eye(4)
            pose[0, 3] = translation
            for z in (1., 1.1, 1.2, 1.3, 1.4):
                depth = np.full_like(a, z)
                result, _ = pair(a, b, depth, depth, self.k, self.k, pose, self.roi,
                                 radius=4, std_min=.02, z_tol=.001, min_windows=40)
                cost = result["mean_cost_with_missing"]
                self.assertEqual(result["missing_centres"], 0)
                if z == 1.2:
                    self.assertLess(cost, 1e-9)
                else:
                    self.assertGreater(cost, .1)

    def test_reject_illegal_depth(self):
        for side in (0, 1):
            for v in (np.nan, np.inf, -1):
                with self.assertRaisesRegex(ValueError, "Depth"):
                    self.check(invalid=(side, v))

    def test_occlusion_cannot_improve_score(self):
        original, base = self.check()
        occluded, new = self.check(hole=(slice(25, 29), slice(32, 48)))
        np.testing.assert_array_equal(base["fixed"], new["fixed"])
        self.assertGreater(occluded["missing_centres"], 0)
        self.assertGreater(occluded["mean_cost_with_missing"], original["mean_cost_with_missing"])
        self.assertTrue(np.all(new["cost"][new["fixed"] & ~new["usable"]] == 2))

    def test_no_baseline_or_no_support(self):
        with self.assertRaisesRegex(ValueError, "Zero baseline"):
            self.check(shift=False)
        report, maps = self.check(roi=np.zeros_like(self.roi))
        self.assertIsNone(report["mean_cost_with_missing"])
        self.assertEqual(report["count_support"], "INSUFFICIENT")
        self.assertTrue(np.isnan(maps["cost"]).all())


if __name__ == "__main__":
    unittest.main(verbosity=2)
