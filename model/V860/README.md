# Ariadne V860 — Front/Side Face Calibration

**Status: diagnostic candidate, not final artistic approval.**

V860 applies a conservative native-geometry calibration using only the front and 90-degree side/profile panels. No oblique face reference participated.

## Main artifacts
- `V860_manifest.json`: hashes, metrics, scope and limitations.
- `V860_report.md`: human-readable execution report.
- `registration.json`: frozen front/side landmarks and contour constraints.
- `face_native_blend.py`: Blender entry point for the native sparse ARAP solver.
- `make_registration.py`: OpenCV skin-mask contour sampling and camera registration.
- `make_opencv_overlay.py`: forward/backward optical-flow verification overlays.
- `transfer_face_delta_to_lod.py`: topology-checked transfer from full native candidate to the groom LOD export source.

## Reproduction boundary
- Blender: 4.5.3.
- OpenCV: system Python environment.
- Native sparse solver: `ariadne_arap`, SHA-256 recorded in manifest.
- The V842_R5 native execution kit is the method provenance; its capabilities are not inherited as passes.
- Full native .blend and static CorePBR GLB are delivered as separate binary artifacts; GitHub stores the reproducibility code and evidence.

## Important limitations
The exact frozen V841 front/side reference could not be materialized in the current execution environment. The available Greek Goddess turnaround is used only as an auxiliary diagnostic target. Face-region resolution is limited. Fine identity, final mouth-corner artistry, eyelid-fold artistry, dynamic expression, dance, and Orrery rendering remain unapproved.
