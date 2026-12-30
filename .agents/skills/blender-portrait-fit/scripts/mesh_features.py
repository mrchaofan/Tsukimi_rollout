"""Topology and local shape cues for finding candidates on a new cage.

Use oriented polygon loops and coordinates in a common, isotropically scaled
frame. No landmark labels, symmetry assumptions or projected nearest points.
Openings may be seams or neck cuts. Verify their anatomical role separately.
"""
from heapq import heappop, heappush
from itertools import count
from numbers import Integral

import numpy as np


def _positions(vertices):
    a = np.asarray(vertices, dtype=float)
    if a.ndim != 2 or a.shape[1] != 3 or len(a) < 3 or not np.isfinite(a).all():
        raise ValueError("Expected finite N x 3 positions")
    return a


def _valid(i, n):
    return isinstance(i, Integral) and not isinstance(i, bool) and 0 <= i < n


def _component(graph, seed):
    seen, todo = {seed}, [seed]
    while todo:
        for v in graph[todo.pop()]:
            if v not in seen:
                seen.add(v)
                todo.append(v)
    return seen


def mesh_features(vertices, faces):
    """Extract cage adjacency, simple boundary cycles and signed shape cues.

    Normals are area weighted. For each incident edge e directed away from i,
    -2 dot(e, n_i)/|e|² estimates normal curvature (positive on an outward
    sphere). Its one-ring mean is a proxy for mean curvature in inverse input
    units. Anisotropic sampling affects it. Use it only to propose candidates.
    Boundary and non-manifold curvature is NaN. A branch or split fan invalidates
    its whole boundary component. Loops omit the repeated closing vertex.
    """
    a = _positions(vertices)
    n = len(a)
    edges, order, polygons = {}, {}, []
    # The link of a manifold vertex is a single path or cycle.
    links = [{} for _ in a]
    for row in faces:
        face = tuple(row)
        if (len(face) < 3 or not all(_valid(i, n) for i in face)
                or len(set(face)) != len(face)):
            raise ValueError("Invalid polygon indices")
        polygons.append(face)
        for k, i in enumerate(face):
            order.setdefault(i, len(order))
            prev, j = face[k-1], face[(k+1) % len(face)]
            links[i].setdefault(prev, set()).add(j)
            links[i].setdefault(j, set()).add(prev)
            edges.setdefault((min(i, j), max(i, j)), []).append(i)
    if len(order) != n:
        raise ValueError("Expected polygons covering all vertices")

    # Polygon area vectors, without introducing fan diagonals into the graph.
    counts = np.array(list(map(len, polygons)))
    offsets = np.cumsum(counts) - counts
    ids = np.concatenate(polygons).astype(np.intp)
    after = np.roll(ids, -1)
    after[offsets + counts - 1] = ids[offsets]
    origin = np.repeat(a[ids[offsets]], counts, axis=0)
    e = a[after] - a[ids]
    if np.any(np.linalg.norm(e, axis=1) == 0):
        raise ValueError("Zero-length polygon edge")
    area = np.add.reduceat(np.cross(a[ids] - origin, e), offsets, axis=0)
    if not np.isfinite(area).all() or np.any(np.linalg.norm(area, axis=1) == 0):
        raise ValueError("Degenerate polygon")
    normals = np.zeros_like(a)
    np.add.at(normals, ids, np.repeat(area, counts, axis=0))
    length = np.linalg.norm(normals, axis=1)
    if (length == 0).any():
        raise ValueError("Undefined vertex normal, inspect winding or split fans")
    normals /= length[:, None]

    rim = {}
    bad = np.zeros(n, dtype=bool)
    for (i, j), starts in edges.items():
        if len(starts) == 1:
            rim.setdefault(i, set()).add(j)
            rim.setdefault(j, set()).add(i)
        elif len(starts) > 2:
            bad[i] = bad[j] = True
        elif starts[0] == starts[1]:
            raise ValueError("Inconsistent polygon winding")
    for i, fan in enumerate(links):
        if len(_component(fan, next(iter(fan)))) != len(fan):
            bad[i] = True
    boundary = np.zeros(n, dtype=bool)
    boundary[list(rim)] = True
    # First face occurrence breaks ties only for coincident positions.
    key = lambda i: (*a[i], order[i])
    neighbors = tuple(tuple(sorted(fan, key=key)) for fan in links)
    loops, visited = [], set()
    for seed in sorted(rim, key=key):
        if seed in visited:
            continue
        vertices_on_rim = _component(rim, seed)
        visited.update(vertices_on_rim)
        if any(bad[i] or len(rim[i]) != 2 for i in vertices_on_rim):
            continue
        path = [seed, min(rim[seed], key=key)]
        while True:
            j = next(i for i in rim[path[-1]] if i != path[-2])
            if j == seed:
                break
            path.append(j)
        loops.append(tuple(path))

    degree = np.array(list(map(len, neighbors)))
    source = np.repeat(np.arange(n), degree)
    e = a[np.concatenate(neighbors).astype(np.intp)] - a[source]
    squared = np.einsum("ij,ij->i", e, e)
    sample = -2 * np.einsum("ij,ij->i", normals[source], e) / squared
    curvature = np.bincount(source, sample) / degree
    curvature[boundary | bad] = np.nan
    return dict(neighbors=neighbors, boundary_loops=tuple(loops), boundary=boundary,
                nonmanifold=bad, normals=normals, curvature=curvature,
                edge_scale=np.bincount(source, np.sqrt(squared)) / degree)


def surface_path(vertices, neighbors, start, end, *, allowed, cost=None):
    """Shortest edge chain in a permitted tissue band, including both ends.

    Supply a Boolean per-vertex mask for ONE side, layer and branch, excluding
    non-manifold vertices. A positive cost density penalizes departures from
    observed arcs. No shortcuts through hidden layers or disconnected parts.
    """
    a = _positions(vertices)
    n = len(a)
    mask = np.asarray(allowed)
    weight = np.ones(n) if cost is None else np.asarray(cost, dtype=float)
    if (len(neighbors) != n or mask.shape != (n,) or mask.dtype.kind != 'b'
            or weight.shape != (n,) or not np.isfinite(weight[mask]).all()
            or (weight[mask] <= 0).any()):
        raise ValueError("Expected adjacency, a Boolean band and positive costs")
    if not all(_valid(i, n) and mask[i] for i in (start, end)):
        raise ValueError("Endpoint outside permitted tissue")
    distance = np.full(n, np.inf)
    distance[start] = 0
    parent = {}
    # Equal-length alternatives follow mesh_features' geometric neighbor order.
    serial = count()
    queue = [(0., next(serial), start)]
    while queue:
        d, _, i = heappop(queue)
        if d > distance[i]:
            continue
        if i == end:
            path = [i]
            while path[-1] != start:
                path.append(parent[path[-1]])
            return tuple(reversed(path))
        for j in neighbors[i]:
            if not _valid(j, n):
                raise ValueError("Invalid neighbor")
            if mask[j]:
                candidate = d + np.linalg.norm(a[i] - a[j]) * (weight[i] + weight[j]) / 2
                if candidate < distance[j]:
                    distance[j], parent[j] = candidate, i
                    heappush(queue, (candidate, next(serial), j))
    raise ValueError("No connecting path inside permitted tissue")
