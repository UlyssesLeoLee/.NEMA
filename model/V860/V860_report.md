# Ariadne V860 — front/side whole-face calibration report

**Status:** diagnostic candidate, not final artistic approval.

## Reference and view policy
- Used only the front and 90-degree side/profile panels from `ariadne_greek_goddess_turnaround.png`.
- No oblique portrait or angled face close-up participated in the geometry solve.
- Reference SHA-256: `3cee81ba5b0572b2a3c4346347967b8160f598f7d501b99330970ea804c04062`; original resolution 1484×1060.
- The exact frozen V841 reference `ariadne_front_side_back.png` could not be materialized, so this available turnaround is an auxiliary diagnostic target only. Face pixels are relatively low-resolution; no upscaling was treated as new evidence.

## Actual 2D/OpenCV method
- Blender 4.5.3 native body mesh, 20,875 vertices / 26,756 polygons.
- Front and side orthographic cameras, same 800×800 / 0.4 m calibration setup.
- 27 front and 10 side semantic landmarks, plus OpenCV skin-mask scanline contours (50 front, 16 side samples).
- Native BVH ray hits and barycentric triangle correspondence; sparse local-global ARAP solver; triangle-flip and area-ratio gate.
- Independent forward/backward OpenCV optical-flow check from V859 to V860.

## Measured solver result
| View | Initial RMS | Final RMS | Reduction |
|---|---:|---:|---:|
| Front | 18.71px | 17.33px | 7.4% |
| Side | 43.97px | 42.00px | 4.5% |

- Accepted ARAP step: 0.25
- Triangle flips: 0
- 1st-percentile triangle area ratio: 0.934
- Independent OpenCV tracking: front 75 stable points, 19.09px → 18.54px; side 23 stable points, 43.43px → 42.50px.

## Topology-safe transfer and GLB
- V850 groom LOD body and V860 native body topology hashes match exactly: `5e322275d204391c7a1e600d517f4beb98a4db7856b7b103bd0a79ed956836ef`.
- Transferred the V860 face delta to the LOD copy only; all 38 shape keys received the same delta; maximum basis transfer error 0.
- Original V842/V852 sources remain untouched.
- GLB 2.0 Core PBR export: 375,296,348 bytes; 377 mesh objects; 10,204,249 vertices; 20,157,908 triangles; 1 skin; 0 animation clips; 12 embedded images; no required extensions.
- GLB structural validation and independent Trimesh readback passed. Full viewer readback and Orrery app rendering were not tested.

## Not approved yet
This is a coarse full-face front/side geometry calibration candidate. It does not certify final identity, fine eyelid folds, mouth-corner artistry, skin/tear-film optics, expression animation, dance dynamics, or Orrery compatibility. The V861 camera-scale experiment was rejected because its residuals were worse; V860 is retained.