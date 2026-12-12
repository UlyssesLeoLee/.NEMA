# Ariadne V883 — Bodice Fit & Dynamics Implementation Contract

**Branch:** `ariadne/v883-bodice-fit-dynamics`  
**Baseline:** preserve V882/V884/V887 and all prior checkpoints unchanged.  
**Status:** implementation contract + Blender audit tooling; model deformation is blocked until the complete editable .blend and verified mesh/action names are available.

## Scope
1. Underbust edge: remove local gaps and intersections without flattening the body or changing the approved bodice silhouette.
2. Side seams: remove stair-step aliasing through seam-curve reconstruction and topology/normal repair, not texture blur.
3. Cleavage transition: use a smooth, anatomically plausible surface transition; preserve supported garment volume and avoid detached shell/sphere artifacts.
4. Dynamics: validate actual cloth/body interaction in Blender across all configured actions.

## Non-destructive edit protocol
- Duplicate the source .blend to a versioned working file; never overwrite source.
- Identify body and bodice meshes by verified object IDs, not guessed names.
- Record vertex counts, topology hashes, modifiers, shape keys, vertex groups, materials and armature bindings before edits.
- Create reversible shape keys or a separate correction mesh for local fit; preserve base geometry.
- Underbust: fit the garment inner surface to the body using a bounded offset field. Keep positive clearance except at designed contact zones; reject negative signed distance/intersections.
- Side seams: reconstruct seam paths as smooth curves, resample evenly, then conform to garment surface. Preserve seam width and panel boundary; evaluate silhouette and normal continuity at front, side and three-quarter views.
- Cleavage: adjust the garment surface and support structure, not the underlying body anatomy. Enforce curvature continuity across the central transition and compare front/side/profile references.
- Never apply global smoothing to hide local defects. Never modify unrelated face, hair, hands, pose, skirt or accessories.

## Blender dynamics
The included `scripts/audit_bodice_dynamics.py` audits evaluated meshes frame-by-frame and writes CSV + JSON. Configure exact object/action names in `model/anchors/bodice_dynamics_v883.json`.
Required test coverage: natural breathing, torso twist, arm raise/return, torso flex/extend and composite dance. The reference plan targets 720 frames total.
The audit is a gate, not a beauty pass: any BVH overlap fails. A zero-overlap result still requires visual review, cloth-solver stability review, normal/seam review and contact-gap review. Do not interpret unsigned sampled distance as proof of correct physical pressure.

## Open blockers (must not be faked)
- Current V882/V879 GLBs are static candidates; the V879 handoff explicitly reports zero animation tracks.
- The available Drive package is a split GLB, not an editable Blender scene.
- V887 is a design/anchor brief, not a verified original orthographic turnaround.
- Blender audit cannot be truthfully run until a complete .blend with the named meshes and five actions is supplied or reconstructed.

## Acceptance
- Underbust: no visible float, clipping, pinching or abrupt silhouette break in front/side/three-quarter close-ups.
- Seams: no stair-stepping at final render resolution; continuous seam path, stable normals and no z-fighting.
- Cleavage transition: smooth curvature with no sharp crease, dent, detached patch or body/garment intersection.
- Dynamics: all five actions pass frame audit; no BVH overlaps; no solver explosions; no frame-to-frame popping; no visible cloth penetration in reviewed renders.
- Deliverables: source .blend unchanged, versioned edited .blend, GLB export, 5-view contact sheet, frame metrics CSV, audit JSON, SHA-256 manifest.
- Any missing asset, action or failed view keeps status **NOT ACCEPTED**.

## Run
```bash
blender -b Ariadne_working.blend --python scripts/audit_bodice_dynamics.py -- --config model/anchors/bodice_dynamics_v883.json --out artifacts/bodice-audit
```
