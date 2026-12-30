"""Blender integration test with known synthetic projections, no scene saves.

Use a fresh background process and the official 1.4.1 .blend as documented in
references/refinement.md. The artificial region and samples below are NOT
production landmarks, camera calibration, visibility checks or human tolerances.
"""
import json
from math import cos, radians, sin
from pathlib import Path
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_controls import ShapeControls, evaluated_surface
from fit_head import initial_trials
from section_profile import section_profile
from landmark_search import find_candidate
from mesh_features import mesh_features
from inspect_base import geometry, REFERENCE
from refine import refine, view_weights
from test_references import fixture


def check(value, message):
    if not value:
        raise RuntimeError(message)


def check_search(mesh, kind):
    signature = geometry(mesh)
    check((signature["topology_sha256"], signature["positions_sha256"]) ==
          REFERENCE[kind], "Unexpected source geometry")
    xyz = np.array([v.co[:] for v in mesh.vertices]) * 1000
    faces = [np.array(p.vertices[:]) for p in mesh.polygons]
    features = mesh_features(xyz, faces)
    # The six extrema are artificial test probes. Reconstruct their positions
    # using two independent projections without passing any source IDs.
    oracle = np.vstack((xyz[xyz.argmin(axis=0)], xyz[xyz.argmax(axis=0)]))
    projections = [np.array([[1., 0, 0, 200], [0, 0, -1, 480]]),
                   np.array([[0., 1, 0, 200], [0, 0, -1, 480]])]

    def search(points, cues):
        eligible = np.isfinite(cues["curvature"])
        penalty = np.zeros(len(points))
        penalty[eligible] = np.minimum(.1, abs(cues["curvature"][eligible])
                                      * cues["edge_scale"][eligible])
        ids = []
        for pt in oracle:
            views = [dict(id=f"virtual-{k}", matrix=m, uv=m @ np.r_[pt, 1.],
                          sigma=.25, spread=0., visible=np.ones(len(points), bool))
                     for k, m in enumerate(projections)]
            proposal = find_candidate(points, views, allowed=eligible, penalty=penalty)
            check(proposal["status"] == "PROPOSED", "Missing synthetic candidate")
            ids.append(proposal["index"])
        check(np.array_equal(points[ids], oracle), "Wrong candidate locations")
        shifted = points + [.5, 0., 0.]
        targets = {i: (shifted[i, 0], None, None) for i in ids}
        trials = list(initial_trials(points, points, targets, strengths=[25, 3]))
        check(len(trials) == 3 and np.array_equal(trials[0][0], points), "Missing baseline")
        for trial, info in trials[1:]:
            check(np.allclose(trial, shifted, atol=1e-9, rtol=0), "TPS translation error")
            check(info["control_error"]["x"]["maximum"] < 1e-9, "Wrong control error")
        return np.asarray(ids)

    ids = search(xyz, features)
    perm = np.random.default_rng(527).permutation(len(xyz))
    inv = np.argsort(perm)
    shuffled = mesh_features(xyz[perm], [inv[face] for face in faces])
    for field in ("normals", "curvature", "edge_scale", "nonmanifold", "boundary"):
        check(np.allclose(features[field][perm], shuffled[field], equal_nan=True),
              f"Changed geometric cue after permutation: {field}")
    found = search(xyz[perm], shuffled)
    check(np.array_equal(perm[found], ids), "Candidate depends on vertex numbering")
    return dict(cage=len(xyz), recovered=len(ids), shuffled=True, translation=True)


def check_evaluated_profile(obj):
    # An edit *after* a fit must change the section evidence of that version.
    # Use an artificial global width control with a known ratio, then restore.
    bpy.context.scene.collection.objects.link(obj)
    obj.shape_key_add(name="Basis", from_mix=False)
    key = obj.shape_key_add(name="synthetic.width", from_mix=False)
    key.value = 0.
    for pt in key.data:
        pt.co.x *= .9
    control = ShapeControls(obj, [key.name])

    def read():
        world, faces = evaluated_surface(obj)
        check(np.array_equal(world, control.vertices()), "Different surface evaluations")
        inverse = np.array(obj.matrix_world.inverted())
        local = world @ inverse[:3, :3].T + inverse[:3, 3]
        return local[:, [0, 2, 1]] * [1., 1., -1.], faces

    baseline, faces = read()
    levels = np.quantile(baseline[:, 1], [.25, .5, .75])
    def widths(points, triangles):
        rows = section_profile(points, triangles, levels)
        check(all(r["status"] == "MEASURED" for r in rows), "Missing section")
        return np.array([r["width"] for r in rows])

    before = widths(baseline, faces)
    control.apply({key.name: 1.})
    actual, current_faces = read()
    after = widths(actual, current_faces)
    # Multires displacement need not scale with the cage. Check actual
    # edge-plane crossings independently instead of assuming a 0.9 ratio.
    edges = current_faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    left, right = actual[edges[:, 0]], actual[edges[:, 1]]
    for y, width in zip(levels, after):
        use = (left[:, 1] < y) & (right[:, 1] > y) | (left[:, 1] > y) & (right[:, 1] < y)
        a, b = left[use], right[use]
        hits = a[:, 0] + (y-a[:, 1]) * (b[:, 0]-a[:, 0]) / (b[:, 1]-a[:, 1])
        hits = np.r_[hits, actual[actual[:, 1] == y, 0]]
        check(abs(np.ptp(hits)-width) < 1e-9, "Surface interpreted incorrectly")
    check((before > after).all() and (after > 0).all(), "Stale section")
    check(np.allclose([v.co.x for v in key.data],
                      [.9*v.co.x for v in obj.data.vertices]), "Wrong cage scaling")
    control.apply({key.name: 0.})
    check(np.allclose(widths(*read()), before), "Section rollback failed")
    return dict(evaluated=len(baseline), triangles=len(faces), cage_ratio=.9,
                evaluated_ratios=(after/before).tolist(), restored=True)


def main(bundle):
    check(bpy.app.background and not bpy.data.filepath, "Start in a fresh factory background process")
    name = "GEO-head_sculpting_realistic"
    names = [name, "GEO-head_animation_realistic"]
    with bpy.data.libraries.load(str(bundle), link=False) as (src, dst):
        check(set(names).issubset(src.objects), "Use the official Human Base Meshes 1.4.1 file")
        dst.objects = names
    checks = {kind: check_search(o.data, kind) for kind, o in
              zip(("realistic_sculpting", "realistic_animation"), dst.objects)}
    profile = check_evaluated_profile(dst.objects[1])
    obj = dst.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    check(not obj.data.shape_keys, "Expected a clean sculpting cage")
    key = "synthetic.jaw"
    obj.shape_key_add(name="Basis", from_mix=False)
    edit = obj.shape_key_add(name=key, from_mix=False)
    edit.value = 0.0
    edit.slider_min = -1.0
    for vertex in edit.data:
        x, y, z = vertex.co
        # Compact smooth support on this particular cage for the numerical test.
        r2 = (x/.055)**2 + ((y+.143)/.048)**2 + ((z-.187)/.033)**2
        w = max(0.0, 1.0-r2)**2
        vertex.co.z -= .007*w
        vertex.co.y -= .003*w
    controls = ShapeControls(obj, [key])
    neutral = controls.vertices()
    known = 0.625
    controls.apply({key:known})
    target = controls.vertices()
    controls.apply({key:0.0})
    # Only the synthetic oracle uses ground truth to mark moving samples.
    moving = np.linalg.norm(target-neutral, axis=1) > .0003
    protected = neutral[:, 2] > neutral[:, 2].max()-.04
    check(moving.sum() > 10 and protected.sum() > 10, "Insufficient synthetic samples")

    d = fixture()
    d["views"][0]["origin"] = "original"
    d["views"][1]["origin"] = "supplement"
    cameras = {}
    for view in d["views"]:
        yaw = radians(view["camera"]["yaw"])
        cameras[view["id"]] = 1200*np.array([[cos(yaw), sin(yaw), 0], [0, 0, -1]])
    reference = {v: target[moving] @ m.T for v, m in cameras.items()}

    def run(reg):
        obs = {v["id"]: dict(part="jaw", sigma=1, group=v["id"]) for v in reg["views"]}
        weights = view_weights(reg, obs)
        plan = dict(parts=["jaw"], terms={
            v:dict(view=v, part="jaw", source=v+".projection", weight=w, tol=1e-5)
            for v, w in weights.items()}, controls={
            key:dict(min=-1, max=1, step=.5, targets=sorted(weights))},
            gates=["fixed_crown", "cap"], levels=6, max_trials=40, max_updates=10, seconds=30)
        raw = {}

        def measure(event):
            xyz = controls.vertices()
            check(xyz.shape == neutral.shape, "Changed evaluated topology")
            projected = {v: xyz[moving] @ m.T for v, m in cameras.items()}
            shift = np.linalg.norm(xyz[protected]-neutral[protected], axis=1).max()
            travel = np.linalg.norm(xyz-neutral, axis=1).max()
            raw[event] = projected, shift, travel
            errors = {v:float(np.linalg.norm(q-reference[v], axis=1).mean())
                      for v, q in projected.items()}
            return dict(errors=errors, gates={
                "fixed_crown":"PASS" if shift < 1e-6 else "FAIL",
                "cap":"PASS" if travel <= 1.25*np.linalg.norm(target-neutral, axis=1).max() else "FAIL"},
                evidence=event)
        result = refine(reg, plan, controls, measure)
        check(len(raw) == len(result["events"]), "Missing event")
        check(result["status"] == "TARGETS_MET" and controls.snapshot()[key] == known,
              "Failed to recover known control")
        check(any(e["reason"] == "gate" for e in result["events"]), "Expected a rejected overshoot")
        check(np.allclose(controls.vertices(), target, rtol=0, atol=1e-7), "Failed to restore best mesh")
        return result

    first = run(d)
    controls.apply({key:0.0})
    d["views"][0]["origin"], d["views"][1]["origin"] = "supplement", "original"
    d["views"].reverse()
    d["files"][0]["regions"].reverse()
    check(first == run(d), "Reference provenance or order affected the result")
    print(json.dumps(dict(status="PASS", candidates=checks, sections=profile,
                          cage=len(obj.data.vertices), evaluated=len(neutral),
                          samples=int(moving.sum()), trials=first["trials"], updates=first["updates"],
                          baseline_error_px=first["events"][0]["total"],
                          final_error_px=first["best"]["total"], recovered=controls.snapshot(),
                          same_after_label_swap=True), allow_nan=False))


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]).expanduser().resolve(strict=True))
