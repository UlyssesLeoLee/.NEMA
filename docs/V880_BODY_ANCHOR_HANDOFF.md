# Ariadne V880 — Full-body anchor calibration handoff

**Status:** 3D anchor extraction implemented; 2D alignment is blocked pending recovery of the approved full-body reference set and calibrated cameras. This is not an artistic or dynamic acceptance.

## Source recovered and verified

- Source: Ariadne_V879_R2_MouthMicrocontour_2D_CANDIDATE_NOT_FINAL.glb
- Reconstructed from nine Google Drive parts.
- Bytes: 505430904
- SHA-256: 3dfffd3ed1b49fe5a36b03b01aade60dc7b5a451de61cdcd831d42e4afc76431
- GLB 2.0; 531 nodes; 311 meshes; 590 primitives; one skin; 219 joints; 45 body morph targets; zero animation tracks.
- The original source remains immutable. The V879 R2 asset is a static viewing derivative with V874 R1 lineage, not a dance-ready production master.

## Implemented

- Stable 32-bit semantic IDs and 62 measured 3D anchors.
- Both eyeballs and iris/pupil centers.
- Bilateral clavicle, shoulder, elbow, wrist, palm center, palm-normal candidate, five finger bases and tips.
- Upper chest, sternum, waist, bilateral breast-volume centers.
- Pelvis center, bilateral hip joints, and a provisional crotch surface anchor.
- Bilateral knees, ankles, plantar centers, heel contacts, forefoot contacts, toe-tip centers, and support centers.
- Gold sphere center and a palm-to-sphere direction diagnostic.
- The full extractor output includes triangle IDs, barycentric coordinates, UVs, and nearest-surface distances for applicable surface anchors.
- The committed anchor snapshot is compact; rerunning the extractor emits the attachment-rich JSON.
- No 2D coordinates are fabricated. The 2D correspondence gate remains blocked until source views and camera calibration are recovered.

## Measurements worth carrying forward

- Right palm-normal candidate points toward the gold sphere: dot alignment 0.94087; palm-to-sphere center distance 65.5011 mm. This is a direction diagnostic only, not proof of physical contact.
- Pedestal top plane is at world Y=0.
- Left forefoot support candidate is +7.479 mm above the pedestal plane; left heel is -2.8273 mm below it.
- Right forefoot and heel candidates are +0.6406 mm and +0.3335 mm above the plane.
- These are static mesh measurements, not dynamic collision certification. The left support mismatch should be reviewed before declaring both feet grounded.

## Reproduce the 3D extraction

    python -m pip install -r requirements-anchors.txt
    python scripts/extract_body_anchors.py \
      --input /path/to/Ariadne_V879_R2_MouthMicrocontour_2D_CANDIDATE_NOT_FINAL.glb \
      --output model/anchors/Ariadne_V880_body_anchors_3d.full.json

The extractor skins the body vertices using the GLB joint matrices, reads bone origins and static mesh geometry, computes the anchor candidates, and emits deterministic JSON. It does not solve cameras or write 2D reference points.

## Next execution order

1. Recover the exact approved front/side/back and three-quarter reference images; verify their hashes.
2. Freeze image dimensions, crop, scale, pose and camera calibration.
3. Fill the V880 reference observation template with measured observations only.
4. Project the 62 anchors into each calibrated view; add dense local contours for eyes, palms, soles and pelvis.
5. Use OpenCV subpixel contours, semantic masks, depth, normals, RGBA/ID channels and 2.5D residuals to isolate local geometry deltas.
6. Apply reversible, region-owned 3D corrections; rebind attachments and rerun anatomy, contact, skinning and export checks.
7. Revalidate native animation, cloth, hair and accessories on the production source before any final promotion.
