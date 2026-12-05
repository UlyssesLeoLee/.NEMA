"""V587 hash-bound structural readback. Numerical optimization remains in the delivered local solver."""
import json,struct,sys,hashlib
from pathlib import Path
import numpy as np
p=Path(sys.argv[1])
expected="29809724ef1bcf3015221a0c3e727767fe11b4a3202597bfb1ec96feb6e42bc1"
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()==expected, "Exact V587 required"
magic,ver,total=struct.unpack_from("<III",raw)
assert (magic,ver,total)==(0x46546c67,2,len(raw))
n,t=struct.unpack_from("<II",raw,12); assert t==0x4e4f534a
g=json.loads(raw[20:20+n]); off=20+n
bl,bt=struct.unpack_from("<II",raw,off); assert bt==0x004e4942 and off+8+bl==len(raw)
buf=memoryview(raw)[off+8:]
def acc(i):
    a=g["accessors"][i]; b=g["bufferViews"][a["bufferView"]]
    assert not a.get("sparse"), "unexpected sparse skin attribute"
    dt=np.dtype({5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}[a["componentType"]])
    k={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]]
    offset=b.get("byteOffset",0)+a.get("byteOffset",0); stride=b.get("byteStride",dt.itemsize*k)
    assert offset+(a["count"]-1)*stride+k*dt.itemsize<=len(buf)
    x=np.ndarray((a["count"],k),dt,buffer=buf,offset=offset,strides=(stride,dt.itemsize))
    if a.get("normalized") and dt.kind=="u": x=x.astype(float)/np.iinfo(dt).max
    return x
rows=[]
for i,m in enumerate(g["meshes"]):
    for j,pr in enumerate(m["primitives"]):
        at=pr["attributes"]
        if "WEIGHTS_0" not in at: continue
        w=acc(at["WEIGHTS_0"]); js=acc(at["JOINTS_0"])
        assert w.shape==js.shape and np.isfinite(w).all()
        assert (w>=0).all() and (js<len(g["skins"][0]["joints"])).all()
        err=float(np.max(np.abs(w.sum(1)-1)))
        assert err<=1e-6
        rows.append({"mesh":i,"primitive":j,"name":m.get("name"),"vertices":len(w),"max_weight_sum_error":err})
assert len(rows)==74 and sum(x["vertices"] for x in rows)==1409006
assert len(g["skins"][0]["joints"])==287 and len(g["animations"])==13
assert len(g["meshes"][1]["primitives"][0]["targets"])==43
result={"status":"EXACT_V587_STRUCTURAL_READBACK_PASS","sha256":expected,"joints":287,"animations":13,"body_morphs":43,"skinned_primitives":rows,"formal_react_credit":0,"release_allowed":False,"limitations":["Structural readback only; no anatomical or artistic certification."]}
Path(sys.argv[2]).write_text(json.dumps(result,indent=2))
print(result["status"])
