"""Bounded search on a live, reversible control copy. See references/refinement.md.

The measurement callback must read actual evaluated geometry. No Blender, NumPy,
or image dependency here. It never receives reference provenance or prompt angles.
"""
from copy import deepcopy
from math import fsum, ulp
from time import monotonic

from check_references import audit, name, names, number, require


def _table(d):
    return isinstance(d, dict) and d and all(map(name, d))


def _positive(x):
    return number(x) and x > 0


def view_weights(registry, observations, budget=1.0):
    """Optional precision weights for one comparable absolute-error feature.

    Entries are keyed by usable view ID. Each supplies part, shared-signal group
    and positive repeat-measurement noise sigma in the same loss units. A related
    group shares the best member's precision. Independent angles get separate groups.
    """
    report = audit(registry)
    require(report["status"] == "READY" and _table(observations) and _positive(budget),
            "Supply a ready stage registry, observations and a positive budget")
    parts = {s["part"] for s in observations.values()}
    require(len(parts) == 1, "Only combine one feature and direction at a time")
    part = next(iter(parts))
    expected = {v for v, items in report["targets"].items() if part in items}
    require(expected == observations.keys(), "Use every eligible view of the feature exactly once")
    groups = {}
    for view, row in sorted(observations.items()):
        group, sigma = row["group"], row["sigma"]
        require(name(group) and _positive(sigma) and _positive(1.0 / sigma), "Invalid group or noise")
        groups.setdefault(group, {})[view] = 1.0 / sigma
    total = fsum(max(g.values()) for g in groups.values())
    weights = {}
    for group in groups.values():
        allocation = budget * (max(group.values()) / total)
        denominator = fsum(group.values())
        for v, precision in group.items():
            weights[v] = allocation * (precision / denominator)
    require(all(map(_positive, weights.values())), "Lost precision during normalization")
    return weights


def _validate(registry, p):
    report = audit(registry)
    require(report["status"] == "READY", f"Resolve reference coverage first: {report}")
    terms, axes, gates = p["terms"], p["controls"], p["gates"]
    require(_table(terms) and _table(axes) and names(gates) and gates, "Empty terms, controls or gates")
    require(not set(gates).intersection(terms), "Gate and error IDs must be distinct")
    require(names(p["parts"]) and p["parts"], "Missing stage part inventory")
    parts = set(p["parts"])
    expected = {(v, part) for v, group in report["targets"].items() for part in group if part in parts}
    require(parts == {part for _, part in expected}, "Stage includes unsupported parts")
    covered, sources = set(), set()
    for key, spec in terms.items():
        source = spec["source"]
        require(name(source) and source not in sources, f"{key}: invalid or duplicate scored source")
        sources.add(source)
        require(_positive(spec["weight"]), f"{key}: invalid weight")
        for field in ("tol", "ceiling"):
            x = spec.get(field)
            require(x is None or (number(x) and x >= 0), f"{key}: invalid {field}")
        if spec.get("prior") is True:
            require(not {"view", "part"}.intersection(spec), f"{key}: prior has image fields")
        else:
            pair = spec["view"], spec["part"]
            require(pair in expected, f"{key}: unsupported reference or part {pair}")
            covered.add(pair)
    require(covered == expected, f"Missing active view/part terms: {sorted(expected - covered)}")
    directions = []
    for key in sorted(axes):
        s = axes[key]
        lo, hi, step = s["min"], s["max"], s["step"]
        require(number(lo) and number(hi) and lo < hi and _positive(step) and step <= hi - lo,
                f"{key}: invalid limits or step")
        require(names(s["targets"]) and s["targets"] and
                all(k in terms and "view" in terms[k] for k in s["targets"]),
                f"{key}: control lacks a supported target")
        directions.append((key, {key: step}))
    joint = p.get("joint", {})
    require(isinstance(joint, dict) and not joint.keys() & axes.keys(), "Ambiguous directions")
    for key, vec in sorted(joint.items()):
        require(name(key) and _table(vec) and len(vec) >= 2 and vec.keys() <= axes.keys()
                and all(number(v) and 0 < abs(v) <= axes[k]["step"] for k, v in vec.items()),
                f"{key}: invalid joint direction")
        directions.append((key, vec))
    for key in ("max_trials", "max_updates", "levels"):
        require(type(p[key]) is int and p[key] > 0, f"Invalid {key}")
    require(p["levels"] <= 50 and _positive(p["seconds"]), "Invalid resolution or time budget")
    margin = p.get("uncertainty", 0)
    require(number(margin) and margin >= 0, "Invalid uncertainty")
    return directions


def _assess(p, data):
    errors, gates = data["errors"], data["gates"]
    require(isinstance(errors, dict) and errors.keys() == p["terms"].keys(),
            "Measurement inventory mismatch")
    require(isinstance(gates, dict) and gates.keys() == set(p["gates"]), "Gate inventory mismatch")
    require(name(data.get("evidence")), "Missing evidence ID")
    require(all(v in ("PASS", "FAIL", "NOT TESTED", "INSUFFICIENT") for v in gates.values()),
            "Invalid gate state")
    failed = [k for k in sorted(gates) if gates[k] != "PASS"]
    unmet, contributions = [], {}
    for key, term in sorted(p["terms"].items()):
        e = errors[key]
        require(number(e) and e >= 0, f"{key}: error must be finite and nonnegative")
        x = term["weight"] * e
        require(number(x) and (x > 0 or e == 0), f"{key}: invalid weighted contribution")
        contributions[key] = x
        if term.get("ceiling") is not None and e > term["ceiling"]:
            failed.append("ceiling/" + key)
        if term.get("tol") is None or e > term["tol"]:
            unmet.append(key)
    return dict(total=fsum(contributions.values()), contributions=contributions, failed=failed,
                unmet=unmet, errors=errors, gates=gates, evidence=data["evidence"])


def refine(registry, plan, controls, measure, record=None):
    """Iterate from a valid baseline. Apply absolute vectors, restoring best on failure.

    measure(event_id) returns {errors, gates, evidence}. record(event) can persist
    each decision immediately. The caller logs raw evidence separately at acquisition.
    """
    p = deepcopy(plan)
    directions = _validate(registry, p)
    axes, margin = p["controls"], p.get("uncertainty", 0)
    deadline = monotonic() + p["seconds"]
    events, evidence = [], set()

    def validate_values(x):
        require(isinstance(x, dict) and x.keys() == axes.keys(), "Control inventory mismatch")
        require(all(number(v) and axes[k]["min"] <= v <= axes[k]["max"] for k, v in x.items()),
                "Control readback outside registered bounds")
        return dict(sorted(x.items()))

    def install(requested):
        actual = validate_values(controls.apply(dict(requested)))
        require(all(abs(v - requested[k]) <= 1e-6 for k, v in actual.items()), "Control write mismatch")
        return actual

    def read(event_id, values):
        data = deepcopy(measure(event_id))
        require(validate_values(controls.snapshot()) == values, "Control changed while measuring")
        row = _assess(p, data)
        require(row["evidence"] not in evidence, "Reused evidence ID")
        evidence.add(row["evidence"])
        return dict(row, id=event_id, values=values)

    def log(row):
        if record:
            record(deepcopy(row))
        events.append(row)

    initial = validate_values(controls.snapshot())
    best = None
    updates = level = sweeps = 0
    try:
        base = read("baseline", install(initial))
        base.update(accept=not base["failed"], reason="baseline")
        log(base)
        if base["failed"]:
            return dict(status="INVALID_BASE", best=None, events=events, trials=0, updates=0)
        best = base
        while True:
            if not best["unmet"]:
                status = "TARGETS_MET"
                break
            if updates >= p["max_updates"] or len(events)-1 >= p["max_trials"] or monotonic() >= deadline:
                status = "BUDGET"
                break
            if level >= p["levels"]:
                status = "REVIEW"
                break
            sweeps += 1
            before = updates
            for direction, vector in directions:
                for sign in (1, -1):
                    if (not best["unmet"] or updates >= p["max_updates"] or
                            len(events)-1 >= p["max_trials"] or monotonic() >= deadline):
                        break
                    proposed = dict(best["values"])
                    for k, delta in vector.items():
                        proposed[k] += sign * delta * 0.5 ** level
                    if any(not axes[k]["min"] <= proposed[k] <= axes[k]["max"] for k in vector):
                        continue
                    actual = install(proposed)
                    row = read(f"trial-{len(events)}", actual)
                    delta = best["total"] - row["total"]
                    floor = 4 * max(map(ulp, (best["total"], row["total"], margin)))
                    if row["failed"]:
                        reason = "gate"
                    elif actual == best["values"]:
                        reason = "unchanged"
                    elif delta - margin <= floor:
                        reason = "no_reliable_gain"
                    else:
                        reason = "improved"
                    row.update(against=best["id"], sweep=sweeps, direction=direction, sign=sign,
                               level=level, requested=proposed, gain=delta,
                               accept=reason == "improved", reason=reason)
                    log(row)
                    if row["accept"]:
                        updates += 1
                        best = row
                    else:
                        require(install(best["values"]) == best["values"], "Rollback mismatch")
            if updates == before:
                level += 1
        return dict(status=status, best=best, events=events, trials=len(events)-1, updates=updates)
    finally:
        restore = best["values"] if best else initial
        require(install(restore) == restore, "Final restoration mismatch")
