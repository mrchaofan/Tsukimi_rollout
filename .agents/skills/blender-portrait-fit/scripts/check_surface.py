"""NumPy checks for registered contours and calibrated real image pairs.
Pixel centres are integer (u,v). Camera axes right, down, forward.
See references/measurements.md for inputs and limits.
"""

import argparse
import json
from pathlib import Path
import numpy as np


def curve(points, closed=False):
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 2 or not np.isfinite(p).all():
        raise ValueError("Expected an ordered N x 2 polyline")
    p = p[np.r_[True, np.any(np.diff(p, axis=0) != 0, axis=1)]]
    if len(p) < 2:
        raise ValueError("Zero-length curve")
    if closed:
        if len(p) < 4 or not np.array_equal(p[0], p[-1]):
            raise ValueError("Closed contours need three vertices and an explicit return to the start")
        if len(np.unique(p[:-1], axis=0)) != len(p) - 1:
            raise ValueError("Repeated vertex in a closed contour")
        # Translate before computing the signed area to reduce cancellation.
        u, v = (p - p[0]).T
        area2 = np.sum(u[:-1] * v[1:] - v[:-1] * u[1:])
        if not np.isfinite(area2) or area2 == 0:
            raise ValueError("Degenerate closed contour")
    return p


def chin_chords(points, offsets):
    """Widths on a continuous, roll-corrected lower chin arc. Pixel v increases down."""
    p = curve(points)
    heights = np.asarray(offsets, float)
    if (heights.ndim != 1 or not heights.size or not np.isfinite(heights).all()
            or (heights <= 0).any()):
        raise ValueError("Expected positive pixel offsets above the bottom")
    x, y = p.T
    bottom = float(y.max())
    out = []
    for level in bottom - heights:
        # Reject incomplete, tangent, flat or multi-branch sections.
        at = np.flatnonzero(y == level)
        if (max(y[0], y[-1]) >= level
                or any((y[i-1]-level)*(y[i+1]-level) >= 0 for i in at)):
            out.append(None)
            continue
        j = np.flatnonzero((y[:-1]-level)*(y[1:]-level) < 0)
        intersections = x[j] + (level-y[j])*(x[j+1]-x[j])/(y[j+1]-y[j])
        hits = sorted(np.r_[x[at], intersections].tolist())
        if len(hits) != 2 or hits[0] == hits[1]:
            out.append(None)
            continue
        out.append(dict(v=float(level), left=hits[0], right=hits[1], width=hits[1]-hits[0]))
    return dict(bottom_v=bottom, rows=out)


def weighted_p95(values, lengths):
    """Smallest threshold covering at least 95% of the source arclength."""
    order = np.argsort(values)
    cum = np.cumsum(lengths[order])
    return float(values[order[np.searchsorted(cum, 0.95 * cum[-1])]])


def threshold_status(lo, hi, tol):
    if lo > tol:
        return "FAIL"
    return "PASS" if hi <= tol else "NOT TESTED"


def directed(p, q, tol, step, records, name, closed=False):
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    n = max(1, int(np.ceil(s[-1] / step)))
    # One centre sample per equal-length interval. Check endpoints separately.
    x = np.r_[0.0, (np.arange(n) + 0.5) * s[-1] / n, s[-1]]
    # Include all vertices and interval edges for extrema, not in arclength quantiles.
    x, idx = np.unique(np.r_[x, s, np.linspace(0, s[-1], n + 1)], return_inverse=True)
    mid = idx.reshape(-1)[1 : n + 1]
    samples = np.column_stack([np.interp(x, s, c) for c in p.T])
    v = np.diff(q, axis=0)
    den = (v * v).sum(axis=1)
    dist, nearest, segment_index = [], [], []
    for a in np.array_split(samples, (len(samples) + 127) // 128):
        u = a[:, None, :] - q[:-1]
        t = np.clip((u * v).sum(axis=2) / den, 0, 1)
        h = q[:-1] + t[..., None] * v
        ds = ((h - a[:, None, :]) ** 2).sum(axis=2)
        i = np.argmin(ds, axis=1)
        segment_index.extend(i)
        nearest.extend(h[np.arange(len(i)), i])
        dist.extend(np.sqrt(ds[np.arange(len(i)), i]))
    d = np.asarray(dist)
    j = int(np.argmax(d))
    if records is not None:
        records[name] = np.column_stack((x, samples, nearest, d))
    # Distance to any fixed closed set is 1-Lipschitz in arclength.
    # Distance to each segment is convex along a straight source segment.
    # If a nearest segment changes at a polyline vertex, two adjacent segments
    # may tie there. Try each endpoint's segment over the entire straight cell.
    seg = np.asarray(segment_index)
    lengths = np.diff(x)
    bounds = np.maximum(d[:-1], d[1:])
    change = np.flatnonzero(seg[:-1] != seg[1:])
    if len(change):
        cap = (d[change] + d[change + 1] + lengths[change]) / 2
        for left, right in [(change, change + 1), (change + 1, change)]:
            k = seg[left]
            offset = samples[right] - q[k]
            frac = np.clip((offset * v[k]).sum(axis=1) / den[k], 0, 1)
            other = np.linalg.norm(offset - frac[:, None] * v[k], axis=1)
            cap = np.minimum(cap, np.maximum(d[left], other))
        bounds[change] = np.maximum(bounds[change], cap)
    # Bound the longest contiguous excursion by certainly/possibly over-limit cells.
    lower = np.maximum(0, (d[:-1] + d[1:] - lengths) / 2)
    # A bound for every interval also bounds the continuous weighted quantile.
    # The midpoint estimate alone can miss a narrow excursion past tolerance.
    p95_bounds = [weighted_p95(a, lengths) for a in (lower, bounds)]

    def excursions(cells, positions):
        edges = np.flatnonzero(np.diff(np.r_[False, cells, False])).reshape(-1, 2)
        spans = positions[edges]
        # An interval across the seam ends at L + end. A full loop counts once.
        if closed and len(spans) > 1 and cells[0] and cells[-1]:
            spans[-1, 1] += spans[0, 1]
            spans = spans[1:]
        return spans, float(max((b - a for a, b in spans), default=0.0))

    spans, longest = excursions(d[mid] > tol, np.linspace(0, s[-1], n + 1))
    return dict(
        length_px=float(s[-1]),
        p95_px=float(np.percentile(d[mid], 95)),
        p95_bounds_px=p95_bounds,
        max_px=float(d[j]),
        upper_px=float(bounds.max()),
        worst_uv=samples[j].tolist(),
        nearest_uv=nearest[j].tolist(),
        estimated_over_intervals_arclength_px=spans.tolist(),
        longest_over_bounds_px=[excursions(lower > tol, x)[1], excursions(bounds > tol, x)[1]],
        longest_over_estimate_px=longest,
    )


def arcs(ref, model, tol, step=0.5, records=None, closed=False):
    if type(closed) is not bool:
        raise ValueError("closed must be a boolean")
    if not (np.isfinite([tol, step]).all() and tol >= 0 and step > 0):
        raise ValueError("Invalid tolerance or step")
    r, m = curve(ref, closed), curve(model, closed)
    a, b = directed(r, m, tol, step, records, "ref_to_model", closed), directed(
        m, r, tol, step, records, "model_to_ref", closed
    )
    p95_bounds = np.maximum(a["p95_bounds_px"], b["p95_bounds_px"]).tolist()
    maximum = max(a["max_px"], b["max_px"])
    upper = max(a["upper_px"], b["upper_px"])
    return dict(
        closed=closed,
        tol_px=tol,
        step_px=step,
        p95_px=max(a["p95_px"], b["p95_px"]),
        p95_bounds_px=p95_bounds,
        p95_status=threshold_status(*p95_bounds, tol),
        max_px=maximum,
        upper_px=upper,
        max_status=threshold_status(maximum, upper, tol),
        ref_to_model=a,
        model_to_ref=b,
    )


def box(im, radius):
    t = np.pad(im.astype(float), radius)
    t = np.pad(t.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    k = 2 * radius + 1
    return t[k:, k:] - t[:-k, k:] - t[k:, :-k] + t[:-k, :-k]


def pair(A, B, ZA, ZB, KA, KB, TBA, roi, *, radius, std_min, z_tol, min_windows):
    A, B, ZA, ZB, KA, KB, TBA = [np.asarray(x, float) for x in (A, B, ZA, ZB, KA, KB, TBA)]
    roi = np.asarray(roi)
    if (
        A.ndim != 2
        or B.ndim != 2
        or ZA.shape != A.shape
        or ZB.shape != B.shape
        or roi.shape != A.shape
        or KA.shape != (3, 3)
        or KB.shape != (3, 3)
        or TBA.shape != (4, 4)
        or min(A.shape + B.shape) < 2
        or not (np.isin(roi, [0, 1]).all() or np.isin(roi, [0, 255]).all())
    ):
        raise ValueError("Check image, mask, depth or camera shapes")
    if (
        not isinstance(radius, (int, np.integer))
        or not isinstance(min_windows, (int, np.integer))
        or radius < 1
        or min_windows < 1
        or not np.isfinite([std_min, z_tol]).all()
        or std_min <= 0
        or z_tol <= 0
        or any(not np.isfinite(i).all() or i.min() < 0 or i.max() > 1 for i in [A, B])
    ):
        raise ValueError("Use finite linear grayscale [0,1] and positive thresholds")
    if any(not np.isfinite(z).all() or np.any(z < 0) for z in (ZA, ZB)):
        raise ValueError("Depth must be finite and nonnegative. Use zero for known exclusions.")
    if not all(np.isfinite(x).all() for x in (KA, KB, TBA)):
        raise ValueError("Non-finite camera parameters")
    for K in (KA, KB):
        if not (K[0, 0] > 0 and K[1, 1] > 0 and np.allclose(K[2], [0, 0, 1]) and abs(K[1, 0]) < 1e-8):
            raise ValueError("Expected pinhole camera intrinsics")
    R = TBA[:3, :3]
    if not (
        np.allclose(TBA[3], [0, 0, 0, 1])
        and np.allclose(R.T.dot(R), np.eye(3), atol=1e-5)
        and np.linalg.det(R) > 0
    ):
        raise ValueError("Expected rigid camera transform")
    if not np.any(TBA[:3, 3]):
        raise ValueError("Zero baseline: no depth evidence")
    # ZA/ZB are first-hit camera Z. Invalid depths, wrong-layer hits = zero.
    valid = (roi > 0) & (ZA > 0)
    y, x = np.nonzero(valid)
    P = np.linalg.solve(KA, np.stack((x, y, np.ones_like(x)))) * ZA[y, x]
    Q = np.einsum("ij,jk->ik", TBA[:3, :3], P) + TBA[:3, 3:4]
    uv = np.einsum("ij,jk->ik", KB, Q)
    u, v = uv[:2] / np.where(uv[2] > 0, uv[2], 1.0)
    # Use the same four-pixel footprint for numerically identical projections
    # in different world units. Snap before domain checks and floor.
    for coord in (u, v):
        nearest = np.rint(coord)
        np.copyto(coord, nearest, where=np.abs(coord - nearest) <= 1e-9)
    good = (Q[2] > 0) & (u >= 0) & (v >= 0) & (u < B.shape[1] - 1) & (v < B.shape[0] - 1)
    x, y, u, v, z = x[good], y[good], u[good], v[good], Q[2, good]
    i, j = u.astype(int), v.astype(int)
    fu, fv = u - i, v - j
    # Conservative visibility at all four bilinear taps.
    ok = np.ones(len(z), bool)
    value = np.zeros(len(z))
    for dx, wx in [(0, 1 - fu), (1, fu)]:
        for dy, wy in [(0, 1 - fv), (1, fv)]:
            depth = ZB[j + dy, i + dx]
            error = np.abs(depth - z)
            roundoff = 16 * np.finfo(float).eps * np.maximum(depth, z)
            ok &= (depth > 0) & (error <= z_tol + roundoff)
            value += B[j + dy, i + dx] * wx * wy
    C = np.zeros_like(A)
    C[y[ok], x[ok]] = value[ok]
    seen = np.zeros_like(valid)
    seen[y[ok], x[ok]] = True
    size = (2 * radius + 1) ** 2

    def mean(t):
        return box(t, radius) / size

    a, c = mean(A), mean(C)
    sa = np.sqrt(np.maximum(0, mean(A * A) - a * a))
    sc = np.sqrt(np.maximum(0, mean(C * C) - c * c))
    fixed = (box(roi > 0, radius) == size) & (sa >= std_min)
    use = fixed & (box(seen, radius) == size) & (sc >= std_min)
    loss = np.full(A.shape, np.nan)
    loss[fixed] = 2.0  # Preset worst-case missing cost, never shrink the denominator.
    loss[use] = 1 - np.clip((mean(A * C)[use] - a[use] * c[use]) / (sa[use] * sc[use]), -1, 1)
    n, m = int(fixed.sum()), int(use.sum())
    stats = dict(
        fixed_centres=n,
        usable_centres=m,
        missing_centres=n - m,
        count_support="INSUFFICIENT" if m < min_windows else "ENOUGH_CENTRES",
        mean_cost_with_missing=float(loss[fixed].mean()) if n else None,
        median_observed_cost=float(np.median(loss[use])) if m else None,
    )
    return stats, dict(cost=loss, usable=use, fixed=fixed)


def demo():
    x = np.arange(101)
    r = np.c_[x, np.zeros_like(x)]
    m = np.c_[x, 6 * np.sin(x * np.pi / 100) ** 2]
    m[[0, -1]] = r[[0, -1]]
    a = arcs(r, m, 1.0)
    assert a["max_px"] > 5.99 and arcs(r, r, 1)["max_px"] < 1e-8
    narrow = arcs([[0, 0], [100, 0]], [[0, 0], [48, 0], [50, 1.01], [52, 0], [100, 0]], 1, 0.25)
    lo, hi = narrow["model_to_ref"]["longest_over_bounds_px"]
    actual = 2 * np.hypot(2, 1.01) * (0.01 / 1.01)
    assert narrow["max_px"] > 1 and lo <= actual <= hi
    # Two rectified cameras. Same outline, actual disparity 8 px, wrong model 6 px.
    rng = np.random.default_rng(5)
    A = rng.uniform(0.1, 0.7, (80, 128))
    B = 0.8 * np.roll(A, -8, axis=1) + 0.1
    roi = np.zeros_like(A, bool)
    roi[10:70, 20:116] = True
    K = np.array([[120.0, 0, 64], [0, 120, 40], [0, 0, 1]])
    T = np.eye(4)
    T[0, 3] = -1.0

    def run(z, flat=False, lost=False):
        d = np.full_like(A, z)
        a, b = (A * 0 + 0.5, B * 0 + 0.6) if flat else (A, B)
        return pair(
            a, b, d, d * 0 if lost else d, K, K, T, roi, radius=4, std_min=0.02, z_tol=0.01, min_windows=40
        )[0]

    good, bad, flat, lost = run(15), run(20), run(15, True), run(15, lost=True)
    assert good["mean_cost_with_missing"] < 1e-9 and bad["mean_cost_with_missing"] > 0.8
    assert flat["mean_cost_with_missing"] is None and lost["mean_cost_with_missing"] == 2
    # Horizontal stripes have contrast but a horizontal disparity cannot locate them.
    stripe = np.broadcast_to((np.arange(80)[:, None] % 2) * 0.6 + 0.2, A.shape)
    ambiguous = []
    for depth in (15, 20):
        d = np.full_like(A, depth)
        report, _ = pair(
            stripe, stripe, d, d, K, K, T, roi, radius=4, std_min=0.02, z_tol=0.01, min_windows=40
        )
        assert report["count_support"] == "ENOUGH_CENTRES"
        ambiguous.append(report["mean_cost_with_missing"])
    assert max(ambiguous) < 1e-9
    mask15, mask20 = np.full_like(A, 15) > 0, np.full_like(A, 20) > 0
    iou = float((mask15 & mask20).sum() / (mask15 | mask20).sum())
    return dict(
        curve_same_endpoints=a,
        identical_outline_iou=iou,
        correct_plane=good,
        wrong_plane=bad,
        flat_texture=flat,
        occluded=lost,
        ambiguous_stripe_costs=ambiguous,
        narrow_span_bounds_px=[lo, hi],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_subparsers(dest="mode", required=True)
    g.add_parser("demo")
    q = g.add_parser("arc")
    q.add_argument("file", type=Path)
    q.add_argument("--maps", type=Path)
    q.add_argument("--tol", required=True, type=float)
    q.add_argument("--step", type=float, default=0.5)
    q.add_argument("--closed", action="store_true", help="Require explicit closed loops and join seam excursions")
    q = g.add_parser("pair")
    q.add_argument("file", type=Path)
    q.add_argument("--radius", type=int, default=4)
    q.add_argument("--std-min", type=float, required=True)
    q.add_argument("--z-tol", type=float, required=True)
    q.add_argument("--min-windows", type=int, required=True)
    q.add_argument("--maps", type=Path)
    args = p.parse_args()
    if args.mode == "demo":
        result = demo()
    elif args.mode == "arc":
        data = json.loads(args.file.read_text(encoding="utf-8"))
        maps = {}
        result = arcs(data["ref"], data["model"], args.tol, args.step, maps, closed=args.closed)
    else:
        with np.load(args.file, allow_pickle=False) as data:
            result, maps = pair(
                *(data[k] for k in "A B ZA ZB KA KB TBA roi".split()),
                radius=args.radius,
                std_min=args.std_min,
                z_tol=args.z_tol,
                min_windows=args.min_windows
            )
    if args.mode != "demo" and args.maps:
        with args.maps.open("xb") as f:
            np.savez_compressed(f, **maps)
    print(json.dumps(result, indent=2, allow_nan=False))
