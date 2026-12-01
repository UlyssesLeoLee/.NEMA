"""Ariadne V285: adult anatomical foundation, not final statue or 2D fit."""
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
def state(x):
    v=adult+np.einsum("i,ijk->jk",x,D)
    return v
def evaluate(x):
    v=state(x); m=measures(v); n=area(v); a=np.linalg.norm(n,axis=1)
    ratio=a[valid]/a0[valid]
    flips=int(np.sum(np.sum(n[valid]*norm0[valid],axis=1)<0))
    loss=(m[0]-97.5)**2+(m[1]-70.)**2
    ok=bool(np.isfinite(v).all() and flips==0 and np.quantile(ratio,.01)>=.45)
    return v,m,float(loss),ok,flips,float(np.quantile(ratio,.01))
x=np.array([0.,0.,0.,0.,0.]); best= evaluate(x); initial=best[1]; ledger=[]; hashes=set()
# 30 distinct native-morph candidates, deterministic bounded coordinate search.
for k in range(30):
    j=(k//2)%5; step=[.5,.25,.125][k//10]; sign=1 if k%2==0 else -1
    c=x.copy(); c[j]=np.clip(c[j]+sign*step,0,1)
    v,m,l,ok,flips,ar=evaluate(c)
    h=hashlib.sha256(v[ids].astype("<f4").tobytes()).hexdigest()
    # No-op and duplicate candidate are not accepted or credited.
    if np.array_equal(c,x) or h in hashes:
        rng=np.random.default_rng(28500+k)
        for _ in range(100):
            c=np.clip(x+rng.uniform(-step,step,size=5),0,1)
            v,m,l,ok,flips,ar=evaluate(c)
            h=hashlib.sha256(v[ids].astype("<f4").tobytes()).hexdigest()
            if h not in hashes and not np.array_equal(c,x): break
    assert h not in hashes and not np.array_equal(c,x)
    hashes.add(h)
    retain=bool(ok and l<best[2]-1e-9)
    if retain: x=c;best=(v,m,l,ok,flips,ar)
    ledger.append(dict(attempt=k+1,weights=c.tolist(),measurements_cm=m,loss=l,retained=retain,flips=flips,area_p01=ar,geometry_sha256=h))
final=best[0]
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
obj["stage"]="anatomical foundation only; not 2D-fitted, not posed, no garments"
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Ariadne_V285_Foundation.blend"))
bpy.ops.export_scene.gltf(filepath=str(out/"Ariadne_V285_Foundation.glb"),export_format="GLB",export_morph=True,export_draco_mesh_compression_enable=False)
assert (out/"Ariadne_V285_Foundation.glb").stat().st_size>10000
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
report=dict(stage="foundation only",source_commit=os.environ["MH_COMMIT"],source_base_sha256=hashlib.sha256(base.read_bytes()).hexdigest(),body_vertices=len(ids),body_faces=len(faces),measurements_initial_cm=initial,measurements_final_cm=best[1],goal_cm=[97.5,70],dimension_gate=bool(abs(best[1][0]-97.5)<=.5 and abs(best[1][1]-70)<=.5),target_hashes=manifest,attempts=ledger,unique_candidates=len(hashes),retained=sum(a["retained"] for a in ledger),face_controls=controls,head_render_views=registry,spherical_registry=sphere,formal_2d_react_attempts=0,art_similarity_verified=False,garment_simulated=False)
(out/"foundation_qa.json").write_text(json.dumps(report,indent=2))
# Validate round trip, independently of presence of output file.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(out/"Ariadne_V285_Foundation.glb"))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert meshes and sum(len(o.data.vertices) for o in meshes)>=len(ids)
report["glb_round_trip"]=True
report["glb_sha256"]=hashlib.sha256((out/"Ariadne_V285_Foundation.glb").read_bytes()).hexdigest()
(out/"foundation_qa.json").write_text(json.dumps(report,indent=2))
