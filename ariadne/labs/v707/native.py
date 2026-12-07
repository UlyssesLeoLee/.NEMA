import bpy, math, json
from pathlib import Path
from mathutils import Vector
out=Path("sculpt-evidence"); out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
# Native multires capability, separate from the inverse-render fixture.
bpy.ops.mesh.primitive_cube_add()
o=bpy.context.object
m=o.modifiers.new("Native Multires","MULTIRES")
for _ in range(2):
    bpy.ops.object.multires_subdivide(modifier=m.name, mode="CATMULL_CLARK")
assert m.total_levels == 2
bpy.ops.wm.save_as_mainfile(filepath=str((out/"multires_fixture.blend").resolve()))
native={"blender":bpy.app.version_string,"multires_levels":m.total_levels,"native_viewport_brush_test":"NOT_RUN","scope":"synthetic only"}
bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=1)
o=bpy.context.object
o.name="SourceFixture"
o.data.calc_loop_triangles()
v=[tuple(x.co) for x in o.data.vertices]
f=[tuple(t.vertices) for t in o.data.loop_triangles]
def ply(path,verts):
    with path.open("w") as h:
        h.write(f"ply\nformat ascii 1.0\nelement vertex {len(verts)}\nproperty float x\nproperty float y\nproperty float z\nelement face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n")
        for p in verts: h.write("%.9g %.9g %.9g\n"%tuple(p))
        for t in f: h.write("3 %d %d %d\n"%t)
ply(out/"source.ply",v)
# Fixed synthetic geometry. Target coordinates are reserved for evaluation.
target=[]
for x,y,z in v:
    d=.17*math.exp(-((x-.55)**2+(y+.4)**2+(z-.55)**2)/.24)-.12*math.exp(-((x+.65)**2+(y-.3)**2+(z+.5)**2)/.20)
    target.append(((1+d)*x*1.04,(1+d)*y*.93,(1+d)*z*1.12))
ply(out/"target.ply",target)
native.update(vertices=len(v),triangles=len(f))
(out/"native.json").write_text(json.dumps(native,indent=2))
