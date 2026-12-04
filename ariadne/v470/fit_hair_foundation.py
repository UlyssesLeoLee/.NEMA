import bpy, numpy as np, pathlib, json, hashlib, os, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=pathlib.Path.cwd()
out=root/"fit-output";out.mkdir(exist_ok=True)
# Reconstruct full source mesh, including helper vertices removed from exported body.
source=root/"historical/tools/ariadne/v286_foundation.py"
code=source.read_text().split("# Keep source ID correspondence, for subsequent rig/UV registration.")[0]
os.environ["MH_ROOT"]=str(root/"mh/makehuman")
os.environ["ARIADNE_OUT"]=str(out/"reproduction")
ns={"__name__":"__main__"}
exec(compile(code,str(source),"exec"),ns)
base=ns["V"]; fitted=ns["final"]; ids=ns["ids"]
ref=np.load(root/"recovered/v286/source_correspondence.npz")
assert np.array_equal(ids,ref["source_ids"])
err=float(np.max(np.abs(fitted[ids]-ref["fitted"])))
assert err<1e-5, f"Foundation reproduction mismatch {err}"
floor=float(fitted[ids,1].min())
def convert(a):
    q=a.copy();q[:,1]-=floor
    return np.stack((q[:,0],-q[:,2],q[:,1]),axis=1)*.1
def parse_obj(p):
    v=[];uv=[];faces=[];fuv=[]
    for line in p.read_text().splitlines():
        a=line.split()
        if not a: continue
        if a[0]=="v":v.append(list(map(float,a[1:4])))
        if a[0]=="vt":uv.append(list(map(float,a[1:3])))
        if a[0]=="f":
            f=[s.split("/") for s in a[1:]];faces.append([int(s[0])-1 for s in f]);fuv.append([int(s[1])-1 if len(s)>1 and s[1] else -1 for s in f])
    return np.array(v),uv,faces,fuv
def parse_mapping(p):
    data=[];axes={};active=False
    for line in p.read_text().splitlines():
        a=line.split()
        if not a or a[0].startswith("#"):continue
        if a[0] in ("x_scale","y_scale","z_scale"):
            axes["xyz".index(a[0][0])]=(int(a[1]),int(a[2]),float(a[3]))
        if a[0]=="verts":active=True;continue
        if not active:continue
        try:int(a[0])
        except ValueError:
            if data:break
            continue
        if len(a)==1:
            i=int(a[0]);data.append(([i,i,i],[1.,0.,0.],[0.,0.,0.]))
        elif len(a)>=9:
            data.append((list(map(int,a[:3])),list(map(float,a[3:6])),list(map(float,a[6:9]))))
        else:raise ValueError(line)
    return np.array([d[0] for d in data]),np.array([d[1] for d in data]),np.array([d[2] for d in data]),axes
def scales(v,axes):
    s=np.ones(3)
    for k,(i,j,r) in axes.items():s[k]=abs(v[i,k]-v[j,k])/r
    return s
report={"version":"V476","source":"V286 foundation (not V463 full statue)","source_reproduction_max_error_dm":err,"release_allowed":False,"formal_react_credit":0,"assets":[]}
for name in ("long01","braid01"):
    p=next((root/"hair-archive/recovered/hair").rglob(name+".obj"))
    raw,uv,faces,fuv=parse_obj(p)
    ind,w,offset,axes=parse_mapping(p.with_suffix(".mhclo"))
    assert len(raw)==len(ind) and ind.min()>=0 and ind.max()<len(base)
    # Transfer native weighted correspondence; preserve source rest residual.
    def mapped(v):
        return np.sum(v[ind]*w[:,:,None],axis=1)+offset*scales(v,axes)
    raw_model=mapped(base)
    residual=raw-raw_model
    target=mapped(fitted)
    assert np.isfinite(target).all()
    base_err=np.linalg.norm(residual,axis=1)*100
    adult_err=np.linalg.norm(raw-mapped(ns["adult"]),axis=1)*100
    print("MAPPING_DIAGNOSTIC",name,"neutral_p95_mm",float(np.quantile(base_err,.95)),"adult_p95_mm",float(np.quantile(adult_err,.95)),"target_bounds",target.min(0).tolist(),target.max(0).tolist(),flush=True)
    assert target[:,1].max()>fitted[ids,1].max()-.3 and target[:,1].max()<fitted[ids,1].max()+1.5, "Hair crown outside plausible head envelope"
    assert np.max(np.abs(target[:,0]))<2.5, "Hair excessively wide"
    bpy.ops.wm.open_mainfile(filepath=str(root/"recovered/v286/Ariadne_V286_Foundation.blend"))
    body=next(o for o in bpy.context.scene.objects if o.type=="MESH")
    mesh=bpy.data.meshes.new(name+"_native_correspondence")
    mesh.from_pydata(convert(target).tolist(),[],faces);mesh.update()
    hair=bpy.data.objects.new(name+"_CC0_fitted",mesh);bpy.context.collection.objects.link(hair)
    layer=mesh.uv_layers.new(name="Source_UV")
    for poly,ft in zip(mesh.polygons,fuv):
        poly.use_smooth=True
        for i,t in zip(poly.loop_indices,ft):
            if t>=0:layer.data[i].uv=uv[t]
    mat=bpy.data.materials.new("CC0 "+name+" source material");mat.use_nodes=True
    nodes=mat.node_tree.nodes;bs=nodes.get("Principled BSDF")
    tex=nodes.new("ShaderNodeTexImage");tex.image=bpy.data.images.load(str(p.with_name(name+"_diffuse.png")))
    mat.node_tree.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value=.43
    for socket in ("Anisotropic","Anisotropic IOR Level"):
        if bs.inputs.get(socket) is not None:
            bs.inputs[socket].default_value=.55;break
    mesh.materials.append(mat)
    bpy.ops.file.pack_all()
    tree=BVHTree.FromPolygons([v.co for v in body.data.vertices],[list(f.vertices) for f in body.data.polygons])
    d=[]
    for v in mesh.vertices:
        nearest,n,idx,dist=tree.find_nearest(v.co)
        if nearest is not None:d.append((v.co-nearest).dot(n))
    stats={"name":name,"source_obj_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"source_mhclo_sha256":hashlib.sha256(p.with_suffix(".mhclo").read_bytes()).hexdigest(),"vertices":len(raw),"faces":len(faces),"mapping_rest_residual_p95_mm":float(np.quantile(base_err,.95)),"mapping_adult_residual_p95_mm":float(np.quantile(adult_err,.95)),"mapping_method":"native weighted target and scaled offset, no raw residual transfer","fit_displacement_p95_mm":float(np.quantile(np.linalg.norm(target-raw,axis=1)*100,.95)),"nearest_surface_signed_proxy_negative_count":int(np.sum(np.array(d)<-.002)),"scalp_collision_certified":False}
    report["assets"].append(stats)
    dest=out/(name+"_V286_fitted.blend");bpy.ops.wm.save_as_mainfile(filepath=str(dest))
    bpy.ops.export_scene.gltf(filepath=str(out/(name+"_V286_fitted.glb")),export_format="GLB")
    # Fixed head and upper body views for source asset comparison, not independent art targets.
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=4
    scene.render.resolution_x=384;scene.render.resolution_y=384;scene.render.resolution_percentage=100
    if not scene.world:scene.world=bpy.data.worlds.new("Studio")
    scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.5,.5,.5,1)
    z=max(v.co.z for v in body.data.vertices)
    center=Vector((0,0,z-.24))
    def point(o):o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
    bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type="ORTHO";cam.data.ortho_scale=.78;scene.camera=cam
    for loc,energy in [((.6,-.8,z+.35),100),((-.6,-.5,z+.25),70),((0,.6,z+.3),90)]:
        bpy.ops.object.light_add(type="AREA",location=loc);lamp=bpy.context.object;lamp.data.energy=energy;lamp.data.size=.7;point(lamp)
    for a in range(0,360,45):
        r=math.radians(a);cam.location=center+Vector((math.sin(r),-math.cos(r),.1));point(cam)
        scene.render.filepath=str(out/(name+f"_{a:03d}.png"));bpy.ops.render.render(write_still=True)
    (out/"fit-report.json").write_text(json.dumps(report,indent=2))
    print("HAIR_FIT",json.dumps(stats),flush=True)
print("FIT_COMPLETE",json.dumps(report),flush=True)
