"""Reversible synthetic measurements for local refinement tests."""
import unittest

from refine import refine, view_weights
from test_references import fixture


class Controls:
    def __init__(self, *keys):
        self.x = dict.fromkeys(keys or ["chin"], 0.0)
        self.writes = []

    def snapshot(self):
        return dict(self.x)

    def apply(self, x):
        self.x.update(x)
        self.writes.append(self.snapshot())
        return self.snapshot()


def plan(registry):
    obs = {v["id"]: dict(part="jaw", sigma=(2 if v["id"] == "b" else 1), group=v["id"])
           for v in registry["views"] if "copy_of" not in v}
    weights = view_weights(registry, obs)
    terms = {v: dict(view=v, part="jaw", source="jaw."+v, weight=w, tol=0.001)
             for v, w in weights.items()}
    return dict(parts=["jaw"], terms=terms, controls={
        "chin": dict(min=-1, max=1, step=0.5, targets=["a", "b", "c"])},
        gates=["neighbor"], levels=8, max_trials=64, max_updates=20, seconds=10)


class RefineTests(unittest.TestCase):
    def setUp(self):
        self.d = fixture()
        self.p = plan(self.d)
        self.c = Controls()

    def measure(self, event):
        x = self.c.x["chin"]
        return dict(errors={v: abs(x-0.625) for v in "abc"},
                    gates={"neighbor": "PASS" if x <= 0.75 else "FAIL"}, evidence="raw/"+event)

    def run_fit(self, measure=None, record=None):
        return refine(self.d, self.p, self.c, measure or self.measure, record)

    def test_lowering_and_rollback(self):
        trace = []
        result = self.run_fit(record=trace.append)
        self.assertEqual(result["events"], trace)
        self.assertEqual(result["status"], "TARGETS_MET")
        self.assertEqual(result["best"]["values"], self.c.x)
        self.assertEqual(self.c.x["chin"], 0.625)
        self.assertTrue(any(e["reason"] == "gate" for e in trace))
        self.assertTrue(any(e.get("level") == 2 for e in trace))

    def test_provenance_swap_reorder_and_duplicate(self):
        a, b, _ = self.d["views"]
        a.update(origin="original")
        b.update(origin="supplement", inputs=["a"])
        first = self.run_fit()
        a["origin"], b["origin"] = b["origin"], a["origin"]
        self.d["views"].reverse()
        self.d["files"][0]["regions"].reverse()
        mirror = [-1, 0, 299, 0, 1, 0]
        self.d["files"].append(dict(id="dup", path="flip.png", digest="d", size=[300,400], regions=["flip"]))
        self.d["views"].append(dict(id="flip", kind="ai", mirrored=True, pixels="a", copy_of="a",
                                    registration="verified", forward=mirror, inverse=mirror))
        self.c = Controls()
        self.assertEqual(self.p, plan(self.d))
        self.p = plan(self.d)
        self.assertEqual(self.run_fit(), first)

    def test_groups_share_signal(self):
        obs = {v: dict(part="jaw", sigma=1, group="shared" if v in "ab" else "separate") for v in "abc"}
        self.assertEqual(view_weights(self.d, obs), {"a":0.25, "b":0.25, "c":0.5})
        obs["a"]["sigma"] = 2
        self.assertAlmostEqual(view_weights(self.d, obs)["b"], 1/3)
        del obs["a"]
        with self.assertRaises(ValueError):
            view_weights(self.d, obs)

    def test_coverage_and_conflict(self):
        self.d["conflicts"] = [dict(part="jaw", views=["a","b"])]
        with self.assertRaises(ValueError):
            self.run_fit()
        self.d = fixture()
        self.d["views"][2].update(holdout=True, camera=None, parts={}, baseline_visible=False)
        self.d["scope"] = "local"
        with self.assertRaises(ValueError):
            self.run_fit()
        self.d = fixture()
        self.p["terms"].pop("a")
        with self.assertRaises(ValueError):
            self.run_fit()
        self.assertFalse(self.c.writes)

    def test_malformed_or_stale_observation_restores_last_accepted(self):
        for bad in (dict(gates={}), dict(errors={"a":0.0}),
                    dict(errors=dict.fromkeys("abc", float("nan"))),
                    dict(evidence="raw/baseline"), dict(evidence="")):
            self.c = Controls()
            def read(event):
                row = self.measure(event)
                if event == "trial-2":
                    row.update(bad)
                return row
            with self.assertRaises(ValueError):
                self.run_fit(read)
            self.assertEqual(self.c.x, {"chin":0.5})

    def test_exception_and_mutation_restore(self):
        def interrupt(event):
            if event == "trial-1":
                raise RuntimeError("injected")
            return self.measure(event)
        with self.assertRaises(RuntimeError):
            self.run_fit(interrupt)
        self.assertEqual(self.c.x, {"chin":0.0})
        def change(event):
            self.c.x["chin"] = 0.25
            return self.measure(event)
        with self.assertRaises(ValueError):
            self.run_fit(change)
        self.assertEqual(self.c.x, {"chin":0.0})

    def test_invalid_baseline(self):
        self.p["terms"]["a"]["ceiling"] = 0.01
        result = self.run_fit()
        self.assertEqual(result["status"], "INVALID_BASE")
        self.assertIsNone(result["best"])

    def test_budget_and_review(self):
        self.p["max_trials"] = 2
        result = self.run_fit()
        self.assertEqual((result["status"],result["trials"]), ("BUDGET", 2))
        self.assertEqual(self.c.x, {"chin":0.5})
        self.p.update(max_trials=80, levels=1)
        self.assertEqual(self.run_fit()["status"], "REVIEW")

    def test_hard_guard_wins_over_loss_reduction(self):
        def measure(event):
            r = self.measure(event)
            if self.c.x["chin"] > 0:
                r["gates"]["neighbor"] = "NOT TESTED"
            return r
        self.assertEqual(self.run_fit(measure)["status"], "REVIEW")
        self.assertEqual(self.c.x, {"chin":0.0})

    def test_joint_step_when_isolated_motion_is_unsafe(self):
        self.c = Controls("chin", "jaw")
        self.p["controls"]["jaw"] = dict(min=-1, max=1, step=0.5, targets=["b"])
        self.p["joint"] = {"together":{"chin":0.5,"jaw":-0.5}}
        def measure(event):
            r = self.measure(event)
            if self.c.x["chin"] != -self.c.x["jaw"]:
                r["gates"]["neighbor"] = "FAIL"
            return r
        result = self.run_fit(measure)
        self.assertEqual(result["status"], "TARGETS_MET")
        self.assertEqual(self.c.x, {"chin":0.625,"jaw":-0.625})

    def test_missing_tolerance_is_not_a_pass(self):
        self.p["terms"]["c"]["tol"] = None
        r = self.run_fit()
        self.assertEqual(r["status"], "REVIEW")
        self.assertEqual(r["best"]["unmet"], ["c"])
