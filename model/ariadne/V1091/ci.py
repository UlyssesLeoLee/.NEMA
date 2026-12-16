"""V1091 authenticated, fail-closed diagnostic rebuild. Never grants art approval."""
import argparse, hashlib, json, os, pathlib, re, shutil, stat, struct, subprocess, sys, zipfile
import yaml

ROOT = pathlib.Path(__file__).resolve().parent
C = yaml.safe_load((ROOT / "contract.yaml").read_text())
def require(test, message):
    if not test:
        raise RuntimeError(message)
def sha(p):
    with pathlib.Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def verify(p, expected, size=None):
    require(p.is_file(), "Expected file missing: " + p.name)
    require(size is None or p.stat().st_size == size, "Size mismatch: " + p.name)
    require(sha(p) == expected, "SHA256 mismatch: " + p.name)
def safe_extract(archive, root):
    root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for e in z.infolist():
            require((root / e.filename).resolve().is_relative_to(root.resolve()), "Unsafe archive member")
            require(not stat.S_ISLNK(e.external_attr >> 16), "Archive symlink prohibited")
        z.extractall(root)
def contract():
    require(C["version"] == "V1091_ORBITAL_BODICE_DIAGNOSTIC", "Wrong active contract")
    require(C["status"] == "DIAGNOSTIC_NOT_ART_ACCEPTED", "Invalid status")
    for h in [C["baseline"]["sha256"], C["baseline"]["recovery_base_sha256"], C["candidate"]["local_verified_sha256"], *C["bundles"].values()]:
        require(re.fullmatch("[0-9a-f]{64}", h) is not None, "Invalid hash")
    for k in ("no_silent_fallback", "no_cross_track_geometry_write", "static_face_over_legacy_visemes", "no_metric_substitution_for_art", "no_reducing_body_target_to_fit_old_bodice"):
        require(C["authority"][k] is True, "Missing authority gate: " + k)
    require(C["validation"]["release_approved"] is False, "Art release cannot be granted by CI")
    require(C["ci"]["missing_credentials"] == "fail_explicitly", "Credential gate missing")
    require(C["ci"]["source_or_candidate_upload_to_public_ci_artifacts"] is False, "Unexpected model exposure")
    print("CONTRACT_PASS — full rebuild and art acceptance not implied")
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract-only", action="store_true")
    ap.add_argument("--work", type=pathlib.Path, default=pathlib.Path("work-v1091"))
    ap.add_argument("--report", type=pathlib.Path, default=pathlib.Path("ci-report"))
    a = ap.parse_args()
    contract()
    if a.contract_only:
        return
    W = a.work.resolve()
    R = a.report.resolve()
    R.mkdir(parents=True, exist_ok=True)
    raw = os.environ.pop("ARIADNE_V1091_REBUILD_CONFIG", "")
    require(bool(raw), "SOURCE_ACCESS_BLOCKED: configure ARIADNE_V1091_REBUILD_CONFIG (read-only Drive service account and file IDs)")
    config = json.loads(raw)
    from google.oauth2.service_account import Credentials
    from google.auth.transport.requests import AuthorizedSession
    creds = Credentials.from_service_account_info(config["service_account"], scopes=["https://www.googleapis.com/auth/drive.readonly"])
    session = AuthorizedSession(creds)
    ids = config["files"]
    W.mkdir(parents=True, exist_ok=False)
    def download(key, dest):
        file_id = ids[key]
        require(re.fullmatch("[A-Za-z0-9_-]+", file_id) is not None, "Invalid Drive file ID")
        with session.get("https://www.googleapis.com/drive/v3/files/" + file_id, params={"alt":"media","supportsAllDrives":"true"}, stream=True, timeout=(30,180)) as r:
            require(r.status_code == 200, "Drive read failed for " + key + " (HTTP " + str(r.status_code) + ")")
            with dest.open("xb") as f:
                for chunk in r.iter_content(1024*1024):
                    f.write(chunk)
    for k in ("v1090","v1091"):
        p = W / (k + ".zip")
        download(k + "_bundle", p)
        verify(p, C["bundles"][k + "_sha256"])
        safe_extract(p, W / k)
    solver = W / "v1091"
    manifest_path = solver / "V1051_manifest.json"
    verify(manifest_path, C["bundles"]["v1051_manifest_sha256"])
    verify(solver / "reference_crop.png", C["bundles"]["reference_crop_sha256"])
    manifest = json.loads(manifest_path.read_text())
    archive = W / manifest["zip_name"]
    with archive.open("xb") as dest:
        for idx, part in enumerate(manifest["parts"], 1):
            name = part["name"]
            require(pathlib.Path(name).name == name, "Invalid part name")
            p = W / name
            download("v1051_part%03d" % idx, p)
            verify(p, part["sha256"], part["bytes"])
            with p.open("rb") as f:
                shutil.copyfileobj(f, dest)
            p.unlink()
    verify(archive, manifest["zip_sha256"])
    base = W / manifest["glb"]
    with zipfile.ZipFile(archive) as z, z.open(manifest["glb"]) as f, base.open("xb") as dest:
        shutil.copyfileobj(f, dest)
    verify(base, C["baseline"]["recovery_base_sha256"], manifest["glb_bytes"])
    # Authenticated archives are hash-verified before executing any bundled code.
    # Remove secret-bearing environment variables before starting the solver.
    env = {k:v for k,v in os.environ.items() if k in ("PATH","HOME","SYSTEMROOT","TMPDIR","LANG","LD_LIBRARY_PATH")}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONUNBUFFERED="1", PYTHONNOUSERSITE="1")
    def run(script, *args, cwd):
        subprocess.run([sys.executable, str(script), *map(str,args)], check=True, cwd=cwd, env=env)
    source = W / C["baseline"]["file"]
    run(W/"v1090"/"restore_exact.py", base, "--output", source, cwd=W/"v1090")
    verify(source, C["baseline"]["sha256"], C["baseline"]["bytes"])
    recovered = W / "local_candidate.glb"
    run(solver/"restore_exact.py", base, "--output", recovered, cwd=solver)
    verify(recovered, C["candidate"]["local_verified_sha256"], C["candidate"]["bytes"])
    run(solver/"refine.py", "--self-test", cwd=solver)
    out = W / "out"
    run(solver/"refine.py", "--input", source, "--output-dir", out, cwd=solver)
    run(solver/"verify_reference.py", "--input", source, "--output-dir", out, "--reference", solver/"reference_crop.png", cwd=solver)
    audit = json.loads((out/"V1091_audit.json").read_text())
    ref = json.loads((out/"V1091_reference_audit.json").read_text())
    candidate = out/C["candidate"]["file"]
    verify(candidate, audit["candidate_sha256"], audit["candidate_bytes"])
    require(audit["status"] == C["status"] and audit["source_sha256"] == C["baseline"]["sha256"], "Invalid audit identity")
    with candidate.open("rb") as f:
        magic, version, length = struct.unpack("<4sII", f.read(12))
        require(magic == b"glTF" and version == 2 and length == candidate.stat().st_size, "Invalid GLB")
        n, kind = struct.unpack("<II", f.read(8))
        require(kind == 0x4e4f534a, "Invalid JSON chunk")
        model = json.loads(f.read(n))
    body = model["meshes"][model["nodes"][235]["mesh"]]
    require(not any(p.get("targets") for p in body["primitives"]), "Legacy body morphs present")
    require(not body.get("weights") and not model["nodes"][235].get("weights"), "Legacy weights present")
    require(audit["body_morph_count"] == 0, "Morph audit mismatch")
    for key in ("face_geometry_delta_mm","hand_geometry_delta_mm"):
        require(audit[key] <= C["validation"]["face_hand_max_delta_mm"], "Cross-track geometry write: " + key)
    eye, torso = audit["eye"], audit["torso"]
    require(eye["changed_pixels"] > 0 and eye["mean_delta_L_star"] < 0 and eye["outside_mask_unchanged"] and not eye["geometry_changed"], "Orbital gate failed")
    require(eye["normal_AO_unchanged"], "Orbital shading layer interference")
    t = C["tracks"]["torso"]
    require(torso["integrated"] and torso["spline_solver_success"], "Torso not integrated")
    require(t["body_target_mm_min"] <= torso["independent_body_max_mm"] <= t["body_target_mm_max"], "Body target was silently reduced or changed")
    for key, bounds in [("body_strain",t["body_area_ratio"]),("garment_strain",t["garment_area_ratio"])]:
        s = torso[key]
        require(s["reversals"] == 0 and bounds[0] <= s["area_ratio"][0] <= s["area_ratio"][1] <= bounds[1], "Strain gate failed: " + key)
    require(torso["sample_count"] > 0 and torso["minimum_sample_gap_mm"] >= t["minimum_sample_gap_mm"], "Sampled clearance failed")
    require(torso["strict_body_cloth"] == torso["strict_body_self"] == 0, "Local strict collision gate failed")
    require(ref["reference_sha256"] == C["bundles"]["reference_crop_sha256"], "Reference mismatch")
    require(ref["neckline_rmse_after_px"] <= ref["neckline_rmse_before_px"] + 0.001, "Neckline regression")
    for name in ("V1091_eye_comparison.png","V1091_torso_comparison.png","V1091_reference_check.png"):
        require((out/name).stat().st_size > 0, "Missing actual render")
    # On this public repository, upload numerical diagnostics only; private input/output models stay private.
    for name in ("V1091_audit.json","V1091_reference_audit.json"):
        shutil.copyfile(out/name,R/name)
    status = {"full_rebuild":"PASS","synthetic_solver_tests":"PASS","local_archive_exact_recovery":"PASS","cloud_candidate_sha256":sha(candidate),"matches_local_candidate_bytes":sha(candidate)==C["candidate"]["local_verified_sha256"],"full_collision":"NOT_RUN","full_pbr":"NOT_RUN","calibrated_multiview":"NOT_RUN","art_acceptance":"PENDING","release_approved":False}
    (R/"ci_status.json").write_text(json.dumps(status,indent=2))
    print(json.dumps(status,indent=2))
if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never expose credentials, signed URLs, or raw response bodies.
        if isinstance(exc, RuntimeError):
            print("::error::" + str(exc), file=sys.stderr)
        else:
            print("::error::V1091 reconstruction failed (" + type(exc).__name__ + ")", file=sys.stderr)
        sys.exit(1)
