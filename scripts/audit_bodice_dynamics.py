#!/usr/bin/env python3
"""Blender-side Ariadne bodice/body fit and cloth collision audit.

Run with:
  blender -b scene.blend --python scripts/audit_bodice_dynamics.py -- \
    --config model/anchors/bodice_dynamics_v883.json --out artifacts/bodice-audit

This is intentionally an audit-first tool: it never moves vertices or rewrites
weights. Geometry edits require a reviewed, reversible correction pass.
"""
import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    p.add_argument("--out", required=True)
    return p.parse_args(argv)


def evaluated_bvh(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    try:
        return BVHTree.FromObject(evaluated, depsgraph, epsilon=0.0)
    except Exception as exc:
        raise RuntimeError(f"Cannot build evaluated BVH for {obj.name}: {exc}")


def world_vertex_samples(obj, depsgraph, stride):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        matrix = evaluated.matrix_world
        return [matrix @ mesh.vertices[i].co for i in range(0, len(mesh.vertices), stride)]
    finally:
        evaluated.to_mesh_clear()


def min_surface_gap(body, garment, depsgraph, stride):
    bvh = evaluated_bvh(body, depsgraph)
    samples = world_vertex_samples(garment, depsgraph, stride)
    distances = []
    for point in samples:
        hit = bvh.find_nearest(point)
        if hit and hit[3] is not None:
            distances.append(hit[3])
    return min(distances) if distances else None


def collision_pairs(body, garment, depsgraph):
    a = evaluated_bvh(body, depsgraph)
    b = evaluated_bvh(garment, depsgraph)
    return len(a.overlap(b))


def resolve_objects(names, role):
    found = []
    missing = []
    for name in names:
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "MESH":
            missing.append(name)
        else:
            found.append(obj)
    if missing:
        raise RuntimeError(f"Missing {role} mesh object(s): {', '.join(missing)}")
    return found


def main():
    args = parse_args()
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    body = resolve_objects(cfg["body_meshes"], "body")
    garment = resolve_objects(cfg["garment_meshes"], "garment")
    scene = bpy.context.scene
    stride = max(1, int(cfg.get("vertex_sample_stride", 20)))
    frame_step = max(1, int(cfg.get("frame_step", 1)))
    actions = cfg.get("actions", [])
    if not actions:
        raise RuntimeError("No named animation actions configured; static GLB cannot pass dynamic validation.")

    armature = bpy.data.objects.get(cfg["armature"])
    if armature is None or armature.type != "ARMATURE":
        raise RuntimeError(f"Configured armature not found: {cfg['armature']}")

    rows = []
    for action_cfg in actions:
        action = bpy.data.actions.get(action_cfg["name"])
        if action is None:
            raise RuntimeError(f"Configured action not found: {action_cfg['name']}")
        if armature.animation_data is None:
            armature.animation_data_create()
        armature.animation_data.action = action
        start = int(action_cfg.get("start", math.floor(action.frame_range[0])))
        end = int(action_cfg.get("end", math.ceil(action.frame_range[1])))
        if end < start:
            raise RuntimeError(f"Invalid frame range for {action.name}")
        for frame in range(start, end + 1, frame_step):
            scene.frame_set(frame)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            for body_obj in body:
                for garment_obj in garment:
                    pairs = collision_pairs(body_obj, garment_obj, depsgraph)
                    gap = min_surface_gap(body_obj, garment_obj, depsgraph, stride)
                    rows.append({
                        "action": action.name, "frame": frame,
                        "body_mesh": body_obj.name, "garment_mesh": garment_obj.name,
                        "bvh_overlap_pairs": pairs,
                        "sampled_min_surface_gap_blender_units": gap,
                        "status": "FAIL" if pairs else "REVIEW",
                    })

    csv_path = out / "bodice_frame_metrics.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    overlap_rows = [r for r in rows if r["bvh_overlap_pairs"] > 0]
    report = {
        "schema": "ariadne.bodice-dynamics-audit.v1",
        "blend_file": bpy.data.filepath,
        "configured_actions": [a["name"] for a in actions],
        "frames_audited": len(set((r["action"], r["frame"]) for r in rows)),
        "body_meshes": [o.name for o in body],
        "garment_meshes": [o.name for o in garment],
        "sample_stride": stride,
        "bvh_overlap_records": len(overlap_rows),
        "result": "FAIL" if overlap_rows else "REVIEW_REQUIRED",
        "limitations": [
            "BVH overlap is a geometric intersection signal, not a complete cloth quality metric.",
            "Nearest sampled vertex gap is unsigned and does not prove correct contact pressure.",
            "Visual review of underbust, side seam, cleavage transition and cloth normals is still required.",
            "No geometry, weights, shape keys or materials were modified by this audit."
        ],
    }
    (out / "bodice_dynamics_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if overlap_rows:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
