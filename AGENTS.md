# .NEMA — Ariadne project entrypoint

## Current project truth

- Read `README.md`, `models/ariadne-model-manifest.json`, and `docs/V880_BODY_ANCHOR_HANDOFF.md` before changing model or website claims.
- The checked-in `ariadne-relief-3d.glb` is a real 3D mesh but is still a 2.5D relief, not a full-round, production-quality 360° sculpture. Preserve this distinction in UI, release notes, and reports.
- The V880 3D anchor contract is measured; 2D correspondence remains blocked until the approved full-body reference views and camera calibration are recovered. Never fabricate 2D pixels or claim 2D/3D alignment before that gate passes.
- Keep original source assets immutable. Make model corrections reversible and region-scoped; preserve prior checkpoints and record source hashes.

## Calibration and evidence

- For 2D/3D comparison, freeze image dimensions, crop, scale, pose, and camera calibration first. Use the semantic anchors in `model/anchors/`; use OpenCV projections and local contours only after approved source views are present.
- Distinguish geometric direction diagnostics from physical contact certification; distinguish static mesh measurements from dynamic collision/animation validation.
- A generated CPU preview, SVG diagnostic, DOM mock, or synthetic projection test is not a browser screenshot or artistic acceptance.
- Report actual command output. Keep missing reference data, browser/GPU tests, and visual acceptance explicitly blocked or `NOT_RUN`.

## Main validation

```powershell
python tests/test_body_anchor_contract.py
node tests/test_interaction_contract.mjs
node tests/test_controls.mjs
node tests/test_semantic_panels.mjs
python tests/test_matrix.py
npm run test:ui
```

Use `npm run bundle:offline` only when intentionally vendoring Three.js for offline rendering. Do not change the current read-only/static model claims merely to make a visual test pass.
