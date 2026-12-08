import bpy, sys, math, json, hashlib, time
from pathlib import Path
from mathutils import Vector

src, out = map(Path, sys.argv[sys.argv.index("--")+1:])
src, out = src.resolve(), out.resolve()
out.mkdir(parents=True, exist_ok=True)
expected = "9897446669f321c09090d89501b33078b960f491200ce4ab5868c1f90b2c8538"
with src.open("rb") as f:
    assert hashlib.file_digest(f, "sha256").hexdigest() == expected, "Incorrect V758 source"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
sc = bpy.context.scene
bones = {b.name for o in sc.objects if o.type == "ARMATURE" for b in o.data.bones}
guides = sorted(n for n in bones if n.startswith("V756.groom."))
heroes = sorted(n for n in bones if n.startswith("V758.hero."))
assert len(guides) == 6 and len(heroes) == 48, (guides, heroes)
meshes = [o for o in sc.objects if o.type == "MESH"]
assert len(meshes) >= 59, len(meshes)
audit = dict(source_sha256=expected, blender=bpy.app.version_string, engine="CYCLES", device="CPU", guide_bones=guides, independent_bones=heroes, imported_meshes=len(meshes), renders=[], status="IN_PROGRESS", artistic_acceptance=False, collision_certified=False)
def write_audit():
    (out / "native_audit.json").write_text(json.dumps(audit, indent=2))
write_audit()
# Preserve all vertex colors, texture links, geometry, skin weights and transforms.
for mat in bpy.data.materials:
    if not mat.use_nodes: continue
    for p in mat.node_tree.nodes:
        if p.type != "BSDF_PRINCIPLED": continue
        def setv(k, v):
            if k in p.inputs and not p.inputs[k].is_linked:
                p.inputs[k].default_value = v
        n = mat.name.lower()
        if "skin |" in n:
            setv("Subsurface Weight", .09)
            setv("Subsurface Radius", (1,.48,.27))
            setv("Subsurface Scale", .006)
            setv("Roughness", .43)
            setv("Specular IOR Level", .34)
        elif "chestnut" in n or "interstitial fibers" in n:
            setv("Roughness", .37)
            setv("Anisotropic IOR Level", .60)
        elif "eye sclera" in n:
            setv("Roughness", .23)
            setv("Coat Weight", .10)
            setv("Coat Roughness", .13)
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.use_denoising = True
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = .015
sc.cycles.max_bounces = 12
sc.cycles.diffuse_bounces = 4
sc.cycles.glossy_bounces = 6
sc.cycles.transmission_bounces = 8
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "16"
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.world = bpy.data.worlds.new("Neutral studio world")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (.14,.14,.14,1)
bg.inputs[1].default_value = .35
sc.view_settings.view_transform = "AgX"
# GLTF +Y-up/+Z-forward is imported as Blender +Z-up/-Y-forward.
d = bpy.data.cameras.new("Inspection camera")
cam = bpy.data.objects.new("Inspection camera", d)
sc.collection.objects.link(cam)
sc.camera = cam
lights = []
def aim(obj, point):
    obj.rotation_euler = (point - obj.location).to_track_quat("-Z","Y").to_euler()
def lighting(center, az, scale, neutral=False):
    for obj in lights:
        bpy.data.objects.remove(obj, do_unlink=True)
    lights.clear()
    a = math.radians(az)
    def rot(v):
        x,y,z = v
        return Vector((x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a),z))
    for name, pos, power, size, color in [
        ("Key",(-.55,-.85,.55),65,.65,(1,.91,.83)),
        ("Fill",(.60,-.52,.16),28,.55,(.84,.92,1)),
        ("Rim",(.45,.48,.50),70,.46,(1,.92,.77))]:
        data = bpy.data.lights.new(name,"AREA")
        data.energy = power*scale*scale
        data.shape = "DISK"
        data.size = size*scale
        data.color = (1,1,1) if neutral else color
        obj = bpy.data.objects.new(name,data)
        sc.collection.objects.link(obj)
        obj.location = center + rot(pos)*scale
        aim(obj,center)
        lights.append(obj)
def render(name, az, portrait, neutral=False):
    center = Vector((0,-.045,1.705)) if portrait else Vector((0,-.03,.89))
    a = math.radians(az)
    d.type = "ORTHO" if neutral or not portrait else "PERSP"
    d.lens = 85
    d.ortho_scale = .31 if portrait else 2.12
    dist = .80 if portrait else 4.0
    cam.location = center + Vector((dist*math.sin(a),-dist*math.cos(a),0))
    aim(cam,center)
    lighting(center,az,1 if portrait else 4.5,neutral)
    sc.render.resolution_x = 1536 if portrait else 1280
    sc.render.resolution_y = 1536 if portrait else 1920
    sc.cycles.samples = 192
    sc.render.filepath = str(out/(name+".png"))
    t=time.monotonic()
    bpy.ops.render.render(write_still=True)
    p=out/(name+".png")
    assert p.is_file() and p.stat().st_size > 0
    with p.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    audit["renders"].append(dict(file=p.name,sha256=digest,seconds=round(time.monotonic()-t,2),azimuth=az,width=sc.render.resolution_x,height=sc.render.resolution_y,samples=sc.cycles.samples,projection=d.type,neutral=neutral))
    write_audit()
for az in (0,45,90,180):
    render(f"portrait_{az:03d}",az,True)
for az in (0,90,180):
    render(f"full_{az:03d}",az,False)
render("neutral_face_000",0,True,True)
# Save a portrait-ready scene (no geometry edits) and keep textures internal.
center=Vector((0,-.045,1.705)); cam.location=center+Vector((0,-.80,0)); aim(cam,center)
d.type="PERSP"; d.lens=85; lighting(center,0,1)
sc.render.resolution_x=sc.render.resolution_y=1536
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"V758_Cycles_Inspection.blend"))
audit["status"]="RENDER_COMPLETE_NOT_ART_APPROVED"
write_audit()
