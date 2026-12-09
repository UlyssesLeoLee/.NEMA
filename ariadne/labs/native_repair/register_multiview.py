"""Use only native baseline marks and the locked triptych. Coarse geometry constraints, not fine identity."""
import sys,json,hashlib
from pathlib import Path
import cv2,numpy as np
REF_SHA="315fd3333339d620fa9a6946bfcef1747ee79747424adab7bb5b674ff5eeb26f"
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def register_view(target,source,anchors,az):
    labels=set(target)
    if set(source)!=labels:raise ValueError("semantic labels differ")
    for p in source.values():
        if len(p)!=2 or not np.isfinite(p).all() or min(p)<0 or max(p)>=800:raise ValueError("invalid source point")
    q=np.array([target[k] for k in anchors],float);p=np.array([source[k] for k in anchors],float)
    if len(q)<2 or np.linalg.norm(q[1]-q[0])<25:raise ValueError("insufficient target pixels")
    M,_=cv2.estimateAffinePartial2D(q,p,method=cv2.LMEDS)
    if M is None or not np.isfinite(M).all():raise ValueError("registration failed")
    scale=float(np.linalg.norm(M[:,0]));angle=float(np.degrees(np.arctan2(M[1,0],M[0,0])))
    error=np.linalg.norm(q@M[:,:2].T+M[:,2]-p,axis=1)
    if not 1<scale<9 or abs(angle)>20 or error.max()>15:raise ValueError("camera correspondence inconsistent")
    rows=[]
    for k,t in target.items():
        pt=np.array(source[k],float);dst=M[:,:2]@np.array(t,float)+M[:,2]
        rows.append(dict(label=k,source=pt.tolist(),target=dst.tolist(),anchor=k in anchors,weight=(.35 if k.startswith("jaw") or az else 1.)))
    return dict(azimuth=az,center=[0,-.07,1.68],width=800,height=800,ortho_scale=.4,scale=scale,rotation_deg=angle,anchor_max_error_px=float(error.max()),points=rows)
def main():
    reference,oldbase,nativebase,marks,target_path,out=map(Path,sys.argv[1:])
    assert sha(reference)==REF_SHA
    target=json.loads(target_path.read_text());m=json.loads(marks.read_text())
    a=cv2.imread(str(reference));assert a is not None and a.shape[:2]==(1086,1448)
    views=[]
    for key,az in [("front",0),("side",90)]:
        old=oldbase/(key+".png");native=nativebase/(key+".png")
        assert sha(old)==m["views"][key]["baseline_sha256"]
        x=cv2.imread(str(old));y=cv2.imread(str(native))
        assert x is not None and y is not None and x.shape==y.shape==(800,800,3)
        if np.mean(cv2.absdiff(x,y))>.5:raise RuntimeError("marks do not match regenerated native baseline")
        tv=target["views"][key];s=m["views"][key]["points"]
        v=register_view(tv["points"],s,tv["anchors"],az)
        v["baseline_sha256"]=sha(native);views.append(v)
    if not .7<=views[1]["scale"]/views[0]["scale"]<=1.3:raise ValueError("inconsistent front/side scale")
    out.write_text(json.dumps(dict(reference_sha256=REF_SHA,views=views,scope="coarse manual 2D correspondences; target depth and normal unknown"),indent=2))
if __name__=="__main__":main()
