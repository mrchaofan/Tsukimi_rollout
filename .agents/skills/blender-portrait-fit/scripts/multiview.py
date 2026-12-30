"""Recover observable components of one fixed surface point from calibrated views."""
from numbers import Real

import numpy as np


def _number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and np.isfinite(value)


def _array(value, shape):
    a = np.asarray(value)
    if a.shape != shape or a.dtype.kind not in "fiu" or not np.isfinite(a).all():
        raise ValueError(f"Expected finite numeric data with shape {shape}")
    return a.astype(float)


def observation_rows(views):
    """Validate independent views, return whitened rows and empty residual slots."""
    samples, residuals = [], {}
    for view in views:
        name = view.get("id")
        if not isinstance(name, str) or not name.strip() or name in residuals:
            raise ValueError("Expected unique nonempty view IDs")
        residuals[name] = [None, None]
        matrix = _array(view.get("matrix"), (2, 4))
        if np.linalg.matrix_rank(matrix[:, :3]) < 2:
            raise ValueError(f"Degenerate camera in {name}")
        sigma, uv = view.get("sigma"), view.get("uv")
        if not _number(sigma) or sigma <= 0 or np.shape(uv) != (2,):
            raise ValueError(f"Expected a positive sigma and two coordinates in {name}")
        for axis, value in enumerate(uv):
            if value is None:
                continue
            if not _number(value):
                raise ValueError(f"Invalid coordinate in {name}")
            row = matrix[axis]
            samples.append((name, axis, row[:3] / sigma, (value - row[3]) / sigma, sigma))
    return samples, residuals


def propose_point(views, prior, *, rcond=0.03, conflict_sigma=3.0):
    """Fit a point in the common head frame of fit_view's 2x4 matrices.

    Each view supplies id, matrix, uv (None for unobserved coordinates) and
    positive pixel sigma. Resolve correlated duplicates before calling. Use only
    verified same-layer correspondences, never silhouette extrema across views.
    The retained SVD subspace alone supplies data. The prior fills its complement.
    For PARTIAL, use projector @ (candidate - xyz) as the observable residual.
    CONFLICT and INSUFFICIENT are diagnostic only. Even a full rank estimate
    needs a separate check of camera stability, visibility and point identity.
    """
    if not _number(rcond) or not 0 < rcond < 1:
        raise ValueError("Require 0 < rcond < 1")
    if not _number(conflict_sigma) or conflict_sigma <= 0:
        raise ValueError("Expected a positive conflict threshold")
    prior = _array(prior, (3,))
    samples, residuals = observation_rows(views)
    if not samples:
        return dict(status="INSUFFICIENT", rank=0, projector=np.zeros((3, 3)).tolist(),
                    xyz=prior.tolist(), residual_px=residuals, singular_values=[],
                    cutoff=None, redundancy=0, conflicts=[])

    samples.sort(key=lambda t: t[:2])
    a = np.stack([s[2] for s in samples])
    b = np.array([s[3] for s in samples])
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Invalid whitened observations")
    u, s, vt = np.linalg.svd(a, full_matrices=False)
    cutoff = float(s[0] * max(rcond, np.finfo(float).eps * max(a.shape)))
    rank = int((s > cutoff).sum())
    basis = vt[:rank]
    projector = basis.T @ basis
    measured = basis.T @ ((u[:, :rank].T @ b) / s[:rank])
    xyz = measured if rank == 3 else measured + (np.eye(3) - projector) @ prior
    error = a @ xyz - b
    if not np.isfinite(xyz).all() or not np.isfinite(error).all():
        raise ValueError("Non-finite point estimate")

    # Residual variance for unit whitened noise is 1 minus row leverage.
    # An exactly determined row cannot independently corroborate itself.
    variance = 1 - np.sum(u[:, :rank]**2, axis=1)
    conflicts = []
    for (name, axis, _, _, sigma), r, var in zip(samples, error, variance):
        residuals[name][axis] = float(r * sigma)
        if var > 1e-10 and abs(r) > conflict_sigma * np.sqrt(var):
            conflicts.append(dict(id=name, axis="uv"[axis], sigma=float(abs(r)/np.sqrt(var))))
    status = "CONFLICT" if conflicts else "ESTIMATE" if rank == 3 else "PARTIAL"
    return dict(status=status, rank=rank, projector=projector.tolist(), xyz=xyz.tolist(),
                residual_px=residuals, singular_values=s.tolist(), cutoff=cutoff,
                redundancy=len(samples)-rank, conflicts=conflicts)
