"""Compare evaluated surface points with image annotations in a shared frame."""
from collections.abc import Mapping

import numpy as np


def relative_positions(located, pairs):
    """Return signed differences for named points measured in this run.

    Pairs map measurement names to (end, start). Missing support stays missing.
    No assumptions about anatomy, ordering, symmetry or the number of landmarks.
    """
    if not isinstance(located, Mapping) or not isinstance(pairs, Mapping):
        raise ValueError("Supply points and pairs by semantic name")
    result = {}
    for name, (end, start) in pairs.items():
        if start not in located or end not in located or start == end:
            raise ValueError(f"Invalid pair for {name}")
        if located[start] is None or located[end] is None:
            result[name] = None
            continue
        a, b = np.asarray(located[start], float), np.asarray(located[end], float)
        if (a.shape not in ((2,), (3,)) or a.shape != b.shape or
                not np.isfinite(a).all() or not np.isfinite(b).all()):
            raise ValueError(f"Incompatible coordinates for {name}")
        result[name] = (b-a).tolist()
    return result


def reproject(camera, observations, located):
    """Compare actual, visible surface locations against frozen image annotations.

    camera is the selected 2x4 weak-perspective matrix. observations contains
    id/uv records. located maps exactly those IDs to evaluated XYZ, or None for
    a missing or hidden model point. Preserve those rows for the loss policy.
    """
    matrix = np.asarray(camera, dtype=float)
    if (matrix.shape != (2, 4) or not np.isfinite(matrix).all()
            or np.linalg.matrix_rank(matrix[:, :3]) < 2):
        raise ValueError("Expected a finite, non-degenerate 2x4 projection")
    observations = list(observations)
    ids = [p["id"] for p in observations]
    if (not ids or len(set(ids)) != len(ids) or set(ids) != set(located)
            or not all(isinstance(i, str) and i for i in ids)):
        raise ValueError("Match each observed ID once; use None for lost model support")
    result = {}
    for obs in observations:
        key = obs["id"]
        uv = np.asarray(obs["uv"], float)
        if uv.shape != (2,) or not np.isfinite(uv).all():
            raise ValueError(f"Invalid observation {key}")
        if located[key] is None:
            result[key] = dict(status="MISSING", error_px=None)
            continue
        p = np.asarray(located[key], float)
        if p.shape != (3,) or not np.isfinite(p).all():
            raise ValueError(f"Invalid geometry {key}")
        projected = np.einsum("ij,j->i", matrix, np.r_[p, 1.0])
        delta = projected - uv
        result[key] = dict(status="MEASURED", uv=projected.tolist(),
                           delta_px=delta.tolist(), error_px=float(np.linalg.norm(delta)))
    return result


def curve_offset(samples, first, second):
    """Signed screen-down offset at matching abscissas, without extrapolation."""
    x = np.asarray(samples, dtype=float)
    if x.ndim != 1 or not x.size or not np.isfinite(x).all():
        raise ValueError("Expected sample coordinates")

    def sample(curve):
        a = np.asarray(curve, dtype=float)
        if (a.ndim != 2 or a.shape[1] != 2 or len(a) < 2 or not np.isfinite(a).all()
                or (np.diff(a[:, 0]) <= 0).any()
                or x.min() < a[0, 0] or x.max() > a[-1, 0]):
            raise ValueError("Use a single increasing visible branch covering all samples")
        return np.interp(x, a[:, 0], a[:, 1])

    return sample(first) - sample(second)
