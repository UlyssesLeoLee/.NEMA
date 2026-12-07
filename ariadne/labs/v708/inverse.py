import math, json, os
from pathlib import Path
import numpy as np
import cv2
import mitsuba as mi
import drjit as dr
mi.set_variant("llvm_ad_rgb")
out=Path("sculpt-evidence")
train_count=4
def sensor(a):
    a=math.radians(a)
    return mi.load_dict(dict(type="perspective",fov=36,to_world=mi.ScalarTransform4f().look_at(origin=[4.5*math.sin(a),-4.5*math.cos(a),0.15],target=[0,0,0],up=[0,0,1]),film=dict(type="hdrfilm",width=128,height=128,pixel_format="rgb",sample_border=True,rfilter=dict(type="box")),sampler=dict(type="independent",sample_count=8)))
sensors=[sensor(a) for a in (0,60,120,240,30,300)]
def scene(name):
    return mi.load_dict({"type":"scene","integrator":{"type":"direct_projective","sppi":0},"emitter":{"type":"constant","radiance":{"type":"rgb","value":[.25,.25,.25]}},"key":{"type":"point","position":[2,-4,4],"intensity":{"type":"rgb","value":[35.,35.,35.]}},"fill":{"type":"point","position":[-3,-2,1],"intensity":{"type":"rgb","value":[12.,12.,12.]}},"shape":{"type":"ply","filename":str(out/name),"bsdf":{"type":"diffuse","reflectance":{"type":"rgb","value":[.32,.25,.19]}}}})
src=scene("source.ply"); tgt=scene("target.ply")
p=mi.traverse(src)
initial=np.array(p["shape.vertex_positions"]).reshape(-1,3).copy()
faces=np.array(p["shape.faces"]).reshape(-1,3).astype(int)
# Only reference images (not target vertices) enter optimizer.
refs=[mi.render(tgt,sensor=s,spp=96,seed=9) for s in sensors]
def render_eval(prefix):
    vals=[]
    for i,s in enumerate(sensors):
        img=mi.render(src,sensor=s,spp=128,seed=9)
        a=np.asarray(img); b=np.asarray(refs[i])
        vals.append(float(np.mean(np.abs(a-b))))
        mi.util.write_bitmap(str(out/f"{prefix}_{i}.png"),img)
        if prefix=="before": mi.util.write_bitmap(str(out/f"target_{i}.png"),refs[i])
    return vals
before=render_eval("before")
ls=mi.ad.LargeSteps(p["shape.vertex_positions"],p["shape.faces"],25)
opt=mi.ad.Adam(lr=.025,uniform=True)
opt["u"]=ls.to_differential(p["shape.vertex_positions"])
log=[]
for it in range(30):
    losses=[]
    for i in range(train_count):
        p["shape.vertex_positions"]=ls.from_differential(opt["u"]); p.update()
        image=mi.render(src,p,sensor=sensors[i],spp=16,seed=it+100+i)
        loss=dr.mean(dr.abs(image-refs[i]).array)
        loss_value=float(dr.detach(loss)[0])
        assert math.isfinite(loss_value), "Non-finite differentiable loss"
        dr.backward(loss)
        opt.step()
        losses.append(loss_value)
    assert np.isfinite(losses).all()
    log.append({"round":it+1,"training_losses":losses})
    (out/"progress.json").write_text(json.dumps(log,indent=2))
p["shape.vertex_positions"]=ls.from_differential(opt["u"]); p.update()
final=np.array(p["shape.vertex_positions"]).reshape(-1,3)
after=render_eval("after")
def normals(v):
    t=v[faces]
    return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
n0=normals(initial); n1=normals(final)
flip=int(np.sum(np.sum(n0*n1,axis=1)<=0))
degenerate=int(np.sum(np.linalg.norm(n1,axis=1)<1e-9))
assert np.isfinite(final).all()
# Ground truth evaluation begins here; no target coordinates used in updates.
truth=np.array(mi.traverse(tgt)["shape.vertex_positions"]).reshape(-1,3)
rms=lambda a:float(np.sqrt(np.mean(np.sum((a-truth)**2,axis=1))))
geom_before=rms(initial); geom_after=rms(final)
roi=np.linalg.norm(truth-initial,axis=1)>0.005
assert roi.sum()>20,"Insufficient morph support"
roi_rms=lambda a:float(np.sqrt(np.mean(np.sum((a[roi]-truth[roi])**2,axis=1))))
roi_before=roi_rms(initial); roi_after=roi_rms(final)
with (out/"optimized.ply").open("w") as h:
    h.write(f"ply\nformat ascii 1.0\nelement vertex {len(final)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(faces)}\nproperty list uchar int vertex_indices\nend_header\n")
    for v in final: h.write("%.9g %.9g %.9g\n"%tuple(v))
    for f in faces: h.write("3 %d %d %d\n"%tuple(f))
cv=[]
for i in range(len(sensors)):
    target=cv2.imread(str(out/f"target_{i}.png"))
    assert target is not None
    te=cv2.Canny(target,50,150)>0
    row={}
    for label in ("before","after"):
        img=cv2.imread(str(out/f"{label}_{i}.png"))
        edge=cv2.Canny(img,50,150)>0
        row[label]=float(np.logical_and(te,edge).sum()/max(1,np.logical_or(te,edge).sum()))
    cv.append(row)
passed=all(a<=b*.95 for a,b in zip(after,before)) and geom_after<geom_before*.95 and roi_after<roi_before*.95 and flip==0 and degenerate==0
audit=dict(scope="MAKEHUMAN_HEAD_MORPH_FIXTURE_ONLY",variant=mi.variant(),rounds=len(log),training_views=train_count,heldout_views=len(sensors)-train_count,roi_vertices=int(roi.sum()),roi_rms_before=roi_before,roi_rms_after=roi_after,before_mae=before,after_mae=after,vertex_rms_before=geom_before,vertex_rms_after=geom_after,normal_reversal_proxy=flip,degenerate_faces=degenerate,opencv_edge_iou=cv,capability_pass=bool(passed),release_allowed=False,ariadne_react_credit=0)
(out/"inverse-audit.json").write_text(json.dumps(audit,indent=2))
print(json.dumps(audit))
