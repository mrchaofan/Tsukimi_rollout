"""Replay separately recorded evaluations and decisions against a frozen stage plan."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

from check_targets import canonical, nonempty, number, unique_object
from stage_metrics import Insufficient, measure, _file


# A family is an inventory requirement. Its individual IDs come from G2.
IMAGE = set("mask arc anchor distance section pair".split())
BROW = {"brow_point", "brow_arc"}
COMMON = IMAGE | {"zero", "visibility", "structure", "response", "controls"}
PHASES = {
    "setup": {"input", "camera", "observability"},
    "base": COMMON,
    "fit": COMMON | BROW,
    "part": COMMON | {"interface"},
    "assembly": COMMON | BROW | {"interface", "binding"},
    "edit": COMMON | {"interface"},
    "final": COMMON | BROW | {"interface", "binding", "motion", "appearance", "package"},
}
ENGINEERING = set().union(*PHASES.values()) - IMAGE - BROW
# Missing reference evidence does not excuse checks of the evaluated model.
CONDITIONAL = IMAGE | BROW | {"interface", "binding", "motion", "appearance", "package"}
KINDS = {k: {k} for k in IMAGE}
KINDS.update(brow_point={"anchor"}, brow_arc={"arc"})


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(data):
    def invalid(x):
        raise ValueError(f"Invalid JSON number {x}")
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=invalid)


def exact(table, keys, label):
    require(isinstance(table, dict), f"{label}: expected an object")
    missing, extra = set(keys) - table.keys(), table.keys() - set(keys)
    require(not (missing or extra), f"{label}: missing {sorted(missing)}, unexpected {sorted(extra)}")


def validate(stage, full):
    if "reopen" in stage:
        require(type(stage["reopen"]) is bool, "reopen must be boolean")
    if "requires" in stage:
        deps = stage["requires"]
        require(isinstance(deps, list) and all(map(nonempty, deps)) and len(set(deps)) == len(deps),
                "Invalid prerequisite IDs")
    phase, required, checks = stage["phase"], stage["required"], stage["checks"]
    require(phase in PHASES and isinstance(required, dict), "Invalid phase or required inventory")
    exact(checks, required, "checks")
    if phase == "base":
        u = stage.get("uncertainty")
        require(number(u) and u >= 0, "Invalid paired uncertainty")
    missing = PHASES[phase] - set(required.values())
    require(not missing, f"Missing families: {sorted(missing)}")
    active, groups = {}, set()
    for key, family in required.items():
        s = checks[key]
        require(nonempty(key) and nonempty(family) and isinstance(s, dict), f"Invalid check {key}")
        if "exclude" in s:
            require(set(s) == {"exclude"} and nonempty(s["exclude"]) and family in CONDITIONAL,
                    f"{key}: invalid exclusion")
            require(not (full and family in {"binding", "motion", "appearance", "package", "interface"}),
                    f"{key}: required engineering check excluded")
            continue
        kind = s["kind"]
        require(kind in KINDS.get(family, {"scalar", "section", "report"}), f"{key}: wrong metric")
        if kind == "report":
            require(nonempty(s.get("rule")) and not (s.keys() & {"weight", "limit", "review"}),
                    f"{key}: expected an external check with a rule")
        else:
            modes = s.keys() & {"weight", "limit", "review"}
            require(len(modes) == 1, f"{key}: choose score, gate or linked review")
            if "weight" in s:
                group = s.get("source", key)
                require(number(s["weight"]) and s["weight"] > 0 and nonempty(group) and group not in groups,
                        f"{key}: invalid weight or duplicate scored source")
                groups.add(group)
            elif "limit" in s:
                require(number(s["limit"]) and s["limit"] >= 0, f"{key}: invalid limit")
            else:
                link = s["review"]
                require(nonempty(link) and isinstance(checks.get(link), dict) and checks[link].get("kind") == "report",
                        f"{key}: missing review gate")
            if kind == "arc" and "limit" in s:
                require(s["limit"] == s["tol"], f"{key}: inconsistent arc tolerance and gate")
            if family in BROW:
                require(s.get("limit", 0) > 0 and (kind != "arc" or s.get("metric") == "max"),
                        f"{key}: brow requires a positive hard limit and maximum arc deviation")
            if family in ENGINEERING:
                require("limit" in s, f"{key}: engineering check requires a gate")
            if "missing" in s:
                require(kind in {"arc", "anchor", "distance"} and "weight" in s
                        and number(s["missing"]) and s["missing"] > 0, f"{key}: invalid missing penalty")
        active[key] = s
    if phase != "setup" and not any(is_reference(required[k], s) for k, s in active.items()):
        raise Insufficient("INSUFFICIENT: no active reference checks", {"phase": phase})
    return active


def is_reference(family, spec):
    if family == "section" and "limit" in spec:
        return False  # A structural bound alone does not establish image correspondence.
    return family in IMAGE | BROW and "review" not in spec


def external(spec, file, root, event, key):
    record = read(_file(root, file).read())
    for name in ("id", "stage", "candidate"):
        require(record[name] == event[name], f"{key}: stale report {name}")
    require(record["check"] == key and record["rule"] == spec["rule"], f"{key}: wrong check or rule")
    require(nonempty(record["finding"]) and isinstance(record["evidence"], list) and record["evidence"],
            f"{key}: missing findings or evidence")
    for artifact in record["evidence"]:
        require(_file(root, artifact).getbuffer().nbytes, f"{key}: empty artifact")
    status = record["status"]
    require(status in ("PASS", "FAIL", "NOT TESTED", "INSUFFICIENT"), f"{key}: invalid status")
    return status, dict(external=True, finding=record["finding"])


def replay(key, spec, model, root, event):
    if spec["kind"] == "report":
        return external(spec, model, root, event, key)
    if isinstance(model, dict) and "missing" in model:
        require(set(model) == {"missing"} and nonempty(model["missing"]) and "missing" in spec,
                f"{key}: undeclared loss of visibility")
        # Missing candidate segments must still have valid, frozen reference data.
        measure(spec, spec["ref"], root)
        error, details = spec["missing"], model
    else:
        error, details = measure(spec, model, root)
    low, high = details.get("bounds", (error, error))
    if "limit" in spec:
        limit = spec["limit"]
        value = "FAIL" if low > limit else "PASS" if high <= limit else "NOT TESTED"
    elif "review" in spec:
        value = error
    else:
        value = error * spec["weight"]
        require(number(value) and (value > 0 or error == 0), f"{key}: non-finite or lost contribution")
    return value, dict(error=error, **details)


def matches(expected, actual):
    if number(expected):
        return number(actual) and math.isclose(expected, actual, rel_tol=1e-10, abs_tol=0)
    return actual == expected


def improved(before, after, margin):
    # Cancellation in a subtraction like 0.8 - 0.7 must not win a 0.1 tie.
    return before - after - margin > 4 * max(map(math.ulp, (before, after, margin)))


def content(data):
    # Relocation may change paths. File bytes have already been checked.
    if isinstance(data, dict) and "sha256" in data:
        return data["sha256"]
    return canonical(data)


def anchor_stats(active, rows):
    groups = {}
    for key, spec in active.items():
        if spec["kind"] != "anchor":
            continue
        group = spec.get("group", key)
        require(nonempty(group), f"{key}: invalid anchor group")
        groups.setdefault(group, {})[key] = rows[key]["details"]
    result = {}
    for group, records in groups.items():
        errors = {k: d["error"] for k, d in records.items() if "missing" not in d}
        entry = dict(observed=len(errors), missing=len(records) - len(errors))
        if errors:
            worst = max(errors, key=errors.get)
            median, p95 = np.percentile(list(errors.values()), [50, 95])
            entry.update(median=float(median), p95=float(p95), maximum=errors[worst], worst_id=worst)
        result[group] = entry
    return result


def evaluate(stage, active, event, raw, decision, root):
    exact(raw, active, "measured")
    exact(decision["items"], active, "used")
    rows, gates, terms = {}, {}, []
    for key, spec in active.items():
        try:
            value, details = replay(key, spec, raw[key], root, event)
        except Insufficient as exc:
            raise Insufficient(f"{key}: {exc}", exc.details) from exc
        except (TypeError, KeyError, ValueError, OSError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
        require(matches(value, decision["items"][key]), f"{key}: used value differs from replay ({value})")
        rows[key] = dict(value=value, details=details)
        if "weight" in spec:
            terms.append(value)
        elif "review" not in spec:
            gates[key] = value
    total = math.fsum(terms)
    require(matches(total, decision["total"]), f"Wrong decision total, expected {total}")
    if stage["phase"] != "setup" and event["mode"] in ("handoff", "reopen"):
        if not any(is_reference(stage["required"][k], s) and "missing" not in rows[k]["details"]
                   for k, s in active.items()):
            raise Insufficient("No observed image target at handoff", {"event": event["id"]})
    return dict(total=total, gates=gates, rows=rows, anchors=anchor_stats(active, rows),
                excluded={k: s["exclude"] for k, s in stage["checks"].items() if k not in active})


def audit(plan, digest, ledger, measured, used, root):
    """The ledger follows actual evaluation order, independently of either logger."""
    full = plan["scope"] == "full"
    require(full or plan["scope"] == "local", "Unknown scope")
    stages = plan["stages"]
    require(isinstance(stages, dict) and stages and all(map(nonempty, stages)), "Missing stage inventory")
    if full:
        missing = set(PHASES) - {"edit"} - {s["phase"] for s in stages.values()}
        require(not missing, f"Missing phases: {sorted(missing)}")
    active = {name: validate(s, full) for name, s in stages.items()}
    phases = {k: s["phase"] for k, s in stages.items()}
    order = ("setup", "base", "fit", "part", "assembly", "final")
    dependencies = {}
    for k, s in stages.items():
        deps = set(s.get("requires", []))
        if full and phases[k] in order[1:]:
            prev = order[order.index(phases[k]) - 1]
            deps.update(i for i in phases if phases[i] == prev)
        require(k not in deps and deps <= stages.keys(), f"{k}: invalid prerequisites")
        dependencies[k] = deps
    required_reopen = {k for k, s in stages.items() if s["phase"] in ("fit", "final") or s.get("reopen")}
    for data in (ledger, measured, used):
        require(data["plan_sha256"] == digest, "Changed plan or stale log")
    events = ledger["events"]
    require(isinstance(events, list) and events, "Missing event ledger")
    ids = [e["id"] for e in events]
    require(all(map(nonempty, ids)) and len(ids) == len(set(ids)), "Empty or duplicate event ID")
    for log in (measured, used):
        exact(log["events"], ids, "events")
    result, winners, sealed, reopened, versions = {}, {}, set(), set(), set()
    originals, tried = {}, set()
    for e in events:
        name, stage_id, candidate, mode = (e[k] for k in ("id", "stage", "candidate", "mode"))
        try:
            stage = stages[stage_id]
            pending = dependencies[stage_id] - (sealed - (required_reopen - reopened))
            require(not pending, f"Unfinished prerequisites: {sorted(pending)}")
            require(nonempty(candidate) and mode in ("baseline", "trial", "handoff", "reopen"),
                    "Invalid candidate or mode")
            a, b = measured["events"][name], used["events"][name]
            for log in (a, b):
                require(log["stage"] == stage_id and log["candidate"] == candidate,
                        "Stage or candidate mismatch")
            report = evaluate(stage, active[stage_id], e, a["items"], b, root)
            ok = all(v == "PASS" for v in report["gates"].values())
            prior = winners.get(stage_id)
            if mode in ("baseline", "trial"):
                require(stage_id not in sealed and (stage_id, candidate) not in versions,
                        "Reused evaluation version or change after handoff")
                versions.add((stage_id, candidate))
                require((mode == "baseline") == (prior is None), "Missing or duplicate baseline")
                if mode == "baseline":
                    accept = ok
                else:
                    margin = stage["uncertainty"] if stage["phase"] == "base" else 0
                    tried.add(stage_id)
                    require(e["against"] == prior["candidate"], "Compared with stale baseline")
                    accept = ok and (not prior["eligible"] or improved(prior["total"], report["total"], margin))
                if accept or prior is None:
                    winners[stage_id] = report
                    originals[stage_id] = a["items"]
            else:
                require(ok, "Handoff/reopen blocked by gate(s): " + str(
                    {k: v for k, v in report["gates"].items() if v != "PASS"}))
                if mode == "handoff":
                    require(stage_id not in sealed, "Repeated handoff")
                    require(prior is not None or stage["phase"] in ("setup", "final"),
                            "No baseline for this stage")
                    if full and stage["phase"] == "base":
                        require(stage_id in tried, "Missing comparison to default base")
                    sealed.add(stage_id)
                else:
                    require(stage_id in sealed and stage_id not in reopened, "Missing handoff or repeated reopen")
                    reopened.add(stage_id)
                if prior is not None:
                    require(prior["eligible"] and prior["candidate"] == candidate, "Not the accepted version")
                    for k, row in report["rows"].items():
                        if not row["details"].get("external"):
                            require(row == prior["rows"][k] and
                                    content(a["items"][k]) == content(originals[stage_id][k]),
                                    f"{k}: replay differs on same version")
                winners[stage_id] = report
                originals[stage_id] = a["items"]
                accept = True
            require(b["accept"] is accept, f"Decision mismatch, expected accept={accept}")
            report.update(candidate=candidate, stage=stage_id, eligible=ok, accept=accept, mode=mode)
            result[name] = report
        except Insufficient as exc:
            raise Insufficient(f"{name}: {exc}", exc.details) from exc
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise ValueError(f"{name}: {exc}") from exc
    require(sealed == stages.keys(), f"Missing handoff: {sorted(stages.keys() - sealed)}")
    require(required_reopen <= reopened, f"Missing reopen: {sorted(required_reopen - reopened)}")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("plan", "ledger", "measured", "used"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    try:
        data = args.plan.read_bytes()
        logs = [read(f.read_bytes()) for f in (args.ledger, args.measured, args.used)]
        result = audit(read(data), hashlib.sha256(data).hexdigest(), *logs, args.plan.parent)
        print(json.dumps(dict(replay="CONSISTENT", events=result), ensure_ascii=False, allow_nan=False))
        return 0
    except Insufficient as exc:
        print(json.dumps(dict(replay="INSUFFICIENT", reason=str(exc), details=exc.details), ensure_ascii=False))
    except (KeyError, ValueError, TypeError, OSError, OverflowError) as exc:
        print(json.dumps(dict(replay="BLOCKED", reason=str(exc)), ensure_ascii=False))
    return 1


if __name__ == "__main__":
    sys.exit(main())
