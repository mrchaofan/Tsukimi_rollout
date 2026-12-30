"""Inventory Blender mesh data without saving scenes or evaluating modifiers.

blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 3 \
    -P inspect_base.py -- bundle.blend [--out new.json]
Omit the input to inspect the loaded file. Blender adds its own log lines around
the single JSON line on stdout. Use --out for plain JSON.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys

import bpy
import numpy as np


# Official Human Base Meshes 1.4.1 read by Blender 5.2.3. These fingerprints
# describe the base cage only, never a landmark table or a guarantee of origin.
# Each entry contains the ordered topology digest and local coordinate digest.
REFERENCE = {
    "realistic_animation": (
        "f41b6169391c5f01ccac682f48d0bc9c06ece03bef2613a560a555cfea88ee1d",
        "1b69ff4cea44cb56744651d6b3f2f25cac2f7a32212ccdbee77e40f9c788c8ac"),
    "realistic_sculpting": (
        "e002da7fef52e5e256519a4960e44d07c689f3ead7de80d924ad97162b5cb5da",
        "b95cf42d366df0665016694192c61efd0d17e3dc9ddd61d70dc9a6f281046a56"),
    "generic_topology": (
        "cbc493460f4916331050e78822dc9e3a2e1d40facf6563e1701f3c54e9c6f991",
        "1a796daa2a0258b247b50b23cdcb2262772f58dcdd86944d6e9eaabb7260a63a"),
}
LABELS = {
    "headanimationrealistic": "realistic_animation",
    "headsculptingrealistic": "realistic_sculpting",
    "headgenerictopology": "generic_topology",
}


def label(name):
    # Match entire names, so GEO-head_animation_realistic.iris.L cannot match.
    stem = re.sub(r"(?:\.\d{3,})+$", "", name.casefold())
    return LABELS.get(re.sub(r"[\W_]+", "", stem).removeprefix("geo"))


def asset(block):
    meta = block.asset_data
    if meta:
        return dict(author=meta.author, description=meta.description,
                    catalog=meta.catalog_id, tags=[tag.name for tag in meta.tags])
    return None


def values(items, attribute, size, dtype):
    data = np.empty(len(items) * size, dtype=dtype)
    if len(items):
        items.foreach_get(attribute, data)
    return data


def geometry(mesh):
    """Ordered vertex indices and local positions of the unmodified cage."""
    counts = [len(x) for x in (mesh.vertices, mesh.edges, mesh.polygons, mesh.loops)]
    topology = sha256(struct.pack("<4Q", *counts))
    for rows, prop, width in ((mesh.edges, "vertices", 2),
                              (mesh.polygons, "loop_total", 1),
                              (mesh.loops, "vertex_index", 1)):
        topology.update(values(rows, prop, width, "<i4"))
    xyz = values(mesh.vertices, "co", 3, "<f4").reshape(-1, 3)
    return dict(zip(("vertices", "edges", "faces", "corners"), counts),
                topology_sha256=topology.hexdigest(), positions_sha256=sha256(xyz).hexdigest())


def inspect_object(obj):
    mesh = obj.data
    geom = geometry(mesh)
    collections = sorted(c.name for c in obj.users_collection)
    names = {label(obj.name), label(mesh.name)} - {None}
    matches = {}
    for role, (topology, positions) in REFERENCE.items():
        if topology == geom["topology_sha256"]:
            matches[role] = ("topology_and_positions" if positions == geom["positions_sha256"]
                             else "topology_only")
        elif role in names:
            matches[role] = "name_only"
    modifiers = []
    for mod in obj.modifiers:
        row = dict(name=mod.name, type=mod.type, viewport=mod.show_viewport, render=mod.show_render)
        if mod.type in {"MULTIRES", "SUBSURF"}:
            row.update(levels=mod.levels, render_levels=mod.render_levels)
        if mod.type == "MULTIRES":
            row.update(sculpt_levels=mod.sculpt_levels, total_levels=mod.total_levels)
        modifiers.append(row)
    return dict(object=obj.name, mesh=mesh.name, library=obj.library.filepath if obj.library else None,
                collections=collections, asset=asset(obj), candidates=matches,
                geometry=geom, modifiers=modifiers, uv_layers=list(mesh.uv_layers.keys()),
                materials=[s.material.name if s.material else None for s in obj.material_slots],
                shape_keys=list(mesh.shape_keys.key_blocks.keys()) if mesh.shape_keys else [])


def inventory():
    meshes = [inspect_object(o) for o in bpy.data.objects if o.type == "MESH" and o.data]
    heads = {role: [] for role in REFERENCE}
    for row in meshes:
        for role, match in row["candidates"].items():
            heads[role].append(dict(object=row["object"], mesh=row["mesh"], library=row["library"],
                                    match=match, collections=row["collections"]))
    return dict(file=bpy.data.filepath or None, blender=bpy.app.version_string,
                file_version=bpy.data.version, reference="Human Base Meshes 1.4.1 / Blender 5.2.3",
                scope="Unevaluated mesh datablocks. Verify duplicates and changed cages manually.",
                head_candidates=heads, mesh_count=len(meshes),
                collections=[dict(name=c.name, asset=asset(c), direct_objects=len(c.objects),
                                  children=list(c.children.keys())) for c in bpy.data.collections],
                meshes=meshes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blend", type=Path, nargs="?")
    parser.add_argument("--out", type=Path, help="Also create a new JSON file, never overwrite")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if args.blend:
        if not bpy.app.background:
            raise RuntimeError("Use background mode to open a file, or omit the input.")
        source = args.blend.expanduser().resolve(strict=True)
        if not source.is_file() or source.suffix.lower() != ".blend":
            raise ValueError(f"Expected a .blend file: {source}")
        status = bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
        if "FINISHED" not in status:
            raise RuntimeError(f"Could not load {source}")
    report = inventory()
    line = json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if args.out:
        with args.out.expanduser().open("x", encoding="utf-8") as dest:
            dest.write(line + "\n")
    print(line, flush=True)


if __name__ == "__main__":
    main()
