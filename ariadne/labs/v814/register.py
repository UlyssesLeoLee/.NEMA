"""Register exact reference marks to actual native baseline; no old-reference fallback."""
import argparse, hashlib, json
from pathlib import Path
import cv2
import numpy as np
def sha(p): 
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def register(reference,baseline,marks,target_manifest):
    t=json.loads(Path(target_manifest).read_text());m=json.loads(Path(marks).read_text())
    if sha(reference)!=t["reference_sha256"] or sha(baseline)!=m["baseline_sha256"]:raise ValueError("reference/baseline hash mismatch")
    a=cv2.imread(str(reference));b=cv2.imread(str(baseline))
    if a is None or b is None or a.shape[:2]!=(t["height"],t["width"]) or b.shape[:2]!=(800,800):raise ValueError("invalid image dimensions")
    names=t["anchors"]
    if set(m["points"])!=set(t["points"]):raise ValueError("source landmarks must have same semantic labels")
    for k,v in m["points"].items():
        if len(v)!=2 or not np.isfinite(v).all() or not all(0<=q<800 for q in v):raise ValueError("invalid source point: "+k)
    q=np.array([t["points"][k] for k in names],np.float64);p=np.array([m["points"][k] for k in names],np.float64)
    if np.linalg.norm(q[1]-q[0])<30 or np.linalg.norm(p[1]-p[0])<40:raise ValueError("insufficient native resolution")
    M,_=cv2.estimateAffinePartial2D(q,p,method=cv2.LMEDS)
    if M is None or not np.isfinite(M).all():raise ValueError("registration failure")
    rows=[]
    for name,pt in t["points"].items():
        src=m["points"][name];dst=(M[:,:2]@np.array(pt)+M[:,2]).tolist()
        rows.append(dict(label=name,source=src,target=dst,weight=0.35 if name.startswith("jaw.") else 1.0,anchor=name in names))
    return dict(view="portrait_000",width=800,height=800,center=[0,-.045,1.705],ortho_width=.4,reference_sha256=sha(reference),baseline_sha256=sha(baseline),points=rows,scope="coarse 2D manual correspondence; no independent fine facial proof")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ["reference","baseline","marks","target_manifest","output"]:p.add_argument(n)
    a=p.parse_args();Path(a.output).write_text(json.dumps(register(a.reference,a.baseline,a.marks,a.target_manifest),indent=2))
