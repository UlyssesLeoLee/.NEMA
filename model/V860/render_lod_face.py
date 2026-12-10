import bpy,math,json
from pathlib import Path
from mathutils import Vector
p=Path('/mnt/data/V860'); src='/mnt/data/V860/V860_face_calibrated_GROOM_LOD_NOT_FINAL.blend'
bpy.ops.wm.open_mainfile(filepath=src);s=bpy.context.scene;bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
eyes=[]
for name in ['Eyeball L','Eyeball R']:
 o=bpy.data.objects[name];e=o.evaluated_get(dg);m=e.to_mesh();pts=[e.matrix_world@v.co for v in m.vertices];eyes.append(sum(pts,Vector())/len(pts));e.to_mesh_clear()
center=(eyes[0]+eyes[1])*0.5;center.z-=.035
allow=['independent adult anatomy','eyeball','iris','pupil','eyebrow','eyeliner','eyelash','lash','cornea','tear']
for o in list(s.objects):
 if o.type in ('CAMERA','LIGHT'): bpy.data.objects.remove(o,do_unlink=True)
 elif o.type in ('MESH','CURVES','CURVE'): o.hide_render=not any(k in o.name.lower() for k in allow)
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=True
s.render.resolution_x=800;s.render.resolution_y=800;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX'
s.world=bpy.data.worlds.new('V860 LOD face calibrated');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.18,.18,.18,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.4
camd=bpy.data.cameras.new('V860 LOD orthographic');cam=bpy.data.objects.new('V860 LOD orthographic',camd);s.collection.objects.link(cam);s.camera=cam;camd.type='ORTHO';camd.ortho_scale=.4
for name,loc,power,size in [('Key',(-.5,-.65,.45),65,.55),('Fill',(.55,-.55,.12),28,.6),('Rim',(.35,.5,.5),70,.45)]:
 d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=center+Vector(loc);o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
axis=(eyes[1]-eyes[0]);axis.z=0;axis.normalize();front=Vector((axis.y,-axis.x,0))
if front.y>0: front=-front
meta={}
for name,angle in [('front',0),('side',90)]:
 a=math.radians(angle)
 direction=Vector((front.x*math.cos(a)-front.y*math.sin(a),front.x*math.sin(a)+front.y*math.cos(a),0))
 cam.location=center+direction*1.5;cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();bpy.context.view_layer.update()
 meta[name]={'azimuth':angle,'center':list(center),'ortho_scale':.4,'resolution':[800,800],'camera_matrix':[list(row) for row in cam.matrix_world]}
 s.render.filepath=str(p/f'lod_{name}.png');bpy.ops.render.render(write_still=True);print('RENDERED',name,flush=True)
(p/'camera_manifest.json').write_text(json.dumps(meta,indent=2))