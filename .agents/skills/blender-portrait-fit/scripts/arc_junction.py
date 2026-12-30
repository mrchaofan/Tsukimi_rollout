"""Measure the local intersection of two identified, visible image arcs."""
import numpy as np


def _line(p, tol):
    """Seed with median ordered chords, then trim perpendicular outliers."""
    k = len(p) // 2
    direction = np.median(p[k:] - p[:-k], axis=0)
    if np.linalg.norm(direction) < 1e-9:
        return None
    d = direction / np.linalg.norm(direction)
    for _ in range(4):
        h = p @ np.array([-d[1], d[0]])
        distance = np.abs(h - np.median(h))
        keep = distance <= max(tol * 0.5, 3.5 * np.median(distance))
        if keep.sum() < max(3, 0.75 * len(p)):
            return None
        centre = p[keep].mean(axis=0)
        d = np.linalg.svd(p[keep] - centre, full_matrices=False)[2][0]
        if d @ direction < 0:
            d = -d
    along = (p[keep] - centre) @ d
    errors = (p[keep] - centre) @ np.array([-d[1], d[0]])
    if not keep[-1] or np.any(np.diff(along) < -tol) or np.max(np.abs(errors)) > tol:
        return None
    return centre, d, float(along[-1] - along[0]), float(np.sqrt(np.mean(errors**2)))


def estimate_junction(first, second, *, visible, max_gap_px, min_span_px=4.0,
                      min_angle_deg=15.0, tolerance_px=0.75):
    """Fit two local tangents in image pixels, with the junction end LAST.

    Each arc needs >=5 distinct, ordered (u,v) samples from a locally straight
    visible segment. Set visible=True only if both arcs and the junction area
    are visible on this layer. max_gap_px bounds distance from each last
    sample. tolerance_px limits line residuals and disagreement across windows.
    This function cannot detect anatomical identity or hidden intersections.
    """
    diagnostics = {"windows": []}

    def reject(status):
        return dict(status=status, uv=None, diagnostics=diagnostics)

    if not isinstance(visible, (bool, np.bool_)):
        raise ValueError("Confirm visibility with a boolean")
    if not visible:
        return reject("OCCLUDED")
    if (not np.isfinite([max_gap_px, min_span_px, min_angle_deg, tolerance_px]).all()
            or max_gap_px < 0 or min_span_px <= 0 or tolerance_px <= 0
            or not 0 < min_angle_deg < 90):
        raise ValueError("Invalid distance or angle limits")
    arcs = [np.asarray(a, dtype=float) for a in (first, second)]
    for i, a in enumerate(arcs):
        if not a.size:
            return reject("SHORT_SUPPORT")
        if a.ndim != 2 or a.shape[1] != 2 or not np.isfinite(a).all():
            raise ValueError("Expected finite N x 2 image coordinates")
        _, indices = np.unique(a, axis=0, return_index=True)
        if len(indices) < 5:
            return reject("SHORT_SUPPORT")
        arcs[i] = a[np.sort(indices)]

    estimates = []
    for short in (False, True):
        window = [a[-max(4, int(np.ceil(0.6*len(a)))):] if short else a for a in arcs]
        lines = [_line(a, tolerance_px) for a in window]
        if any(line is None for line in lines):
            return reject("UNSTABLE")
        (c, d, span1, rms1), (b, e, span2, rms2) = lines
        angle = float(np.degrees(np.arccos(np.clip(abs(d @ e), 0, 1))))
        info = dict(span_px=[span1, span2], rms_px=[rms1, rms2], angle_deg=angle)
        diagnostics["windows"].append(info)
        if min(span1, span2) + 1e-9 < min_span_px * (0.4 if short else 1):
            return reject("SHORT_SUPPORT")
        if angle < max(min_angle_deg, 1e-5):
            return reject("NEAR_PARALLEL")
        s, _ = np.linalg.solve(np.column_stack((d, -e)), b - c)
        hit = c + s*d
        diff = hit - np.array([a[-1] for a in arcs])
        gaps = np.linalg.norm(diff, axis=1)
        info["gap_px"] = gaps.tolist()
        if (gaps.max() > max_gap_px + 1e-9
                or (not short and np.any(gaps > np.array([span1, span2])*0.5 + 1e-9))):
            return reject("TOO_FAR")
        if min(diff[0] @ d, diff[1] @ e) < -tolerance_px:
            return reject("WRONG_DIRECTION")
        estimates.append(hit)
    shift = float(np.linalg.norm(estimates[0] - estimates[1]))
    diagnostics["window_shift_px"] = shift
    if shift > tolerance_px:
        return reject("UNSTABLE")
    return dict(status="MEASURED", uv=estimates[1].tolist(), diagnostics=diagnostics)
