"""Replay finite differences on one fixed set of independent data observations.

Read a JSON object on stdin, or call analyze(**data). Supply raw signed readings,
not losses or regularization rows. Use a separate call for each baseline and
evidence class. Extra joint or ablation probes need not be basis directions.
"""
import json
import math
import sys

import numpy as np

from check_targets import nonempty, number, unique_object


def _matrix(columns, rank_tol):
    if not columns:  # All directions were diagnostic probes.
        return None
    j = np.column_stack(columns)
    s = np.linalg.svd(j, compute_uv=False)
    # The user specifies an absolute threshold in noise-normalized units.
    threshold = max(rank_tol, float(s[0]) * (max(j.shape) * np.finfo(float).eps))
    rank = int(np.count_nonzero(s > threshold))
    missing = j.shape[1] - rank  # Includes the implicit null space of a wide J.
    return dict(jacobian=j.tolist(), singular_values=s.tolist(), threshold=float(threshold),
                rank=rank, unidentified=missing,
                condition=None if missing else float(s[0] / s[-1]))


def _analyze(rows, base, noise, directions, rank_tol):
    if (not isinstance(rows, list) or not rows or not all(map(nonempty, rows))
            or len(set(rows)) != len(rows)):
        raise ValueError("Expected unique observation IDs")
    if not isinstance(directions, list) or not directions:
        raise ValueError("Expected at least one direction")
    if not number(rank_tol) or rank_tol <= 0:
        raise ValueError("Expected a positive absolute rank threshold")

    def vector(values):
        if (not isinstance(values, list) or len(values) != len(rows)
                or not all(map(number, values))):
            raise ValueError("Expected one finite number per observation")
        return np.asarray(values, float)

    y, sigma = vector(base), vector(noise)
    if (sigma <= 0).any():
        raise ValueError("Noise scales must be positive")
    seen, basis, columns, unchanged = set(), [], [], []
    full, half = [], []
    for d in directions:
        if not isinstance(d, dict) or not nonempty(d.get("id")) or d["id"] in seen:
            raise ValueError("Expected unique direction IDs")
        name = d["id"]
        seen.add(name)
        side, probe = d.get("side", "both"), d.get("probe", False)
        if side not in ("both", "plus", "minus") or type(probe) is not bool:
            raise ValueError(f"{name}: invalid side or probe flag")
        h, scale = d.get("step"), d.get("scale")
        if not all(number(x) and x > 0 for x in (h, scale)) or not h / 2:
            raise ValueError(f"{name}: expected positive step, half step and scale")
        sides = ("plus", "minus") if side == "both" else (side,)
        keys = {s + suffix for s in sides for suffix in ("", "_half")}
        if d.keys() - {"id", "step", "scale", "side", "probe"} != keys:
            raise ValueError(f"{name}: supply exactly the requested full and half steps")
        readings = {k: vector(d[k]) for k in keys}
        change = max(float(np.max(np.abs((v - y) / sigma))) for v in readings.values())
        # Opposite perturbations can change an even response by the same amount.
        # A vanishing central derivative alone is not evidence of no response.
        if all(np.array_equal(v, y) for v in readings.values()):
            unchanged.append(name)

        def derivative(suffix, step):
            positive = readings.get("plus" + suffix, y)
            negative = readings.get("minus" + suffix, y)
            return (positive - negative) / len(sides) / step

        a, b = derivative("", h), derivative("_half", h / 2)
        u, v = a * scale / sigma, b * scale / sigma
        columns.append(dict(**d, d_full=a.tolist(), d_half=b.tolist(),
                            d_half_minus_full=(b - a).tolist(), max_change_sigma=change,
                            norm_full=math.hypot(*u), norm_half=math.hypot(*v),
                            norm_difference=math.hypot(*(v - u))))
        if not probe:
            basis.append(name)
            full.append(u)
            half.append(v)
    return dict(rows=rows, base=base, noise=noise, rank_tol=rank_tol,
                columns=columns, no_observed_change=unchanged, basis=basis,
                full=_matrix(full, rank_tol), half=_matrix(half, rank_tol))


def analyze(*, rows, base, noise, directions, rank_tol):
    """Return raw derivatives and normalized full/half-step data Jacobians.

    Each direction gives a positive step and parameter scale. Default side
    'both' requires plus, minus, plus_half and minus_half. At a bound use side
    'plus' or 'minus' with only those readings. probe=true excludes a direction
    from the basis. A rank deficit is a diagnostic, not a validation failure.
    """
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise", under="raise"):
            result = _analyze(rows, base, noise, directions, rank_tol)
        json.dumps(result, allow_nan=False)
        return result
    except (TypeError, OverflowError, FloatingPointError, np.linalg.LinAlgError) as exc:
        raise ValueError(f"Invalid response input or arithmetic: {exc}") from exc


if __name__ == "__main__":
    try:
        result = analyze(**json.load(sys.stdin, object_pairs_hook=unique_object))
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        sys.exit(f"Invalid response: {exc}")
