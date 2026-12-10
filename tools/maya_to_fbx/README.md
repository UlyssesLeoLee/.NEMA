# Maya ASCII → FBX conversion (GitHub Actions)

This workflow converts a Maya ASCII scene to FBX using Blender 4.5.3 LTS and the
pinned open-source Maya Scene IO importer.

## Run

1. Open the repository's **Actions** tab.
2. Select **Maya ASCII to FBX**.
3. Choose **Run workflow**.
4. Supply a temporary HTTPS direct-download URL to the `完全版0707.ma` file. The source
   must be readable by GitHub's hosted runner (for Google Drive, use an
   "Anyone with the link — Viewer" link).
5. The expected SHA-256 is pre-filled for this exact source file; keep it unchanged unless you intentionally use a different file.
6. Download the `Complete0707-FBX` artifact after the run succeeds.

The source URL is supplied as a workflow input and is not committed into the
repository. The source file is downloaded to the ephemeral runner, validated,
and deleted at the end of the job. The FBX artifact has a one-day retention.

## What is preserved / what is not

The native importer reconstructs supported polygon meshes, UVs, skeleton,
skinCluster weights, blendShape targets, basic materials, visibility and
time-based animation curves.

The Maya control-rig dependency graph is not equivalent to Blender's rig
system. In particular, set-driven keys and utility-node relationships are not
evaluated by the native importer. Shape keys are transferred, but their Maya
control relationships are not recreated. The audit report explicitly counts
time-based and SDK animCurve nodes and records readback results.

Mental ray / Turtle-specific renderer nodes, NURBS controller curves, cameras
and lights are not included in the FBX export. The conversion is not presented
as a lossless Maya-scene replacement.

## Third-party dependency

- [MenuuTUX/maya-scene-io](https://github.com/MenuuTUX/maya-scene-io), pinned to
  commit `076671765ae70e732017dfc44fd2715bbef101ab`, GPL-3.0-or-later.
  It is fetched at build time and is not copied into this repository.

## Files

- `download_source.py`: HTTPS download, optional checksum, Maya ASCII validation.
- `convert_blender.py`: import, audit, FBX export.
- `verify_fbx.py`: clean-process FBX re-import and structural readback.
