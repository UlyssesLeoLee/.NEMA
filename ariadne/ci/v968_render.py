import argparse, hashlib, json, math, pathlib, sys
import bpy
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument("--model",required=True)
p.add_argument("--out",required=True)
p.add_argument("--sha256",required=True)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
src=pathlib.Path(a.model)
out=pathlib.Path(a.out)
out.mkdir(parents=True,exist_ok=True)
with src.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
if digest.lower()!=a.sha256.lower(): raise RuntimeError("Input SHA-256 mismatch")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
if not meshes: raise RuntimeError("No meshes imported")
pts=[o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo=Vector(tuple(min(v[i] for v in pts) for i in range(3)))
hi=Vector(tuple(max(v[i] for v in pts) for i in range(3)))
center=(lo+hi)/2
height=hi.z-lo.z
if height<=0: raise RuntimeError("Invalid scene bounds")
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.samples=64
scene.cycles.use_denoising=True
scene.render.resolution_x=1000
scene.render.resolution_y=1400
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.world=bpy.data.worlds.new("Studio")
scene.world.use_nodes=True
scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.22,.22,.22,1)
scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.35
scene.view_settings.view_transform="AgX"
def aim(o,target):
    o.rotation_euler=(target-o.location).to_track_quat("-Z","Y").to_euler()
for name,offset,energy,size in [
    ("Key",(2,-3,3),650,2.0),("Fill",(-2,-2,1),300,2.5),("Rim",(1,2,2),500,1.5)]:
    d=bpy.data.lights.new(name,"AREA")
    d.energy=energy*height**2/4
    d.shape="DISK"; d.size=size*height/2
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.location=center+Vector(offset)*height/2
    aim(o,center)
d=bpy.data.cameras.new("Review")
cam=bpy.data.objects.new("Review",d); scene.collection.objects.link(cam); scene.camera=cam
d.type="ORTHO"
def render(label,angle,target,scale):
    t=math.radians(angle)
    cam.location=target+Vector((math.sin(t),-math.cos(t),.03))*height*3
    aim(cam,target)
    d.ortho_scale=scale
    scene.render.filepath=str(out/(label+".png"))
    bpy.ops.render.render(write_still=True)
for angle in (0,45,90,135,180,225,270,315):
    render(f"full_{angle:03}",angle,center,max(height,(hi.x-lo.x)*1.4,(hi.y-lo.y)*1.4)*1.15)
# The close-up is a geometric framing estimate, not a validated anatomical landmark.
for angle in (0,15,-15,45,-45,90,-90):
    target=Vector((center.x,center.y,lo.z+height*.67))
    render(f"torso_{angle:+04}",angle,target,height*.48)
report={"input_sha256":digest,"mesh_count":len(meshes),"armature_count":sum(o.type=="ARMATURE" for o in scene.objects),"render_engine":"CYCLES","geometry_modified":False,"status":"RENDER_DIAGNOSTIC_ONLY","limitations":["Input materials retained as imported; photorealism not certified","Camera front direction and torso framing need visual verification","No anatomy, garment collision or artistic acceptance claimed"]}
(out/"audit.json").write_text(json.dumps(report,indent=2))
