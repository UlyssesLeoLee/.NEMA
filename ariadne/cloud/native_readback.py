import bpy, json, hashlib, math, sys
from pathlib import Path
from mathutils import Vector
import numpy as np

source=Path("input/source.glb")
out=Path("evidence"); out.mkdir(exist_ok=True)
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b""): h.update(chunk)
    return h.hexdigest()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
rigs=[o for o in bpy.context.scene.objects if o.type=="ARMATURE"]
assert meshes and rigs, "Expected complete character mesh and armature"
assert len(bpy.data.actions)>0, "Animation missing"
inventory=[dict(name=o.name,vertices=len(o.data.vertices),faces=len(o.data.polygons),shape_keys=len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0,vertex_groups=len(o.vertex_groups)) for o in meshes]
scene=bpy.context.scene
scene.frame_set(scene.frame_start)
bpy.context.view_layer.update()
# Native authoring checkpoint; keep original asset byte-for-byte as the next-run source.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str((out/"authoring.blend").resolve()),compress=True)
# Fixed-camera diagnostic renders, not independent 2D references or artistic acceptance.
deps=bpy.context.evaluated_depsgraph_get()
bounds=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
lo=Vector(tuple(min(v[k] for v in bounds) for k in range(3)))
hi=Vector(tuple(max(v[k] for v in bounds) for k in range(3)))
center=(lo+hi)/2; radius=max((v-center).length for v in bounds)
assert radius>0
scene.render.engine="BLENDER_WORKBENCH"
scene.display.shading.light="STUDIO"
scene.display.shading.color_type="MATERIAL"
scene.display.shading.show_shadows=True
scene.display.shading.show_cavity=True
scene.render.resolution_x=640; scene.render.resolution_y=640; scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
bpy.ops.object.camera_add(); cam=bpy.context.object; scene.camera=cam
cam.data.type="ORTHO"; cam.data.ortho_scale=2.25*radius
cam.data.clip_end=max(100,12*radius)
for deg,elev in [(0,0),(90,0),(180,0),(270,0),(0,45),(0,-45)]:
    a=math.radians(deg); e=math.radians(elev)
    cam.location=center+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*radius*4
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str((out/f"az{deg}_el{elev}.png").resolve())
    bpy.ops.render.render(write_still=True)
audit=dict(status="NATIVE_IMPORT_AND_DIAGNOSTIC_RENDER_ONLY",source_sha256=sha(source),blender_version=bpy.app.version_string,mesh_count=len(meshes),rigs=[dict(name=o.name,bones=len(o.data.bones)) for o in rigs],actions=[a.name for a in bpy.data.actions],inventory=inventory,views=6,formal_react_credit=0,release_allowed=False)
(out/"native-audit.json").write_text(json.dumps(audit,indent=2),encoding="utf-8")
