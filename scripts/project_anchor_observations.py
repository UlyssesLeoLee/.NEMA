#!/usr/bin/env python3
"""Project 3D anchors into calibrated original 2D views and measure residuals.

The script refuses to invent camera parameters or pixel observations. A view is
usable only when its original image hash, intrinsics, world-to-camera matrix,
and observed anchor coordinates are supplied.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

REQUIRED_VIEWS = ("front", "left_profile", "right_profile", "left_three_quarter", "right_three_quarter", "back")


def project_world_point(point_world: list[float], intrinsics: list[list[float]], world_to_camera: list[list[float]], distortion: list[float] | None = None) -> list[float]:
    K = np.asarray(intrinsics, dtype=np.float64)
    T = np.asarray(world_to_camera, dtype=np.float64)
    if K.shape != (3, 3) or T.shape != (4, 4):
        raise ValueError("Camera intrinsics must be 3x3 and world_to_camera must be 4x4")
    if not np.isfinite(K).all() or not np.isfinite(T).all():
        raise ValueError("Camera matrices contain non-finite values")
    R = T[:3, :3]
    t = T[:3, 3].reshape(3, 1)
    rvec, _ = cv2.Rodrigues(R)
    point = np.asarray(point_world, dtype=np.float64).reshape(1, 1, 3)
    dist = np.asarray(distortion or [], dtype=np.float64)
    projected, _ = cv2.projectPoints(point, rvec, t, K, dist)
    return [float(projected[0, 0, 0]), float(projected[0, 0, 1])]


def audit(anchors_doc: dict[str, Any], observations_doc: dict[str, Any], confidence_min: float = 0.5) -> dict[str, Any]:
    anchors = {a["id"]: a for a in anchors_doc.get("anchors", [])}
    views = observations_doc.get("views", {})
    observations = observations_doc.get("anchor_observations", [])
    missing = []
    for view_id in REQUIRED_VIEWS:
        view = views.get(view_id)
        if not view or not view.get("file") or not view.get("sha256") or not view.get("intrinsics") or not view.get("world_to_camera"):
            missing.append(view_id)
    if missing or not observations:
        return {
            "schema": "nema.ariadne.anchor_projection_audit.v1",
            "status": "BLOCKED_MISSING_REFERENCE_OR_CAMERA_DATA",
            "missing_views": missing,
            "observation_count": len(observations),
            "projected_count": 0,
            "reason": "Original reference image hashes, calibrated camera matrices, and measured pixel observations are required.",
        }

    rows = []
    by_view: dict[str, list[float]] = {}
    by_anchor: dict[str, set[str]] = {}
    for obs in observations:
        anchor_id = obs.get("anchor_id")
        view_id = obs.get("view_id")
        if anchor_id not in anchors:
            raise ValueError(f"Unknown anchor_id: {anchor_id}")
        if view_id not in REQUIRED_VIEWS:
            raise ValueError(f"Unknown view_id: {view_id}")
        if obs.get("visibility") != "VISIBLE" or obs.get("observation_type") != "OBSERVED":
            continue
        confidence = float(obs.get("confidence", 0.0))
        if confidence < confidence_min:
            continue
        pixel_xy = obs.get("pixel_xy")
        if not isinstance(pixel_xy, list) or len(pixel_xy) != 2 or not all(math.isfinite(float(v)) for v in pixel_xy):
            raise ValueError(f"Invalid pixel_xy for {anchor_id} in {view_id}")
        view = views[view_id]
        projected = project_world_point(anchors[anchor_id]["world_position_m"], view["intrinsics"], view["world_to_camera"], view.get("distortion", []))
        dx, dy = projected[0] - float(pixel_xy[0]), projected[1] - float(pixel_xy[1])
        error = math.hypot(dx, dy)
        rows.append({"anchor_id": anchor_id, "view_id": view_id, "observed_pixel_xy": pixel_xy,
                     "projected_pixel_xy": [round(projected[0], 5), round(projected[1], 5)],
                     "residual_xy_px": [round(dx, 5), round(dy, 5)], "error_px": round(error, 5),
                     "confidence": confidence})
        by_view.setdefault(view_id, []).append(error)
        by_anchor.setdefault(anchor_id, set()).add(view_id)

    view_stats = {}
    for view_id, errors in by_view.items():
        arr = np.asarray(errors, dtype=np.float64)
        view_stats[view_id] = {"count": int(len(arr)), "mean_error_px": round(float(arr.mean()), 5),
                               "median_error_px": round(float(np.median(arr)), 5),
                               "p95_error_px": round(float(np.percentile(arr, 95)), 5),
                               "max_error_px": round(float(arr.max()), 5)}
    all_errors = np.asarray([r["error_px"] for r in rows], dtype=np.float64)
    anchors_with_two_views = sorted(aid for aid, vset in by_anchor.items() if len(vset) >= 2)
    return {
        "schema": "nema.ariadne.anchor_projection_audit.v1",
        "status": "MEASURED_DIAGNOSTIC_NOT_ART_ACCEPTANCE" if rows else "BLOCKED_NO_VISIBLE_OBSERVATIONS",
        "observation_count": len(observations),
        "projected_count": len(rows),
        "anchors_observed_in_two_or_more_views": anchors_with_two_views,
        "view_stats": view_stats,
        "global_stats": ({"mean_error_px": round(float(all_errors.mean()), 5),
                          "median_error_px": round(float(np.median(all_errors)), 5),
                          "p95_error_px": round(float(np.percentile(all_errors, 95)), 5),
                          "max_error_px": round(float(all_errors.max()), 5)} if len(all_errors) else None),
        "residuals": rows,
        "promotion_allowed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anchors", required=True, type=Path)
    parser.add_argument("--observations", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--confidence-min", type=float, default=0.5)
    args = parser.parse_args()
    anchors_doc = json.loads(args.anchors.read_text(encoding="utf-8"))
    observations_doc = json.loads(args.observations.read_text(encoding="utf-8"))
    result = audit(anchors_doc, observations_doc, args.confidence_min)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "status": result["status"], "projected_count": result["projected_count"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
