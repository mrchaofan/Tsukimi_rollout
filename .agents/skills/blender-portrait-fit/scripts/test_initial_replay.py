"""Synthetic G3 replay. A perfect canthus fit can spoil the upper lid."""
from pathlib import Path
import unittest

from check_stages import audit
from stage_metrics import measure


class InitialReplayTests(unittest.TestCase):
    def test_mid_lid_deviation_overrides_perfect_anchor(self):
        # Frozen front-view pixels. Trim the lid segment clear of the canthus.
        checks = dict(
            canthus=dict(kind="anchor", ref=[10, 24], weight=1),
            lid=dict(kind="arc", ref=[[14, 21], [24, 16], [34, 21]],
                     metric="max", tol=1, step=0.25, weight=1))
        required = dict(canthus="anchor", lid="arc")
        for k in ("mask", "pair", "distance", "section", "brow_point", "brow_arc"):
            required[k] = k
            checks[k] = dict(exclude="Only one corner and an open lid segment observed")
        gates = ("zero", "visibility", "structure", "response", "controls")
        for k in gates:
            required[k] = k
            checks[k] = dict(kind="scalar", ref=0, limit=0)
        plan = dict(scope="local", stages=dict(
            initial=dict(phase="fit", checks=checks, required=required)))
        ledger, measured, used = (dict(plan_sha256="synthetic", events=x) for x in ([], {}, {}))
        root = Path(__file__).parent
        best, loss = None, float("inf")
        for event, mode, version, corner_u, apex_v in (
                ("start", "baseline", "V_base", 12, 15),
                ("point", "trial", "point_only", 10, 11),
                ("balanced", "trial", "V0", 10.5, 16),
                ("save", "handoff", "V0", 10.5, 16),
                ("open", "reopen", "V0", 10.5, 16)):
            context = dict(stage="initial", candidate=version)
            entry = dict(context, id=event, mode=mode)
            if mode == "trial":
                entry["against"] = best
            ledger["events"].append(entry)
            raw = dict(canthus=[corner_u, 24], lid=[[14, 21], [24, apex_v], [34, 21]])
            scores = {k: measure(checks[k], v, root)[0] * checks[k]["weight"]
                      for k, v in raw.items()}
            total = sum(scores.values())
            accept = total < loss if mode in ("baseline", "trial") else version == best
            if accept:
                best, loss = version, total
            measured["events"][event] = dict(context, items={**raw, **dict.fromkeys(gates, 0)})
            used["events"][event] = dict(context, total=total, accept=accept,
                                          items={**scores, **dict.fromkeys(gates, "PASS")})

        report = audit(plan, "synthetic", ledger, measured, used, root)
        expected = dict(start=3, point=5, balanced=0.5, save=0.5, open=0.5)
        for event, total in expected.items():
            self.assertAlmostEqual(report[event]["total"], total, places=10)
        self.assertEqual(report["point"]["rows"]["canthus"]["value"], 0)
        arc = report["point"]["rows"]["lid"]["details"]
        self.assertEqual(arc["model_to_ref"]["worst_uv"], [24, 11])
        self.assertTrue(report["point"]["eligible"])
        self.assertFalse(report["point"]["accept"])
        self.assertEqual(ledger["events"][2]["against"], "V_base")
        self.assertEqual(report["open"]["candidate"], "V0")


if __name__ == "__main__":
    unittest.main()
