#!/usr/bin/env python3
"""Validate the one active Ariadne authority; never execute historical YAML."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = "model/authority/Ariadne_Active.yaml"
REGISTRY = "model/authority/registry.json"

class IntegrityError(ValueError):
    pass

class StrictLoader(yaml.SafeLoader):
    pass

def unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            raise IntegrityError("Implicit YAML inheritance is forbidden")
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise IntegrityError(f"Duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result

StrictLoader.add_constructor("tag:yaml.org,2002:map", unique_mapping)

def require(condition, message):
    if not condition:
        raise IntegrityError(message)

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def blob_digest(path):
    data = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def load_active(root=ROOT, requested=ACTIVE):
    root = Path(root)
    reg = json.loads((root / REGISTRY).read_text(encoding="utf-8"))
    require(reg["active"] == ACTIVE and requested == ACTIVE, "Only the canonical active contract is executable")
    path = root / ACTIVE
    require(digest(path) == reg["active_sha256"], "Active authority SHA-256 mismatch")
    actual = {p.relative_to(root).as_posix() for p in (root / "model").rglob("*")
              if p.is_file() and p.suffix.lower() in {".yaml", ".yml"}}
    historical = reg["historical_yaml_git_blobs"]
    require(actual == set(historical) | {ACTIVE}, "Unregistered or missing model YAML")
    for name, sha in historical.items():
        require(blob_digest(root / name) == sha, f"Historical record changed: {name}")
    c = yaml.load(path.read_text(encoding="utf-8"), Loader=StrictLoader)
    require(c["version"] == reg["active_version"], "Version mismatch")
    require(c["authority"]["single_active_contract"] is True, "Competing authority")
    b = c["baseline"]
    require(re.fullmatch(r"[0-9a-f]{64}", b["sha256"]) is not None and b["bytes"] > 12, "Invalid source identity")
    require(b["no_silent_fallback"] is True and b["preserve_checkpoints"] is True, "Source policy weakened")
    d = c["development"]
    require({"chest", "pose"} <= set(d["independent_tracks"]), "Independent tracks missing")
    p = d["working_candidate_permissions"]
    for key in ("replace_defective_topology", "replace_defective_skin_weights", "replace_defective_morphs",
                "remap_uv_and_attributes", "preserve_original_files", "global_release_gate_does_not_block_local_experiment"):
        require(p[key] is True, f"Scope permission lost: {key}")
    g = c["react_controller"]
    require(g["cross_version_lock"] is True and g["forbid_reset_by_version_change"] is True
            and g["unresolved_diagnostic_consumes_budget"] is False, "Persistent scope policy weakened")
    require(c["acceptance"]["no_proxy_substitution"] is True, "Proxy acceptance forbidden")
    require(c["current_execution_evidence"]["release"] == "BLOCKED", "Diagnostic cannot become release by YAML alone")
    return c

def verify_model(model, baseline):
    model = Path(model)
    require(model.is_file(), "Exact active baseline unavailable; no fallback")
    require(model.stat().st_size == baseline["bytes"], "Source byte count mismatch")
    require(digest(model) == baseline["sha256"], "Source SHA-256 mismatch")
    with model.open("rb") as stream:
        magic, version, length = struct.unpack("<4sII", stream.read(12))
    require(magic == b"glTF" and version == 2 and length == model.stat().st_size, "Invalid GLB container header")
    return {"source_sha256": baseline["sha256"], "header": "VALID", "release": "BLOCKED"}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--contract", default=ACTIVE)
    ap.add_argument("--model", type=Path, help="Optional local exact baseline GLB; checks bytes/header only")
    args = ap.parse_args()
    c = load_active(requested=args.contract)
    out = {"policy": "VALID", "version": c["version"], "baseline": c["baseline"]["file"],
           "baseline_sha256": c["baseline"]["sha256"], "geometry_validation": "NOT_RUN", "release": "BLOCKED"}
    if args.model is not None:
        out["model_preflight"] = verify_model(args.model, c["baseline"])
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
