#!/usr/bin/env python3
"""Re-import an exported FBX in a clean Blender process and audit it."""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path


def cli_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--fbx", required=True)
    parser.add_argument("--conversion-report", required=True)
    parser.add_argument("--report", required=True)
    return parser.parse_args(argv)


def count_scene():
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
    for action in actions:
        curves = getattr(action, "fcurves", [])
        fcurves += len(curves)
        keyframes += sum(len(c.keyframe_points) for c in curves)
    return {
        "mesh_objects": len(meshes),
        "armature_objects": len(arms),
        "bones": bones,
        "armature_modifiers": armature_modifiers,
        "blendshape_keys": shape_keys,
        "actions": len(actions),
        "animation_fcurves": fcurves,
        "animation_keyframes": keyframes,
    }


def main():
    args = cli_args()
    fbx = Path(args.fbx).resolve()
    conversion_report_path = Path(args.conversion_report).resolve()
    output = Path(args.report).resolve()
    import bpy

    conversion = json.loads(conversion_report_path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    available = bpy.ops.import_scene.fbx.get_rna_type().properties
    settings = {
        "filepath": str(fbx),
        "use_custom_normals": True,
        "use_anim": True,
    }
    settings = {k: v for k, v in settings.items() if k in available}
    result = bpy.ops.import_scene.fbx(**settings)
    if "FINISHED" not in result:
        raise RuntimeError("FBX re-import operator did not finish.")

    counts = count_scene()
    expected = conversion["blender_import"]["scene_counts"]
    warnings = []
    if counts["mesh_objects"] == 0:
        warnings.append("FBX readback contains no mesh objects.")
    if counts["armature_objects"] == 0 or counts["bones"] == 0:
        warnings.append("FBX readback contains no armature/bones.")
    if expected["blendshape_keys"] > 0 and counts["blendshape_keys"] == 0:
        warnings.append("FBX readback lost all blendShape keys.")
    if expected["armature_modifiers"] > 0 and counts["armature_modifiers"] == 0:
        warnings.append("FBX readback contains no armature skin modifiers.")
    if expected["animation_keyframes"] > 0 and counts["animation_keyframes"] == 0:
        warnings.append("FBX readback contains no animation keyframes.")

    hard_failure = counts["mesh_objects"] == 0 or counts["armature_objects"] == 0 or counts["bones"] == 0
    report = {
        "status": "failed" if hard_failure else ("passed_with_warnings" if warnings else "passed"),
        "blender_version": bpy.app.version_string,
        "fbx": str(fbx.name),
        "readback": counts,
        "pre_export": expected,
        "warnings": warnings,
        "checks": {
            "fbx_reimported": True,
            "mesh_present": counts["mesh_objects"] > 0,
            "armature_present": counts["armature_objects"] > 0 and counts["bones"] > 0,
            "shape_keys_present": counts["blendshape_keys"] > 0 if expected["blendshape_keys"] > 0 else True,
            "skin_modifiers_present": counts["armature_modifiers"] > 0 if expected["armature_modifiers"] > 0 else True,
            "animation_present": counts["animation_keyframes"] > 0 if expected["animation_keyframes"] > 0 else True,
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[NEMA-FBX-VERIFY] " + json.dumps(report, ensure_ascii=False))
    if hard_failure:
        raise RuntimeError("FBX failed the basic readback gate.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
