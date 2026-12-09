"""Resolve only explicitly authorized, SHA-pinned assets. Never execute archive metadata."""
import hashlib, json, os, shutil, subprocess, tempfile, zipfile
from pathlib import Path
import yaml
base=Path("ariadne/labs/v808")
cfg=yaml.safe_load((base/"contract.yaml").read_text())
Path("evidence").mkdir(exist_ok=True); Path("input").mkdir(exist_ok=True)
report={"status":"IN_PROGRESS","assets":{},"release_allowed":False}
def record():
    Path("evidence/preflight.json").write_text(json.dumps(report,indent=2))
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def extract_member(archive, filename, destination, depth=0):
    if depth>1:return False
    with zipfile.ZipFile(archive) as z:
        direct=[x for x in z.infolist() if not x.is_dir() and Path(x.filename).name==filename]
        if len(direct)>1:raise ValueError("Ambiguous asset filename")
        if direct:
            if direct[0].file_size>1_500_000_000:raise ValueError("Oversized asset")
            with z.open(direct[0]) as f,destination.open("wb") as out:shutil.copyfileobj(f,out,8*1024*1024)
            return True
        nested=[x for x in z.infolist() if not x.is_dir() and x.filename.lower().endswith(".zip")]
        if depth==0 and len(nested)==1 and nested[0].file_size<1_500_000_000:
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/"nested.zip"
                with z.open(nested[0]) as f,p.open("wb") as out:shutil.copyfileobj(f,out,8*1024*1024)
                return extract_member(p,filename,destination,depth+1)
    return False
def resolve(kind,dst):
    spec=cfg["inputs"][kind]
    filename=spec["filename"]
    local=(base/filename) if kind=="recipe" else Path("ariadne/assets")/filename
    aid=os.environ.get(kind.upper()+"_ARTIFACT_ID","").strip()
    url=os.environ.get(kind.upper()+"_URL","").strip()
    if local.is_file():
        shutil.copyfile(local,dst); mode="repository"
    else:
        if not aid and not url:raise RuntimeError("BLOCKED_"+kind.upper()+"_NOT_CONFIGURED")
        if aid and url:raise ValueError("Choose one asset source per kind")
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"download"
            if aid:
                if not aid.isdecimal():raise ValueError("Invalid artifact ID")
                repo=os.environ["GITHUB_REPOSITORY"]
                with p.open("wb") as out:
                    subprocess.run(["gh","api",f"repos/{repo}/actions/artifacts/{aid}/zip"],stdout=out,check=True)
                mode="authorized_actions_artifact"
            else:
                if not url.startswith("https://"):raise ValueError("HTTPS required")
                subprocess.run(["curl","--proto","=https","--proto-redir","=https","-fLsS","--retry","3","--max-time","900",url,"-o",str(p)],check=True)
                mode="authorized_https"
            if zipfile.is_zipfile(p):
                if not extract_member(p,filename,dst):raise RuntimeError("Exact member missing")
            else:shutil.copyfile(p,dst)
    actual=digest(dst)
    if actual!=spec["sha256"]:raise RuntimeError("HASH_MISMATCH_"+kind.upper())
    if "bytes" in spec and dst.stat().st_size!=spec["bytes"]:raise RuntimeError("SIZE_MISMATCH_"+kind.upper())
    report["assets"][kind]={"sha256":actual,"bytes":dst.stat().st_size,"mode":mode};record()
try:
    assert cfg["state"]["final_release_allowed"] is False
    resolve("source",Path("input/source.glb"))
    resolve("recipe",Path("input/V808_rebuild_groom.py"))
    report["status"]="EXACT_SOURCE_AND_RECIPE_VERIFIED"
except Exception as e:
    report["status"]="BLOCKED_OR_INVALID_INPUT"
    report["reason"]=str(e) if not isinstance(e,subprocess.CalledProcessError) else "Authorized download failed"
    record(); raise SystemExit(1)
record()
