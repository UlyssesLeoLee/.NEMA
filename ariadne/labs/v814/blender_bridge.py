"""Blender native adapter: evaluated surface ray constraints -> Rust -> native coordinate edit.
Only armature deformation is supported; mesh/shape-key semantics remain in Blender.
"""
import bpy, sys, json, subprocess, hashlib, math
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
def coords(obj):
    dg=bpy.context.evaluated_depsgraph_get();ob=obj.evaluated_get(dg);me=ob.to_mesh()
    try:
        if len(me.vertices)!=len(obj.data.vertices):raise RuntimeError("evaluated topology changed")
        v=np.array([ob.matrix_world@x.co for x in me.vertices],dtype=np.float64)
        return v
    finally:ob.to_mesh_clear()
def set_key(k,arr):k.data.foreach_set("co",np.asarray(arr,dtype=np.float32).ravel())
def get_key(k):
    arr=np.empty(len(k.data)*3,np.float32);k.data.foreach_get("co",arr);return arr.reshape(-1,3).astype(float)
def jacobian(obj):
    if any(m.type!="ARMATURE" for m in obj.modifiers if m.show_viewport):raise RuntimeError("unsupported modifier")
    before=coords(obj)
    had=obj.data.shape_keys is not None
    if had and not obj.data.shape_keys.use_relative:raise RuntimeError("absolute shape keys unsupported")
    if not had:obj.shape_key_add(name="Basis",from_mix=False)
    basis=obj.data.shape_keys.reference_key;orig=get_key(basis)
    probe=obj.shape_key_add(name="V814_probe",from_mix=False);probe.relative_key=basis;probe.value=1
    cols=[]
    for c in range(3):
        a=orig.copy();a[:,c]+=.0001
        set_key(probe,a);obj.data.update();bpy.context.view_layer.update()
        cols.append((coords(obj)-before)/.0001)
    obj.shape_key_remove(probe)
    if not had:obj.shape_key_remove(basis)
    obj.data.update();bpy.context.view_layer.update()
    if np.max(np.abs(coords(obj)-before))>2e-6:raise RuntimeError("probe not reversible")
    return before,np.stack(cols,axis=-1)
def read_delta(path,n):
    a=np.loadtxt(path,skiprows=1)
    if int(Path(path).read_text().splitlines()[0])!=n:raise RuntimeError("delta vertex count")
    a=np.asarray(a).reshape(n,3)
    if not np.isfinite(a).all() or np.linalg.norm(a,axis=1).max()>2.501:raise RuntimeError("bad delta")
    return a/1000
def apply_delta(obj,delta):
    keys=obj.data.shape_keys
    if keys:
        old=[(k,get_key(k)) for k in keys.key_blocks]
        for k,a in old:set_key(k,a+delta)
    else:
        for v,d in zip(obj.data.vertices,delta):v.co+=Vector(d)
    obj.data.update();bpy.context.view_layer.update()
def quality(before,after,tri):
    a=before[tri];b=after[tri];n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]);m=np.cross(b[:,1]-b[:,0],b[:,2]-b[:,0])
    ar=np.linalg.norm(n,axis=1);br=np.linalg.norm(m,axis=1)
    sel=(ar>1e-12)&(np.max(np.linalg.norm((after-before)[tri],axis=2),axis=1)>1e-7)
    if not sel.any():raise RuntimeError("no geometry effect")
    flips=int(((n*m).sum(1)[sel]<0).sum());ratio=float(np.percentile(br[sel]/ar[sel],1))
    if flips or ratio<.5:raise RuntimeError("triangle gate")
    return dict(triangles=int(sel.sum()),flips=flips,p01_area_ratio=ratio)
def solve(obj,reg,solver,out):
    before,J=jacobian(obj);obj.data.calc_loop_triangles()
    tri=np.array([list(t.vertices) for t in obj.data.loop_triangles],int)
    tree=BVHTree.FromPolygons([Vector(v) for v in before],tri.tolist(),all_triangles=True)
    points=reg["points"];cx,cy,cz=reg["center"];fac=reg["width"]/reg["ortho_width"]
    # Native front camera: Blender X right, Z up, viewing from -Y. Pixel coordinates top-left.
    rows=[];used=set();rejected=[]
    for p in points:
        if p["anchor"]:continue  # pupil anchors register cameras, not body geometry
        x,y=p["source"];origin=Vector((cx+(x+.5-reg["width"]/2)/fac,cy-2,cz+(reg["height"]/2-y-.5)/fac))
        hit,no,idx,dist=tree.ray_cast(origin,Vector((0,1,0)),4)
        if hit is None:
            rejected.append((p["label"],"body ray miss"));continue
        scene_hit,scene_co,_,_,scene_obj,_=bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(),origin,Vector((0,1,0)),distance=4)
        if scene_hit and scene_obj.original!=obj and (scene_co-origin).length<dist-.0015:
            rejected.append((p["label"],"occluded by "+scene_obj.name));continue
        ids=tri[idx];v=before[ids]
        bary=np.array(barycentric_transform(hit,*map(Vector,v),Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))))
        if np.min(bary)<-.001 or abs(bary.sum()-1)>.001:raise RuntimeError("invalid barycentric")
        if not p["anchor"]:used.update(ids.tolist())
        for k,(axis,sign) in enumerate([(0,1),(2,-1)]):
            rhs=float(p["target"][k]-p["source"][k]);coef=[(int(i),J[i,axis]*bary[j]*fac*sign/1000) for j,i in enumerate(ids)]
            rows.append((rhs,float(p["weight"])*(4 if p["anchor"] else 1),coef))
    if len(used)<3 or len(rows)<6:raise RuntimeError("too few visible constrained vertices")
    # Keep standard body topology. Pin distant vertices strongly; graph smoothness is solved in Rust.
    mask=np.zeros(len(before),bool)
    for i in used:mask|=np.linalg.norm(before-before[i],axis=1)<.055
    for i in np.flatnonzero(~mask):
        for ax in range(3):
            vec=np.eye(3)[ax];rows.append((0.,100.,[(int(i),vec)]))
    edges=[(int(e.vertices[0]),int(e.vertices[1])) for e in obj.data.edges]
    # Edges use unit weights in current implementation (graph regularization, not ARAP).
    path=out/"problem.txt";dest=out/"delta.txt"
    with path.open("w") as f:
        print(len(before),len(edges),len(rows),1.,.08,2.5,file=f)
        for i,j in edges:print(i,j,1.,file=f)
        for rhs,w,terms in rows:
            print(rhs,w,len(terms),*(x for i,v in terms for x in [i,*v]),file=f)
    r=subprocess.run([str(solver),str(path),str(dest)],check=True,capture_output=True,text=True)
    delta=read_delta(dest,len(before));delta[~mask]=0
    names=[k.name for k in obj.data.shape_keys.key_blocks] if obj.data.shape_keys else []
    apply_delta(obj,delta);after=coords(obj)
    q=quality(before,after,tri)
    if names!=([k.name for k in obj.data.shape_keys.key_blocks] if obj.data.shape_keys else []):raise RuntimeError("shape key names changed")
    q.update(rejected_landmarks=rejected,moved_vertices=int((np.linalg.norm(delta,axis=1)>1e-7).sum()),max_delta_mm=float(np.linalg.norm(delta,axis=1).max()*1000),solver_log=r.stdout,scope="static front face, not dynamic certification")
    return q
def fixture(solver,out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Four vertices, two triangles; no production asset needed.
    me=bpy.data.meshes.new("fixture");me.from_pydata([(-.08,0,1.62),(.08,0,1.62),(.08,0,1.78),(-.08,0,1.78)],[],[(0,1,2),(0,2,3)]);me.update()
    ob=bpy.data.objects.new("fixture",me);bpy.context.collection.objects.link(ob);bpy.context.view_layer.update()
    ob.shape_key_add(name="Basis");k=ob.shape_key_add(name="Expression");k.data[1].co.z+=.005;k.value=.2
    reg=dict(width=800,height=800,center=[0,-.045,1.705],ortho_width=.4,points=[dict(label=str(i),source=[x,y],target=[x+3,y-2],weight=1,anchor=False) for i,(x,y) in enumerate([(280,480),(520,480),(520,280),(280,280)])])
    q=solve(ob,reg,solver,out);assert q["moved_vertices"]>0
    (out/"fixture.json").write_text(json.dumps(q,indent=2))
def main():
    args=sys.argv[sys.argv.index("--")+1:];mode=args[0]
    if bpy.app.version[:3]!=(4,5,3):raise RuntimeError("Blender version mismatch")
    if mode=="fixture":
        out=Path(args[2]).resolve();out.mkdir(parents=True,exist_ok=True);fixture(Path(args[1]).resolve(),out);return
    src,reg,solver,out=map(lambda x:Path(x).resolve(),args[1:])
    out.mkdir(parents=True,exist_ok=True)
    with src.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!="6b0cc3ed76f96f2104233ede6bd08a15b265b1ee56bae8b7e7414fe503aac090":raise RuntimeError("source hash mismatch")
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(src))
    matches=[o for o in bpy.context.scene.objects if o.type=="MESH" and "independent adult anatomy" in (o.name+" "+o.data.name).lower()]
    if len(matches)!=1:raise RuntimeError("semantic body mesh ambiguous")
    q=solve(matches[0],json.loads(reg.read_text()),solver,out)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"candidate.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out/"candidate.glb"),export_format="GLB",export_animations=True,export_skins=True,export_morph=True)
    (out/"geometry.json").write_text(json.dumps(q,indent=2))
if __name__=="__main__":main()
