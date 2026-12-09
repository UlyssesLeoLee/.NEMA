"""Stage the exact V812 donor and approved three-view reference for native V814.
No network access or publication. A release upload is a separate explicit decision.
Python >=3.11. Usage: python stage_input.py source.glb reference.png output.zip
Refinement optionally adds --baseline and --marks from actual native baseline.
"""
import argparse, hashlib, json, os, zipfile
from pathlib import Path
SOURCE = "6b0cc3ed76f96f2104233ede6bd08a15b265b1ee56bae8b7e7414fe503aac090"
REFERENCE = "315fd3333339d620fa9a6946bfcef1747ee79747424adab7bb5b674ff5eeb26f"
def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def main():
    a=argparse.ArgumentParser()
    for name in ("source","reference","output"):
        a.add_argument(name,type=Path)
    a.add_argument("--baseline",type=Path);a.add_argument("--marks",type=Path)
    x=a.parse_args()
    if sha(x.source)!=SOURCE or sha(x.reference)!=REFERENCE:
        raise SystemExit("Exact donor or reference hash mismatch")
    if bool(x.baseline)!=bool(x.marks):
        raise SystemExit("Provide baseline and marks together")
    if x.baseline:
        marks=json.loads(x.marks.read_text(encoding="utf-8"))
        if marks.get("baseline_sha256")!=sha(x.baseline):
            raise SystemExit("Native baseline hash mismatch")
    items=[(x.source,"source.glb"),(x.reference,"reference.png")]
    if x.baseline:items += [(x.baseline,"baseline.png"),(x.marks,"marks.json")]
    if x.output.exists():raise SystemExit("Refusing to overwrite existing ZIP")
    if any(x.output.resolve()==p.resolve() for p,_ in items):raise SystemExit("Input/output collision")
    tmp=x.output.with_name(x.output.name+".tmp")
    try:
        with zipfile.ZipFile(tmp,"x",zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for p,n in items:z.write(p,n)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:raise RuntimeError("ZIP CRC verification failed")
            for p,n in items:
                with z.open(n) as f:
                    if hashlib.file_digest(f,"sha256").hexdigest()!=sha(p):raise RuntimeError("ZIP content verification failed")
        os.replace(tmp,x.output)
    finally:
        if tmp.exists():tmp.unlink()
    print(json.dumps({"status":"EXACT_INPUT_STAGED_NOT_UPLOADED","bytes":x.output.stat().st_size,"sha256":sha(x.output),"production_run":False}))
if __name__=="__main__":main()
