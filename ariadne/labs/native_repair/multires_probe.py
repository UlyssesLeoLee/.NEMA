"""Native Multires reshape capability on a controlled quad patch, not a character."""
import bpy,sys,json,subprocess
from pathlib import Path
import numpy as np
from mathutils import Vector
def eval_coords(o):
    ob=o.evaluated_get(bpy.context.evaluated_depsgraph_get());m=ob.to_mesh()
    try:return np.array([v.co[:] for v in m.vertices],float)
    finally:ob.to_mesh_clear()
def main():
    solver,out=map(lambda x:Path(x).resolve(),sys.argv[sys.argv.index("--")+1:]);out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    n=9;v=[((x-4)*.012,(y-4)*.012,.006*np.exp(-((x-4)**2+(y-4)**2)/8)) for y in range(n) for x in range(n)]
    faces=[(y*n+x,y*n+x+1,(y+1)*n+x+1,(y+1)*n+x) for y in range(n-1) for x in range(n-1)]
    me=bpy.data.meshes.new("quad patch");me.from_pydata(v,[],faces);me.update();ob=bpy.data.objects.new("native multires test",me);bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    mod=ob.modifiers.new("Multiresculpt","MULTIRES")
    for _ in range(2):bpy.ops.object.multires_subdivide(modifier=mod.name,mode="CATMULL_CLARK")
    mod.levels=2;mod.sculpt_levels=2;mod.render_levels=2;bpy.context.view_layer.update()
    before=eval_coords(ob)
    # A copy of the exact evaluated topology is the source of native Multires Reshape.
    dg=bpy.context.evaluated_depsgraph_get();patch=bpy.data.meshes.new_from_object(ob.evaluated_get(dg));target=bpy.data.objects.new("sculpt displacement source",patch);bpy.context.collection.objects.link(target)
    p=np.array([x.co[:] for x in patch.vertices],float);edges=[tuple(e.vertices) for e in patch.edges];c=int(np.argmin(np.linalg.norm(p[:,:2],axis=1)))
    pins=(np.max(abs(p[:,:2]),axis=1)>.044)
    # Orthogonal observations: front X/Z and side Y/Z in mm. Actual ARAP local/global rotations.
    with (out/"problem.txt").open("w") as f:
        print(len(p),len(edges),3,1.,.01,4.,file=f)
        for i,x in enumerate(p):print(*(x*1000),int(pins[i]),file=f)
        for i,j in edges:print(i,j,1.,file=f)
        for axis,r in [(0,1.),(1,-.5),(2,3.)]:
            a=np.eye(3)[axis];print(30.,r,1,c,*a,file=f)
    rr=subprocess.run([str(solver),str(out/"problem.txt"),str(out/"delta.txt")],capture_output=True,text=True,check=True)
    delta=np.loadtxt(out/"delta.txt",skiprows=1)/1000;assert delta.shape==p.shape and np.linalg.norm(delta,axis=1).max()>1e-5
    assert np.max(abs(delta[pins]))<1e-10
    for i,x in enumerate(patch.vertices):x.co=Vector(p[i]+delta[i])
    patch.update();target.select_set(True);ob.select_set(True);bpy.context.view_layer.objects.active=ob
    result=bpy.ops.object.multires_reshape(modifier=mod.name);assert "FINISHED" in result,result
    bpy.data.objects.remove(target,do_unlink=True);bpy.context.view_layer.update()
    after=eval_coords(ob);assert before.shape==after.shape
    effect=np.linalg.norm(after-before,axis=1);assert effect.max()>1e-4
    match=np.linalg.norm(after-(p+delta),axis=1);assert match.max()<.0005,match.max()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"multires_probe.blend"))
    (out/"multires.json").write_text(json.dumps({"scope":"quad fixture only","native_multires_levels":mod.total_levels,"evaluated_vertices":len(after),"max_actual_delta_mm":float(effect.max()*1000),"max_reshape_residual_mm":float(match.max()*1000),"rust_log":rr.stdout,"final_release_allowed":False},indent=2))
main()
