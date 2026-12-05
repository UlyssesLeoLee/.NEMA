"""Run inside Blender. Render exact current source with locked orthographic cameras.
Outputs image and projection manifest, not generated art or verified 3D improvement."""
import bpy, sys, json, itertools, hashlib, math
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]
src=Path(args[0]);out=Path(args[1]);out.mkdir(parents=True,exist_ok=True)
expected='7481f57759ed128525d03df54ee2cfff66b859339519c387f6232d308c33a7e7'
digest=hashlib.sha256(src.read_bytes()).hexdigest()
assert digest==expected,'Exact V534 source is mandatory'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src.resolve()))
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=True
scene.render.resolution_x=512;scene.render.resolution_y=512;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.world=bpy.data.worlds.new('Neutral studio');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.32,.32,.32,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
def area(name,pos,power,size):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector((0,0,1.1))-o.location).to_track_quat('-Z','Y').to_euler()
area('Key',(2,-3,3),400,3);area('Fill',(-2,-2,2),220,3);area('Rim',(0,2,3),350,2)
cam=bpy.data.objects.new('Locked spherical camera',bpy.data.cameras.new('Locked spherical camera'));scene.collection.objects.link(cam);scene.camera=cam;cam.data.type='ORTHO'
def conv(v):return Vector((v[0],-v[2],v[1]))
rows=[]
for region,center,span in [('head',(0,1.64,.045),.43),('whole',(0,.87,0),2.15)]:
    k=0
    for d in itertools.product((-1,0,1),repeat=3):
        if not any(d):continue
        k+=1;n=Vector(d).normalized();u=Vector((0,1,0)) if abs(n.y)<.99 else Vector((0,0,1))
        right=u.cross(n).normalized();up=n.cross(right)
        from mathutils import Matrix
        cam.location=conv(Vector(center)+3*n)
        cam.rotation_euler=Matrix((conv(right),conv(up),conv(n))).transposed().to_euler()
        cam.data.ortho_scale=span
        filename=f'{region}_C{k:02}.png';scene.render.filepath=str((out/filename).resolve())
        bpy.ops.render.render(write_still=True)
        rows.append(dict(region=region,camera=f'C{k:02}',center=center,direction=list(n),right=list(right),up=list(up),span_m=span,size_px=512,file=filename,sha256=hashlib.sha256((out/filename).read_bytes()).hexdigest()))
(out/'camera_manifest.json').write_text(json.dumps(dict(source_sha256=digest,scope='MODEL_DERIVED_RENDER_NOT_ART_TARGET',views=rows,formal_react_credit=0),indent=2))
