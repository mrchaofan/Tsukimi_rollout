"""Local measurements of a visible edge. No anatomical or layer inference."""
import numpy as np


def refine_edge(gray, uv, normal, *, radius, polarity, valid=None, min_contrast=0.08):
    """Refine a pixel-centre (u right, v down) along a supplied normal.

    Use float grayscale in [0,1] or uint8, radius >= 2 px, polarity +1 for
    dark-to-light or -1 for light-to-dark. The optional boolean valid mask
    marks visible same-layer pixels. The filters require up to 3.75 px of
    extra support on each side. Mark known occlusion explicitly; a lone
    occluder can look like a target edge. Uncertain results have no position.
    """
    a = np.asarray(gray)
    p, n = np.asarray(uv, float), np.asarray(normal, float)
    if a.ndim != 2 or not a.size or not (a.dtype == np.uint8 or a.dtype.kind == "f"):
        raise ValueError("Expected a 2D float or uint8 grayscale image")
    if (p.shape != (2,) or n.shape != (2,) or not np.isfinite([p, n]).all()
            or not np.isfinite(np.hypot(*n)) or np.hypot(*n) == 0):
        raise ValueError("Expected finite uv and a nonzero image normal")
    if (not np.isfinite(radius) or radius < 2 or polarity not in (-1, 1)
            or not 0 < min_contrast <= 1):
        raise ValueError("Invalid search radius, polarity or contrast threshold")
    if valid is not None:
        valid = np.asarray(valid)
        if valid.shape != a.shape or valid.dtype.kind != "b":
            raise ValueError("valid must be a boolean mask matching gray")
    n = n / np.hypot(*n)
    diagnostics = {"scales": []}

    def reject(reason):
        return dict(status=reason, uv=None, offset_px=None, delta_px=None,
                    diagnostics=diagnostics)

    # Quarter-pixel bilinear profile including the derivative filter support.
    pad = 15
    half = int(np.floor(radius * 4)) + pad
    limit = np.array(a.shape[::-1]) - 1
    ends = p + np.array([[-1], [1]]) * (half / 4) * n
    if np.any(ends < 0) or np.any(ends > limit):
        return reject("OUT_OF_BOUNDS")
    xy = p + np.arange(-half, half + 1)[:, None] / 4 * n
    lo = np.floor(xy).astype(int)
    hi = np.minimum(lo + 1, limit)
    u, v = (xy - lo).T
    profile = np.zeros(len(xy))
    for x, wx in ((lo[:, 0], 1-u), (hi[:, 0], u)):
        for y, wy in ((lo[:, 1], 1-v), (hi[:, 1], v)):
            weight = wx * wy
            if valid is not None and np.any((weight > 0) & ~valid[y, x]):
                return reject("OCCLUDED")
            profile += weight * a[y, x]
    if a.dtype == np.uint8:
        profile /= 255
    if not np.isfinite(profile).all() or profile.min() < -1e-8 or profile.max() > 1+1e-8:
        raise ValueError("Profile must have finite normalized intensities")

    offsets = []
    for sigma in (0.65, 1.1):
        t = np.arange(1-pad, pad) / 4
        kernel = t * np.exp(-0.5 * (t/sigma)**2)
        # Normalize the signed first derivative to a unit step response.
        response = polarity * np.correlate(profile, kernel / kernel[t > 0].sum(), "valid")
        mag = np.abs(response)
        peaks = np.flatnonzero((mag[1:-1] > mag[:-2]) & (mag[1:-1] >= mag[2:])) + 1
        strength = float(mag[1:-1].max())
        info = dict(sigma_px=sigma, strength=strength)
        diagnostics["scales"].append(info)
        if strength < min_contrast:
            return reject("LOW_CONTRAST")
        strong = peaks[mag[peaks] >= max(min_contrast, strength * 0.5)]
        info["strong_peaks"] = len(strong)
        if len(strong) > 1:
            return reject("AMBIGUOUS")
        if not len(strong) or mag[strong[0]] < strength:
            return reject("UNSTABLE")
        i = strong[0]
        if response[i] < 0:
            return reject("POLARITY_MISMATCH")
        left, mid, right = response[i-1:i+2]
        curvature = 2 * mid - left - right
        if curvature < 1e-5 * strength:
            return reject("UNSTABLE")
        offset = float((i - len(response)//2 + 0.5 * (right-left)/curvature) / 4)
        info["offset_px"] = offset
        offsets.append(offset)
    if abs(offsets[0] - offsets[1]) > 0.5 or max(map(abs, offsets)) > radius:
        return reject("UNSTABLE")
    delta = offsets[0] * n
    return dict(status="MEASURED", uv=(p+delta).tolist(), delta_px=delta.tolist(),
                offset_px=offsets[0], diagnostics=diagnostics)
