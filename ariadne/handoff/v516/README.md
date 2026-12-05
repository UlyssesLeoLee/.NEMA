# Ariadne V516 handoff

This branch inherits `ariadne/v470-production-preflight` and adds the complete V516 production contract. It is an isolated handoff branch, not a completed V516 model or a change to main.

- Read [the complete V516 YAML](Ariadne_V516_Fidelity_Rebuild_Complete_Master.yaml), especially `active_execution_contract` and `v516_fidelity_handoff`.
- Current verified inspection: `Ariadne_V515_Lower_Face_Proportion_Inspection.glb` (84,299,332 bytes; SHA-256 `07dd02bed3e39c26202e675187be757e143f76164d9de8bc9b3c279c67fc8674`; 103 meshes, 163 joints, 4 animations).
- V500 approved art: `ariadne_weaver_of_golden_destiny.png`; auxiliary rear art: `ariadne_and_the_glowing_golden_thread.png` (different pose, not calibrated holdout).
- The local V516 handoff ZIP contains the model, reference images, source evidence, audit and contract. The binary assets are NOT uploaded to this GitHub branch. Obtain the bundle from the user, verify the hashes in the contract, and do not substitute a legacy cloud artifact.
- State: Phase A, B00 capability BLOCKED, B00 product NOT_RUN, D01–D08 OPEN, formal ReAct 0/8760. No new geometry or GPU implementation is claimed.

## Execution order

1. Check actual assets, license, Blender runtime and GPU/CPU capability. Independently validate a new learned or licensed scan-based face representation; stop blind four-control fitting.
2. Obtain coherent supplemental reference views, lock camera and pose, build uncertainty-aware 2.25D/2.5D/2.75D layers, and validate real inverse reconstruction on held-out views.
3. Independently validate human elbow anatomy from photos/scans and dynamic correction, then solve palm/orb/thread and ornament alignment. Preserve accepted engineering components.
4. Validate remaining D04–D08 capabilities. Enter integrated production only after Phase A gates pass. Switch method after repeated stagnation; keep failed evidence. Never confuse inspection delivery with acceptance.
5. On every execution window, deliver the latest genuine inspection GLB and complete YAML, even on failure, with source version and actual evidence.

Historical scripts in the evidence ZIPs can contain absolute paths and dependencies on earlier checkpoints; adapt paths and restore needed assets rather than claiming they are a standalone executable build. The inherited GitHub workflows are not a verified V516 build. No production run is triggered or claimed by this handoff.
