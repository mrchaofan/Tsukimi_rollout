"""Exercise the live search and independent stage replay with a synthetic lip edit."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check_stages import audit
from refine import refine
from test_references import fixture as references
from test_stages import fixture as stages


class LipControl:
    def __init__(self, lift=0):
        self.lift = lift
        self.writes = []

    def snapshot(self):
        return dict(lift=self.lift)

    def apply(self, values):
        self.lift = values["lift"]
        self.writes.append(self.lift)
        return self.snapshot()


class RefineReplayTests(unittest.TestCase):
    def test_edit_through_reopen(self):
        registry = references()
        registry.update(scope="local", required_parts=["lip"])
        for view in registry["views"]:
            view["parts"] = {"lip": "DESIGN"}
        plan = stages()[0]  # Reuse only the frozen specifications, never the example logs.
        checks = plan["stages"]["lip"]["checks"]
        terms = {k: dict(view=v, part="lip", weight=checks[k]["weight"], tol=t,
                         source=checks[k].get("source", k))
                 for k, v, t in (("width", "a", 0.5), ("corner", "b", 0.25), ("outer", "c", 1))}
        gates = [k for k, spec in checks.items() if "limit" in spec]
        search = dict(parts=["lip"], terms=terms, gates=gates, levels=2, seconds=10,
                      max_trials=10, max_updates=5,
                      controls=dict(lift=dict(min=0, max=2, step=1, targets=list(terms))))
        digest = sha256(json.dumps(plan).encode()).hexdigest()
        ledger, measured, used = (dict(plan_sha256=digest, events=x) for x in ([], {}, {}))
        control = LipControl()
        winner = None

        def observe(event, mode=None):
            # Record evaluation order before scoring, including unsuccessful probes.
            mode = mode or ("baseline" if winner is None else "trial")
            candidate = winner if mode in ("handoff", "reopen") else event
            entry = dict(id=event, mode=mode, stage="lip", candidate=candidate)
            if mode == "trial":
                entry["against"] = winner
            ledger["events"].append(entry)
            x = control.snapshot()["lift"]
            h = 2 - x
            raw = dict(outer=[[0, 0], [5, 2*h], [10, 0]], corner=[h/2, None],
                       width=[[1, 0], [3 + h, 0]], profile=[1, 0, 1],
                       neutral=0, hit=0, lock=0, step=0, contact=0, fold=max(0, x - 1.5))
            measured["events"][event] = dict(stage="lip", candidate=candidate, items=raw)
            # Exact errors for this triangular contour, horizontal anchor and span.
            errors = dict(outer=2 * abs(h), corner=abs(h) / 2, width=abs(h))
            states = dict.fromkeys(gates, "PASS")
            if raw["fold"]:
                states["fold"] = "FAIL"
            return dict(errors=errors, gates=states, evidence=event)

        def record(row):
            nonlocal winner
            event = row["id"]
            self.assertEqual(row.get("against"), winner)
            self.assertEqual(row["evidence"], ledger["events"][-1]["id"])
            used["events"][event] = dict(stage="lip", candidate=event, accept=row["accept"],
                                         total=row["total"], items={**row["contributions"], **row["gates"]})
            if row["accept"]:
                winner = event

        result = refine(registry, search, control, observe, record)
        self.assertEqual(result["status"], "TARGETS_MET")
        self.assertEqual(control.writes, [0, 1, 0, 1, 2, 1, 0, 1, 1.5, 1.5])
        with TemporaryDirectory(dir="/tmp") as folder:
            root = Path(folder)
            saved = root / "lip.json"
            saved.write_text(json.dumps(control.snapshot()))
            for mode in ("handoff", "reopen"):
                if mode == "reopen":
                    control = LipControl(**json.loads(saved.read_text()))
                data = observe(mode, mode)
                scores = {k: terms[k]["weight"] * e for k, e in data["errors"].items()}
                eligible = all(s == "PASS" for s in data["gates"].values())
                used["events"][mode] = dict(stage="lip", candidate=winner, accept=eligible,
                                            items={**scores, **data["gates"]}, total=sum(scores.values()))
            report = audit(plan, digest, ledger, measured, used, root)
            self.assertEqual([r["accept"] for r in report.values()],
                             [True, True, False, False, False, True, True, True])
            self.assertFalse(report["trial-3"]["eligible"])  # Better score, but a fold.
            self.assertEqual(report["reopen"]["candidate"], result["best"]["id"])
            self.assertEqual(report["reopen"]["total"], 2)
            measured["events"]["trial-3"]["items"]["fold"] = 0
            with self.assertRaisesRegex(ValueError, "trial-3: fold: used value"):
                audit(plan, digest, ledger, measured, used, root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
