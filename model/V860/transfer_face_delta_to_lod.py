import bpy,sys,numpy as np,json,hashlib
from pathlib import Path
src=Path(sys.argv[sys.argv.index('--')+1]);dst=Path(sys.argv[sys.argv.index('--')+2])
a=np.load('/mnt/data/V860/v850_body2.npz')['basis'];b=np.load('/mnt/data/V860/v860_body2.npz')['basis'];delta=b-a
bpy.ops.wm.open_mainfile(filepath=str(src));bpy.context.view_layer.update()
objs=[o for o in bpy.context.scene.objects if o.type=='MESH' and 'independent adult anatomy' in (o.name+' '+o.data.name).lower()]
if len(objs)!=1:raise RuntimeError(f'body candidates {[(o.name,o.data.name) for o in objs]}')
o=objs[0];kb=o.data.shape_keys.key_blocks
if len(o.data.vertices)!=len(delta) or 'Basis' not in kb:raise RuntimeError('topology mismatch')
for k in kb:
 if len(k.data)!=len(delta):raise RuntimeError('shape key vertex mismatch '+k.name)
 for i,d in enumerate(delta):k.data[i].co.x+=float(d[0]);k.data[i].co.y+=float(d[1]);k.data[i].co.z+=float(d[2])
o.data.update();bpy.context.view_layer.update()
# Verify basis exactness against the V860 target arrays after transfer.
actual=np.array([v.co[:] for v in kb['Basis'].data],dtype=np.float64)
err=np.linalg.norm(actual-b,axis=1)
report={'source_lod':str(src),'output':str(dst),'topology_vertices':len(delta),'shape_keys_updated':len(kb),'max_basis_error_m':float(err.max()),'mean_basis_error_m':float(err.mean()),'p99_basis_error_m':float(np.percentile(err,99)),'max_transferred_delta_mm':float(np.linalg.norm(delta,axis=1).max()*1000),'changed_vertices':int((np.linalg.norm(delta,axis=1)>1e-7).sum()),'native_master_source_untouched':True}
dst.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(dst));Path(str(dst)+'.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))