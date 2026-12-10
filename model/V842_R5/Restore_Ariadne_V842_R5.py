from pathlib import Path
import hashlib,json,zipfile,os,sys
root=Path(__file__).resolve().parent
m=json.loads((root/"Ariadne_V842_R5_Transfer_Manifest.json").read_text(encoding="utf-8"))
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
for g in m["groups"]:
    if not any((root/p["zip"]).exists() for p in g["parts"]):continue
    dst=root/g["output"];tmp=dst.with_suffix(dst.suffix+".tmp")
    try:
        with tmp.open("wb") as out:
            for p in g["parts"]:
                zp=root/p["zip"]
                if zp.stat().st_size!=p["zip_bytes"] or sha(zp)!=p["zip_sha256"]:raise ValueError(zp.name)
                h=hashlib.sha256();n=0
                with zipfile.ZipFile(zp) as z,z.open(p["member"]) as f:
                    while b:=f.read(1024*1024):h.update(b);out.write(b);n+=len(b)
                if h.hexdigest()!=p["member_sha256"] or n!=p["member_bytes"]:raise ValueError(p["member"])
        if tmp.stat().st_size!=g["bytes"] or sha(tmp)!=g["sha256"]:raise ValueError(dst.name)
        os.replace(tmp,dst);print("Verified",dst.name,g["sha256"])
    except BaseException:
        tmp.unlink(missing_ok=True);raise
