"""Horizontal envelopes on evaluated triangles in a frozen head frame.

Coordinates are (right, up, forward). Caller must select the relevant surface
layer. A depth slab cannot by itself distinguish a jaw, neck, hair or inner
wall. Extrema can span disconnected components. Width measures their outer
envelope, not tissue thickness, contour arc length or visible image width.
"""
import numpy as np


def _slice(tris, height):
    """Return x,z segment endpoints, including vertex contacts and flat faces."""
    on = tris[:, :, 1] == height
    flat = on.all(axis=1)
    edges = tris[flat][:, [0, 1, 1, 2, 2, 0], :][:, :, [0, 2]].reshape(-1, 2, 2)
    t, on = tris[~flat], on[~flat]
    if not len(t):
        return edges

    # Keep exact vertices and interpolate strict crossings only. Always go
    # from lower to higher y so adjacent triangles agree at a shared edge.
    nxt = t[:, [1, 2, 0]]
    rises = (t[:, :, 1] < nxt[:, :, 1])[:, :, None]
    lo, hi = np.where(rises, t, nxt), np.where(rises, nxt, t)
    cross = (lo[:, :, 1] < height) & (height < hi[:, :, 1])
    a, b = lo[cross], hi[cross]
    u = (height - a[:, 1]) / (b[:, 1] - a[:, 1])
    points = np.zeros((len(t), 6, 2))
    points[:, :3] = t[:, :, [0, 2]]
    points[:, 3:][cross] = (a + u[:, None] * (b-a))[:, [0, 2]]
    valid = np.hstack((on, cross))
    # For a tangent vertex both indices select that vertex.
    row = np.arange(len(t))
    start = points[row, valid.argmax(axis=1)]
    end = points[row, 5-valid[:, ::-1].argmax(axis=1)]
    return np.concatenate((edges, np.stack((start, end), axis=1)))


def _clip(lines, z_min, z_max):
    """Clip segments to a closed z interval without discarding interior cuts."""
    low = (lines[:, 0, 1] <= lines[:, 1, 1])[:, None]
    a = np.where(low, lines[:, 0], lines[:, 1])
    b = np.where(low, lines[:, 1], lines[:, 0])
    keep = (a[:, 1] <= z_max) & (b[:, 1] >= z_min)
    a, b = a[keep], b[keep]
    out = np.stack((a, b), axis=1)
    for j, bound, cut in ((0, z_min, a[:, 1] < z_min), (1, z_max, b[:, 1] > z_max)):
        x, z = a[cut].T
        dx, dz = (b[cut] - a[cut]).T
        out[cut, j, 0] = x + ((bound-z)/dz) * dx
        out[cut, j, 1] = bound
    return out


def section_profile(vertices, triangles, heights, *, depth=None):
    """List one measurement per requested y, preserving order and duplicates.

    Use evaluated positions and corresponding triangle indices (possibly a
    selected subset). depth is an optional closed (z_min, z_max) interval.
    A point contact measures zero width. MISSING denotes no support. For ties
    return the most anterior z. segments counts clipped triangle intersections
    including points, shared duplicates and each edge of a coplanar triangle.
    It is not a count of independent observations.
    """
    v = np.asarray(vertices, dtype=float)
    f = np.asarray(triangles)
    h = np.asarray(heights, dtype=float)
    if f.shape == (0,):
        f = np.empty((0, 3), dtype=int)
    if (v.ndim != 2 or v.shape[1] != 3 or not np.isfinite(v).all()
            or h.ndim != 1 or not np.isfinite(h).all()):
        raise ValueError("Expected finite N x 3 positions and a vector of heights")
    if (f.ndim != 2 or f.shape[1] != 3 or f.dtype.kind not in 'iu'
            or (f < 0).any() or (f >= len(v)).any()):
        raise ValueError("Expected valid evaluated triangle indices")
    if depth is not None:
        depth = np.asarray(depth, dtype=float)
        if depth.shape != (2,) or not np.isfinite(depth).all() or depth[0] > depth[1]:
            raise ValueError("Expected a closed depth interval in ascending order")

    mesh = v[f]
    area = np.cross(mesh[:, 1]-mesh[:, 0], mesh[:, 2]-mesh[:, 0])
    if np.any(np.all(area == 0, axis=1)):
        raise ValueError("Degenerate triangle in selected surface")
    bottom = mesh[:, :, 1].min(axis=1)
    top = mesh[:, :, 1].max(axis=1)
    rows = []
    for y in h:
        lines = _slice(mesh[(bottom <= y) & (y <= top)], y)
        if depth is not None:
            lines = _clip(lines, *depth)
        row = dict(height=float(y), status="MISSING", left=None, right=None,
                   width=None, left_z=None, right_z=None, segments=len(lines))
        if len(lines):
            x, z = lines.reshape(-1, 2).T
            left, right = x.min(), x.max()
            row.update(status="MEASURED", left=float(left), right=float(right),
                       width=float(right-left), left_z=float(z[x == left].max()),
                       right_z=float(z[x == right].max()))
        rows.append(row)
    return rows
