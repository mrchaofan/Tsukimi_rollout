"""Synthetic manifests only. Run with python3 -B -m unittest discover -s scripts."""
import unittest
from check_references import audit


def fixture():
    """Small complete three-view example for integration tests."""
    return {
        "scope": "full", "required_parts": ["jaw"],
        "files": [{"id": "sheet", "path": "sheet.png", "digest": "example-v1",
                   "size": [900, 400], "regions": ["a", "b", "c"]}],
        "views": [
            {"id": name, "kind": "ai", "pixels": name, "mirrored": False,
             "crop": [300*i, 0, 300*(i+1), 400], "baseline_visible": True,
             "camera": {"yaw": yaw, "elevation": 0, "roll": 0,
                        "yaw_range": [yaw-1, yaw+1], "elevation_range": [-2, 2],
                        "stable": True, "proof": name + ".g1"},
             "parts": {"jaw": "DESIGN"}}
            for i, (name, yaw) in enumerate(zip("abc", [0, 45, 90]))]}


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.d = fixture()
        self.a, self.b, self.c = self.d["views"]

    def invalid(self):
        r = audit(self.d)
        self.assertEqual((r["status"], r["targets"], r["usable"]), ("INVALID", {}, []))

    def copy(self):
        self.d["files"].append(dict(id="flip", path="flip.png", size=[300, 400],
                                    digest="flip-v1", regions=["d"]))
        mirror = [-1, 0, 299, 0, 1, 0]
        self.d["views"].append(dict(id="d", kind="ai", pixels="a", copy_of="a", mirrored=True,
                                    forward=mirror, inverse=mirror, registration="tie-points.d"))

    def test_ai_order_and_lineage(self):
        self.a.update(origin="original", identity="same")
        self.b.update(origin="supplement", identity="same", inputs=["a"])
        result = audit(self.d)
        self.assertEqual(result["status"], "READY")
        self.assertEqual(result["usable"], ["a", "b", "c"])
        self.a["origin"], self.b["origin"] = self.b["origin"], self.a["origin"]
        self.d["views"].reverse()
        self.d["files"][0]["regions"].reverse()
        self.assertEqual(result, audit(self.d))

    def test_angles_and_precision(self):
        self.a["requested"] = {"yaw": 0}
        self.a["camera"]["yaw_range"] = [-1, 10.0001]
        self.b["camera"].update(yaw=-45, yaw_range=[-60, -30])
        self.c["camera"].update(elevation=30, elevation_range=[19, 40])
        r = audit(self.d)
        self.assertEqual(r["missing_angles"], ["front", "profile"])
        self.assertEqual(r["coverage"]["oblique"], ["b"])
        self.assertEqual(r["targets"]["c"], ["jaw"])
        self.assertEqual(r["status"], "INSUFFICIENT")

    def test_bad_camera(self):
        for patch in ({"stable": False}, {"elevation_range": None}, {"yaw": float("nan")},
                      {"proof": ""}, {"roll": None}, {"yaw_range": [1, 2]}):
            d = fixture()
            d["views"][0]["camera"].update(patch)
            result = audit(d)
            self.assertNotIn("a", result["targets"])
            self.assertEqual(result["status"], "INSUFFICIENT")

    def test_inventory(self):
        self.d["files"][0]["regions"].pop()
        self.invalid()
        self.d["files"][0]["regions"].append("c")
        self.a["crop"] = self.c["crop"]
        self.invalid()
        self.a["crop"] = [0, 0, 901, 400]
        self.invalid()

    def test_registered_copy(self):
        self.copy()
        r = audit(self.d)
        self.assertEqual(r["copies"], {"d": "a"})
        self.assertEqual(r["usable"], ["a", "b", "c"])
        self.d["views"][-1]["inverse"] = [1, 0, 0, 0, 1, 0]
        self.invalid()

    def test_same_pixels_new_camera(self):
        self.b["pixels"] = "a"
        self.invalid()

    def test_quarantine(self):
        self.copy()
        self.a["holdout"] = True
        self.invalid()
        self.d["views"][-1]["holdout"] = True
        self.invalid()
        self.d["frozen"] = "final-1"
        result = audit(self.d)
        self.assertEqual(result["holdouts"], ["a", "d"])
        self.assertEqual(result["missing_angles"], ["front"])
        self.d["uses"] = {"stop": ["d"]}
        self.invalid()
        self.d["uses"] = {}
        self.b["inputs"] = ["a"]
        self.invalid()

    def test_no_holdout_fit_even_after_freeze(self):
        self.a.update(holdout=True, parts={}, camera=None, baseline_visible=False)
        self.assertNotIn("a", audit(self.d)["targets"])
        self.d["frozen"] = "final-1"
        self.a["tuned"] = True
        self.invalid()

    def test_conflict_excludes_both(self):
        self.a["parts"]["bangs"] = self.b["parts"]["bangs"] = "DESIGN"
        self.d.update(required_parts=["bangs"], conflicts=[dict(part="bangs", views=["b", "a"])])
        r = audit(self.d)
        self.assertEqual(r["missing_parts"], ["bangs"])
        self.assertEqual(r["targets"], {"a": ["jaw"], "b": ["jaw"], "c": ["jaw"]})
        self.assertEqual(r["status"], "INSUFFICIENT")

    def test_clear_and_drift(self):
        self.b.update(purpose="clear", changed=["bangs"], exposed=["ear.L"],
                      parts={"ear.L": "DESIGN", "jaw": "DESIGN", "bangs": None})
        self.assertEqual(audit(self.d)["targets"]["b"], ["ear.L", "jaw"])
        self.b["parts"]["bangs"] = "DESIGN"
        self.invalid()

    def test_diagnostics(self):
        self.a.update(kind="screenshot", parts={"jaw": "C"})
        self.c.update(kind="render", parts={"jaw": "DESIGN"})
        self.invalid()
        self.c["user_design"] = {"jaw": "request-1"}
        result = audit(self.d)
        self.assertEqual(result["usable"], ["b", "c"])
        self.assertEqual(result["missing_angles"], ["front", "profile"])

    def test_local_and_absent(self):
        self.a["parts"] = {"jaw": "D"}
        self.c["baseline_visible"] = False
        self.d.update(scope="local", required_angles=["oblique"])
        self.assertEqual(audit(self.d)["status"], "READY")
        self.d["scope"] = "full"
        self.assertEqual(audit(self.d)["missing_angles"], ["front", "profile"])
        self.d.update(scope="partial", files=[], views=[], required_angles=[], required_parts=[])
        self.assertEqual(audit(self.d)["status"], "INSUFFICIENT")

    def test_no_fabricated_depth(self):
        self.a["parts"]["jaw"] = "A"
        self.invalid()
        self.a["kind"] = "photo"
        self.assertEqual(audit(self.d)["status"], "READY")

    def test_third_view_cannot_resolve_a_contested_direction_by_count(self):
        self.a["parts"]["jaw"] = None
        for view in self.d["views"]:
            view["parts"]["jaw.height"] = "DESIGN"
        self.d["conflicts"] = [dict(part="jaw", views=["b", "a"])]
        r = audit(self.d)
        self.assertEqual(r["unresolved"], {"jaw": ["a", "b"]})
        self.assertEqual(r["missing_parts"], ["jaw"])
        self.assertEqual(r["status"], "INSUFFICIENT")
        self.assertEqual(r["targets"], {k: ["jaw.height"] for k in "abc"})
        self.d["required_parts"] = ["jaw.height"]
        self.assertEqual(audit(self.d)["status"], "READY")

    def test_generated_view_cannot_be_a_photo(self):
        self.b.update(kind="photo", inputs=["a"], parts={"jaw":"A"})
        self.invalid()
