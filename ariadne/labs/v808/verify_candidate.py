"""Require a real complete candidate and changed geometry; verify retained animation/skin counts."""
import json, struct, hashlib, mmap
from pathlib import Path
import yaml
cfg=yaml.safe_load(Path("ariadne/labs/v808/contract.yaml").read_text())
def read(p):
    with p.open("rb") as f:
        h=struct.unpack("<4sII",f.read(12)); assert h==(b"glTF",2,p.stat().st_size)
        n,t=struct.unpack("<I4s",f.read(8));assert t==b"JSON";d=json.loads(f.read(n))
        n,t=struct.unpack("<I4s",f.read(8));assert t==b"BIN"+bytes([0])
        offset=f.tell();assert offset+n==p.stat().st_size
        assert all(v.get("byteOffset",0)+v["byteLength"]<=n for v in d["bufferViews"])
    with p.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    return d,digest,offset
s=Path("input/source.glb");p=Path("build/Ariadne_V808_Coherent_Groom_NOT_FINAL.glb")
a,sh,so=read(s);b,ch,co=read(p)
report=json.loads(Path("build/groom_build.json").read_text())
assert sh==cfg["inputs"]["source"]["sha256"] and ch!=sh and ch==report["output_sha256"]
assert report["source_sha256"]==sh and report["output_bytes"]==p.stat().st_size
assert report["guides"]==84 and report["fibers"]==19080 and report["new_bones"]==0
assert report["release_allowed"] is False and report["dynamic_collision_certified"] is False
assert len(a["skins"])==len(b["skins"]) and len(a.get("animations",[]))==len(b.get("animations",[]))
assert a["materials"]==b["materials"]
def digest_accessors(p,d,offset,ids):
    result=[]
    with p.open("rb") as f:
        mm=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
        for ai in ids:
            ac=d["accessors"][ai];v=d["bufferViews"][ac["bufferView"]]
            start=offset+v.get("byteOffset",0)
            result.append(hashlib.sha256(mm[start:start+v["byteLength"]]).hexdigest())
        mm.close()
    return result
new_meshes=[m for m in b["meshes"] if m.get("name","").startswith("V808 coherent ")]
assert len(new_meshes)==84
ids=[m["primitives"][0]["attributes"]["POSITION"] for m in new_meshes]
assert sum(b["accessors"][i]["count"] for i in ids)==report["new_vertices"]
hashes=digest_accessors(p,b,co,ids)
assert len(set(hashes))==84
report.update({"status":"CANDIDATE_GEOMETRY_VERIFIED_NOT_ART_APPROVED","native_render_verified":False,"active_meshes":len(b["meshes"]),"geometry_position_stream_sha256":hashes,"source_sha256":sh,"candidate_sha256":ch})
Path("evidence/candidate_validation.json").write_text(json.dumps(report,indent=2))
