"""Native Cycles diagnostic / lookdev stage. Never awards reconstruction credit."""
import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
fixture="--fixture" in args
out=Path("cinema-evidence"); out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
if fixture:
    # Deliberately unrelated optical test chart; not an Ariadne substitute.
    def mat(name,color,metal,rough,sss=0,anis=0):
        m=bpy.data.materials.new(name);m.use_nodes=True
        n=m.node_tree.nodes.get("Principled BSDF")
        for k,v in {"Base Color":(*color,1),"Metallic":metal,"Roughness":rough,"Subsurface Weight":sss,"Anisotropic IOR Level":anis}.items():
            if k in n.inputs:n.inputs[k].default_value=v
        return m
    for i,m in enumerate([mat("skin swatch",(.68,.36,.23),0,.38,.08),mat("gold swatch",(.83,.51,.13),1,.23,0,.3),mat("crimson textile swatch",(.28,.014,.026),0,.36,0,.35)]):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=.34,location=((i-1)*.76,0,.35))
        o=bpy.context.object;o.data.materials.append(m)
        for p in o.data.polygons:p.use_smooth=True
else:
    source=Path("input/source.glb")
    assert source.is_file(),"Verified source required"
    bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
    assert any(o.type=="ARMATURE" for o in bpy.context.scene.objects)
scene=bpy.context.scene
meshes=[o for o in scene.objects if o.type=="MESH" and not o.hide_render]
assert meshes
scene.frame_set(scene.frame_start)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
bounds=[o.evaluated_get(dg).matrix_world@Vector(c) for o in meshes for c in o.evaluated_get(dg).bound_box]
lo=Vector(tuple(min(v[k] for v in bounds) for k in range(3))); hi=Vector(tuple(max(v[k] for v in bounds) for k in range(3)))
center=(lo+hi)/2
height=max(hi.z-lo.z, .1); width=max(hi.x-lo.x,hi.y-lo.y,.1)
size=max(height,width)
# Scene-scaled studio: no opaque overlays on the character.
world=bpy.data.worlds.new("Neutral studio world"); world.use_nodes=True
world.node_tree.nodes["Background"].inputs["Color"].default_value=(.18,.20,.24,1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value=.22
scene.world=world
def area(name,offset,power,diameter,color,target=center):
    l=bpy.data.lights.new(name,"AREA");l.energy=power*size**2;l.shape="DISK";l.size=diameter*size;l.color=color
    o=bpy.data.objects.new(name,l);scene.collection.objects.link(o);o.location=center+Vector(offset)*size
    o.rotation_euler=(target-o.location).to_track_quat("-Z","Y").to_euler()
    return o
area("Warm soft key",(-.85,-1.4,.9),340,1.0,(1,.88,.76))
area("Cool broad fill",(1,-.6,.35),110,1.25,(.75,.85,1))
area("Gold hair rim",(.65,1.1,.85),400,.85,(1,.81,.56))
area("Top softbox",(-.25,.1,1.6),180,.9,(1,.95,.87))
# Studio plane below lowest geometry, never hides an unsupported heel.
bpy.ops.mesh.primitive_plane_add(size=size*200,location=(center.x,center.y,lo.z-.005*size))
floor=bpy.context.object;floor.name="Diagnostic studio floor"
m=bpy.data.materials.new("Neutral graphite studio");m.diffuse_color=(.045,.052,.065,1);m.use_nodes=True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=m.diffuse_color
m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.72
floor.data.materials.append(m)
bpy.ops.object.camera_add()
cam=bpy.context.object;scene.camera=cam;cam.data.type="PERSP";cam.data.lens=70;cam.data.sensor_width=36
cam.data.clip_end=max(100,size*300)
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=32 if fixture else 96
scene.cycles.use_denoising=True;scene.cycles.adaptive_threshold=.03
scene.cycles.max_bounces=8;scene.cycles.transparent_max_bounces=16
scene.view_settings.view_transform="AgX"
scene.render.resolution_x=720 if fixture else 1080
scene.render.resolution_y=480 if fixture else 1440
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.image_settings.color_mode="RGBA"
scene.render.film_transparent=False
views=[("optical_fixture",0,7)] if fixture else [("beauty_front",0,4),("beauty_three_quarter",35,7),("beauty_profile",90,3),("beauty_back",180,3)]
for name,az,el in views:
    a,e=map(math.radians,(az,el))
    direction=Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))
    cam.location=center+direction*size*3.1
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.dof.use_dof=False
    scene.render.filepath=str((out/(name+".png")).resolve())
    bpy.ops.render.render(write_still=True)
    assert (out/(name+".png")).stat().st_size>1000
# Preserve the authored scene only for a real imported character.
if not fixture:
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str((out/"cinematic-lookdev.blend").resolve()),compress=True)
(out/"cinema-audit.json").write_text(json.dumps(dict(status="FIXTURE_ONLY" if fixture else "LOOKDEV_ONLY",blender=bpy.app.version_string,engine=scene.render.engine,samples=scene.cycles.samples,views=[v[0] for v in views],source_materials_preserved=True,formal_react_credit=0,release_allowed=False),indent=2))
