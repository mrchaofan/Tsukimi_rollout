"""Batch relative shape controls on an independent Blender 5.2 mesh copy.

Run on Blender's main thread at a fixed frame. Keep the copy in Object Mode
in the evaluated view layer. Keep animation, NLA and other writers off the
controlled values. Only the listed values are restored on an apply failure.
The viewport modifier stack can change vertex count or order. Verify its
correspondence before comparing points across trials.
"""

from collections.abc import Mapping
import math
from numbers import Real

import bpy
from bpy_extras.anim_utils import animdata_get_channelbag_for_assigned_slot
import numpy as np


class ShapeControls:
    """Set complete absolute slider states, even though the keys are relative."""

    def __init__(self, obj, keys):
        if isinstance(keys, str):
            raise TypeError("Pass a sequence of shape key names.")
        self.keys = tuple(keys)
        if (not self.keys or not all(isinstance(k, str) and k for k in self.keys)
                or len(set(self.keys)) != len(self.keys)):
            raise ValueError("Shape key names must be nonempty and unique.")
        if obj.type != "MESH" or not obj.data or not obj.data.shape_keys:
            raise ValueError("Expected a mesh object with shape keys.")
        self.obj = obj
        self._mesh = obj.data
        self._key = obj.data.shape_keys
        self._blocks()

    def _blocks(self):
        obj, mesh, key = self.obj, self._mesh, self._key
        if obj.data != mesh or mesh.shape_keys != key or obj.mode != "OBJECT":
            raise ValueError("Keep the same mesh and shape keys in Object Mode.")
        if not mesh.is_editable or not key.is_editable or mesh.users - int(mesh.use_fake_user) != 1:
            raise ValueError("Use an independently copied editable mesh.")
        if not key.use_relative or obj.show_only_shape_key:
            raise ValueError("Use relative shape keys with Show Only Shape Key disabled.")
        blocks = {}
        for name in self.keys:
            block = key.key_blocks.get(name)
            if block is None or block == key.reference_key or block.mute or block.is_property_readonly("value"):
                raise ValueError(f"Missing, basis, muted or read-only shape key: {name!r}")
            blocks[name] = block
        animation = key.animation_data
        if animation:
            paths = {b.path_from_id("value") for b in blocks.values()}
            bag = animdata_get_channelbag_for_assigned_slot(animation)
            for curves in (animation.drivers, bag.fcurves if bag else ()):
                for curve in curves:
                    if not curve.mute and curve.data_path in paths:
                        raise ValueError(f"Animated or driven shape key: {curve.data_path}")
        return blocks

    def snapshot(self):
        return {name: block.value for name, block in self._blocks().items()}

    def _evaluated(self):
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        obj = self.obj.evaluated_get(graph)
        key = self._key.evaluated_get(graph)
        if not obj.is_evaluated or not key.is_evaluated:
            raise RuntimeError("The object and its shape keys must participate in the current dependency graph.")
        return obj, key

    def _write(self, blocks, values):
        for name, value in values.items():
            blocks[name].value = value
        _, evaluated = self._evaluated()
        actual = {}
        for name, expected in values.items():
            actual[name] = evaluated.key_blocks[name].value
            for value in (blocks[name].value, actual[name]):
                if not math.isclose(value, expected, abs_tol=1e-6, rel_tol=0.0):
                    raise RuntimeError(f"{name!r} read back {value} after requesting {expected}.")
        return actual

    def apply(self, values):
        """Validate first. Return evaluated slider values or roll back the batch."""
        blocks = self._blocks()
        if not isinstance(values, Mapping) or set(values) != set(self.keys):
            raise ValueError("Supply all and only the permitted shape keys.")
        requested = {}
        for name, block in blocks.items():
            value = values[name]
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise ValueError(f"{name!r} requires a finite number.")
            if not block.slider_min <= value <= block.slider_max:
                raise ValueError(f"{name!r} outside [{block.slider_min}, {block.slider_max}]: {value}")
            requested[name] = float(value)
        before = {name: b.value for name, b in blocks.items()}
        try:
            return self._write(blocks, requested)
        except Exception as error:
            try:
                self._write(blocks, before)
            except Exception as rollback:
                raise RuntimeError(f"Shape update failed ({error}). Rollback failed ({rollback}).") from error
            raise

    def vertices(self):
        """Return detached world-space viewport vertices as an (N, 3) float64 array."""
        obj, _ = self._evaluated()
        return _read_surface(obj, triangles=False)


def evaluated_surface(obj):
    """Detach world positions and triangle indices from one viewport evaluation.

    The temporary mesh is freed before returning. Transform the output to the
    calibrated head frame, re-identify branches and test visibility separately.
    """
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if not evaluated.is_evaluated or evaluated.type != "MESH":
        raise ValueError("Use a mesh participating in the current view layer")
    return _read_surface(evaluated, triangles=True)


def _read_surface(obj, *, triangles):
    mesh = obj.to_mesh()
    if mesh is None:
        raise RuntimeError("Evaluated mesh unavailable.")
    try:
        xyz = np.empty(3 * len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get("co", xyz)
        matrix = np.asarray(obj.matrix_world, dtype=np.float64)
        world = xyz.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
        if not np.isfinite(world).all():
            raise ValueError("Non-finite evaluated vertex coordinates.")
        if not triangles:
            return world
        mesh.calc_loop_triangles()
        faces = np.empty(3 * len(mesh.loop_triangles), dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", faces)
        return world, faces.reshape(-1, 3)
    finally:
        obj.to_mesh_clear()
