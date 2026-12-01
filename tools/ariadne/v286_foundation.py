"""Ariadne V286: adult anatomical foundation with decoupled sizing and approximate face landmark fit."""
import bpy, numpy as np, pathlib, hashlib, json, ast, re, os, math
from mathutils import Vector
root=pathlib.Path(os.environ["MH_ROOT"])
out=pathlib.Path(os.environ["ARIADNE_OUT"]); out.mkdir(parents=True,exist_ok=True)
base=root/"data/3dobjs/base.obj"
targets=root/"data/targets"
verts=[]; uv=[]; faces=[]; fuv=[]; group=""
for line in base.read_text().splitlines():
    q=line.split()
    if not q: continue
    if q[0]=="v": verts.append(tuple(map(float,q[1:4])))
    elif q[0]=="vt": uv.append(tuple(map(float,q[1:3])))
    elif q[0]=="g": group=q[1]
    elif q[0]=="f" and group=="body":
        parts=[a.split("/") for a in q[1:]]
        faces.append([int(a[0])-1 for a in parts])
        fuv.append([int(a[1])-1 if len(a)>1 and a[1] else -1 for a in parts])
V=np.asarray(verts,dtype=np.float64)
ids=np.unique(np.concatenate(faces)); remap=np.full(len(V),-1); remap[ids]=np.arange(len(ids))
assert len(V)==19158 and len(ids)==13380 and len(faces)==13378
manifest={}
def delta(rel):
    p=targets/rel
    d=np.zeros_like(V)
    for line in p.read_text().splitlines():
        q=line.split()
        if len(q)!=4 or q[0].startswith("#"): continue
        i=int(q[0]); assert 0<=i<len(V)
        d[i]=list(map(float,q[1:]))
    manifest[rel]=hashlib.sha256(p.read_bytes()).hexdigest()
    return d
# Explicit adult-only source macros; no child or old-age targets.
adult=V+0.8*delta("macrodetails/caucasian-female-young.target")+0.2*delta("macrodetails/asian-female-young.target")+delta("macrodetails/universal-female-young-averagemuscle-averageweight.target")
ruler_source=root/"plugins/0_modeling_a_measurement.py"
rulers={}
for name in ("bust","underbust"):
    pattern=r"self\.Measures\['measure/measure-"+name+r"-circ-decr\|incr'\]\s*=\s*(\[[^\]]+\])"
    rulers[name]=np.asarray(ast.literal_eval(re.search(pattern,ruler_source.read_text()).group(1)),dtype=int)
def measure(v,name): return float(10*np.linalg.norm(np.diff(v[rulers[name]],axis=0),axis=1).sum())
def measures(v): return [measure(v,"bust"),measure(v,"underbust")]
# Native targets plus bidirectional native circumference controls; no mesh scaling.
D=np.array([delta("breast/female-young-averagemuscle-averageweight-maxcup-averagefirmness.target"),
delta("measure/measure-bust-circ-incr.target"),delta("measure/measure-bust-circ-decr.target"),
delta("measure/measure-underbust-circ-incr.target"),delta("measure/measure-underbust-circ-decr.target")])
tri=np.asarray([(f[0],f[j],f[j+1]) for f in faces for j in range(1,len(f)-1)],dtype=int)
def area(v):
    return np.cross(v[tri[:,1]]-v[tri[:,0]],v[tri[:,2]]-v[tri[:,0]])
norm0=area(adult); a0=np.linalg.norm(norm0,axis=1); valid=a0>1e-7
# Smooth, localized control fields built from measured adult geometry.
by=float(adult[rulers["bust"],1].mean()); uy=float(adult[rulers["underbust"],1].mean())
xx,yy,zz=adult.T; cz=float(adult[rulers["underbust"],2].mean())
def smooth(t):
    t=np.clip(t,0,1);return t*t*(3-2*t)
torso=np.exp(-(np.abs(xx)/1.55)**8)
front=smooth((zz-cz+.1)/.65)
localized=D[0]*np.exp(-((yy-by)/.56)**2)[:,None]
radial=np.column_stack((xx,np.zeros_like(xx),zz-cz))
under=-.14*radial*(np.exp(-((yy-uy)/.55)**2)*torso)[:,None]
bust=np.column_stack((np.zeros_like(xx),np.zeros_like(xx),.26*np.exp(-((yy-by)/.52)**2)*torso*front*(.5+.5*np.exp(-((np.abs(xx)-.63)/.48)**2))))
D=np.concatenate((D,np.array([localized,under,bust])),axis=0)
edges=np.unique(np.sort(np.concatenate((tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]])),axis=1),axis=0)
e0=np.linalg.norm(adult[edges[:,1]]-adult[edges[:,0]],axis=1)
ev=e0>1e-6
def guard(v):
    n=area(v);a=np.linalg.norm(n,axis=1);ratio=a[valid]/a0[valid]
    flips=int(np.sum(np.sum(n[valid]*norm0[valid],axis=1)<0))
    strain=np.abs(np.linalg.norm(v[edges[:,1]]-v[edges[:,0]],axis=1)[ev]/e0[ev]-1)
    ar=float(ratio.min());es=float(np.quantile(strain,.99))
    return bool(np.isfinite(v).all() and flips==0 and ar>=.5 and es<=.35),flips,ar,es
def state(x):return adult+np.einsum("i,ijk->jk",x,D)
def evaluate(x):
    v=state(x);m=measures(v);ok,flips,ar,es=guard(v)
    l=(m[0]-97.5)**2+(m[1]-70.)**2
    return v,m,float(l),ok,flips,ar,es
# Start from neutral adult, no inherited invalid deformation. Levenberg-Marquardt
# steps on both actual ruler residuals, with deterministic backtracking and
# alternate active subspaces; unique candidate geometry only.
x=np.zeros(len(D));best=evaluate(x);initial=best[1];ledger=[];hashes=set()
rng=np.random.default_rng(286)
for k in range(90):
    residual=np.array([97.5,70.])-np.array(best[1])
    J=np.column_stack([(np.array(measures(state(x+np.eye(len(D))[i]*.001)))-np.array(best[1]))/.001 for i in range(len(D))])
    # Alternate full, native-only and localized subspaces.
    subset=[np.arange(len(D)),np.array([0,1,2,3,4]),np.array([0,5,6,7])][(k//10)%3]
    if np.linalg.norm(residual)>.015 and k%10<7:
        j=J[:,subset];d=np.zeros(len(D));d[subset]=j.T@np.linalg.solve(j@j.T+np.eye(2)*(.03+.07*(k%3)),residual)
        c=np.clip(x+d*[1,.5,.25,.125][k%4],0,1)
    else:
        c=np.clip(x+rng.normal(0,max(.0007,.15*(.96**k)),len(D)),0,1)
    v,m,l,ok,flips,ar,es=evaluate(c);h=hashlib.sha256(v[ids].astype("<f4").tobytes()).hexdigest()
    for _ in range(100):
        if h not in hashes and not np.array_equal(c,x):break
        c=np.clip(x+rng.normal(0,max(.001,.15*(.97**k)),len(D)),0,1)
        v,m,l,ok,flips,ar,es=evaluate(c);h=hashlib.sha256(v[ids].astype("<f4").tobytes()).hexdigest()
    if h in hashes or np.array_equal(c,x):continue
    hashes.add(h);retain=bool(ok and l<best[2]-1e-9)
    if retain:x=c;best=(v,m,l,ok,flips,ar,es)
    ledger.append(dict(attempt=k+1,weights=c.tolist(),measurements_cm=m,loss=l,retained=retain,flips=flips,min_area_ratio=ar,edge_strain_p99=es,geometry_sha256=h))
final=best[0]
# Approximate independent two-view manually annotated lower-face landmarks.
# 768px reference-to-model alignment fixed from V285 camera, eye spacing;
# manual semantic locations, not dense or calibrated ground truth.
face_names=["head/head-oval.target","chin/chin-width-decr.target","chin/chin-prominent-decr.target","chin/chin-height-decr.target","chin/chin-height-incr.target","mouth/mouth-cupidsbow-incr.target","mouth/mouth-upperlip-volume-incr.target","mouth/mouth-lowerlip-volume-incr.target","nose/nose-width1-decr.target","nose/nose-scale-depth-incr.target","cheek/l-cheek-volume-decr.target","cheek/r-cheek-volume-decr.target","eyes/l-eye-scale-incr.target","eyes/r-eye-scale-incr.target","mouth/mouth-lowerlip-height-incr.target","mouth/mouth-upperlip-height-incr.target"]
FD=np.array([delta(t) for t in face_names])
headtop=float(final[ids,1].max()); center_y=headtop-1.2
def project(v,az):
    # coordinate transform identical to the rendered orthographic rig
    u=v[:,0] if az==0 else -v[:,2]-.4
    return np.column_stack((384+u*768/3.6,384-(v[:,1]-center_y)*768/3.6))
# Actual V285 baseline rendered points, desired positions registered by eye spacing.
# Avoid occluded landmarks, include nose base, mouth corners, lower jaw and chin.
front_obs=np.array([[384,432],[335,484],[433,484],[384,472],[384,506],[384,562],[267,498],[501,498],[289,540],[479,540]],float)
front_ref=np.array([[375,266],[327,308],[424,308],[375,293],[375,331],[375,393],[276,327],[473,327],[306,364],[447,364]],float)
front_target=(front_ref-[372.5,176])* (127/125)+[384,354]
# profile left-facing: align nose base and eye level; scale from eye-to-chin distance.
side_obs=np.array([[138,416],[159,444],[158,469],[170,496],[184,527],[213,560]],float)
side_ref=np.array([[831,235],[861,268],[849,288],[853,310],[865,345],[894,380]],float)
side_target=(side_ref-[920,172])*1.02+[202,350]
# Landmarks picked from actual frontmost surface near projected observations.
landmarks=[]
for az,obs,tgt in [(0,front_obs,front_target),(90,side_obs,side_target)]:
    p=project(final,az)
    for k,(o,t) in enumerate(zip(obs,tgt)):
        dd=np.linalg.norm(p[ids]-o,axis=1)
        near=ids[np.argsort(dd)[:12]]
        if az==0: idx=int(near[np.argmax(final[near,2]-.02*np.linalg.norm(p[near]-o,axis=1))])
        else: idx=int(near[np.argmin(np.abs(final[near,0])+.02*np.linalg.norm(p[near]-o,axis=1))])
        # Apply measured displacement relative to bound vertex rather than pretending
        # manually clicked pixel equals exact vertex projection.
        landmarks.append((az,idx,(p[idx]+(t-o)).tolist()))
baseface=final.copy()
def face_state(w):return baseface+np.einsum("i,ijk->jk",w,FD)
def face_res(v):return np.concatenate([project(v[i:i+1],az)[0]-t for az,i,t in landmarks])
def face_eval(w):
    v=face_state(w);r=face_res(v);ok,fl,ar,es=guard(v)
    return v,r,float(np.mean(r*r)),ok,fl,ar,es
fw=np.zeros(len(FD));fb=face_eval(fw);face_initial=fb[2];flog=[];fhash=set()
J=np.column_stack([(face_res(face_state(np.eye(len(FD))[i]*.001))-fb[1])/.001 for i in range(len(FD))])
for k in range(30):
    r=fb[1];step=-np.linalg.solve(J.T@J+np.eye(len(FD))*(15+5*(k%4)),J.T@r)
    c=np.clip(fw+step*[1,.5,.25,.125][k%4],0,.8)
    if k%5==4:c=np.clip(fw+rng.normal(0,.06,len(FD)),0,.8)
    evl=face_eval(c);h=hashlib.sha256(evl[0][ids].astype("<f4").tobytes()).hexdigest()
    for _ in range(100):
        if h not in fhash and not np.array_equal(c,fw):break
        c=np.clip(fw+rng.normal(0,.035,len(FD)),0,.8);evl=face_eval(c);h=hashlib.sha256(evl[0][ids].astype("<f4").tobytes()).hexdigest()
    if h in fhash or np.array_equal(c,fw):continue
    fhash.add(h);retain=bool(evl[3] and evl[2]<fb[2]-1e-7)
    if retain:fw=c;fb=evl
    flog.append(dict(attempt=k+1,weights=c.tolist(),landmark_mse=evl[2],retained=retain,flips=evl[4],min_area_ratio=evl[5],edge_strain_p99=evl[6],geometry_sha256=h))
final=fb[0]
# Keep source ID correspondence, for subsequent rig/UV registration.
np.savez_compressed(out/"source_correspondence.npz",source_ids=ids,adult_neutral=adult[ids],fitted=final[ids],v285_baseline= (adult+np.einsum("i,ijk->jk",np.array([.5,.5,0,0,.5]),D[:5]))[ids])
# Rebuild Blender mesh from the source body group only. MakeHuman units are dm.
floor=float(final[ids,1].min())
def convert(v):
    w=v[ids].copy();w[:,1]-=floor
    return np.stack((w[:,0],-w[:,2],w[:,1]),axis=1)*.1
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh=bpy.data.meshes.new("MH_CC0_Adult_Body")
mesh.from_pydata(convert(final).tolist(),[],[remap[f].tolist() for f in faces]);mesh.update()
obj=bpy.data.objects.new("ARIADNE_Adult_Foundation_NOT_FINAL",mesh);bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active=obj;obj.select_set(True)
uvlayer=mesh.uv_layers.new(name="Source_UV")
for poly, ft in zip(mesh.polygons,fuv):
    poly.use_smooth=True
    for i,t in zip(poly.loop_indices,ft):
        if t>=0:uvlayer.data[i].uv=uv[t]
mat=bpy.data.materials.new("Neutral_Clay");mat.diffuse_color=(.52,.42,.35,1);obj.data.materials.append(mat)
obj.shape_key_add(name="Basis")
controls=["head/head-oval.target","chin/chin-width-decr.target","chin/chin-prominent-decr.target","chin/chin-height-decr.target","mouth/mouth-cupidsbow-incr.target","mouth/mouth-upperlip-volume-incr.target","mouth/mouth-lowerlip-volume-incr.target","nose/nose-width1-decr.target","nose/nose-scale-depth-incr.target","cheek/l-cheek-volume-decr.target","cheek/r-cheek-volume-decr.target","eyes/l-eye-scale-incr.target","eyes/r-eye-scale-incr.target"]
for rel in controls:
    key=obj.shape_key_add(name=pathlib.Path(rel).stem)
    coords=convert(final+delta(rel))
    key.data.foreach_set("co",coords.astype(np.float32).ravel())
    key.value=0.
# Preserved morph controls are not a reference-fitted face.
obj["stage"]="anatomical foundation; approximate two-view landmark fit, not posed, no garments"
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Ariadne_V286_Foundation.blend"))
bpy.ops.export_scene.gltf(filepath=str(out/"Ariadne_V286_Foundation.glb"),export_format="GLB",export_morph=True,export_draco_mesh_compression_enable=False)
assert (out/"Ariadne_V286_Foundation.glb").stat().st_size>10000
# Same mesh, head-only 26 views. Separate camera registry for 266 future directions.
scene=bpy.context.scene
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=4
scene.render.resolution_x=256;scene.render.resolution_y=256;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new("Studio");scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.4,.4,.4,1)
def point(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat("-Z","Y").to_euler()
z=float(convert(final)[:,2].max());center=Vector((0,-.04,z-.12))
bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type="ORTHO";cam.data.ortho_scale=.36;scene.camera=cam
for loc,energy,size in [((.6,-.8,z+.45),100, .7),((-.7,-.5,z+.25),65,.7),((0,.6,z+.4),85,.6)]:
    bpy.ops.object.light_add(type="AREA",location=loc);lamp=bpy.context.object;lamp.data.energy=energy;lamp.data.shape="DISK";lamp.data.size=size;point(lamp,center)
registry=[]
for el in (-45,0,45):
    for az in range(0,360,45):registry.append((az,el))
registry += [(0,-90),(0,90)]
sphere=[(a,e) for e in range(-75,76,15) for a in range(0,360,15)]+[(0,-90),(0,90)]
assert len(registry)==26 and len(sphere)==266
(out/"views").mkdir(exist_ok=True)
for i,(az,el) in enumerate(registry):
    a,e=map(math.radians,(az,el));direction=Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))
    cam.location=center+direction*.65;point(cam,center)
    scene.render.filepath=str(out/"views"/f"head_{i:02d}.png");bpy.ops.render.render(write_still=True)
report=dict(stage="foundation sizing and approximate face landmark fit",face_landmark_count=len(landmarks),face_initial_rmse_px=float(np.sqrt(face_initial)),face_final_rmse_px=float(np.sqrt(fb[2])),face_attempts=flog,face_retained=sum(a["retained"] for a in flog),full_guard=guard(final),face_reference_method="manual frontal and profile point registration; not artistic 95 percent",source_commit=os.environ["MH_COMMIT"],source_base_sha256=hashlib.sha256(base.read_bytes()).hexdigest(),body_vertices=len(ids),body_faces=len(faces),measurements_initial_cm=initial,measurements_final_cm=measures(final),goal_cm=[97.5,70],dimension_gate=bool(abs(measures(final)[0]-97.5)<=.5 and abs(measures(final)[1]-70)<=.5),target_hashes=manifest,attempts=ledger,unique_candidates=len(hashes),retained=sum(a["retained"] for a in ledger),face_controls=controls,head_render_views=registry,spherical_registry=sphere,formal_2d_react_attempts=0,art_similarity_verified=False,garment_simulated=False)
(out/"foundation_qa.json").write_text(json.dumps(report,indent=2))
# Validate round trip, independently of presence of output file.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"Ariadne_V286_Foundation.glb"))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert meshes and sum(len(o.data.vertices) for o in meshes)>=len(ids)
report["glb_round_trip"]=True
report["glb_sha256"]=hashlib.sha256((out/"Ariadne_V286_Foundation.glb").read_bytes()).hexdigest()
(out/"foundation_qa.json").write_text(json.dumps(report,indent=2))
