"""Apply explicit per-camera 2D correction observations to exact V534. No generated target fabrication.
This is a neutral-pose lower-face geometry inspection tool, not a production release."""
import argparse, copy, hashlib, json, struct
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from reverse_solver import cameras, solve
EXPECTED='7481f57759ed128525d03df54ee2cfff66b859339519c387f6232d308c33a7e7'
def load(p):
    b=Path(p).read_bytes();assert hashlib.sha256(b).hexdigest()==EXPECTED
    magic,ver,total,n,kind=struct.unpack_from('<4sIIII',b,0)
    assert magic==b'glTF' and ver==2 and total==len(b) and kind==0x4e4f534a
    j=json.loads(b[20:20+n]);size,kind=struct.unpack_from('<II',b,20+n)
    assert kind==0x004e4942 and 28+n+size==len(b)
    return j,bytearray(b[28+n:])
def acc(j,b,i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']]
    assert 'sparse' not in a
    dt=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']])
    k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    return np.ndarray((a['count'],k),dtype=dt,buffer=b,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',dt.itemsize*k),dt.itemsize))
def append(j,b,q):
    q=np.ascontiguousarray(q,dtype='<f4');pad=(-len(b))%4;b.extend(b'\0'*pad);offset=len(b);b.extend(q.tobytes())
    j['bufferViews'].append({'buffer':0,'byteOffset':offset,'byteLength':q.nbytes})
    j['accessors'].append({'bufferView':len(j['bufferViews'])-1,'componentType':5126,'count':len(q),'type':'VEC3'})
    return len(j['accessors'])-1
def norm(q,f):
    a=q[f];n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]);r=np.zeros_like(q)
    for k in range(3):np.add.at(r,f[:,k],n)
    return r/np.maximum(np.linalg.norm(r,axis=1,keepdims=True),1e-15)
def check(a,b,f):
    x=a[f];y=b[f];n=np.cross(x[:,1]-x[:,0],x[:,2]-x[:,0]);m=np.cross(y[:,1]-y[:,0],y[:,2]-y[:,0]);good=np.sum(n*n,axis=1)>1e-22
    return bool(np.all(np.sum(n*m,axis=1)[good]>.1*np.sum(n*n,axis=1)[good]))
def main():
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('targets');p.add_argument('out');a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    j,b=load(a.source);m=j['meshes'][2];assert m['name']=='GEO-body_female_realistic'
    pr=m['primitives'][0];attr=pr['attributes'];v=acc(j,b,attr['POSITION']).astype(float);f=acc(j,b,pr['indices']).reshape(-1,3).astype(int)
    morph=[acc(j,b,t['POSITION']).astype(float) for t in pr['targets']]
    w=m.get('weights',[0]*len(morph));v0=v+sum((a*d for a,d in zip(w,morph)),start=np.zeros_like(v))
    parents={c:i for i,n in enumerate(j['nodes']) for c in n.get('children',[])}
    cache={}
    def world(i):
        if i in cache:return cache[i]
        n=j['nodes'][i];q=np.eye(4)
        if 'matrix' in n:q=np.array(n['matrix']).reshape(4,4).T
        else:
            q[:3,:3]=Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix()@np.diag(n.get('scale',[1,1,1]));q[:3,3]=n.get('translation',[0,0,0])
        cache[i]=world(parents[i])@q if i in parents else q
        return cache[i]
    nodes=[(i,n) for i,n in enumerate(j['nodes']) if n.get('mesh')==2];assert len(nodes)==1
    skin=j['skins'][nodes[0][1]['skin']];ib=acc(j,b,skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    sm=np.array([world(i) for i in skin['joints']])@ib
    ids=acc(j,b,attr['JOINTS_0']).astype(int);weights=acc(j,b,attr['WEIGHTS_0']).astype(float)
    mat=np.einsum('nv,nvij->nij',weights,sm[ids])
    posed=np.einsum('nij,nj->ni',mat,np.c_[v0,np.ones(len(v0))])[:,:3]
    manifest=json.loads(Path(a.targets).read_text())
    assert manifest['source_sha256']==EXPECTED and manifest['region']=='head'
    assert manifest['provenance'] in ('generated_same_camera_art','artist_same_camera_edit')
    # Artist-generated observations are design targets, not measured anatomy.
    obs=manifest['observations'];cam={c['id']:c for c in cameras()};hold=set(manifest['holdout_cameras']);assert hold and hold<set(cam)
    assert set(o['camera'] for o in obs)==set(cam)
    assert len(obs)>=52
    # Local smooth support for cheeks, mouth-side, jaw and chin; protect eyes and neck.
    basis=[];x,y,z=v.T
    support=np.clip((y-1.54)/.025,0,1)*np.clip((1.65-y)/.02,0,1)*np.clip((z-.06)/.025,0,1)
    support=support*support*(3-2*support)
    for cx,cy,cz,sx,sy,sz in [(s*.044,1.63,.12,.033,.028,.034) for s in (-1,1)]+[(s*.037,1.606,.13,.026,.022,.028) for s in (-1,1)]+[(0,1.565,.102,.036,.026,.035),(0,1.585,.104,.05,.035,.035)]:
        g=.0015*support*np.exp(-((x-cx)/sx)**2-((y-cy)/sy)**2-((z-cz)/sz)**2)
        for d in range(3):
            q=np.zeros_like(v);q[:,d]=g;basis.append(q)
    basis=np.stack(basis,axis=-1);pb=np.einsum('nij,njk->nik',mat[:,:3,:3],basis)
    for o in obs:
        i=int(o['vertex']);assert 0<=i<len(v) and support[i]>.001
        assert float(o['span_m'])==.43 and int(o['size_px'])==512
        assert len(o['delta_px'])==2 and np.linalg.norm(o['delta_px'])<=40
    train=[o for o in obs if o['camera'] not in hold];test=[o for o in obs if o['camera'] in hold]
    q,c,report=solve(posed,f,pb,train,max_mm=5.)
    def errors(delta):
        result={}
        for o in test:
            C=cam[o['camera']];R=np.array([C['right'],-np.array(C['up'])]);e=R@delta[o['vertex']]*(512/.43)-o['delta_px']
            result.setdefault(o['camera'],[]).append(np.sum(e*e)*o['confidence'])
        return {k:float(np.sqrt(np.mean(v))) for k,v in result.items()}
    before=errors(np.zeros_like(posed));after=errors(q-posed)
    delta=np.einsum('nck,k->nc',basis,c);new=v+delta
    passed=bool(report['orientation_proxy_pass'] and np.max(np.linalg.norm(delta,axis=1))<=.005 and check(v,new,f) and all(check(v+d,new+d,f) for d in morph) and all(after[k]<=before[k]+.01 for k in before) and sum(after.values())<sum(before.values())-1e-6)
    report.update(source_sha256=EXPECTED,targets_sha256=hashlib.sha256(Path(a.targets).read_bytes()).hexdigest(),holdout_before=before,holdout_after=after,accepted_numerical_candidate=passed,scope='GENERATED_OR_ARTIST_TARGET_NEUTRAL_LOWER_FACE_ONLY',formal_react_credit=0,release_allowed=False)
    (out/'inverse_audit.json').write_text(json.dumps(report,indent=2))
    if not passed:raise SystemExit('Candidate rejected; no GLB promoted')
    # Preserve rig, weights, animations and morph position deltas; refresh base and target normals.
    pr['attributes']['POSITION']=append(j,b,new)
    pa=j['accessors'][pr['attributes']['POSITION']];pa['min']=new.astype('f4').min(0).tolist();pa['max']=new.astype('f4').max(0).tolist()
    nn=norm(new,f);pr['attributes']['NORMAL']=append(j,b,nn)
    for t,d in zip(pr['targets'],morph):t['NORMAL']=append(j,b,norm(new+d,f)-nn)
    j['buffers'][0]['byteLength']=len(b)
    js=json.dumps(j,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
    data=struct.pack('<4sII',b'glTF',2,28+len(js)+len(b))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(b),b'BIN\0')+b
    p=out/'Ariadne_V535_Reverse_Inspection.glb';p.write_bytes(data);report['output_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();report['output_bytes']=p.stat().st_size
    (out/'inverse_audit.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
