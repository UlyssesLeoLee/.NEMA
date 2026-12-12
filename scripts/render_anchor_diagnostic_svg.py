#!/usr/bin/env python3
"""Render an orthographic SVG diagnostic of extracted 3D anchors (not reference art)."""
from __future__ import annotations
import argparse, json
from pathlib import Path

COLORS = {
    "face": "#18a6b8", "upper_body": "#4263eb", "torso": "#3b82f6",
    "hands": "#f08c00", "hands.fingers": "#e8590c", "pelvis": "#845ef7",
    "pelvis.hips": "#9775fa", "legs": "#2f9e44", "feet": "#d97706",
    "feet.plantar": "#e67700", "feet.support": "#f59f00", "props.contact": "#c08b00",
}
CONNECTIONS = [
    ("neck.base", "torso.upper_chest"), ("torso.upper_chest", "torso.sternum_center"),
    ("torso.sternum_center", "torso.waist_center"), ("torso.waist_center", "pelvis.center"),
    ("pelvis.center", "pelvis.crotch_center"),
    ("shoulder.left.joint", "arm.left.elbow"), ("arm.left.elbow", "arm.left.wrist"), ("arm.left.wrist", "hand.left.palm_center"),
    ("shoulder.right.joint", "arm.right.elbow"), ("arm.right.elbow", "arm.right.wrist"), ("arm.right.wrist", "hand.right.palm_center"),
    ("pelvis.left_hip_joint", "leg.left.knee"), ("leg.left.knee", "leg.left.ankle"), ("leg.left.ankle", "foot.left.sole_center"), ("foot.left.sole_center", "foot.left.toe_tip_center"),
    ("pelvis.right_hip_joint", "leg.right.knee"), ("leg.right.knee", "leg.right.ankle"), ("leg.right.ankle", "foot.right.sole_center"), ("foot.right.sole_center", "foot.right.toe_tip_center"),
    ("hand.left.palm_center", "hand.left.thumb_base"), ("hand.left.thumb_base", "hand.left.thumb_tip"),
    ("hand.left.palm_center", "hand.left.index_base"), ("hand.left.index_base", "hand.left.index_tip"),
    ("hand.right.palm_center", "hand.right.thumb_base"), ("hand.right.thumb_base", "hand.right.thumb_tip"),
    ("hand.right.palm_center", "hand.right.index_base"), ("hand.right.index_base", "hand.right.index_tip"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    doc = json.loads(args.input.read_text(encoding="utf-8"))
    anchors = {a["id"]: a for a in doc["anchors"]}
    width, height = 1500, 650
    panels = [
        ("FRONT", 30, 60, 460, 520, lambda p: (-p[0], p[1]), "character-left +X / up +Y"),
        ("SIDE", 520, 60, 460, 520, lambda p: (p[2], p[1]), "forward +Z / up +Y"),
        ("TOP", 1010, 60, 460, 520, lambda p: (-p[0], p[2]), "character-left +X / forward +Z"),
    ]
    labels = {
        "eye.left.iris_pupil_center": "Eye L", "eye.right.iris_pupil_center": "Eye R",
        "hand.left.palm_center": "Palm L", "hand.right.palm_center": "Palm R",
        "pelvis.center": "Pelvis", "pelvis.crotch_center": "Crotch",
        "foot.left.sole_center": "Sole L", "foot.right.sole_center": "Sole R",
        "prop.gold_sphere.center": "Sphere",
    }
    label_offsets = {
        "eye.left.iris_pupil_center": (8, -13), "eye.right.iris_pupil_center": (8, 13),
        "hand.left.palm_center": (9, 14), "hand.right.palm_center": (9, -13),
        "pelvis.center": (9, -12), "pelvis.crotch_center": (9, 13),
        "foot.left.sole_center": (9, -12), "foot.right.sole_center": (9, 13),
        "prop.gold_sphere.center": (9, -13),
    }
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#0b1020"/>',
        '<text x="30" y="32" fill="#f8fafc" font-family="Arial" font-size="22" font-weight="700">ARIADNE · V880 3D BODY ANCHOR MAP</text>',
        '<text x="30" y="52" fill="#94a3b8" font-family="Arial" font-size="12">Orthographic GLB anchor projection only — NOT aligned to original 2D artwork.</text>',
    ]
    for title, x, y, w, h, project, subtitle in panels:
        coords = [project(a["world_position_m"]) for a in anchors.values()]
        xs, ys = [p[0] for p in coords], [p[1] for p in coords]
        xmin, xmax = min(xs) - .08, max(xs) + .08
        ymin, ymax = min(ys) - .08, max(ys) + .08
        scale = min(w / (xmax - xmin), h / (ymax - ymin))
        cx, cy, mx, my = x + w / 2, y + h / 2, (xmin + xmax) / 2, (ymin + ymax) / 2

        def screen(point):
            q = project(point)
            return cx + (q[0] - mx) * scale, cy - (q[1] - my) * scale

        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#111a2e" stroke="#334155"/>')
        parts.append(f'<text x="{x+16}" y="{y+25}" fill="#f8fafc" font-family="Arial" font-size="16" font-weight="700">{title}</text>')
        parts.append(f'<text x="{x+16}" y="{y+44}" fill="#94a3b8" font-family="Arial" font-size="10">{subtitle}</text>')
        ox, oy = screen([0, 0, 0])
        parts.append(f'<line x1="{x+10}" y1="{oy:.1f}" x2="{x+w-10}" y2="{oy:.1f}" stroke="#334155" stroke-dasharray="4 5"/>')
        parts.append(f'<line x1="{ox:.1f}" y1="{y+55}" x2="{ox:.1f}" y2="{y+h-10}" stroke="#334155" stroke-dasharray="4 5"/>')
        for anchor_a, anchor_b in CONNECTIONS:
            if anchor_a in anchors and anchor_b in anchors:
                ax, ay = screen(anchors[anchor_a]["world_position_m"])
                bx, by = screen(anchors[anchor_b]["world_position_m"])
                parts.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="#64748b" stroke-width="1.4" opacity="0.75"/>')
        for anchor_id, anchor in anchors.items():
            px, py = screen(anchor["world_position_m"])
            group = anchor["group"]
            color = next((v for k, v in COLORS.items() if group == k or group.startswith(k + ".")), "#cbd5e1")
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{5 if anchor_id in labels else 3}" fill="{color}" stroke="#020617" stroke-width="1"/>')
            if anchor_id in labels and title != "TOP":
                dx, dy = label_offsets[anchor_id]
                parts.append(f'<text x="{px+dx:.1f}" y="{py+dy:.1f}" fill="#e2e8f0" font-family="Arial" font-size="10">{labels[anchor_id]}</text>')
    legend = [("face", "#18a6b8"), ("torso / shoulders", "#4263eb"), ("hands / fingers", "#f08c00"),
              ("pelvis", "#845ef7"), ("legs", "#2f9e44"), ("feet / support", "#e67700"), ("sphere", "#c08b00")]
    for i, (label, color) in enumerate(legend):
        xx = 35 + i * 205
        parts.append(f'<circle cx="{xx}" cy="615" r="5" fill="{color}"/><text x="{xx+10}" y="619" fill="#cbd5e1" font-family="Arial" font-size="11">{label}</text>')
    parts.append(f'<text x="1465" y="640" text-anchor="end" fill="#64748b" font-family="Arial" font-size="10">{len(anchors)} anchors · 2D reference correspondence blocked</text>')
    parts.append("</svg>")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} ({len(anchors)} anchors)")


if __name__ == "__main__":
    main()
