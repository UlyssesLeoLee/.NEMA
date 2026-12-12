# Agent context audit — 2026-12-11

## Findings

- The repository had no root `AGENTS.md`, while the current handoff, model manifest, and test contract contain important distinctions that agents must not lose.
- The V880 handoff says 3D anchor extraction is implemented but 2D alignment is blocked pending the approved reference views and camera calibration. The test contract explicitly rejects fabricated 2D points.
- The model manifest and README correctly describe the shipped asset as a real 3D mesh but only a 2.5D relief, not a complete round sculpture.
- The repository already has focused anchor validation and a path-filtered GitHub Actions workflow. This cleanup preserves them and adds a separate lightweight context-budget workflow.

## Change

- Add a short root entrypoint routing agents to README, model manifest, V880 handoff, anchors, and real validation commands.
- Add a Node budget test and a GitHub Actions workflow enforcing an 8 KiB limit.
- No GLB, anchor data, art references, model checkpoints, or implementation files were changed.

## Evaluation

The A/B/C blind ablation has not been run. This change preserves current model limitations and adds an executable entrypoint budget, not a claim of improved model fidelity.
