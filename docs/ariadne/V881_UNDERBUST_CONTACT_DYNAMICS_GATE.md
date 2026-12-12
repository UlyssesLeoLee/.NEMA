# Ariadne V881 — Underbust Contact & Bodice Dynamics Gate

**Status:** `EXECUTION_GATE_ADDED_NOT_GEOMETRY_MODIFIED`  
**Branch:** `ariadne/v881-underbust-contact-gate`  
**Parent branch:** `ariadne/v883-bodice-fit-dynamics`  
**Immutable source:** V879  
**Candidate under test:** V880  
**Release status:** NOT APPROVED

## Why this is the next step

V880 already contains reversible bust/cup morphs and 12-influence skinning for 28 torso-costume meshes on the existing 219-joint rig. Its GLB structure and trimesh import passed, but Blender/Cycles validation did not run. Therefore the next safe operation is a native Blender contact/deformation gate, not another blind displacement pass.

## Required inputs

- Exact V880 candidate GLB and its SHA-256: `13ff1aadaa1b22250b32093bbfee15257dfa3c1b825b0b7defd9f4318d4526d4`.
- Matching V879 immutable baseline.
- Approved original front, three-quarter and profile references. Until verified, V886 crops remain provisional.
- Blender 4.5.3 and the production scene/materials where available.

Do not silently substitute the website relief GLB, an LOD, a generated annotation board, or a different costume colorway.

## Work sequence

### A. Freeze and inventory
1. Verify V880 SHA-256 before import; preserve the source file read-only.
2. Record all mesh names, vertex/triangle counts, material slots, UV layers, shape keys, armature modifiers, vertex groups and parent relationships.
3. Confirm the 28 torso costume meshes remain skinned to the intended armature and that all weight sums are normalized.
4. Record the evaluated rest-pose geometry before any test pose.

### B. Static fit — fixed cameras
Render identical resolution, focal length, crop, exposure and orthographic/perspective settings for:
- front close-up;
- three-quarter close-up;
- true side/profile close-up;
- underbust underside inspection;
- left and right side-seam macro views.

Render separate anatomy-only, bodice-only, trim-only, and combined passes with depth and normal outputs. Do not infer hidden anatomy from the combined beauty render.

### C. Contact and seam diagnostics
Measure the evaluated meshes, not the undeformed source coordinates:
- signed body-to-bodice distance over the underbust support arc;
- penetration depth and affected triangle area;
- unsupported fabric gap distribution;
- left/right side-seam normal discontinuity;
- piping/princess-seam distance from the deformed bodice surface;
- seam boundary tangent continuity and local triangle aspect ratio.

Classify each sample as contact, acceptable ease, unsupported gap, or penetration. Do not force zero distance everywhere: preserve a small physically plausible garment ease and avoid shrink-wrapping fabric onto the skin.

### D. Dynamic deformation matrix
Run the following controlled poses using the existing rig, preserving the baseline pose as test zero:
1. neutral/rest;
2. bilateral shoulder flexion and abduction at small, medium and large safe angles;
3. unilateral arm raise to expose each axilla and side-bust;
4. gentle torso twist and side bend;
5. combined shoulder motion plus torso twist;
6. return-to-rest round trip.

Use small staged increments and capture every frame. Verify the cup, underbust arc, neckline piping, princess seams, shoulder straps, chains and cascades remain attached. Do not introduce the runway animation until these gates pass.

### E. Corrective loop
For every failed region:
1. identify the owning mesh and exact vertex/triangle region;
2. determine whether the cause is body shape, garment pattern, skin weights, normals, topology or collision settings;
3. change only the owning region and its dependent trims;
4. rerun all three fixed-camera views and the full deformation matrix;
5. reject any update that improves one view by degrading another beyond tolerance.

No global scaling, blanket smoothing, arbitrary vertex pushing, or camera reframing to hide a defect.

## Provisional numerical gates

These are engineering screening thresholds, not substitutes for visual approval:
- no visible body-through-fabric penetration in any evaluated test pose;
- no detached or floating piping/princess seam/strap;
- no connected-component break in the neckline or underbust boundary;
- no unexplained local normal flip or non-manifold seam defect;
- skin-weight sums within 1e-4 of 1.0 for every weighted vertex;
- rest-pose round-trip maximum vertex drift <= 0.05 mm;
- all pose tests return to the same rest-pose geometry within 0.05 mm;
- all three fixed-camera silhouettes remain within the approved reference tolerance once the original references are authenticated.

Report percentiles and affected areas, not only a single maximum. Every metric must include units and the exact mesh/pose/camera identity.

## Evidence required for promotion

- Blender version, command line, input hashes and scene settings;
- machine-readable JSON audit;
- front / three-quarter / profile before-after renders;
- underbust and left/right seam macro renders;
- per-pose contact/deformation report;
- failure list with mesh and region identifiers;
- proof V879 was not modified.

## Release decision

V880 remains a candidate. Passing GLB parsing or mesh import is not Blender validation. Passing static contact is not dynamic validation. Passing engineering metrics is not artistic approval. Do not mark V881 approved or publish a final GLB until the complete evidence set and approved multi-view art review pass.
