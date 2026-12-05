# Independent CC0 anatomy fixture. Not the integrated Ariadne character.
import bpy, json, math, hashlib, os, sys
from pathlib import Path
from mathutils import Vector, Quaternion
import numpy as np
root=Path("source"); out=Path("evidence"); out.mkdir(exist_ok=True)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def gitsha(p):
    b=p.read_bytes(); return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
pins={"base.obj":"d26635e9326e3cca30778fd7b9c00062b03cce09","female.target":"9d1f0cbeedc9a6a51abe33f1ebb5fa7c5a7edbf1","default.mhskel":"b02cbecae00143856410d7561adf006d83bf9b3e","default_weights.mhw":"66185806afacf87749be8e5cf6dbf66496b2a6b0","LICENSE.ASSETS.md":"f3ede1fc3318f8d794e2cb51924186c62f02f71a"}
for f,h in pins.items(): assert gitsha(root/f)==h,(f,gitsha(root/f))
v=[]; faces=[]; group=""
for line in (root/"base.obj").read_text().splitlines():
    t=line.split()
    if not t: continue
    if t[0]=="v": v.append(list(map(float,t[1:4])))
    if t[0]=="g": group=t[1]
    if t[0]=="f" and group=="body": faces.append([int(s.split("/")[0])-1 for s in t[1:]])
v=np.array(v,dtype=np.float64); assert len(v)==19158 and len(faces)>10000
d=np.zeros_like(v)
for line in (root/"female.target").read_text().splitlines():
    t=line.split()
    if len(t)==4 and t[0].isdigit(): d[int(t[0])]=list(map(float,t[1:]))
assert np.count_nonzero(d)>10000
v+=d
# MakeHuman decimeters, Y-up, forward Z -> Blender meters, Z-up, forward -Y.
v=v[:,[0,2,1]]*.1; v[:,1]*=-1
ids=sorted(set(i for f in faces for i in f)); remap={i:j for j,i in enumerate(ids)}
v[:,2]-=v[ids,2].min()
spec=json.loads((root/"default.mhskel").read_text()); weights=json.loads((root/"default_weights.mhw").read_text())
assert spec["license"]=="CC0" and weights["license"]=="CC0"
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh=bpy.data.meshes.new("Independent_HM08_body_quads")
mesh.from_pydata(v[ids].tolist(),[],[[remap[i] for i in f] for f in faces]);mesh.update()
body=bpy.data.objects.new("CC0_Adult_Anatomy_Lab",mesh);bpy.context.collection.objects.link(body)
for p in mesh.polygons:p.use_smooth=True
mat=bpy.data.materials.new("Neutral_clay");mat.diffuse_color=(.58,.52,.45,1);body.data.materials.append(mat)
ad=bpy.data.armatures.new("Fresh_source_landmark_rig")
rig=bpy.data.objects.new("Fresh_source_landmark_rig",ad);bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
j={k:Vector(v[indices].mean(0)) for k,indices in spec["joints"].items()}
for name,s in spec["bones"].items():
    b=ad.edit_bones.new(name); b.head=j[s["head"]]; b.tail=j[s["tail"]]
    if b.length<1e-5: b.tail=b.head+Vector((0,0,.001))
    plane=spec.get("planes",{}).get(s.get("rotation_plane"))
    if plane and len(plane)==3 and all(k in j for k in plane):
        normal=(j[plane[1]]-j[plane[0]]).cross(j[plane[2]]-j[plane[0]])
        if normal.length>1e-6: b.align_roll(normal.normalized())
for name,s in spec["bones"].items():
    if s.get("parent"): ad.edit_bones[name].parent=ad.edit_bones[s["parent"]]
bpy.ops.object.mode_set(mode="OBJECT")
# Independent source weights are a baseline, not an optimized BBW result.
names=list(spec["bones"]); lookup={n:k for k,n in enumerate(names)}
W=np.zeros((len(ids),len(names)))
for n,entries in weights["weights"].items():
    if n in lookup:
        for i,w in entries:
            if i in remap: W[remap[i],lookup[n]]+=w
assert np.min(W)>=0
s=W.sum(1); assert (s>0).all(),int((s==0).sum())
W/=s[:,None]

# V605 independent comparison. No imported Ariadne legacy geometry, no artistic pass.
import struct, time
X=v[ids]; N=len(ids); K=len(names)
body.parent=rig
mod=body.modifiers.new("Armature_reference","ARMATURE"); mod.object=rig
def install(obj,weights):
    obj.vertex_groups.clear()
    for n in names: obj.vertex_groups.new(name=n)
    for i,row in enumerate(weights):
        for k in np.flatnonzero(row>1e-9): obj.vertex_groups[int(k)].add([i],float(row[k]),"REPLACE")
def cap(w,k):
    x=np.zeros_like(w); idx=np.argsort(w,axis=1)[:,-k:]; np.put_along_axis(x,idx,np.take_along_axis(w,idx,axis=1),axis=1)
    discarded=1-x.sum(1); x/=x.sum(1)[:,None]
    return x,discarded
W4,d4=cap(W,4); W8,d8=cap(W,8)
# A surface graph squared-Laplacian constrained refinement, not volumetric BBW.
edges=np.array([tuple(e.vertices) for e in mesh.edges],dtype=np.int32)
neighbors=[[] for _ in range(N)]
for a,b in edges:neighbors[a].append(b);neighbors[b].append(a)
M=max(map(len,neighbors)); nei=np.zeros((N,M),dtype=np.int32); mask=np.zeros((N,M),dtype=np.float64)
for i,ns in enumerate(neighbors):
    nei[i,:len(ns)]=ns;mask[i,:len(ns)]=1
degree=mask.sum(1)
def lap(a):
    z=a*degree[:,None]
    for k in range(M):z-=a[nei[:,k]]*mask[:,k,None]
    return z
def energy(a):return float(np.sum(lap(a)**2)+4*np.sum((a-W)**2))
# Keep original semantic joint supports and dominant rigid anchor rows; no new arbitrary cross-limb weights.
support=W>0; locked=W.max(1)>.995
def simplex_project(z):
    # exact row simplex projection onto the original nonzero support.
    z=np.where(support,z,-1e6);u=np.sort(z,axis=1)[:,::-1]; css=np.cumsum(u,axis=1)-1
    kk=np.arange(1,K+1)[None,:]; valid=u-css/kk>0
    rho=valid.sum(1)-1;theta=css[np.arange(N),rho]/(rho+1)
    result=np.maximum(z-theta[:,None],0);result[~support]=0;result[locked]=W[locked]
    return result
S=W.copy(); e0=energy(S); lr=1/(4*float(degree.max())**2+4)
for it in range(24):
    S=simplex_project(S-lr*(lap(lap(S))+4*(S-W)))
e1=energy(S)
# Native bone heat independently; retain explicit failure if the full mesh cannot be heated.
heat={"status":"NOT_RUN"}; H=None
hb=body.copy(); hb.data=body.data.copy(); bpy.context.collection.objects.link(hb); hb.parent=None
hb.modifiers.clear();hb.vertex_groups.clear()
try:
    bpy.ops.object.select_all(action="DESELECT");hb.select_set(True);rig.select_set(True);bpy.context.view_layer.objects.active=rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    H=np.zeros_like(W)
    for i,vert in enumerate(hb.data.vertices):
        for g in vert.groups:
            name=hb.vertex_groups[g.group].name
            if name in lookup:H[i,lookup[name]]=g.weight
    hs=H.sum(1);heat={"status":"COMPUTED","unweighted":int((hs<1e-9).sum()),"mean_new_support_mass":float(np.sum(H*~support,axis=1).mean())}
    if (hs<1e-9).any():H=None;heat["status"]="REJECT_UNWEIGHTED"
    else:H/=hs[:,None]
except Exception as e:heat={"status":"FAILED","error":str(e)};H=None
bpy.data.objects.remove(hb,do_unlink=True)
# Source rig geometry unchanged. Independently perturb each side, forearm twist, shoulder, wrist, and combined poses.
axis={}
for side in ["L","R"]:
    b=rig.pose.bones["lowerarm01."+side].bone
    direction=(b.tail_local-b.head_local).normalized()
    axis[side]=b.matrix_local.to_3x3().inverted()@direction.cross(Vector((0,-1,0))).normalized()
for pb in rig.pose.bones:pb.rotation_mode="QUATERNION"
def clearpose():
    for pb in rig.pose.bones:pb.rotation_quaternion=Quaternion()
def pose(side,flex,twist,shoulder,wrist):
    clearpose()
    sides=["L","R"] if side=="B" else [side]
    for s in sides:
        rig.pose.bones["lowerarm01."+s].rotation_quaternion=Quaternion(axis[s],math.radians(flex))
        rig.pose.bones["lowerarm02."+s].rotation_quaternion=Quaternion((0,1,0),math.radians(twist*(1 if s=="L" else -1)))
        rig.pose.bones["upperarm01."+s].rotation_quaternion=Quaternion((1,0,0),math.radians(shoulder))
        rig.pose.bones["wrist."+s].rotation_quaternion=Quaternion((1,0,0),math.radians(wrist))
    bpy.context.view_layer.update()
def evaluated():
    bpy.context.view_layer.update();ob=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m=ob.to_mesh();arr=np.array([tuple(x.co) for x in m.vertices]);ob.to_mesh_clear();return arr
mesh.calc_loop_triangles();tris=np.array([tuple(t.vertices) for t in mesh.loop_triangles])
def areas(P):
    return np.linalg.norm(np.cross(P[tris[:,1]]-P[tris[:,0]],P[tris[:,2]]-P[tris[:,0]]),axis=1)*.5
basearea=areas(X);baselen=np.linalg.norm(X[edges[:,0]]-X[edges[:,1]],axis=1)
validedge=baselen>1e-7;validtri=basearea>1e-10
regions={}
for side in ["L","R"]:
    arm=[lookup[n] for n in names if n.endswith("."+side) and n.startswith(("upperarm","lowerarm","wrist","shoulder","clavicle"))]
    elbow=[lookup[n] for n in names if n.endswith("."+side) and n.startswith(("upperarm02","lowerarm01","lowerarm02"))]
    for reg,idx in [("arm_"+side,arm),("elbow_"+side,elbow)]:
        select=W[:,idx].sum(1)>.15
        regions[reg]=(select[edges].any(1)&validedge,select[tris].any(1)&validtri)
def metrics(P):
    es=np.abs(np.log(np.maximum(np.linalg.norm(P[edges[:,0]]-P[edges[:,1]],axis=1),1e-12)/np.maximum(baselen,1e-12)))
    a=areas(P)/np.maximum(basearea,1e-20)
    result={}
    for reg,(em,tm) in regions.items():
        result[reg]={"edge_p99":float(np.quantile(es[em],.99)),"area_p01":float(np.quantile(a[tm],.01)),"collapse_lt_005":int((a[tm]<.05).sum())}
    return result
states=[]
for side in ["L","R"]:
    for f in [0,30,45,60,90,110,135]:states.append((side,f,0,0,0))
    for t in [-60,60]:states.extend([(side,45,t,0,0),(side,90,t,15,15)])
    states.extend([(side,70,30,-20,-20),(side,120,-30,25,20)])
states.extend([("B",45,0,0,0),("B",90,30,10,15),("B",135,-30,0,0)])

# Compare localized, semantic-filtered bone heat against the full source baseline.
assert H is not None
def arm_heat(blend):
    out=W.copy()
    for side in ["L","R"]:
        names_allowed=[n for n in names if n.endswith("."+side) and n.startswith(("clavicle","shoulder","upperarm","lowerarm","wrist"))]
        idx=[lookup[n] for n in names_allowed]
        arm=W[:,idx].sum(1)
        allow=support.copy();allow[:,idx]=True
        # Only use new influences on the same arm; no new finger, face or opposite-arm supports.
        hp=H*allow; total=hp.sum(1)
        valid=(arm>.05)&(total>1e-9)
        t=np.clip((arm-.05)/.75,0,1);t=t*t*(3-2*t)*blend
        out[valid]=W[valid]*(1-t[valid,None])+hp[valid]/total[valid,None]*t[valid,None]
    out/=out.sum(1)[:,None]
    return out
heldout=[(s,f,t,sh,wr) for s in ["L","R"] for f,t,sh,wr in [(22,20,0,10),(52,-40,12,-12),(77,50,-15,25),(102,-20,20,10),(127,15,-10,-10)]]
test=states+heldout
candidates={"source_full":W,"guarded_heat_025":arm_heat(.25),"guarded_heat_05":arm_heat(.5),"guarded_heat_075":arm_heat(.75),"guarded_heat_1":arm_heat(1)}
scores={}; allrows=[]
for name,w in candidates.items():
    install(body,w);mod.use_deform_preserve_volume=True
    rows=[]
    for st in test:
        pose(*st);P=evaluated();a=areas(P)/np.maximum(basearea,1e-20)
        row={"pose":list(st),"all_body_collapse":int(((a<.05)&validtri).sum()),"region":metrics(P)}
        rows.append(row);allrows.append({"candidate":name,**row})
    scores[name]={"total_collapse_events":sum(z["all_body_collapse"] for z in rows),"worst_pose_collapse":max(z["all_body_collapse"] for z in rows),"worst_elbow_p99":max(max(z["region"]["elbow_L"]["edge_p99"],z["region"]["elbow_R"]["edge_p99"]) for z in rows),"holdout_collapse_events":sum(z["all_body_collapse"] for z in rows[len(states):]),"new_support_weight_mass_mean":float(np.sum(w*~support,axis=1).mean())}
chosen=min(scores,key=lambda n:(scores[n]["total_collapse_events"],scores[n]["worst_pose_collapse"],scores[n]["worst_elbow_p99"]))
weights=candidates[chosen];install(body,weights);clearpose()
# Source DQS is a numerical target only, not an independent authored anatomical pose.
# Bake a single bilateral flexion diagnostic clip into ordinary glTF LBS + morph keys.
def mat_skin():
    M=np.array([np.asarray(rig.pose.bones[n].matrix@rig.data.bones[n].matrix_local.inverted(),dtype=np.float64) for n in names])
    return np.einsum("nk,kij->nij",weights,M[:,:3,:3],optimize=True)
knots=[0,15,30,45,60,75,90,105,120,135]
targets={}; deltas={}; fit=[]
for angle in knots:
    pose("B",angle,0,0,0);mod.use_deform_preserve_volume=True;Y=evaluated()
    mod.use_deform_preserve_volume=False;Z=evaluated();A=mat_skin()
    At=A.transpose(0,2,1);C=At@A+np.eye(3)[None]*1e-8
    d=np.linalg.solve(C,(At@(Y-Z)[:,:,None])).squeeze(-1)
    # Refuse huge corrections; report if target is unreachable within this numerical bound.
    length=np.linalg.norm(d,axis=1);d*=np.minimum(1,.06/np.maximum(length,1e-12))[:,None]
    d[length<1e-7]=0;targets[angle]=Y;deltas[angle]=d
    fit.append({"angle":angle,"max_delta_mm":float(np.linalg.norm(d,axis=1).max()*1000),"linear_prediction_rmse_mm":float(np.sqrt(np.mean(np.sum((np.einsum("nij,nj->ni",A,d)+Z-Y)**2,axis=1)))*1000)})
clearpose()
basis=body.shape_key_add(name="Basis",from_mix=False)
keys={}
for a in knots[1:]:
    k=body.shape_key_add(name=f"DQS_Flex_{a:03d}",from_mix=False);k.data.foreach_set("co",(X+deltas[a]).astype(np.float32).ravel());keys[a]=k
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=136
for a in knots:
    f=a+1
    for side in ["L","R"]:
        pb=rig.pose.bones["lowerarm01."+side];pb.rotation_quaternion=Quaternion(axis[side],math.radians(a));pb.keyframe_insert(data_path="rotation_quaternion",frame=f,group=pb.name)
    for k,key in keys.items():key.value=float(k==a);key.keyframe_insert(data_path="value",frame=f)
# Blender 4.5 action may expose legacy fcurves; force linear where available.
for owner in [rig,body.data.shape_keys]:
    action=owner.animation_data.action
    try:
        for fc in action.fcurves:
            for p in fc.keyframe_points:p.interpolation="LINEAR"
    except AttributeError:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for p in fc.keyframe_points:p.interpolation="LINEAR"
rig.animation_data.action.name="V606_DQS_bilateral_flexion";body.data.shape_keys.animation_data.action.name="V606_DQS_flex_correctives"
baked=[]
for a in sorted(set(knots+[7,22,37,52,67,82,97,112,127])):
    scene.frame_set(a+1);bpy.context.view_layer.update()
    vals={k:float(key.value) for k,key in keys.items()}
    # compare same actual interpolated skeleton with and without corrections and DQS.
    mod.use_deform_preserve_volume=False;C=evaluated()
    for key in keys.values():key.value=0
    L=evaluated();mod.use_deform_preserve_volume=True;D=evaluated()
    for k,key in keys.items():key.value=vals[k]
    mod.use_deform_preserve_volume=False
    row={"angle":a,"role":"fit" if a in knots else "interstitial","lbs_rmse_mm":float(np.sqrt(np.mean(np.sum((L-D)**2,axis=1)))*1000),"baked_rmse_mm":float(np.sqrt(np.mean(np.sum((C-D)**2,axis=1)))*1000),"lbs_collapse":int(((areas(L)/np.maximum(basearea,1e-20)<.05)&validtri).sum()),"baked_collapse":int(((areas(C)/np.maximum(basearea,1e-20)<.05)&validtri).sum()),"dqs_collapse":int(((areas(D)/np.maximum(basearea,1e-20)<.05)&validtri).sum())}
    baked.append(row)
scene.frame_set(1);mod.use_deform_preserve_volume=False
bpy.ops.object.select_all(action="DESELECT");body.select_set(True);rig.select_set(True);bpy.context.view_layer.objects.active=body
p=out/"V606_Bilateral_Flexion_Bake_Lab.glb"
bpy.ops.wm.save_as_mainfile(filepath=str((out/"V606_Bilateral_Flexion_Bake_Lab.blend").resolve()))
bpy.ops.export_scene.gltf(filepath=str(p.resolve()),export_format="GLB",use_selection=True,export_animations=True,export_skins=True,export_apply=False,export_all_influences=True,export_morph=True)
raw=p.read_bytes();n,t=struct.unpack_from("<II",raw,12);g=json.loads(raw[20:20+n]);assert len(g["meshes"][0]["primitives"][0]["targets"])==len(keys)
report={"status":"INDEPENDENT_BAKE_FIXTURE_ONLY","selected_native_candidate":chosen,"selection_scores":scores,"selection_pose_count":len(test),"holdout_count":len(heldout),"holdout_consulted_for_selection":True,"formal_independent_holdout":False,"fit":fit,"baked_samples":baked,"glb_sha256":sha(p),"glb_morphs":len(keys),"glb_animations":len(g.get("animations",[])),"release_allowed":False,"formal_react_credit":0,"limitations":["Same-rig native DQS is a numerical target only; no independent anatomy or art acceptance.","Only one bilateral flexion clip; not generic pose-driven runtime deformation.","Held-out probes used in candidate selection are development samples, not final holdout.","Blender evaluated interpolation, GLB structural check; independent runtime numerical playback still required."]}
(out/"V606_Audit.json").write_text(json.dumps(report,indent=2));(out/"V606_Weight_Probes.json").write_text(json.dumps(allrows,indent=2));print("V606_AUDIT",json.dumps(report),flush=True)
