"""Inspect projected vertices and propose reversible deformations. See references/head-fit.md.

Fitting only requires NumPy. The optional index diagram uses Pillow.
No scene, camera, file or shape-key changes. Supply current design coordinates.
"""
from collections.abc import Mapping
from numbers import Integral, Real

import numpy as np


def vertex_map(uv, edges, ids, *, width=1200, height=800):
    """Draw a local index diagram for a selected layer in projected pixel space.

    Caller provides original cage IDs, a visibility selection and screen-down v.
    This is a topology lookup, not a camera calibration or a face detector.
    """
    from PIL import Image, ImageDraw

    uv = np.asarray(uv, dtype=float)
    ids = np.asarray(list(ids))
    if (uv.ndim != 2 or uv.shape[1] != 2 or ids.ndim != 1 or ids.size == 0
            or ids.dtype.kind not in "iu" or ids.min() < 0 or ids.max() >= len(uv)
            or not np.isfinite(uv[ids]).all() or width < 100 or height < 100):
        raise ValueError("Supply a nonempty selection of valid projected cage IDs")
    xy = uv[ids]
    span = np.ptp(xy, axis=0)
    scale = np.min((np.array([width, height]) - 60) / np.maximum(span, 1e-12))
    coords = (xy - xy.min(axis=0) - span / 2) * scale + [width / 2, height / 2]
    points = {int(i): tuple(p) for i, p in zip(ids, coords)}
    image = Image.new("RGB", (width, height), "#18232e")
    draw = ImageDraw.Draw(image)
    for a, b in edges:
        if a in points and b in points:
            draw.line([points[a], points[b]], fill="#637b93", width=2)
    for i, (x, y) in points.items():
        draw.ellipse((x-2, y-2, x+2, y+2), fill="#65e8bd")
        draw.text((x, y-10), str(i), anchor="mm", fill="#f5f6fc",
                  stroke_width=1, stroke_fill="#18232e")
    return image


def _kernel(a, b):
    """Thin-plate radial basis r² log r, including its limit at zero."""
    delta = a[:, None, :] - b[None, :, :]
    r2 = np.einsum("ijk,ijk->ij", delta, delta)
    return 0.5 * r2 * np.log(np.where(r2 > 0, r2, 1.0))


def _finite(x):
    return isinstance(x, Real) and not isinstance(x, bool) and np.isfinite(x)


def _inputs(source_mm, prior, targets, smoothing, mask):
    src = np.asarray(source_mm, dtype=float)
    base = np.asarray(prior, dtype=float)
    if (src.ndim != 2 or src.shape[1] != 3 or base.shape != src.shape
            or not np.isfinite(src).all() or not np.isfinite(base).all()):
        raise ValueError("Expected two finite N x 3 arrays in the same vertex order")
    if not _finite(smoothing) or smoothing < 0:
        raise ValueError("Expected nonnegative finite smoothing in mm²")
    weight = np.ones(len(src)) if mask is None else np.asarray(mask, dtype=float)
    if (weight.shape != (len(src),) or not np.isfinite(weight).all()
            or (weight < 0).any() or (weight > 1).any()):
        raise ValueError("Expected one mask weight in [0, 1] per vertex")
    if not isinstance(targets, Mapping):
        raise ValueError("Supply control targets")
    axes = [{}, {}, {}]
    for i, row in targets.items():
        if not isinstance(i, Integral) or isinstance(i, bool) or not 0 <= i < len(src):
            raise ValueError(f"Invalid cage vertex {i!r}")
        if np.shape(row) != (3,):
            raise ValueError(f"Expected a target triple at {i}")
        for axis, value in enumerate(row):
            if value is not None:
                if not _finite(value):
                    raise ValueError(f"Use a finite value or None at {i}")
                axes[axis][i] = value
    return src, base, weight, axes


def tps_candidate(source_mm, prior, targets, *, smoothing, mask=None):
    """Propose a displacement from a frozen prior, in its own design frame.

    targets maps zero-based vertex IDs to absolute triples. None omits a
    component from its solve. A missing component is not a lock. Optional
    per-vertex mask blends the resulting displacement back into the prior.
    """
    src, base, weight, axes = _inputs(source_mm, prior, targets, smoothing, mask)
    if not any(axes):
        raise ValueError("No observed components")

    # Fit the residual field, with an affine tail and its four side conditions.
    # Normalizing the distances requires the same squared scale on smoothing.
    scale = float(np.ptp(src, axis=0).max())
    if not scale:
        raise ValueError("Degenerate source cage")
    xyz = (src - src.mean(axis=0)) / scale
    affine = np.column_stack((np.ones(len(xyz)), xyz))
    result = base.copy()
    for axis, values in enumerate(axes):
        if not values:
            continue
        ids = sorted(values)
        p, a = xyz[ids], affine[ids]
        if np.linalg.matrix_rank(a) < 4 or len(np.unique(p, axis=0)) < len(p):
            raise ValueError(f"Axis {axis} needs distinct controls spanning 3D")
        k = _kernel(p, p) + np.eye(len(p)) * (smoothing / scale**2)
        mat = np.block([[k, a], [a.T, np.zeros((4, 4))]])
        rhs = np.array([values[i] - base[i, axis] for i in ids])
        coef = np.linalg.solve(mat, np.r_[rhs, np.zeros(4)])
        for start in range(0, len(src), 1024):
            s = slice(start, start + 1024)
            delta = (np.einsum("ij,j->i", _kernel(xyz[s], p), coef[:-4])
                     + np.einsum("ij,j->i", affine[s], coef[-4:]))
            result[s, axis] += weight[s] * delta
    if not np.isfinite(result).all():
        raise ValueError("Non-finite proposal")
    return result


def initial_trials(source_mm, prior, targets, *, strengths, mask=None):
    """Yield (cage, diagnostics) for the unmodified baseline and independent TPS trials.

    Diagnostics are per-axis control residuals in the prior's units, never
    image or evaluated-surface measurements. Re-evaluate each cage in Blender.
    Unsupported axes stay at the prior and are listed for local/projection work.
    """
    values = list(strengths)
    if not all(_finite(s) and s >= 0 for s in values) or len(set(values)) != len(values):
        raise ValueError("Use distinct nonnegative finite smoothing strengths")
    src, base, weight, axes = _inputs(source_mm, prior, targets, 0., mask)
    # The caller may edit the returned candidate or its source between trials.
    src, base, weight = src.copy(), base.copy(), weight.copy()
    active, deferred = {}, {}
    for axis, support in enumerate(axes):
        pts = src[sorted(support)]
        if not len(pts):
            deferred["xyz"[axis]] = "unobserved"
        elif np.unique(pts, axis=0).shape[0] < len(pts):
            deferred["xyz"[axis]] = "coincident controls"
        elif len(pts) < 4 or np.linalg.matrix_rank(pts - pts.mean(axis=0)) < 3:
            deferred["xyz"[axis]] = "insufficient 3D span"
        else:
            for i, x in support.items():
                active.setdefault(i, [None]*3)[axis] = x

    def describe(cage, strength):
        stats = {}
        for axis, support in enumerate(axes):
            if not support:
                continue
            ids = sorted(support)
            delta = abs(cage[ids, axis] - [support[i] for i in ids])
            stats["xyz"[axis]] = dict(count=len(ids), mean=float(delta.mean()),
                p95=float(np.quantile(delta, .95)), maximum=float(delta.max()),
                worst_index=int(ids[delta.argmax()]))
        return dict(smoothing_mm2=strength, deferred_axes=deferred.copy(), control_error=stats)

    yield base.copy(), describe(base, None)
    if active:
        for s in values:
            cage = tps_candidate(src, base, active, smoothing=s, mask=weight)
            yield cage, describe(cage, float(s))
