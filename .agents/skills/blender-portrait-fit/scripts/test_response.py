"""Synthetic regressions for response replay. No project files are read."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

from check_response import analyze


class ResponseTests(unittest.TestCase):
    def setUp(self):
        self.x = dict(id="x", step=2, scale=4, plus=[5, 0], minus=[-3, 0],
                      plus_half=[3, 0], minus_half=[-1, 0])
        self.y = dict(id="y", step=1, scale=0.5, side="minus",
                      minus=[1, -4], minus_half=[1, -2])
        self.data = dict(rows=["u", "v"], base=[1, 0], noise=[2, 1], rank_tol=0.01,
                         directions=[self.x, self.y])

    def test_centered_and_backward(self):
        out = analyze(**self.data)
        self.assertEqual(out["basis"], ["x", "y"])
        self.assertEqual(out["columns"][0]["d_full"], [2, 0])
        self.assertEqual(out["columns"][1]["d_half"], [0, 4])
        self.assertEqual(out["columns"][1]["max_change_sigma"], 4)
        for matrix in (out["full"], out["half"]):
            self.assertEqual(matrix["jacobian"], [[4, 0], [0, 2]])
            self.assertEqual(matrix["singular_values"], [4, 2])
            self.assertEqual((matrix["rank"], matrix["condition"]), (2, 2))
            self.assertEqual(matrix["unidentified"], 0)

    def test_forward_nonlinearity_and_step_disagreement(self):
        # y(t) = (1 + t*t, 0) at t=0 with only positive steps allowed.
        d = dict(id="edge", side="plus", step=2, scale=3, plus=[5, 0], plus_half=[2, 0])
        out = analyze(**dict(self.data, directions=[d], rank_tol=1.5))
        c = out["columns"][0]
        self.assertEqual(c["d_half_minus_full"], [-1, 0])
        self.assertEqual((c["norm_full"], c["norm_half"], c["norm_difference"]), (3, 1.5, 1.5))
        self.assertEqual((out["full"]["rank"], out["half"]["rank"]), (1, 0))

    def test_cancelled_derivative_is_not_no_response(self):
        even = dict(self.x, minus=[5, 0], minus_half=[3, 0])
        flat = dict(self.y, minus=[1, 0], minus_half=[1, 0])
        out = analyze(**dict(self.data, directions=[even, flat]))
        self.assertEqual(out["no_observed_change"], ["y"])
        self.assertEqual(out["half"]["rank"], 0)
        self.assertEqual(out["half"]["unidentified"], 2)
        self.assertIsNone(out["half"]["condition"])
        json.dumps(out, allow_nan=False)

    def test_dependent_columns_and_roundoff_floor(self):
        twin = dict(self.x, id="other")
        out = analyze(**dict(self.data, directions=[self.x, twin], rank_tol=1e-30))
        self.assertEqual(out["no_observed_change"], [])
        self.assertGreater(out["half"]["threshold"], 1e-30)
        self.assertEqual(out["half"]["rank"], 1)
        self.assertIsNone(out["half"]["condition"])

    def test_wide_matrix_and_derived_probe(self):
        joint = dict(id="joint", side="plus", step=1, scale=1, plus=[3, 4], plus_half=[2, 2])
        out = analyze(**dict(self.data, directions=[self.x, self.y, joint]))
        self.assertEqual(out["half"]["unidentified"], 1)
        self.assertIsNone(out["half"]["condition"])
        joint["probe"] = True
        out = analyze(**dict(self.data, directions=[self.x, self.y, joint]))
        self.assertEqual(out["columns"][2]["d_half"], [2, 4])
        self.assertEqual(out["half"], analyze(**self.data)["half"])
        only = analyze(**dict(self.data, directions=[joint]))
        self.assertIsNone(only["half"])
        self.assertIsNone(only["full"])

    def test_scaling_measurements_and_parameters(self):
        a = analyze(**self.data)
        x = dict(self.x, plus=[50, 0], minus=[-30, 0], plus_half=[30, 0], minus_half=[-10, 0])
        y = dict(self.y, step=100, scale=50, minus=[10, -4], minus_half=[10, -2])
        b = analyze(**dict(self.data, directions=[x, y], noise=[20, 1], base=[10, 0]))
        self.assertEqual(a["half"], b["half"])

    def test_reject_missing_or_wrong_sided_data(self):
        for override in (dict(side="both"), dict(side="plus"), dict(probe=1),
                         dict(minus=[1]), dict(minus_half=[None, 0]), dict(step=-1),
                         dict(scale=0), dict(minus=[np.inf, 0]), dict(step=True),
                         dict(minus=[1, False]), dict(regularization=0.1)):
            with self.subTest(override=override), self.assertRaises(ValueError):
                analyze(**dict(self.data, directions=[dict(self.y, **override)]))

    def test_reject_duplicate_or_invalid_input(self):
        for override in (dict(rows=["u", "u"]), dict(directions=[self.x, self.x]),
                         dict(rows=[]), dict(directions=[]), dict(rank_tol=0),
                         dict(rank_tol=np.inf), dict(noise=[0, 1]), dict(noise=[2, "1"]),
                         dict(base=[np.nan, 0]), dict(noise=[1e-320, 1])):
            with self.subTest(override=override), self.assertRaises(ValueError):
                analyze(**dict(self.data, **override))

    def test_cli(self):
        def run(text):
            command = [sys.executable, "-B", str(Path(__file__).with_name("check_response.py"))]
            return subprocess.run(command, input=text, text=True, capture_output=True)

        text = json.dumps(self.data)
        result = run(text)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), analyze(**self.data))
        for bad in ('{"rows": [],' + text[1:], text.replace("0.01", "NaN")):
            result = run(bad)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Invalid response", result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
