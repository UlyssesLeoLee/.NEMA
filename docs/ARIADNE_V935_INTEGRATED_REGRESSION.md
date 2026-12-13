# Ariadne V935 integrated regression contract

The automatic push run uses the historical V340 artifact from run 46991710695. It is a real asset smoke test, not V934 acceptance. For a current run, supply a trusted Actions artifact containing exactly one GLB, SHA-256 of the GLB, and optionally `region_config.json` and `reference_contract.json` with actual calibrated evidence. Keep private Drive assets private; do not embed credentials or signed download URLs in Git.

## Historical defect coverage

| Defect | Automated gate / diagnostic | Remaining requirement |
|---|---|---|
| Cumulative oral corrections | SHA-pinned V928/V934; 25 combinations of two legacy/recent groups; rest-space triangle/normal consistency; conservative reversible reset | Evaluated pose, original art and independent views |
| Wrong active mesh / stale renders | Default scene traversal; Blender actual imported scene | Semantic region mapping; no hidden legacy mesh as reference |
| Missing second/third weight set | Combined JOINTS/WEIGHTS across all sets, range and normalization, inverse bind count | Rig/expression stress test |
| Inconsistent topology and attributes | Accessor/buffer bounds, finite values, vertex counts, index range and degenerate triangles | Self-intersection, seam welding, local retopology |
| Low native pixel information | Native reference feature support and perturbation spread, separate front and side | New approved native detail; upsampling is not evidence |
| Wrong 2D/3D correspondence | Explicit region camera and independent calibration, masks and held-out views | Actual reference calibration; unknown depth/normal cannot be called observed |
| Body/cloth/ornament drift | Unbound garment list; exact configured mesh BVH intersection | Signed clearance, seam/embroidery attachment, self-collision, visual inspection |
| Mouth, eyes, shoulder, clavicle, hands, breasts and skirt | Independent region cameras (3/26/122), RGB/depth/normal EXR | Per-region annotated references and no visual regression |
| 720-frame animation | Only reviewed 5 actual motion actions with cloth and collision modifiers; evaluated frame intersections | Solver cache isolation/bake, dynamic expression and visual review |

## Operation
* Automatic runs do not mutate historical assets.
* On V928/V934 hash match, optional 25-trial ablation writes a diagnostic-only candidate with V934's 19 correction weights disabled. The ranking does not auto-select new weights, and binary geometry payload is unchanged.
* No geometry write when reference evidence is missing or granularity gate fails. Never label a structural pass as photorealistic quality, collision-free, or final.
* For each semantic region use independently calibrated front, side and three-quarter views; reserve held-out views. First solve shape, then location, depth and pattern; do not globally smooth accepted areas.
* A GLB without animation or actual cloth settings cannot pass a 720-frame physical validation. Blender imports GLB but cannot recover original cloth simulation settings from absent data.
* Output diagnostic artifacts only, with source hash, reports, RGB/EXR passes and candidate if permitted. No auto-merge or final publication.
