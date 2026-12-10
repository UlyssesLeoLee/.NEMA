#!/usr/bin/env python3
"""Headless Blender conversion of Maya ASCII to FBX using Maya Scene IO."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import traceback
from collections import Counter
from pathlib import Path
from types import SimpleNamespace


def cli_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--addon-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)
    return parser.parse_args(argv)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def count_blender_scene():
    import bpy
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    shape_keys = 0
    armature_modifiers = 0
    for obj in meshes:
        if obj.data.shape_keys:
            shape_keys += max(0, len(obj.data.shape_keys.key_blocks) - 1)
        armature_modifiers += sum(1 for m in obj.modifiers if m.type == "ARMATURE")
    bones = sum(len(a.data.bones) for a in arms)
    actions = list(bpy.data.actions)
    fcurves = 0
    keyframes = 0
    frame_values = []
    for action in actions:
        curves = getattr(action, "fcurves", [])
        fcurves += len(curves)
        for curve in curves:
            for point in curve.keyframe_points:
                keyframes += 1
                frame_values.append(float(point.co.x))
    return {
        "mesh_objects": len(meshes),
        "armature_objects": len(arms),
        "bones": bones,
        "armature_modifiers": armature_modifiers,
        "blendshape_keys": shape_keys,
        "actions": len(actions),
        "animation_fcurves": fcurves,
        "animation_keyframes": keyframes,
        "keyframe_min": min(frame_values) if frame_values else None,
        "keyframe_max": max(frame_values) if frame_values else None,
    }


def main():
    args = cli_args()
    source = Path(args.source).resolve()
    addon_root = Path(args.addon_root).resolve()
    output = Path(args.output).resolve()
    report_path = Path(args.report).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    import bpy
    sys.path.insert(0, str(addon_root))
    import maya_scene_importer
    maya_scene_importer.register()
    from maya_scene_importer import ma_model, ma_parser, scene_builder

    messages = []
    def log(level, message):
        line = "%s: %s" % (level, message)
        messages.append(line)
        print("[NEMA-CONVERT] " + line)

    parsed = ma_parser.parse_file(str(source))
    if not parsed.nodes:
        raise RuntimeError("Maya parser returned an empty scene.")

    data = ma_model.extract(parsed)
    preflight_meshes = data.meshes()
    preflight_skins = data.skins()
    preflight_shapes = data.blendshapes()
    preflight_animations = data.animations()

    node_types = Counter(node.ntype for node in parsed.nodes.values())
    time_curve_types = ("animCurveTL", "animCurveTA", "animCurveTU", "animCurveTT")
    sdk_curve_types = ("animCurveUU", "animCurveUA", "animCurveUL", "animCurveUT")
    preflight = {
        "maya_nodes": len(parsed.nodes),
        "maya_joint_nodes": node_types.get("joint", 0),
        "maya_mesh_shape_nodes": node_types.get("mesh", 0),
        "maya_skin_cluster_nodes": node_types.get("skinCluster", 0),
        "maya_blendshape_nodes": node_types.get("blendShape", 0),
        "maya_time_anim_curve_nodes": sum(node_types.get(t, 0) for t in time_curve_types),
        "maya_sdk_anim_curve_nodes": sum(node_types.get(t, 0) for t in sdk_curve_types),
        "maya_anim_curve_nodes_total": sum(v for k, v in node_types.items() if k.startswith("animCurve")),
        "reconstructed_meshes": len(preflight_meshes),
        "reconstructed_skin_clusters": len(preflight_skins),
        "reconstructed_blendshape_meshes": len(preflight_shapes),
        "reconstructed_blendshape_targets": sum(len(v) for v in preflight_shapes.values()),
        "reconstructed_time_animation_nodes": len(preflight_animations),
        "parser_skipped_statements": getattr(parsed, "skipped", 0),
        "references": list(getattr(parsed, "references", [])),
    }

    options = SimpleNamespace(
        global_scale=0.01,
        apply_axis=True,
        import_meshes=True,
        import_normals=False,
        import_materials=True,
        import_blendshapes=True,
        import_cameras=False,
        import_lights=False,
        import_animation=True,
        import_skeleton=True,
        import_skin=True,
        orient_bones=True,
        hidden_handling="HIDE",
        experimental_rig=False,
    )

    # Call the builder core directly: the public wrapper uses a UI progress
    # manager that is not guaranteed to exist in Blender background mode.
    stats = scene_builder._build(
        str(source), options, log, lambda _percent: None,
        parse=lambda _path: parsed
    )
    scene = bpy.context.scene

    # Expand the scene range to the full imported time-based action range,
    # not merely Maya's saved playback range.
    counts = count_blender_scene()
    if counts["keyframe_min"] is not None:
        scene.frame_start = int(math.floor(counts["keyframe_min"]))
        scene.frame_end = int(math.ceil(counts["keyframe_max"]))
    scene.frame_set(scene.frame_start)

    if counts["mesh_objects"] == 0:
        raise RuntimeError("No mesh objects were imported; refusing to export an empty FBX.")
    if counts["armature_objects"] == 0 or counts["bones"] == 0:
        raise RuntimeError("No usable armature was imported; refusing to export a rigless FBX.")
    if preflight["reconstructed_blendshape_targets"] > 0 and counts["blendshape_keys"] == 0:
        raise RuntimeError("Maya blendShape targets were found but no Blender shape keys were created.")

    export_settings = {
        "filepath": str(output),
        "use_selection": False,
        "use_visible": False,
        "object_types": {"MESH", "ARMATURE"},
        "global_scale": 1.0,
        "apply_unit_scale": True,
        "apply_scale_options": "FBX_SCALE_UNITS",
        "use_mesh_modifiers": True,
        "use_mesh_edges": False,
        "use_custom_props": True,
        "add_leaf_bones": False,
        "use_armature_deform_only": False,
        "bake_anim": counts["actions"] > 0,
        "bake_anim_use_all_bones": True,
        "bake_anim_use_nla_strips": False,
        "bake_anim_use_all_actions": True,
        "bake_anim_step": 1.0,
        "bake_anim_simplify_factor": 0.0,
        "path_mode": "AUTO",
        "embed_textures": False,
    }
    available = bpy.ops.export_scene.fbx.get_rna_type().properties
    export_settings = {k: v for k, v in export_settings.items() if k in available}
    result = bpy.ops.export_scene.fbx(**export_settings)
    if "FINISHED" not in result or not output.exists() or output.stat().st_size < 1024:
        raise RuntimeError("Blender FBX exporter did not produce a valid-sized file.")

    report = {
        "status": "exported_pending_readback",
        "source": {
            "name": source.name,
            "size_bytes": source.stat().st_size,
            "sha256": sha256(source),
            "maya_format": "Maya ASCII 2015",
            "encoding": "Windows code page 936 / GBK",
        },
        "toolchain": {
            "blender_version": bpy.app.version_string,
            "maya_scene_io_repository": "https://github.com/MenuuTUX/maya-scene-io",
            "maya_scene_io_commit": "076671765ae70e732017dfc44fd2715bbef101ab",
            "maya_scene_io_license": "GPL-3.0-or-later (used as an external runtime dependency)",
        },
        "preflight": preflight,
        "blender_import": {
            "reported_stats": stats,
            "scene_counts": counts,
            "warnings": messages,
        },
        "fbx": {
            "name": output.name,
            "size_bytes": output.stat().st_size,
            "sha256": sha256(output),
            "coordinate_system": "Z-up (Maya Y-up converted to Blender Z-up)",
            "unit_scale": "meters (Maya centimeters scaled by 0.01)",
            "animation_sampling": "1 frame; simplification disabled",
        },
        "known_limitations": [
            "Maya control-rig node graphs, FK/IK switching and utility-node logic are not transferred.",
            "Maya set-driven-key animCurveUU/UA/UL/UT relationships are not evaluated by the native importer; blendShape targets are exported as static shape keys unless time-based animation exists.",
            "Mental ray and Turtle renderer-specific nodes are not reproduced; supported basic materials are rebuilt for FBX.",
            "Only meshes, armatures, skin weights, blend shapes, materials and imported time-based animation are included; Maya NURBS control curves and camera/light objects are excluded.",
        ],
    }
    write_json(report_path, report)
    print("[NEMA-CONVERT] FBX exported: %s (%d bytes)" % (output, output.stat().st_size))
    print("[NEMA-CONVERT] Report: %s" % report_path)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
