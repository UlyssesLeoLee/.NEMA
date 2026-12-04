"""Evaluated mesh surface roundtrip gate; samples are not full collision or art certification."""
import bpy,numpy as np,json,sys,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def capture(path):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.gltf(filepath=str(path));bpy.context.scene.frame_set(1);bpy.context.view_layer.update()
 dep=bpy.context.evaluated_depsgraph_get();result={}
 for o in bpy.context.scene.objects:
  if o.type!='MESH':continue
  e=o.evaluated_get(dep);m=e.data;m.calc_loop_triangles()
  v=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',v)
  v=v.reshape(-1,3).astype(float);M=np.array(e.matrix_world);v=v@M[:3,:3].T+M[:3,3]
  f=np.array([t.vertices[:] for t in m.loop_triangles],np.int32)
  if len(f)==0:continue
  if not np.isfinite(v).all():raise ValueError('nonfinite geometry')
  result[o.name]=(v,f)
 if not result:raise ValueError('empty mesh')
 return result
def compare(a,b):
 if set(a)!=set(b):return {'pass':False,'reason':'mesh identity mismatch'}
 scale=float(np.linalg.norm(np.ptp(np.concatenate([v for v,f in a.values()]),axis=0)));tol=max(scale*1e-5,1e-8);reports={}
 for k,(v,f) in a.items():
  w,g=b[k];trees=[BVHTree.FromPolygons(x.tolist(),y.tolist(),all_triangles=True) for x,y in ((v,f),(w,g))];sides=[]
  for (x,y),tree in zip(((v,f),(w,g)),trees[::-1]):
   vi=np.unique(np.r_[np.linspace(0,len(x)-1,min(1200,len(x)),dtype=int),x.argmin(0),x.argmax(0)])
   fi=np.linspace(0,len(y)-1,min(1200,len(y)),dtype=int);pts=np.r_[x[vi],x[y[fi]].mean(1)]
   ds=[]
   for p in pts:
    hit=tree.find_nearest(Vector(p));ds.append(float(hit[3]) if hit[0] is not None else float('inf'))
   sides.append({'samples':len(ds),'max':max(ds),'p95':float(np.percentile(ds,95))})
  bounds=float(max(np.max(np.abs(v.min(0)-w.min(0))),np.max(np.abs(v.max(0)-w.max(0)))))
  reports[k]={'triangles_before':len(f),'triangles_after':len(g),'bounds_error':bounds,'directions':sides,'pass':len(f)==len(g) and bounds<=tol and all(d['max']<=tol for d in sides)}
 return {'pass':all(r['pass'] for r in reports.values()),'world_tolerance':tol,'components':reports}
src,dst,out=map(Path,sys.argv[sys.argv.index('--')+1:]);a=capture(src);b=capture(dst);r=compare(a,b);k=max(b,key=lambda x:len(b[x][0]));v,f=b[k];moved=dict(b);moved[k]=(v+np.array([.02,0,0]),f);negative=not compare(a,moved)['pass'];out.write_text(json.dumps({'source_sha256':sha(src),'readback_sha256':sha(dst),'geometry':r,'same_count_translation_rejected':negative,'formal_react_credit':0,'release_allowed':False,'scope':'sampled evaluated geometry only'},indent=2))
print('GEOMETRY_GATE',r['pass'],'NEGATIVE_CONTROL',negative)
if not r['pass'] or not negative:raise RuntimeError('geometry gate failed')
