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
candidates={"source_4":W4,"source_8":W8,"source_full":W,"surface_biharmonic_regularized":S}
if H is not None:candidates["bone_heat"]=H
rows=[]
for name,weights in candidates.items():
    install(body,weights)
    for preserve in [False,True]:
        mod.use_deform_preserve_volume=preserve
        for st in states:
            pose(*st);P=evaluated();assert np.isfinite(P).all()
            rows.append({"candidate":name,"mode":"DQS" if preserve else "LBS","pose":list(st),"regions":metrics(P)})
    print("V605_CANDIDATE_DONE",name,flush=True)
def summarize(name):
    r=[x for x in rows if x["candidate"]==name and x["mode"]=="LBS"]
    return {reg:{"max_edge_p99":max(x["regions"][reg]["edge_p99"] for x in r),"sum_collapse_events":sum(x["regions"][reg]["collapse_lt_005"] for x in r),"worst_area_p01":min(x["regions"][reg]["area_p01"] for x in r)} for reg in regions}
summary={name:summarize(name) for name in candidates}
# The full-source baseline is retained independent of proxy scores; no artistic candidate selected.
install(body,W);clearpose();mod.use_deform_preserve_volume=True
bpy.ops.object.select_all(action="DESELECT");body.select_set(True);bpy.context.view_layer.objects.active=body
multi=body.modifiers.new("Multires_authoring","MULTIRES")
bpy.ops.object.modifier_move_up(modifier=multi.name)
bpy.ops.object.multires_subdivide(modifier=multi.name,mode="CATMULL_CLARK")
multi.levels=1;multi.sculpt_levels=1;multi.render_levels=1
body["lab_only"]=True;body["all_source_weights_preserved"]=True
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=121
for side in ["L","R"]:
    pb=rig.pose.bones["lowerarm01."+side]
    for frame,angle in [(1,0),(31,45),(61,90),(91,135),(121,0)]:
        pb.rotation_quaternion=Quaternion(axis[side],math.radians(angle));pb.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=pb.name)
rig.animation_data.action.name="Bilateral_flexion_diagnostic"
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str((out/"V605_Full_Weight_Anatomy_Lab.blend").resolve()))
multi.show_viewport=False;multi.show_render=False;mod.use_deform_preserve_volume=False
bpy.ops.object.select_all(action="DESELECT");body.select_set(True);rig.select_set(True);bpy.context.view_layer.objects.active=body
p=out/"V605_Full_Weight_Anatomy_Lab.glb"
bpy.ops.export_scene.gltf(filepath=str(p.resolve()),export_format="GLB",use_selection=True,export_animations=True,export_skins=True,export_apply=False,export_all_influences=True)
raw=p.read_bytes();magic,ver,total=struct.unpack_from("<III",raw);n,t=struct.unpack_from("<II",raw,12);g=json.loads(raw[20:20+n]);buf=memoryview(raw)[28+n:]
assert magic==0x46546c67 and total==len(raw)
def acc(i):
    a=g["accessors"][i];b=g["bufferViews"][a["bufferView"]];dt=np.dtype({5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}[a["componentType"]]);k={"SCALAR":1,"VEC3":3,"VEC4":4,"MAT4":16}[a["type"]]
    z=np.ndarray((a["count"],k),dt,buffer=buf,offset=b.get("byteOffset",0)+a.get("byteOffset",0),strides=(b.get("byteStride",dt.itemsize*k),dt.itemsize)).astype(np.float64)
    if a.get("normalized") and dt.kind=="u":z/=np.iinfo(dt).max
    return z
attrs=g["meshes"][0]["primitives"][0]["attributes"];sets=sorted(k for k in attrs if k.startswith("WEIGHTS_"))
assert len(sets)>=2
WW=np.hstack([acc(attrs[k]) for k in sets]);JJ=np.hstack([acc(attrs[k.replace("WEIGHTS","JOINTS")]).astype(int) for k in sets])
assert np.max(abs(WW.sum(1)-1))<1e-5 and np.min(WW)>=0 and JJ.max()<len(g["skins"][0]["joints"])
# Check export source weights against actual original coordinate correspondence (nearest 3D positions).
# Blender export converts XYZ to X,Z,-Y. Mesh duplicated for normals is acceptable.
P=acc(attrs["POSITION"]);Q=X[:,[0,2,1]].copy();Q[:,2]*=-1
qmap={tuple(np.round(x,6)):i for i,x in enumerate(Q)}
jmap=[lookup[g["nodes"][i]["name"]] for i in g["skins"][0]["joints"]]
err=[];miss=0
for i,x in enumerate(P):
    k=qmap.get(tuple(np.round(x,6)))
    if k is None:miss+=1;continue
    a=np.zeros(K);np.add.at(a,np.array(jmap)[JJ[i]],WW[i])
    err.append(float(np.abs(a-W[k]).sum()))
report={"status":"INDEPENDENT_WEIGHT_LAB_ONLY","source_commit":"a8bc2d54ff0ac92e78ff71431b1023eda42bf482","source_sha256":{f:sha(root/f) for f in pins},"vertices":N,"bones":K,"max_source_influences":int((W>0).sum(1).max()),"four_cap":{"max_discard":float(d4.max()),"affected_vertices":int((d4>1e-8).sum())},"eight_cap":{"max_discard":float(d8.max()),"affected_vertices":int((d8>1e-8).sum())},"graph_regularization":{"energy_before":e0,"energy_after":e1,"new_support_vertices":int(np.any((S>1e-8)&~support,axis=1).sum()),"max_sum_error":float(abs(S.sum(1)-1).max()),"scope":"source-supported surface graph, not volumetric BBW"},"bone_heat":heat,"pose_cases":len(states),"metric_rows":len(rows),"summary":summary,"export":{"sha256":sha(p),"weight_sets":sets,"max_export_influences":int((WW>0).sum(1).max()),"max_normalization_error":float(abs(WW.sum(1)-1).max()),"coordinate_matches":len(err),"coordinate_unmatched":miss,"max_weight_l1_error_matched":max(err) if err else None},"release_allowed":False,"formal_react_credit":0}
(out/"V605_Audit.json").write_text(json.dumps(report,indent=2));(out/"V605_Pose_Rows.json").write_text(json.dumps(rows,indent=2));print("V605_AUDIT",json.dumps(report),flush=True)
