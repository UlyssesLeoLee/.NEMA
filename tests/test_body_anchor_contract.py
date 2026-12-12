#!/usr/bin/env python3
"""Validate the V880 body-anchor contract, measured anchors and projection math."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from project_anchor_observations import audit, project_world_point

CONTRACT = ROOT / "model/anchors/Ariadne_V880_Body_Anchor_Contract.yaml"
ANCHORS = ROOT / "model/anchors/Ariadne_V880_body_anchors_3d.json"
TEMPLATE = ROOT / "model/anchors/Ariadne_V880_reference_observations.template.json"


def main() -> None:
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    data = json.loads(ANCHORS.read_text(encoding="utf-8"))
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))

    assert contract["authority"]["version"] == "V880.0"
    assert contract["source_model"]["sha256"] == data["source_model"]["sha256"]
    assert data["schema"] == "nema.ariadne.body_anchors.v1"
    assert data["summary"]["anchor_count"] >= 60
    assert data["summary"]["all_anchor_ids_unique"] is True
    assert data["reference_status"]["status"] == "BLOCKED_MISSING_APPROVED_FULL_BODY_VIEWS_AND_CAMERA_CALIBRATION"

    anchors = data["anchors"]
    ids = [a["id"] for a in anchors]
    semantic_ids = [a["semantic_id"] for a in anchors]
    assert len(ids) == len(set(ids)), "anchor IDs must be unique"
    assert len(semantic_ids) == len(set(semantic_ids)), "semantic IDs must be unique"

    by_id = {a["id"]: a for a in anchors}
    required = {
        "eye.left.iris_pupil_center", "eye.right.iris_pupil_center",
        "hand.left.palm_center", "hand.right.palm_center",
        "hand.left.palm_normal_candidate", "hand.right.palm_normal_candidate",
        "foot.left.sole_center", "foot.right.sole_center",
        "foot.left.heel_contact", "foot.right.heel_contact",
        "foot.left.forefoot_contact", "foot.right.forefoot_contact",
        "pelvis.crotch_center", "pelvis.left_hip_joint", "pelvis.right_hip_joint",
        "prop.gold_sphere.center",
    }
    assert required.issubset(by_id), f"missing required anchors: {sorted(required - set(by_id))}"

    for anchor in anchors:
        point = anchor["world_position_m"]
        assert len(point) == 3 and all(math.isfinite(float(v)) for v in point), anchor["id"]
        if "reference_2d" in anchor:
            assert anchor["reference_2d"]["pixel_xy"] is None, "2D pixels must not be fabricated"
            assert anchor["reference_2d"]["status"] == "BLOCKED_MISSING_APPROVED_FULL_BODY_VIEWS"
        if "projected_2d" in anchor:
            assert anchor["projected_2d"] is None
        if "orientation_axis_world" in anchor:
            axis = anchor["orientation_axis_world"]
            assert len(axis) == 3 and all(math.isfinite(float(v)) for v in axis)
            norm = math.sqrt(sum(float(v) ** 2 for v in axis))
            assert abs(norm - 1.0) < 1e-4, (anchor["id"], norm)
        attachment = anchor.get("surface_attachment")
        if attachment:
            assert attachment["triangle_id"] is not None, anchor["id"]
            bary = attachment["barycentric"]
            assert len(bary) == 3 and all(float(v) >= -1e-7 for v in bary), anchor["id"]
            assert abs(sum(float(v) for v in bary) - 1.0) < 1e-5, anchor["id"]
            assert attachment["nearest_surface_distance_m"] >= 0.0

    relation = data["contact_relations"][0]
    assert relation["id"] == "hand.right.palm_to_gold_sphere_direction"
    assert 0.8 < relation["palm_normal_alignment_dot"] <= 1.0
    assert relation["status"] == "GEOMETRIC_DIRECTION_DIAGNOSTIC_ONLY_NOT_CONTACT_CERTIFICATION"

    support = data["support_plane"]
    assert support["top_y_m"] == 0.0
    offsets = {x["anchor_id"]: x["offset_from_pedestal_top_m"] for x in support["contact_offsets"]}
    assert set(offsets) == {
        "foot.left.forefoot_contact", "foot.left.heel_contact",
        "foot.right.forefoot_contact", "foot.right.heel_contact",
    }

    assert template["status"] == "WAITING_FOR_APPROVED_ORIGINAL_REFERENCE_IMAGES"
    assert set(template["views"]) == set(contract["reference_views"]["required"])
    assert all(v["file"] is None and v["intrinsics"] is None for v in template["views"].values())

    # Synthetic unit test only: validates OpenCV projection math, never used as artwork evidence.
    K = [[1000.0, 0.0, 512.0], [0.0, 1000.0, 512.0], [0.0, 0.0, 1.0]]
    T = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]]
    projected = project_world_point([0.0, 0.0, 2.0], K, T)
    assert all(abs(float(x) - float(y)) <= 1e-5 for x, y in zip(projected, [512.0, 512.0]))

    blocked = audit(data, template)
    assert blocked["status"] == "BLOCKED_MISSING_REFERENCE_OR_CAMERA_DATA"
    assert blocked["projected_count"] == 0

    print(f"PASS: {len(anchors)} unique 3D anchors; OpenCV projection math; 2D correspondence correctly blocked; attachments and contact diagnostics valid")


if __name__ == "__main__":
    main()
