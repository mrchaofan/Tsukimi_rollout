"""Synthetic Blender test, no scene reads or writes. Run with -b --factory-startup."""
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_visibility import visible_vertices
from fit_view import axes


def camera(yaw, pitch, roll):
    basis = 3 * axes(yaw, pitch) * np.exp(1j * np.deg2rad(roll))
    return np.column_stack(([basis.real, basis.imag], [10, 20]))


def run():
    triangle = np.array([[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]])
    faces = [(0, 1, 2)]
    sheet = np.array([[-.5, -.6, 1.], [.7, -.6, 1.], [.7, .4, 1.], [-.5, .4, 1.]])
    quad = [(0, 1, 2, 3)]
    expected = [False, True, True]
    front = camera(0, 0, 0)
    np.testing.assert_array_equal(visible_vertices(triangle, faces, front), [True]*3)
    np.testing.assert_array_equal(visible_vertices(np.vstack([triangle, sheet]),
                                  faces + [(3, 4, 5, 6)], front)[:3], expected)
    # A blocker behind the first vertex cannot hide it.
    np.testing.assert_array_equal(visible_vertices(triangle, faces, camera(180, 0, 0),
                                  occluders=[(sheet, quad)]), [True]*3)
    for yaw, pitch, roll in [(0, 0, 90), (90, 0, -30), (-31, 17, 22)]:
        a, b = np.deg2rad([yaw, pitch])
        # Rotate both layers so the same point is hidden in each view.
        R = np.array([[np.cos(a), -np.sin(a)*np.sin(b), np.sin(a)*np.cos(b)],
                      [0, np.cos(b), np.sin(b)],
                      [-np.sin(a), -np.cos(a)*np.sin(b), np.cos(a)*np.cos(b)]])
        shift = [1e6, -2e6, 5e6]
        target, blocker = (p @ R.T + shift for p in (triangle, sheet))
        mask = visible_vertices(target, faces, camera(yaw, pitch, roll),
                                occluders=[(blocker, [(3, 2, 1, 0)])])
        np.testing.assert_array_equal(mask, expected)
    close = [(sheet - [0., 0., .999], quad)]
    for tol, first in [(.0002, False), (.002, True)]:
        mask = visible_vertices(triangle, faces, front, occluders=close, tolerance=tol)
        np.testing.assert_array_equal(mask, [first, True, True])
    for invalid in [dict(matrix=np.zeros((2, 4))), dict(matrix=front, tolerance=0),
                    dict(matrix=front, occluders=[(sheet, [(1, 2, 4)])])]:
        with np.testing.assert_raises(ValueError):
            visible_vertices(triangle, faces, **invalid)
    print("PASS synthetic weak-perspective visibility")


if __name__ == "__main__":
    run()
