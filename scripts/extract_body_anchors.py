#!/usr/bin/env python3
"""Extract stable anatomical 3D anchors from a rigged Ariadne GLB.

This tool deliberately does not invent 2D reference coordinates. It records the
3D candidate anchors and marks 2D correspondence BLOCKED until approved source
views and calibrated cameras are supplied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from pathlib import Path
from typing import Any

import numpy as np

GLB_MAGIC = b"glTF"
JSON_CHUNK = 0x4E4F534A
BIN_CHUNK = 0x004E4942
COMPONENTS = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
TYPE_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_glb(path: Path) -> tuple[dict[str, Any], bytes]:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError("GLB is shorter than its header and first chunk")
    magic, version, total = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC or version != 2 or total != len(data):
        raise ValueError("Invalid GLB 2.0 header or declared file length")
    offset = 12
    document = None
    binary = None
    while offset + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        if len(chunk) != length:
            raise ValueError("GLB chunk exceeds file length")
        if kind == JSON_CHUNK:
            document = json.loads(chunk.decode("utf-8").rstrip(" \t\r\n\0"))
        elif kind == BIN_CHUNK:
            binary = chunk
        offset += length
    if document is None or binary is None:
        raise ValueError("GLB must contain JSON and BIN chunks")
    return document, binary


def accessor_array(document: dict[str, Any], binary: bytes, accessor_index: int) -> np.ndarray:
    accessor = document["accessors"][accessor_index]
    if "sparse" in accessor:
        raise ValueError(f"Sparse accessor {accessor_index} is not supported by this extractor")
    component_type = accessor["componentType"]
    fmt, component_size = COMPONENTS[component_type]
    width = TYPE_WIDTH[accessor["type"]]
    count = accessor["count"]
    view = document["bufferViews"][accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", component_size * width)
    if stride < component_size * width:
        raise ValueError(f"Invalid byteStride for accessor {accessor_index}")
    result = np.empty((count, width), dtype=np.float64)
    unpacker = struct.Struct("<" + fmt * width)
    for row in range(count):
        result[row] = unpacker.unpack_from(binary, start + row * stride)
    if accessor["type"] == "MAT4":
        result = result.reshape(count, 4, 4).transpose(0, 2, 1)
    if accessor.get("normalized") and component_type != 5126:
        if component_type in (5120, 5122):
            max_value = 127.0 if component_type == 5120 else 32767.0
            result = np.maximum(result / max_value, -1.0)
        else:
            max_value = 255.0 if component_type == 5121 else (65535.0 if component_type == 5123 else 4294967295.0)
            result = result / max_value
    return result


def quaternion_matrix(q: list[float]) -> np.ndarray:
    x, y, z, w = [float(v) for v in q]
    return np.array([
        [1 - 2 * (y*y + z*z), 2 * (x*y - z*w), 2 * (x*z + y*w)],
        [2 * (x*y + z*w), 1 - 2 * (x*x + z*z), 2 * (y*z - x*w)],
        [2 * (x*z - y*w), 2 * (y*z + x*w), 1 - 2 * (x*x + y*y)],
    ], dtype=np.float64)


def local_matrix(node: dict[str, Any]) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=np.float64).reshape((4, 4), order="F")
    translation = np.asarray(node.get("translation", [0, 0, 0]), dtype=np.float64)
    rotation = quaternion_matrix(node.get("rotation", [0, 0, 0, 1]))
    scale = np.diag(np.asarray(node.get("scale", [1, 1, 1]), dtype=np.float64))
    result = np.eye(4, dtype=np.float64)
    result[:3, :3] = rotation @ scale
    result[:3, 3] = translation
    return result


class Scene:
    def __init__(self, document: dict[str, Any], binary: bytes):
        self.doc = document
        self.binary = binary
        self.nodes = document["nodes"]
        self.names = {node.get("name"): i for i, node in enumerate(self.nodes) if node.get("name")}
        self.parents: dict[int, int] = {}
        for parent_index, node in enumerate(self.nodes):
            for child in node.get("children", []):
                if child in self.parents:
                    raise ValueError(f"Node {child} has more than one parent")
                self.parents[child] = parent_index
        self.world_cache: dict[int, np.ndarray] = {}
        self._skin_data: tuple[int, int, list[int], np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray | None] | None = None

    def node_index(self, name: str) -> int:
        if name not in self.names:
            raise KeyError(f"Required node not found: {name}")
        return self.names[name]

    def world(self, index: int, stack: set[int] | None = None) -> np.ndarray:
        if index in self.world_cache:
            return self.world_cache[index]
        stack = set() if stack is None else stack
        if index in stack:
            raise ValueError("Cycle in glTF node hierarchy")
        stack.add(index)
        matrix = local_matrix(self.nodes[index])
        if index in self.parents:
            matrix = self.world(self.parents[index], stack) @ matrix
        stack.remove(index)
        self.world_cache[index] = matrix
        return matrix

    def point(self, node_name: str) -> np.ndarray:
        return self.world(self.node_index(node_name))[:3, 3]

    def mesh_world_vertices(self, mesh_index: int, node_index: int) -> np.ndarray:
        primitive = self.doc["meshes"][mesh_index]["primitives"][0]
        positions = accessor_array(self.doc, self.binary, primitive["attributes"]["POSITION"])
        matrix = self.world(node_index)
        return (matrix @ np.column_stack([positions, np.ones(len(positions))]).T).T[:, :3]

    def skin_data(self):
        if self._skin_data is not None:
            return self._skin_data
        mesh_nodes = [i for i, n in enumerate(self.nodes) if n.get("skin") == 0]
        if len(mesh_nodes) != 1:
            raise ValueError(f"Expected exactly one node using skin 0, found {len(mesh_nodes)}")
        mesh_node = mesh_nodes[0]
        mesh_index = self.nodes[mesh_node]["mesh"]
        primitive = self.doc["meshes"][mesh_index]["primitives"][0]
        attrs = primitive["attributes"]
        positions = accessor_array(self.doc, self.binary, attrs["POSITION"])
        joints = np.concatenate([accessor_array(self.doc, self.binary, attrs[f"JOINTS_{i}"]) for i in range(3)], axis=1).astype(np.int64)
        weights = np.concatenate([accessor_array(self.doc, self.binary, attrs[f"WEIGHTS_{i}"]) for i in range(3)], axis=1)
        skin = self.doc["skins"][0]
        joint_nodes = skin["joints"]
        inverse_bind = accessor_array(self.doc, self.binary, skin["inverseBindMatrices"])
        mesh_world = self.world(mesh_node)
        inverse_mesh_world = np.linalg.inv(mesh_world)
        joint_matrices = np.asarray([
            inverse_mesh_world @ self.world(node_index) @ inverse_bind[joint_index]
            for joint_index, node_index in enumerate(joint_nodes)
        ])
        homogeneous = np.column_stack([positions, np.ones(len(positions))])
        deformed = np.zeros((len(positions), 4), dtype=np.float64)
        for influence in range(joints.shape[1]):
            joint_ids = joints[:, influence]
            transformed = np.einsum("nij,nj->ni", joint_matrices[joint_ids], homogeneous)
            deformed += transformed * weights[:, influence, None]
        world_positions = (mesh_world @ deformed.T).T[:, :3]
        indices = accessor_array(self.doc, self.binary, primitive["indices"]).reshape(-1).astype(np.int64)
        triangles = indices.reshape(-1, 3)
        uv = accessor_array(self.doc, self.binary, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else None
        self._skin_data = (mesh_node, mesh_index, joint_nodes, joints, weights, world_positions, triangles, uv)
        return self._skin_data

    def _closest_point_on_triangle(self, point: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray):
        ab, ac, ap = b - a, c - a, point - a
        d1, d2 = float(np.dot(ab, ap)), float(np.dot(ac, ap))
        if d1 <= 0.0 and d2 <= 0.0:
            return a, np.array([1.0, 0.0, 0.0])
        bp = point - b
        d3, d4 = float(np.dot(ab, bp)), float(np.dot(ac, bp))
        if d3 >= 0.0 and d4 <= d3:
            return b, np.array([0.0, 1.0, 0.0])
        vc = d1 * d4 - d3 * d2
        if vc <= 0.0 and d1 >= 0.0 and d3 <= 0.0:
            v = d1 / (d1 - d3)
            return a + v * ab, np.array([1.0 - v, v, 0.0])
        cp = point - c
        d5, d6 = float(np.dot(ab, cp)), float(np.dot(ac, cp))
        if d6 >= 0.0 and d5 <= d6:
            return c, np.array([0.0, 0.0, 1.0])
        vb = d5 * d2 - d1 * d6
        if vb <= 0.0 and d2 >= 0.0 and d6 <= 0.0:
            w = d2 / (d2 - d6)
            return a + w * ac, np.array([1.0 - w, 0.0, w])
        va = d3 * d6 - d5 * d4
        if va <= 0.0 and (d4 - d3) >= 0.0 and (d5 - d6) >= 0.0:
            w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
            return b + w * (c - b), np.array([0.0, 1.0 - w, w])
        denom = 1.0 / (va + vb + vc)
        v, w = vb * denom, vc * denom
        return a + ab * v + ac * w, np.array([1.0 - v - w, v, w])

    def nearest_attachment(self, point: np.ndarray, mesh_index: int, node_index: int, vertices: np.ndarray, triangles: np.ndarray, uv: np.ndarray | None = None) -> dict[str, Any]:
        distances2 = np.sum((vertices - point[None, :]) ** 2, axis=1)
        nearest_order = np.argsort(distances2)[:32]
        vertex_index = int(nearest_order[0])
        candidate_mask = np.any(np.isin(triangles, nearest_order), axis=1)
        candidate_ids = np.flatnonzero(candidate_mask)
        best = None
        for triangle_id in candidate_ids:
            tri = triangles[triangle_id]
            closest, bary = self._closest_point_on_triangle(point, vertices[tri[0]], vertices[tri[1]], vertices[tri[2]])
            d2 = float(np.dot(closest - point, closest - point))
            if best is None or d2 < best[0]:
                best = (d2, int(triangle_id), bary, closest, tri)
        attachment: dict[str, Any] = {
            "mesh_index": int(mesh_index),
            "mesh_name": self.doc["meshes"][mesh_index].get("name", f"mesh_{mesh_index}"),
            "node_name": self.nodes[node_index].get("name", f"node_{node_index}"),
            "nearest_vertex_index": vertex_index,
            "triangle_id": None,
            "barycentric": None,
            "rest_uv": None,
            "nearest_surface_distance_m": float(math.sqrt(float(distances2[vertex_index]))),
        }
        if best is not None:
            d2, triangle_id, bary, closest, tri = best
            attachment["triangle_id"] = triangle_id
            attachment["barycentric"] = [round(float(v), 8) for v in bary]
            attachment["nearest_surface_distance_m"] = round(math.sqrt(d2), 8)
            attachment["surface_point_world_m"] = [round(float(v), 7) for v in closest]
            if uv is not None:
                uv_point = np.sum(uv[tri] * bary[:, None], axis=0)
                attachment["rest_uv"] = [round(float(v), 8) for v in uv_point]
        return attachment

    def body_attachment(self, point: np.ndarray) -> dict[str, Any]:
        mesh_node, mesh_index, _, _, _, vertices, triangles, uv = self.skin_data()
        return self.nearest_attachment(point, mesh_index, mesh_node, vertices, triangles, uv)

    def static_mesh_attachment(self, point: np.ndarray, node_name: str) -> dict[str, Any]:
        node_index = self.node_index(node_name)
        mesh_index = self.nodes[node_index]["mesh"]
        primitive = self.doc["meshes"][mesh_index]["primitives"][0]
        vertices = self.mesh_world_vertices(mesh_index, node_index)
        indices = accessor_array(self.doc, self.binary, primitive["indices"]).reshape(-1).astype(np.int64)
        triangles = indices.reshape(-1, 3)
        uv = accessor_array(self.doc, self.binary, primitive["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in primitive["attributes"] else None
        return self.nearest_attachment(point, mesh_index, node_index, vertices, triangles, uv)


def vec(point: np.ndarray) -> list[float]:
    return [round(float(v), 7) for v in point]


def unit(v: np.ndarray) -> np.ndarray:
    length = float(np.linalg.norm(v))
    if length < 1e-12:
        raise ValueError("Cannot normalize a zero-length vector")
    return v / length


def extract(glb_path: Path) -> dict[str, Any]:
    document, binary = read_glb(glb_path)
    scene = Scene(document, binary)
    model_hash = sha256_file(glb_path)
    mesh_node, mesh_index, joint_nodes, joints, weights, body_vertices, body_triangles, body_uv = scene.skin_data()
    joint_name_to_slot = {document["nodes"][node_index].get("name"): slot for slot, node_index in enumerate(joint_nodes)}
    anchors: list[dict[str, Any]] = []

    def add(anchor_id: str, group: str, point: np.ndarray, method: str, confidence: float,
            source: dict[str, Any], orientation: np.ndarray | None = None,
            attachment: dict[str, Any] | None = None, notes: str | None = None):
        record: dict[str, Any] = {
            "id": anchor_id,
            "semantic_id": 0,
            "group": group,
            "world_position_m": vec(point),
            "status": "CANDIDATE_3D_ONLY",
            "confidence": round(float(confidence), 3),
            "method": method,
            "source": source,
            "reference_2d": {
                "status": "BLOCKED_MISSING_APPROVED_FULL_BODY_VIEWS",
                "pixel_xy": None,
                "camera_id": None,
            },
            "projected_2d": None,
            "visibility": "NOT_EVALUATED",
        }
        if orientation is not None:
            record["orientation_axis_world"] = vec(unit(orientation))
            record["orientation_semantics"] = "unoriented_axis" if "axis" in anchor_id else "directed_vector_candidate"
        if attachment is not None:
            record["surface_attachment"] = attachment
        if notes:
            record["notes"] = notes
        anchors.append(record)
        return record

    def add_bone(anchor_id: str, group: str, node_name: str, confidence: float = 0.96):
        return add(anchor_id, group, scene.point(node_name), "joint_world_origin", confidence,
                   {"node_name": node_name, "node_index": scene.node_index(node_name)})

    def add_mesh_centroid(anchor_id: str, group: str, node_name: str, confidence: float = 0.9, attach: bool = True):
        node_index = scene.node_index(node_name)
        mesh_index_local = document["nodes"][node_index]["mesh"]
        vertices = scene.mesh_world_vertices(mesh_index_local, node_index)
        point = vertices.mean(axis=0)
        attachment = scene.static_mesh_attachment(point, node_name) if attach else None
        return add(anchor_id, group, point, "world_mesh_vertex_centroid", confidence,
                   {"node_name": node_name, "node_index": node_index, "mesh_index": mesh_index_local},
                   attachment=attachment)

    def weighted_body_center(anchor_id: str, group: str, joint_names: list[str], threshold: float, confidence: float, method: str):
        slots = [joint_name_to_slot[n] for n in joint_names]
        selected_weight = np.where(np.isin(joints, slots), weights, 0.0).sum(axis=1)
        selected = selected_weight >= threshold
        if int(selected.sum()) < 5:
            raise ValueError(f"Not enough vertices for {anchor_id}: {int(selected.sum())}")
        point = np.average(body_vertices[selected], axis=0, weights=selected_weight[selected])
        return add(anchor_id, group, point, method, confidence,
                   {"mesh_node": document["nodes"][mesh_node].get("name"), "mesh_index": mesh_index,
                    "joint_names": joint_names, "weight_threshold": threshold,
                    "selected_vertex_count": int(selected.sum())},
                   attachment=scene.body_attachment(point))

    add_mesh_centroid("eye.left.iris_pupil_center", "face.eyes", "V726 conformal iris and pupil L")
    add_mesh_centroid("eye.right.iris_pupil_center", "face.eyes", "V726 conformal iris and pupil R")
    add_mesh_centroid("eye.left.eyeball_center", "face.eyes", "Eyeball L")
    add_mesh_centroid("eye.right.eyeball_center", "face.eyes", "Eyeball R")
    add_bone("head.center", "face.head", "head")
    add_bone("neck.base", "upper_body.neck", "neck01")

    for side in ("L", "R"):
        prefix = "left" if side == "L" else "right"
        add_bone(f"shoulder.{prefix}.clavicle", "upper_body.shoulders", f"clavicle.{side}")
        add_bone(f"shoulder.{prefix}.joint", "upper_body.shoulders", f"shoulder01.{side}")
        add_bone(f"arm.{prefix}.elbow", "upper_body.arms", f"lowerarm01.{side}")
        add_bone(f"arm.{prefix}.wrist", "upper_body.arms", f"wrist.{side}")
        palm_record = weighted_body_center(f"hand.{prefix}.palm_center", "hands",
                                            [f"wrist.{side}"] + [f"metacarpal{i}.{side}" for i in range(1, 5)],
                                            0.5, 0.86, "skin_vertices_weighted_to_wrist_and_metacarpals")
        palm_center = np.asarray(palm_record["world_position_m"], dtype=np.float64)
        wrist = scene.point(f"wrist.{side}")
        index_base = scene.point(f"finger2-1.{side}")
        little_base = scene.point(f"finger5-1.{side}")
        finger_bases = [scene.point(f"finger{i}-1.{side}") for i in range(2, 6)]
        longitudinal = np.mean(finger_bases, axis=0) - wrist
        transverse = little_base - index_base
        palm_axis = unit(np.cross(longitudinal, transverse))
        add(f"hand.{prefix}.palm_normal_candidate", "hands", palm_center,
            "cross_product_of_wrist_to_knuckle_axis_and_index_to_little_finger_axis", 0.68,
            {"node_names": [f"wrist.{side}", f"finger2-1.{side}", f"finger5-1.{side}"]},
            orientation=palm_axis,
            notes="Normal direction is a candidate; verify palmar-side sign in calibrated hand close-ups.",
            attachment=scene.body_attachment(palm_center))
        for finger, base_node, tip_node in [
            ("thumb", f"finger1-1.{side}", f"finger1-2.{side}"),
            ("index", f"finger2-1.{side}", f"finger2-3.{side}"),
            ("middle", f"finger3-1.{side}", f"finger3-3.{side}"),
            ("ring", f"finger4-1.{side}", f"finger4-3.{side}"),
            ("little", f"finger5-1.{side}", f"finger5-3.{side}"),
        ]:
            add_bone(f"hand.{prefix}.{finger}_base", "hands.fingers", base_node, 0.9)
            add_bone(f"hand.{prefix}.{finger}_tip", "hands.fingers", tip_node, 0.88)

    add_bone("torso.upper_chest", "torso", "spine02")
    add_bone("torso.sternum_center", "torso", "spine03")
    add_bone("torso.waist_center", "torso", "spine04")
    weighted_body_center("torso.left_breast_volume_center", "torso.breast_volume", ["breast.L"], 0.5, 0.82,
                         "skin_vertices_weighted_to_left_breast_joint")
    weighted_body_center("torso.right_breast_volume_center", "torso.breast_volume", ["breast.R"], 0.5, 0.82,
                         "skin_vertices_weighted_to_right_breast_joint")

    hip_left = scene.point("upperleg01.L")
    hip_right = scene.point("upperleg01.R")
    hip_mid = (hip_left + hip_right) / 2.0
    add("pelvis.center", "pelvis", hip_mid, "midpoint_of_bilateral_hip_joint_origins", 0.9,
        {"node_names": ["upperleg01.L", "upperleg01.R"]}, attachment=scene.body_attachment(hip_mid))
    add_bone("pelvis.left_hip_joint", "pelvis.hips", "upperleg01.L")
    add_bone("pelvis.right_hip_joint", "pelvis.hips", "upperleg01.R")
    crotch_target = hip_mid + np.array([0.0, -0.128, 0.023])
    local_region = ((np.abs(body_vertices[:, 0] - hip_mid[0]) < 0.055) &
                    (np.abs(body_vertices[:, 1] - crotch_target[1]) < 0.055) &
                    (np.abs(body_vertices[:, 2] - crotch_target[2]) < 0.075))
    candidates = np.flatnonzero(local_region)
    if len(candidates) < 3:
        candidates = np.arange(len(body_vertices))
    distances = np.linalg.norm(body_vertices[candidates] - crotch_target[None, :], axis=1)
    nearest = candidates[np.argsort(distances)[:6]]
    crotch_point = body_vertices[nearest].mean(axis=0)
    add("pelvis.crotch_center", "pelvis", crotch_point, "six_nearest_body_surface_vertices_to_inferior_hip_midline_seed", 0.56,
        {"mesh_node": document["nodes"][mesh_node].get("name"), "mesh_index": mesh_index,
         "seed_world_m": vec(crotch_target), "nearest_vertex_indices": [int(i) for i in nearest]},
        attachment=scene.body_attachment(crotch_point),
        notes="Anatomical surface candidate only; confirm in front, side, and three-quarter original views before geometry edits.")

    for side in ("L", "R"):
        prefix = "left" if side == "L" else "right"
        add_bone(f"leg.{prefix}.knee", "legs", f"lowerleg01.{side}")
        add_bone(f"leg.{prefix}.ankle", "legs", f"foot.{side}")
        terminal_nodes = [f"toe1-2.{side}", f"toe2-3.{side}", f"toe3-3.{side}", f"toe4-3.{side}", f"toe5-3.{side}"]
        toe_points = np.asarray([scene.point(n) for n in terminal_nodes])
        add(f"foot.{prefix}.toe_tip_center", "feet", toe_points.mean(axis=0), "mean_of_five_terminal_toe_joint_origins", 0.84,
            {"node_names": terminal_nodes})
        heel_node = f"V822 {side} sculpted satin stiletto heel"
        forefoot_node = f"V822R3 {side} contoured beveled sole"
        contact_points = []
        for contact_name, node_name in [("heel", heel_node), ("forefoot", forefoot_node)]:
            node_index = scene.node_index(node_name)
            mesh_index_local = document["nodes"][node_index]["mesh"]
            vertices = scene.mesh_world_vertices(mesh_index_local, node_index)
            min_y = float(vertices[:, 1].min())
            bottom = vertices[:, 1] <= min_y + 0.0025
            contact = vertices[bottom].mean(axis=0)
            contact_points.append(contact)
            add(f"foot.{prefix}.{contact_name}_contact", "feet.support", contact,
                "centroid_of_lowest_2_5mm_contact_band", 0.82,
                {"node_name": node_name, "mesh_index": mesh_index_local,
                 "bottom_band_m": 0.0025, "contact_vertex_count": int(bottom.sum()),
                 "lowest_world_y_m": round(min_y, 7)},
                attachment=scene.static_mesh_attachment(contact, node_name))
        support_center = np.mean(contact_points, axis=0)
        add(f"foot.{prefix}.support_center", "feet.support", support_center,
            "midpoint_of_heel_and_forefoot_contact_centroids", 0.78,
            {"contact_anchor_ids": [f"foot.{prefix}.heel_contact", f"foot.{prefix}.forefoot_contact"]},
            notes="Support-polygon proxy; use full contact patches for balance and collision checks.")
        foot_joint_names = [f"foot.{side}"] + [f"toe{i}-{j}.{side}" for i in range(1, 6) for j in range(1, 4)]
        foot_slots = [joint_name_to_slot[n] for n in foot_joint_names if n in joint_name_to_slot]
        foot_weight = np.where(np.isin(joints, foot_slots), weights, 0.0).sum(axis=1)
        foot_selected = foot_weight >= 0.5
        foot_points = body_vertices[foot_selected]
        plantar_cutoff = float(np.quantile(foot_points[:, 1], 0.20))
        plantar_mask_local = foot_points[:, 1] <= plantar_cutoff
        plantar_points = foot_points[plantar_mask_local]
        plantar_weights = foot_weight[foot_selected][plantar_mask_local]
        plantar_center = np.average(plantar_points, axis=0, weights=plantar_weights)
        add(f"foot.{prefix}.sole_center", "feet.plantar", plantar_center,
            "weighted_centroid_of_lowest_20_percent_of_skinned_foot_vertices", 0.78,
            {"mesh_node": document["nodes"][mesh_node].get("name"), "mesh_index": mesh_index,
             "joint_names": foot_joint_names, "weight_threshold": 0.5,
             "plantar_vertex_count": int(plantar_mask_local.sum()), "plantar_y_cutoff_m": round(plantar_cutoff, 7)},
            attachment=scene.body_attachment(plantar_center),
            notes="Anatomical plantar center on the skinned body mesh; distinct from footwear support center.")

    sphere_node_name = next((n for n in scene.names if n.startswith("V760 Ariadne wound gold thread sphere")), None)
    sphere_center = None
    if sphere_node_name:
        sphere_record = add_mesh_centroid("prop.gold_sphere.center", "props.contact", sphere_node_name, 0.9, attach=False)
        sphere_center = np.asarray(sphere_record["world_position_m"], dtype=np.float64)

    anchors.sort(key=lambda a: a["id"])
    for semantic_id, anchor in enumerate(anchors, start=1001):
        anchor["semantic_id"] = semantic_id

    pedestal_node_name = next((n for n in scene.names if n.startswith("Reference-size pedestal")), None)
    support_plane_y = None
    support_offsets = []
    if pedestal_node_name:
        pedestal_index = scene.node_index(pedestal_node_name)
        pedestal_mesh_index = document["nodes"][pedestal_index]["mesh"]
        pedestal_vertices = scene.mesh_world_vertices(pedestal_mesh_index, pedestal_index)
        support_plane_y = float(pedestal_vertices[:, 1].max())
        for anchor in anchors:
            if anchor["id"].startswith("foot.") and (anchor["id"].endswith("heel_contact") or anchor["id"].endswith("forefoot_contact")):
                support_offsets.append({
                    "anchor_id": anchor["id"],
                    "contact_y_m": anchor["world_position_m"][1],
                    "offset_from_pedestal_top_m": round(float(anchor["world_position_m"][1] - support_plane_y), 7),
                })

    right_palm = next(a for a in anchors if a["id"] == "hand.right.palm_center")
    right_normal = next(a for a in anchors if a["id"] == "hand.right.palm_normal_candidate")
    contact_relations = []
    if sphere_center is not None:
        palm_point = np.asarray(right_palm["world_position_m"], dtype=np.float64)
        sphere_direction = unit(sphere_center - palm_point)
        contact_relations.append({
            "id": "hand.right.palm_to_gold_sphere_direction",
            "palm_anchor_id": "hand.right.palm_center",
            "sphere_anchor_id": "prop.gold_sphere.center",
            "center_distance_m": round(float(np.linalg.norm(sphere_center - palm_point)), 7),
            "palm_normal_alignment_dot": round(float(np.dot(np.asarray(right_normal["orientation_axis_world"]), sphere_direction)), 5),
            "status": "GEOMETRIC_DIRECTION_DIAGNOSTIC_ONLY_NOT_CONTACT_CERTIFICATION",
        })

    return {
        "schema": "nema.ariadne.body_anchors.v1",
        "authority": "V880_BODY_ANCHOR_CALIBRATION",
        "status": "3D_ANCHORS_EXTRACTED_2D_CORRESPONDENCE_BLOCKED",
        "source_model": {
            "file": glb_path.name,
            "bytes": glb_path.stat().st_size,
            "sha256": model_hash,
            "glb_version": document["asset"].get("version"),
            "baseline": document.get("asset", {}).get("extras", {}).get("NEMA_baseline", "unknown"),
        },
        "coordinate_frame": {
            "space": "glTF scene world after node hierarchy and skinning",
            "units": "meters",
            "up_axis": "+Y",
            "character_left_axis": "+X",
            "character_forward_axis": "+Z",
            "origin": "GLB scene origin; no per-view recentering or rescaling",
        },
        "reference_status": {
            "status": "BLOCKED_MISSING_APPROVED_FULL_BODY_VIEWS_AND_CAMERA_CALIBRATION",
            "required_views": ["front", "left_profile", "right_profile", "left_three_quarter", "right_three_quarter", "back"],
            "pixel_coordinates_written": False,
            "do_not_infer_2d_coordinates": True,
        },
        "support_plane": {
            "node_name": pedestal_node_name,
            "top_y_m": round(support_plane_y, 7) if support_plane_y is not None else None,
            "contact_offsets": support_offsets,
            "status": "STATIC_GEOMETRY_DIAGNOSTIC_ONLY_NOT_DYNAMIC_CONTACT_CERTIFICATION",
        },
        "contact_relations": contact_relations,
        "summary": {
            "anchor_count": len(anchors),
            "groups": sorted({a["group"] for a in anchors}),
            "all_anchor_ids_unique": len({a["id"] for a in anchors}) == len(anchors),
            "2d_correspondence_count": 0,
        },
        "anchors": anchors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Source GLB")
    parser.add_argument("--output", required=True, type=Path, help="Output anchor JSON")
    args = parser.parse_args()
    result = extract(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), **result["summary"], "source_sha256": result["source_model"]["sha256"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
