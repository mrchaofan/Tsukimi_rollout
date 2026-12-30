"""End-to-end synthetic fitting logs. The expected decisions are computed by hand."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from check_stages import PHASES, audit, improved, validate


def fixture():
    required = {"outer": "arc", "corner": "anchor", "closed": "mask", "depth": "pair",
                "width": "distance", "profile": "section", "contact": "interface",
                "neutral": "zero", "hit": "visibility", "lock": "controls",
                "step": "response", "fold": "structure"}
    checks = dict(outer=dict(kind="arc", ref=[[0, 0], [10, 0]], metric="max",
                             step=0.25, tol=1, weight=1, source="outer silhouette"),
                  corner=dict(kind="anchor", ref=[0, None], axis="u", weight=2),
                  closed=dict(exclude="only an open contour is visible"),
                  depth=dict(exclude="design references only"),
                  width=dict(kind="distance", ref=[[0, 0], [2, 0]], weight=1),
                  profile=dict(kind="section", ref=[1, 0, 1], limit=0.5))
    for k in ("neutral", "hit", "lock", "step", "fold", "contact"):
        checks[k] = dict(kind="scalar", ref=0, limit=0)
    stage = dict(phase="edit", required=required, checks=checks, reopen=True)
    plan = dict(scope="local", stages={"lip": stage})
    ledger, measured, used = (dict(plan_sha256="v1", events=x) for x in ([], {}, {}))
    for event_id, mode, version, height, u, yes in [
            ("old", "baseline", "mesh1", 4, 1, True),
            ("point", "trial", "mesh2", 4, 0, True),
            ("curve", "trial", "mesh3", 2, 0, True),
            ("worse", "trial", "mesh4", 1, 1, False),
            ("save", "handoff", "mesh3", 2, 0, True),
            ("open", "reopen", "mesh3", 2, 0, True)]:
        context = dict(stage="lip", candidate=version)
        event = dict(context, id=event_id, mode=mode)
        if mode == "trial":
            event.update(against=winner)
        if yes:
            winner = version
        ledger["events"].append(event)
        raw = dict(outer=[[0, 0], [5, height], [10, 0]], corner=[u, None],
                   width=[[1, 0], [3, 0]], profile=[1, 0, 1])
        values = dict(outer=height, corner=2*u, width=0, profile="PASS")
        for k in ("neutral", "hit", "lock", "step", "fold", "contact"):
            raw[k], values[k] = 0, "PASS"
        measured["events"][event_id] = dict(context, items=raw)
        used["events"][event_id] = dict(context, items=values, total=height + 2*u, accept=yes)
    return plan, ledger, measured, used


class StageTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.plan, self.ledger, self.measured, self.used = fixture()
        self.stage = self.plan["stages"]["lip"]
        self.checks = self.stage["checks"]
        self.raw = self.measured["events"]
        self.log = self.used["events"]

    def replay(self):
        return audit(self.plan, "v1", self.ledger, self.measured, self.used, self.root)

    def test_point_and_arc_individually_change_selection(self):
        report = self.replay()
        self.assertEqual([v["total"] for v in report.values()], [6, 4, 2, 3, 2, 2])
        self.assertFalse(report["worse"]["accept"])
        self.assertEqual(report["save"]["candidate"], "mesh3")
        self.assertEqual(set(report["open"]["excluded"]), {"closed", "depth"})

    def test_required_channels_and_whole_stage(self):
        for k in self.checks:
            trial = deepcopy(self.stage)
            del trial["checks"][k], trial["required"][k]
            with self.subTest(k=k), self.assertRaisesRegex(ValueError, "families"):
                validate(trial, False)
        self.plan["stages"]["hair"] = self.stage
        with self.assertRaisesRegex(ValueError, "Missing handoff"):
            self.replay()
        self.plan["scope"] = "full"
        with self.assertRaisesRegex(ValueError, "Missing phases"):
            self.replay()

    def test_no_substitution_or_blanket_exclusion(self):
        for k in ("outer", "corner"):
            old = self.checks[k]
            self.checks[k] = dict(kind="scalar", ref=0, weight=1)
            with self.assertRaisesRegex(ValueError, "wrong metric"):
                self.replay()
            self.checks[k] = old
        for k in ("outer", "corner", "profile", "width"):
            self.checks[k] = dict(exclude="obscured")
        with self.assertRaisesRegex(ValueError, "INSUFFICIENT"):
            self.replay()

    def test_structure_alone_is_not_reference_support(self):
        for k in ("outer", "corner", "width"):
            self.checks[k] = dict(exclude="obscured")
        with self.assertRaisesRegex(ValueError, "INSUFFICIENT"):
            self.replay()

    def test_binding_is_hard_even_if_added_early(self):
        self.stage["required"]["lash.root"] = "binding"
        self.checks["lash.root"] = dict(kind="scalar", ref=0, weight=1)
        with self.assertRaisesRegex(ValueError, "engineering check requires a gate"):
            self.replay()

    def test_anchor_groups_report_missing_without_imputing_zero(self):
        self.stage["required"]["edge"] = "anchor"
        self.checks["corner"].update(group="lip.u")
        self.checks["edge"] = dict(kind="anchor", ref=[2, None], axis="u",
                                    weight=1, group="lip.u", missing=3)
        for name in self.raw:
            self.raw[name]["items"]["edge"] = [5, None] if name == "old" else {"missing":"occlusion"}
            self.log[name]["items"]["edge"] = 3
            self.log[name]["total"] += 3
        out = self.replay()
        self.assertEqual(out["old"]["anchors"]["lip.u"]["median"], 2)
        self.assertEqual(out["old"]["anchors"]["lip.u"]["worst_id"], "edge")
        self.assertEqual(out["save"]["anchors"]["lip.u"]["missing"], 1)
        self.assertEqual(out["save"]["anchors"]["lip.u"]["observed"], 1)

    def test_stale_candidate_or_scope(self):
        self.raw["curve"]["candidate"] = "mesh1"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            self.replay()
        self.measured["plan_sha256"] = "older"
        with self.assertRaisesRegex(ValueError, "Changed plan"):
            self.replay()

    def test_detect_missing_and_wrong_measurement_even_if_logs_agree(self):
        for channel in ("outer", "corner", "fold"):
            for data in (self.raw, self.log):
                items = data["point"]["items"]
                old = items.pop(channel)
                with self.subTest(k=channel), self.assertRaisesRegex(ValueError, "missing"):
                    self.replay()
                items[channel] = old
        self.raw["curve"]["items"]["outer"][1][1] = 6
        with self.assertRaisesRegex(ValueError, "outer: used value"):
            self.replay()

    def test_decision_aggregate_and_winner(self):
        self.log["worse"]["accept"] = True
        with self.assertRaisesRegex(ValueError, "Decision mismatch"):
            self.replay()
        self.log["worse"].update(accept=False, total=1)
        with self.assertRaisesRegex(ValueError, "total"):
            self.replay()
        self.log["worse"]["total"] = 3
        self.ledger["events"][3]["against"] = "mesh1"
        with self.assertRaisesRegex(ValueError, "stale baseline"):
            self.replay()

    def test_fail_hard_gate_even_where_loss_improves(self):
        self.raw["worse"]["items"].update(corner=[0, None], fold=1)
        self.log["worse"]["items"].update(corner=0, fold="FAIL")
        self.log["worse"]["total"] = 1
        self.assertFalse(self.replay()["worse"]["eligible"])
        self.raw["open"]["items"]["fold"] = 1
        self.log["open"]["items"]["fold"] = "FAIL"
        with self.assertRaisesRegex(ValueError, "blocked by gate"):
            self.replay()

    def test_reopen_and_replay(self):
        self.raw["open"]["items"]["outer"][1][1] = -2
        with self.assertRaisesRegex(ValueError, "replay differs"):
            self.replay()
        self.ledger["events"].pop()
        del self.raw["open"], self.log["open"]
        with self.assertRaisesRegex(ValueError, "Missing reopen"):
            self.replay()

    def test_same_maximum_does_not_hide_profile_drift(self):
        self.raw["open"]["items"]["profile"] = [1.25, 0.5, 0.75]
        for name in ("curve", "save"):
            self.raw[name]["items"]["profile"] = [1, 0.5, 1]
        with self.assertRaisesRegex(ValueError, "profile: replay differs"):
            self.replay()

    def test_require_reference_even_for_newly_occluded_point(self):
        self.checks["corner"].update(axis="invalid", missing=2)
        self.raw["old"]["items"]["corner"] = dict(missing="occluded")
        with self.assertRaisesRegex(ValueError, "old: corner"):
            self.replay()

    def test_brow_maximum_and_tolerance(self):
        self.stage["required"]["brow"] = "brow_arc"
        s = self.checks["brow"] = self.checks["outer"].copy()
        del s["weight"]
        s["limit"] = 3
        with self.assertRaisesRegex(ValueError, "inconsistent arc"):
            self.replay()
        s.update(limit=1, metric="p95")
        with self.assertRaisesRegex(ValueError, "requires a positive"):
            self.replay()

    def test_macro_improvement_must_exceed_uncertainty(self):
        self.assertFalse(improved(0.8, 0.7, 0.1))
        self.assertTrue(improved(0.8, 0.6999, 0.1))
        self.assertFalse(improved(0.8, 0.8001, 0))

    def test_pending_dependency(self):
        self.plan["stages"]["eye"] = deepcopy(self.stage)
        self.stage["requires"] = ["eye"]
        with self.assertRaisesRegex(ValueError, "Unfinished prerequisites"):
            self.replay()

    def test_fixed_missing_cost(self):
        self.raw["worse"]["items"]["outer"] = dict(missing="occluded by changed mesh")
        with self.assertRaisesRegex(ValueError, "undeclared"):
            self.replay()
        self.checks["outer"]["missing"] = 8
        self.log["worse"]["items"]["outer"] = 8
        self.log["worse"]["total"] = 10
        self.assertEqual(self.replay()["worse"]["total"], 10)

    def test_duplicate_scoring_and_ignored_weight(self):
        self.checks["corner"]["source"] = "outer silhouette"
        with self.assertRaisesRegex(ValueError, "duplicate scored"):
            self.replay()
        self.checks["corner"].update(weight=0, source="point")
        with self.assertRaisesRegex(ValueError, "weight"):
            self.replay()

    def write(self, name, data):
        blob = json.dumps(data).encode()
        (self.root / name).write_bytes(blob)
        return dict(path=name, sha256=sha256(blob).hexdigest())

    def test_evidence_report_must_match_current_event(self):
        self.checks["fold"] = dict(kind="report", rule="intersections == 0")
        evidence = self.write("raw.json", {"pairs": [], "tested_faces": 200})
        for name, row in self.raw.items():
            record = dict(id=name, stage="lip", check="fold", rule="intersections == 0",
                          candidate=row["candidate"], status="PASS", finding="0 hits", evidence=[evidence])
            row["items"]["fold"] = self.write(name + ".json", record)
        self.assertTrue(self.replay()["save"]["rows"]["fold"]["details"]["external"])
        self.raw["open"]["items"]["fold"] = self.raw["save"]["items"]["fold"]
        with self.assertRaisesRegex(ValueError, "stale report"):
            self.replay()
        (self.root / "raw.json").write_text("replaced")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.replay()

    def test_all_phases_and_reopen_with_independent_stages(self):
        stages, events, observed, decisions = {}, [], {}, {}
        for phase in ("setup", "base", "fit", "part", "assembly", "final"):
            required = {k: k for k in PHASES[phase]}
            checks = {k: dict(kind="scalar", ref=0, limit=0) for k in required}
            model = {k: 0 for k in required}
            scores = {k: "PASS" for k in required}
            for key in ("mask", "pair", "section", "distance"):
                if key in checks:
                    checks[key] = {"exclude": "not identifiable in this synthetic view"}
                    del model[key], scores[key]
            if phase != "setup":
                for key, kind in (("arc", "outer"), ("anchor", "corner"),
                                  ("brow_arc", "outer"), ("brow_point", "corner")):
                    if key in checks:
                        spec = checks[key] = self.checks[kind].copy()
                        model[key] = spec["ref"]
                        if key.startswith("brow"):
                            del spec["weight"]
                            spec["limit"] = 1
                        else:
                            scores[key] = 0
            stages[phase] = dict(phase=phase, required=required, checks=checks, uncertainty=0.1)
            modes = ["handoff"]
            if phase not in ("setup", "final"):
                modes.insert(0, "baseline")
            if phase == "base":
                modes.insert(1, "trial")
            if phase in ("fit", "final"):
                modes.append("reopen")
            for mode in modes:
                evt = phase + "." + mode
                context = dict(stage=phase, candidate=phase + ("-trial" if mode == "trial" else "-v1"))
                events.append(dict(context, id=evt, mode=mode))
                if mode == "trial":
                    events[-1]["against"] = phase + "-v1"
                observed[evt] = dict(context, items=deepcopy(model))
                decisions[evt] = dict(context, items=scores.copy(), total=0, accept=mode != "trial")
        self.plan = dict(scope="full", stages=stages)
        self.ledger["events"], self.measured["events"], self.used["events"] = events, observed, decisions
        result = self.replay()
        self.assertTrue(result["final.reopen"]["accept"])
        self.assertFalse(result["base.trial"]["accept"])
        events.insert(0, events.pop(-2))
        with self.assertRaisesRegex(ValueError, "Unfinished prerequisites"):
            self.replay()

    def test_cli_plan_digest_and_duplicate_fields(self):
        plan = self.write("plan.json", self.plan)
        for name, obj in zip(("runs", "measured", "used"), (self.ledger, self.measured, self.used)):
            self.write(name, dict(obj, plan_sha256=plan["sha256"]))
        def run():
            cmd = [sys.executable, "-B", str(Path(__file__).resolve().with_name("check_stages.py")),
                   "plan.json", "runs", "measured", "used"]
            return subprocess.run(cmd, cwd=self.root, text=True, capture_output=True)
        result = run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        path = self.root / "runs"
        path.write_text('{"events":[],' + path.read_text()[1:])
        result = run()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Duplicate JSON key", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
