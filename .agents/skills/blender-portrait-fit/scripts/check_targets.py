"""Compare a frozen target list with a candidate's measurement and decision logs.

Call audit() with independent records, or pass a JSON object with the same keys
on stdin. This checks trace consistency, not image evidence or fit quality.
"""
import json
import math
import sys
from collections import Counter


def nonempty(x):
    return isinstance(x, str) and bool(x.strip())


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def valid_target(x):
    return number(x) or nonempty(x) or (
        isinstance(x, list) and len(x) == 2 and all(map(number, x)) and x[0] <= x[1]
    )


def canonical(x):
    """Compare JSON numbers by value, while keeping booleans distinct."""
    if isinstance(x, dict):
        return {k: canonical(v) for k, v in x.items()}
    if isinstance(x, list):
        return [canonical(v) for v in x]
    if number(x):
        return ("number", x)
    if x is None or isinstance(x, (str, bool)):
        return x
    raise ValueError("Expected finite JSON data")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def audit(*, candidate, required, plan, measured, used):
    """Return discrepancies for one candidate. A rejected candidate can be fully audited."""
    if not nonempty(candidate) or not isinstance(required, list) or not required:
        raise ValueError("Supply a candidate ID and the independent list of required IDs")
    if not all(nonempty(k) for k in required):
        raise ValueError("Expected nonempty string IDs")
    issues = [f"required: duplicate {k}" for k, n in Counter(required).items() if n > 1]

    def index(name, rows):
        if not isinstance(rows, list):
            raise ValueError(f"{name}: expected a list of records")
        result = {}
        for r in rows:
            if not isinstance(r, dict) or not nonempty(r.get("id")):
                raise ValueError(f"{name}: expected a record with a nonempty ID")
            k = r["id"]
            if k in result:
                issues.append(f"{name}: duplicate {k}")
            result[k] = r
        return result

    def check_ids(name, expected, actual):
        for key in sorted(expected - actual.keys()):
            issues.append(f"{name}: missing {key}")
        for key in sorted(actual.keys() - expected):
            issues.append(f"{name}: unexpected {key}")

    frozen = index("plan", plan)
    check_ids("plan", set(required), frozen)
    active = {}
    for k, row in frozen.items():
        if "exclude" in row:
            if not nonempty(row["exclude"]) or "spec" in row:
                issues.append(f"plan: invalid exclusion {k}")
            continue
        s = row.get("spec")
        if not isinstance(s, dict) or not valid_target(s.get("target")):
            issues.append(f"plan: missing or invalid target {k}")
            continue
        weight = s.get("weight")
        rule = s.get("rule")
        if not ((number(weight) and weight > 0 and rule is None) or
                (nonempty(rule) and weight is None)):
            issues.append(f"plan: expected positive weight or decision rule {k}")
        active[k] = s

    observed = index("measured", measured)
    consumed = index("used", used)
    for name, rows in (("measured", observed), ("used", consumed)):
        check_ids(name, set(active), rows)
        for k in sorted(active.keys() & rows.keys()):
            r = rows[k]
            if r.get("candidate") != candidate:
                issues.append(f"{name}: wrong candidate {k}")
            if canonical(r.get("spec")) != canonical(active[k]):
                issues.append(f"{name}: changed specification {k}")
            value = r.get("value")
            if active[k].get("rule") is not None:
                if type(value) is not bool:
                    issues.append(f"{name}: expected boolean decision {k}")
            elif not number(value):
                issues.append(f"{name}: expected finite contribution {k}")
    for k in sorted(active.keys() & observed.keys() & consumed.keys()):
        if observed[k].get("value") != consumed[k].get("value"):
            issues.append(f"used: contribution or decision differs {k}")
    return issues


if __name__ == "__main__":
    try:
        problems = audit(**json.load(sys.stdin, object_pairs_hook=unique_object))
    except (TypeError, ValueError, OverflowError) as exc:
        sys.exit(f"Invalid trace: {exc}")
    print(json.dumps({"discrepancies": problems}, ensure_ascii=False))
    sys.exit(1 if problems else 0)
