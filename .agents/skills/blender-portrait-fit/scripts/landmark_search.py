"""Find correspondences from current observations and geometry, with abstention.

This module has no model, landmark dictionary or file access. Only compare
homologous features. One observation per independent view of a physical point.
"""
from numbers import Real

import numpy as np

from multiview import observation_rows, propose_point


def _mask(x, n):
    a = np.asarray(x)
    if a.shape != (n,) or a.dtype.kind != "b":
        raise ValueError("Expected a per-vertex Boolean mask")
    return a


def _scale(x, zero=False):
    if (not isinstance(x, Real) or isinstance(x, bool) or not np.isfinite(x)
            or x < 0 or (x == 0 and not zero)):
        raise ValueError("Invalid scale")
    return float(x)


def find_candidate(vertices, views, *, allowed, penalty, min_gap=1.0, max_sigma=4.0):
    """Rank visible vertices on one verified tissue band of the aligned cage.

    views: id, 2x4 matrix, uv (missing axis = None), sigma (measurement noise
    in pixels), spread (initial shape mismatch in pixels), visible (Boolean N).
    penalty: nonnegative dimensionless geometry cost per vertex. Zero if unknown.
    min_gap is a heuristic cost margin, not a probability. max_sigma tests the
    worst view including spread. An isolated candidate still needs visual checks.
    """
    p = np.asarray(vertices, dtype=float)
    if p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all():
        raise ValueError("Expected finite N x 3 aligned positions")
    n = len(p)
    eligible = _mask(allowed, n).copy()
    costs = np.asarray(penalty, dtype=float).copy()
    if costs.shape != (n,) or not np.isfinite(costs).all() or (costs < 0).any():
        raise ValueError("Expected a nonnegative finite cost per vertex")
    min_gap, max_sigma = _scale(min_gap), _scale(max_sigma)
    views = list(views)
    # Share the same validation and missing-axis convention as the 3D solve.
    samples, _ = observation_rows(views)
    out = dict(index=None, gap=None, candidates=[], eligible=0)
    if not samples:
        return dict(status="INSUFFICIENT", **out)
    worst = np.zeros(n)
    errors = {}
    for view in sorted(views, key=lambda v: v["id"]):
        axes = [i for i, x in enumerate(view["uv"]) if x is not None]
        if not axes:
            continue
        eligible &= _mask(view["visible"], n)
        matrix = np.asarray(view["matrix"], float)[axes]
        scale = np.hypot(view["sigma"], _scale(view["spread"], zero=True))
        target = [view["uv"][i] for i in axes]
        delta = np.einsum("ij,kj->ik", p, matrix[:, :3]) + matrix[:, 3] - target
        residual = np.linalg.norm(delta, axis=1)
        errors[view["id"]] = residual
        r = residual / scale
        costs += np.hypot(1., r) - 1.
        worst = np.maximum(worst, r)
    if not np.isfinite(costs).all():
        raise ValueError("Non-finite score")
    ids = np.flatnonzero(eligible)
    out["eligible"] = int(len(ids))
    if not len(ids):
        return dict(status="NO_SUPPORT", **out)
    # Order equal costs by position only for presentation. Always reject ties.
    top = ids[np.lexsort((*p[ids].T, costs[ids]))[:2]]
    for i in top:
        out["candidates"].append(dict(index=int(i), score=float(costs[i]),
            max_scaled=float(worst[i]), error_px={k: float(v[i]) for k, v in errors.items()}))
    best = top[0]
    if len(top) > 1:
        out["gap"] = float(costs[top[1]] - costs[best])
    if worst[best] > max_sigma:
        return dict(status="OUT_OF_RANGE", **out)
    if out["gap"] is not None and out["gap"] < min_gap:
        return dict(status="AMBIGUOUS", **out)
    if len(ids) == 1:
        return dict(status="REVIEW", **out)
    # Near-parallel views leave part of the result at the candidate's prior.
    # Testing with a zero prior would make conflicts depend on the frame origin.
    fit = propose_point(views, p[best])
    out["estimate"] = fit
    if fit["status"] == "CONFLICT":
        return dict(status="CONFLICT", **out)
    out["index"] = int(best)
    return dict(status="PROPOSED", **out)


def match_point(vertices, views, *, perturbations, max_shift=None, **search):
    """Retain one vertex only if it survives independent camera/annotation trials.

    Each perturbation repeats the same views and axes with perturbed matrices
    and/or image observations and recomputed visibility. Use a shared nonempty
    feature_key encoding point, side, layer and branch. View IDs are camera IDs.
    max_shift bounds per-axis changes in head units. Do not pool trials as data.
    Returns the nominal 3D estimate, including the observable projector, and
    diagnostics for review. axis_targets omits all non-identifiable XYZ axes.
    """
    views = list(views)
    trials = [list(t) for t in perturbations]
    if not trials:
        raise ValueError("Supply plausible G1 perturbations, not extra observations")

    keys = [v.get("feature_key") for rows in [views] + trials for v in rows]
    if keys and (not all(isinstance(k, str) and k.strip() for k in keys)
                 or len(set(keys)) != 1):
        raise ValueError("Match a single feature_key across views and trials")
    limits = None if max_shift is None else np.asarray(max_shift, dtype=float)
    if limits is not None and (limits.shape != (3,) or (limits <= 0).any()
                               or not np.isfinite(limits).all()):
        raise ValueError("Use three positive finite shift limits")

    def domain(rows):
        return {v["id"]: tuple(x is not None for x in v["uv"]) for v in rows}

    if any(domain(t) != domain(views) for t in trials):
        raise ValueError("Repeat the same views and observed axes")
    scans = [find_candidate(vertices, v, **search) for v in [views] + trials]
    result = dict(index=None, axis_targets=None, scans=scans, estimates=[],
                  feature_key=keys[0] if keys else None, shift=None)
    i = scans[0]["index"]
    if i is None:
        return dict(status=scans[0]["status"], **result)
    if any(s["index"] != i for s in scans[1:]):
        return dict(status="UNSTABLE", **result)
    originals = {v["id"]: v for v in views}
    for rows in trials:
        if all(np.array_equal(v["matrix"], originals[v["id"]]["matrix"])
               and np.array_equal(v["uv"], originals[v["id"]]["uv"]) for v in rows):
            raise ValueError("Perturb the camera or annotation, do not copy it")
    fits = [s["estimate"] for s in scans]
    result["estimates"] = fits
    if any(q["rank"] != fits[0]["rank"] for q in fits[1:]):
        return dict(status="UNSTABLE", **result)
    # An oblique image coordinate constrains a combination of axes. Do not
    # convert the prior-filled null direction to an independent observation.
    projectors = np.array([q["projector"] for q in fits])
    observed = (np.linalg.norm(projectors - np.eye(3), axis=1) < 1e-8).all(axis=0)
    xyz = np.array([q["xyz"] for q in fits])
    shift = abs(xyz[1:]-xyz[0]).max(axis=0)
    result["shift"] = shift.tolist()
    if limits is not None and (shift > limits).any():
        return dict(status="UNSTABLE", **result)
    result["index"] = i
    result["axis_targets"] = [x if ok else None for x, ok in zip(fits[0]["xyz"], observed)]
    return dict(status=fits[0]["status"], **result)


def arc_samples(uv, *, tolerance_px, max_step_px):
    """Adaptive proposal indices for one ordered, dense, unoccluded image arc.

    Split at the largest chord deviation, then at half arc length if needed.
    Use a tolerance derived from annotation noise. Split at occlusions and
    semantic corners before calling. These are image samples, not 3D matches.
    """
    xy = np.asarray(uv, dtype=float)
    if xy.ndim != 2 or xy.shape[1] != 2 or len(xy) < 2 or not np.isfinite(xy).all():
        raise ValueError("Expected a visible N x 2 arc")
    tol, step = _scale(tolerance_px), _scale(max_step_px)
    ds = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    if (ds <= 0).any() or (ds > step).any():
        raise ValueError("Remove duplicates and measure intervening support first")
    length = np.r_[0., np.cumsum(ds)]
    selected = {0, len(xy)-1}
    todo = [(0, len(xy)-1)]
    while todo:
        a, b = todo.pop()
        if b-a <= 1:
            continue
        diff, line = xy[a+1:b]-xy[a], xy[b]-xy[a]
        squared = line @ line
        t = np.clip(diff @ line / squared, 0, 1) if squared else np.zeros(len(diff))
        error = np.linalg.norm(diff - t[:, None]*line, axis=1)
        if error.max() > tol:
            split = a+1+int(error.argmax())
        elif length[b]-length[a] > step:
            split = a+1+int(abs(length[a+1:b]-(length[a]+length[b])/2).argmin())
        else:
            continue
        selected.add(split)
        todo.extend(((a, split), (split, b)))
    return sorted(selected)
