"""Two-sided opaque ray visibility for a fit_view weak-perspective camera."""
from numbers import Integral, Real

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np


def visible_vertices(vertices, faces, matrix, *, occluders=(), tolerance=None):
    """Return a bool mask in the input vertex order.

    Supply evaluated geometry in the same right-handed XYZ (right, up, front)
    frame as fit_view. Each optional blocker is another (vertices, faces) pair
    with its own local indices. Undo image reflections before fitting the camera.
    Include only opaque surfaces. The mask does not check framing, normals,
    transparency, pixel footprint or whether a point belongs to the right layer.

    tolerance is a distance along the ray in input units. It skips self hits
    within this distance, including any closer overlapping layers. The default
    is 32 float32 epsilons times the combined bounding-box diagonal. Recheck
    grazing edges and near contacts at different tolerances and camera poses.
    """
    m = np.asarray(matrix, dtype=float)
    if m.shape != (2, 4) or not np.isfinite(m).all():
        raise ValueError("Expected a 2x4 weak-perspective camera matrix")
    # Image v is down, so down cross right points toward the camera.
    scale = np.abs(m[:, :3]).max()
    if not scale:
        raise ValueError("Degenerate camera axes")
    right, down = m[:, :3] / scale
    front = np.cross(down, right)
    if np.linalg.norm(front) <= 1e-12:
        raise ValueError("Degenerate camera axes")
    front /= np.linalg.norm(front)

    blocks, polygons, offset = [], [], 0
    for xyz, rows in [(vertices, faces), *occluders]:
        xyz = np.asarray(xyz, dtype=float)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or not len(xyz) or not np.isfinite(xyz).all():
            raise ValueError("Expected nonempty finite N x 3 vertices")
        blocks.append(xyz)
        previous = len(polygons)
        for face in rows:
            ids = tuple(face)
            if (len(ids) < 3 or len(set(ids)) != len(ids)
                    or any(not isinstance(i, Integral) or isinstance(i, bool)
                           or not 0 <= i < len(xyz) for i in ids)):
                raise ValueError("Invalid polygon or local index")
            polygons.append(tuple(offset + int(i) for i in ids))
        if len(polygons) == previous:
            raise ValueError("Expected faces on every supplied mesh")
        offset += len(xyz)

    # Keep Blender's float32 BVH near the origin even for translated meshes.
    points = np.vstack(blocks)
    low = points.min(axis=0)
    diagonal = np.linalg.norm(points.max(axis=0) - low)
    if not np.isfinite(diagonal) or diagonal <= 0:
        raise ValueError("Degenerate geometry scale")
    if tolerance is None:
        tolerance = 32 * np.finfo(np.float32).eps * diagonal
    if (not isinstance(tolerance, Real) or isinstance(tolerance, bool)
            or not np.isfinite(tolerance) or not 0 < tolerance < diagonal):
        raise ValueError("Use a positive tolerance shorter than the scene diagonal")
    points = (points - low) / diagonal
    tree = BVHTree.FromPolygons(points.tolist(), polygons)
    direction = Vector(front)
    origins = points[:len(blocks[0])] + front * (tolerance / diagonal)
    return np.fromiter((tree.ray_cast(Vector(p), direction, 2.0)[0] is None
                        for p in origins), dtype=bool, count=len(origins))
