# Ariadne V882 — Facial Anatomy Refinement

**Status:** candidate; not final artistic approval.

## GLB candidate
- File: `Ariadne_V882_Facial_Anatomy_Refinement_CANDIDATE_NOT_FINAL.glb`
- Size: 583,218,432 bytes
- SHA-256: `732cd8c9cc6eebc40b204619ec70fc695d0ec5d587c7412ee37a7f547d0e8ac7`
- This large binary is delivered separately in the active ChatGPT conversation; it is not committed to Git because it exceeds GitHub's standard 100 MB file limit.

## Source and tests
[Google Drive source/test package](https://drive.google.com/file/d/13vTu2zGgYVGNDVg0_1ZeSZD-CmhT2xs2/view?usp=drivesdk)

## Changes
- Adaptive face subdivision: 20,980 to 30,140 vertices; 26,756 to 43,482 triangles.
- 98 total facial/body morph targets: 45 original + 22 V881 + 31 V882.
- 21 default-on static facial correctives and 10 zero-weight expression correctives.
- Hidden DCC facial anatomy guide: 20,540 vertices, 39,776 triangles, 120 structure labels.
- Embedded 4096×4096 face microrelief normal map.
- Original mesh retained as a rollback source; 219-joint skin rig and 12 influences preserved.

## Validation
Local regression test passed:
- GLB v2 chunk bounds and preserved V881 binary payload.
- Skin weight normalization and active joint index range.
- Morph accessor lengths and finite values.
- Hidden anatomy parentage and embedded 4K normal map.
- Independent Trimesh scene reload: 593 geometries.

## Limitations
- Blender was unavailable in the build runtime; no Cycles beauty render was produced.
- Subcutaneous anatomy is a procedural DCC guide, not CT/MRI-derived or medical-grade.
- No calibrated full-resolution 2D face target set was supplied; artistic convergence remains pending.
- No runway animation is included; the source still has zero animation clips.
