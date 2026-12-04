import bpy, json, math, hashlib, os, sys
from mathutils import Vector
from pathlib import Path
args=sys.argv[sys.argv.index("--")+1:]
source,out=Path(args[0]).resolve(),Path(args[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(p))
    bpy.context.view_layer.update()
def inspect():
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert meshes
    points=[o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo=Vector([min(v[i] for v in points) for i in range(3)])
    hi=Vector([max(v[i] for v in points) for i in range(3)])
    assert all(math.isfinite(float(x)) for v in points for x in v)
    assert min(hi-lo)>1e-7
    n=0; t=0; bad=0
    for o in meshes:
        o.data.calc_loop_triangles()
        n+=len(o.data.vertices);t+=len(o.data.loop_triangles)
        assert all(math.isfinite(x) for v in o.data.vertices for x in v.co)
        bad+=sum(p.area<=1e-14 for p in o.data.polygons)
    assert n>=100 and t>=100
    return {"vertices":n,"triangles":t,"degenerate_polygon_count":bad,"bounds":[list(lo),list(hi)],"mesh_objects":len(meshes)},lo,hi
load(source)
before,_,_=inspect()
p=out/"seed_inspection.glb"
bpy.ops.export_scene.gltf(filepath=str(p),export_format="GLB",export_animations=False)
assert p.is_file() and p.stat().st_size>1024
load(p)
after,lo,hi=inspect()
assert before["triangles"]==after["triangles"]
audit={"status":"SEED_GLTF_READBACK_OK_NOT_ART_APPROVED","raw_mesh_sha256":sha(source),"glb_sha256":sha(p),"before":before,"readback":after,"formal_react_credit":0,"release_allowed":False,"anatomical_rig_verified":False,"hidden_surface_evidence":"inferred","rendered_views":[]}
def saveaudit():
    (out/"audit.json").write_text(json.dumps(audit,indent=2))
saveaudit()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"seed_inspection.blend"))
scene=bpy.context.scene
center=(lo+hi)/2
extent=max(hi-lo)
scene.render.engine="CYCLES"
scene.cycles.device="CPU";scene.cycles.samples=8
scene.render.resolution_x=512;scene.render.resolution_y=512;scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.world=bpy.data.worlds.new("Studio")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.22,.22,.22,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.55
scene.view_settings.view_transform="AgX"
for name,direction,energy in [("Key",(2,-3,4),900),("Fill",(-3,-2,1),500),("Rim",(1,3,2),700)]:
    data=bpy.data.lights.new(name,"AREA");data.energy=energy*extent*extent;data.shape="DISK";data.size=extent*1.3
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o)
    o.location=center+Vector(direction).normalized()*extent*3
    o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
cam=bpy.data.objects.new("ReadbackCamera",bpy.data.cameras.new("ReadbackCamera"))
scene.collection.objects.link(cam);scene.camera=cam;cam.data.type="ORTHO";cam.data.ortho_scale=extent*1.5
for a in (0,90,180,270):
    r=math.radians(a)
    cam.location=center+Vector((math.sin(r),-math.cos(r),.12)).normalized()*extent*3
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(out/("readback_%03d.png"%a))
    bpy.ops.render.render(write_still=True)
    audit["rendered_views"].append(a);saveaudit()
print("SEED_GLTF_READBACK_OK_NOT_ART_APPROVED")
