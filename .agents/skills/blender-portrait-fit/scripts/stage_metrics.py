"""Replay one frozen metric from raw observations. No fitting, weights or decisions."""
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

from check_surface import arcs, pair
from check_targets import number
from mask import compare, load_mask


class Insufficient(ValueError):
    """Valid inputs but too little evidence. Keep missing costs for diagnostics."""
    def __init__(self, message, details):
        super().__init__(message)
        self.details = details


def _file(root, record):
    path = record["path"]
    if not isinstance(path, str) or not path.strip() or Path(path).is_absolute():
        raise ValueError("Expected a relative evidence path")
    source = (root / path).resolve()
    if root.resolve() not in source.parents:
        raise ValueError("Evidence outside the measurement directory")
    data = source.read_bytes()
    if sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"Evidence digest mismatch: {path}")
    return BytesIO(data)


def _npz(root, record, keys):
    arrays = []
    with np.load(_file(root, record), allow_pickle=False) as archive:
        for key in keys:
            if archive.files.count(key) != 1:
                raise ValueError(f"Expected exactly one {key} array")
            values = archive[key]
            if values.dtype.kind not in ("biuf" if key in ("roi", "roiB") else "iuf"):
                raise ValueError(f"Invalid array type for {key}")
            arrays.append(values)
    return arrays


def _positive(x):
    if not number(x) or x <= 0:
        raise ValueError("Expected a positive finite number")
    return x


def _vector(x, length=2):
    if not isinstance(x, list) or len(x) != length or not all(map(number, x)):
        raise ValueError(f"Expected {length} finite numbers")
    return np.asarray(x, float)


def _offset(start, end, axis):
    """Project a 2D offset, without inventing an unobserved component."""
    if axis in ("u", "v"):
        i = 0 if axis == "u" else 1
        for pt in (start, end):
            if (not isinstance(pt, list) or len(pt) != 2 or not number(pt[i])
                    or not (pt[1-i] is None or number(pt[1-i]))):
                raise ValueError(f"Expected a finite {axis} coordinate")
        return end[i] - start[i], dict(axis=axis)
    delta = _vector(end) - _vector(start)
    details = dict(delta_uv=delta.tolist())
    if axis == "uv":
        return math.hypot(*delta), details
    direction = _vector(axis)
    if not math.isclose(math.hypot(*direction), 1, rel_tol=1e-6):
        raise ValueError("Expected a unit direction")
    return float(delta @ direction), details


def _pair(spec, model, root):
    a, b, ka, kb, t, roi, roi_b = _npz(root, spec["ref"], "A B KA KB TBA roi roiB".split())
    za, zb = _npz(root, model, ("ZA", "ZB"))
    options = {k: _positive(spec[k]) for k in ("radius", "min_windows", "std_min", "z_tol")}
    if any(type(options[k]) is not int for k in ("radius", "min_windows")):
        raise ValueError("radius and min_windows must be integers")
    if a.ndim == b.ndim == 2 and 2 * options["radius"] + 1 > min(a.shape + b.shape):
        raise Insufficient("At least one image cannot contain the requested window", {})
    ab, _ = pair(a, b, za, zb, ka, kb, t, roi, **options)
    ba, _ = pair(b, a, zb, za, kb, ka, np.linalg.inv(t.astype(float)), roi_b, **options)
    details = dict(A_to_B=ab, B_to_A=ba)
    if any(x["count_support"] != "ENOUGH_CENTRES" for x in (ab, ba)):
        raise Insufficient("Insufficient paired support in one or both directions", details)
    return (ab["mean_cost_with_missing"] + ba["mean_cost_with_missing"]) / 2, details


def _metric(spec, model, root):
    kind, ref = spec["kind"], spec["ref"]
    if kind == "anchor":
        value, details = _offset(ref, model, spec.get("axis", "uv"))
        return abs(value), dict(details, residual=value)
    if kind == "distance":
        def separation(points):
            if not isinstance(points, list) or len(points) != 2:
                raise ValueError("Expected two ordered 2D points")
            return _offset(points[0], points[1], spec.get("axis", "uv"))[0]

        a, b = separation(ref), separation(model)
        return abs(b - a), dict(reference=a, model=b, residual=b - a)
    if kind == "section":
        if not isinstance(ref, list) or len(ref) < 2:
            raise ValueError("A section requires at least two registered samples")
        delta = _vector(model, len(ref)) - _vector(ref, len(ref))
        i = int(np.argmax(np.abs(delta)))
        return abs(float(delta[i])), dict(worst_index=i, residual=float(delta[i]), count=len(ref))
    if kind == "scalar":
        lo, hi = (ref, ref) if number(ref) else _vector(ref).tolist()
        if lo > hi or not number(model):
            raise ValueError("Expected an ordered interval and a finite reading")
        delta = model - min(max(model, lo), hi)
        return abs(delta), dict(model=model, residual=delta)
    if kind == "mask":
        minimum = _positive(spec["min_ref_px"])
        threshold = spec.get("threshold", 0)
        if type(threshold) is not int:
            raise ValueError("Expected an integer mask threshold")
        images = (load_mask(_file(root, item)) for item in (ref, model, spec["valid"]))
        _, stats = compare(*images, threshold=threshold)
        if stats["ref_px"] < minimum:
            raise Insufficient("Insufficient reference coverage in the fixed domain", stats)
        return 1 - stats["iou"], stats
    if kind == "arc":
        metric = spec["metric"]
        if metric not in ("max", "p95"):
            raise ValueError("Expected max or p95")
        for points in (ref, model):
            if not isinstance(points, list):
                raise ValueError("Expected ordered 2D points")
            for point in points:
                _vector(point)
        stats = arcs(ref, model, _positive(spec["tol"]), _positive(spec["step"]),
                     closed=spec.get("closed", False))
        stats["bounds"] = ([stats["max_px"], stats["upper_px"]] if metric == "max"
                           else stats["p95_bounds_px"])
        return stats[metric + "_px"], stats
    if kind == "pair":
        return _pair(spec, model, root)
    raise ValueError(f"Unknown metric kind: {kind}")


def measure(spec, model, root):
    """Return (nonnegative error, JSON details). See stage instructions for inputs.

    Coordinates are original pixel centres. A signed separation uses point 2
    minus point 1. Sequence samples must already share fixed positions.
    """
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            error, details = _metric(spec, model, root)
        if not number(error) or error < 0:
            raise ValueError("Invalid error")
        json.dumps(details, allow_nan=False)
        return error, details
    except (KeyError, TypeError, OSError, OverflowError, FloatingPointError,
            BadZipFile, EOFError, np.linalg.LinAlgError) as exc:
        raise ValueError(f"Invalid measurement input: {exc}") from exc
