"""V812 R2 diagnostic face/veil reconstruction. Not artistic approval."""
import sys, os, json, struct, hashlib, mmap, shutil, copy
from pathlib import Path
import numpy as np
import cv2
from scipy.spatial.transform import Rotation
from scipy.spatial.distance import cdist
from scipy.spatial import cKDTree
from scipy.linalg import solve
p=str(Path(sys.argv[1]).resolve())
refpath=str(Path(sys.argv[2]).resolve())
outdir=Path(sys.argv[3]).resolve()
outdir.mkdir(parents=True,exist_ok=True)
def sha(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(p)=="e0aebb3036eb688d504d29475f45015bb110934f48f9eeb6b8b18439b3a0e0e4"
assert sha(refpath)=="02a2beb2ffa7b986be5ee5ac9e00340b8fdbf7afbbd3b14b9f8d30bc3853b672"
f=open(p,'rb')
magic,version,total=struct.unpack('<4sII',f.read(12))
jl,jt=struct.unpack('<I4s',f.read(8));D=json.loads(f.read(jl))
bl,bt=struct.unpack('<I4s',f.read(8));bo=f.tell()
assert (magic,version,total)==(b'glTF',2,os.path.getsize(p))
assert jt==b'JSON' and bt==b'BIN\x00'
mm=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
def readacc(i,normalized=True):
    a=D['accessors'][i];v=D['bufferViews'][a['bufferView']]
    dt={5126:'<f4',5125:'<u4',5123:'<u2',5122:'<i2',5121:'u1',5120:'i1'}[a['componentType']]
    c={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']];z=np.dtype(dt).itemsize
    x=np.ndarray((a['count'],c),dtype=dt,buffer=mm,offset=bo+v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',c*z),z))
    if normalized and a.get('normalized'):return np.maximum(x.astype('f4')/np.iinfo(x.dtype).max,-1)
    return x
parents={c:i for i,n in enumerate(D['nodes']) for c in n.get('children',[])}
W={}
def wm(i):
    if i in W:return W[i]
    n=D['nodes'][i];M=np.eye(4)
    if 'matrix'in n:M=np.array(n['matrix']).reshape(4,4,order='F')
    else:
        M[:3,:3]=Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix()@np.diag(n.get('scale',[1,1,1]));M[:3,3]=n.get('translation',[0,0,0])
    W[i]=(wm(parents[i]) if i in parents else np.eye(4))@M
    return W[i]
skins=[(np.array([wm(j) for j in s['joints']])@readacc(s['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)).astype('f4') for s in D['skins']]
def pose(ni,q):
    a=q['attributes'];nd=D['nodes'][ni]
    v=readacc(a['POSITION']).astype('f4').copy();n=readacc(a['NORMAL']).astype('f4').copy()
    for w,t in zip(nd.get('weights',D['meshes'][nd['mesh']].get('weights',[])),q.get('targets',[])):
        if abs(w)>1e-7:
            if 'POSITION'in t:v+=w*readacc(t['POSITION'])
            if 'NORMAL'in t:n+=w*readacc(t['NORMAL'])
    if 'skin'in nd:
        sk=skins[nd['skin']];pp=np.zeros_like(v);nn=np.zeros_like(n);tot=np.zeros(len(v),'f4')
        for k in range(3):
            if f'JOINTS_{k}' not in a:continue
            j=readacc(a[f'JOINTS_{k}'],False);w=readacc(a[f'WEIGHTS_{k}'])
            for h in range(4):
                ii=np.flatnonzero(w[:,h]>0)
                for sel in np.array_split(ii,max(1,len(ii)//40000+1)):
                    M=sk[j[sel,h]];pp[sel]+=w[sel,h,None]*(np.einsum('nij,nj->ni',M[:,:3,:3],v[sel])+M[:,:3,3]);nn[sel]+=w[sel,h,None]*np.einsum('nij,nj->ni',M[:,:3,:3],n[sel]);tot[sel]+=w[sel,h]
        v=pp/np.maximum(tot[:,None],1e-9);n=nn
    else:
        M=wm(ni);v=v@M[:3,:3].T+M[:3,3];n=n@np.linalg.inv(M[:3,:3])
    return v.astype('f4'),(n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9)).astype('f4')
src_path=p
src=np.array([[352,364],[480,366],[325,358],[386,371],[352,354],[352,375],[453,372],[514,363],[480,357],[480,377],[414,438],[391,449],[441,450],[371,488],[457,490],[413,473],[414,507],[311,466],[528,467],[353,520],[482,521],[414,544]],float)
ref=np.array([[495,460],[674,459],[435,450],[538,466],[495,446],[495,478],[634,466],[732,451],[674,445],[674,477],[584,565],[555,587],[612,587],[524,644],[647,644],[584,628],[584,678],[435,631],[732,631],[474,685],[693,685],[584,750]],float)
M,_=cv2.estimateAffinePartial2D(ref[:2],src[:2],method=cv2.LMEDS)
target=cv2.transform(ref[None],M)[0];target[:2]=src[:2]
for i in [17,18,19,20]:
    if abs(target[i,0]-416)<abs(src[i,0]-416):target[i,0]=src[i,0]
delta=(target-src)*.72
delta*=np.minimum(1,14/np.maximum(np.linalg.norm(delta,axis=1),1e-9))[:,None]
anchors=np.array([[270,340],[570,340],[270,465],[570,465],[415,570],[415,300],[415,400],[415,460],[315,315],[520,315]],float)
c=np.vstack([src,anchors]);y=np.vstack([delta,np.zeros((len(anchors),2))]);sigma=36.
coef=solve(np.exp(-cdist(c,c,'sqeuclidean')/(2*sigma*sigma))+np.eye(len(c))*.055,y,assume_a='pos')
def flow(q):return np.exp(-cdist(q,c,'sqeuclidean')/(2*sigma*sigma))@coef
def ss(x):x=np.clip(x,0,1);return x*x*(3-2*x)
def warp(v):
    v=np.asarray(v,dtype=float);x,y,z=v.T
    pr=np.column_stack([400+x*2000,400-(y-1.68)*2000])
    u=flow(pr)*.0005
    gate=ss((z-.065)/.04)*ss((y-1.56)/.04)*ss((1.78-y)/.035)
    out=v.copy();out[:,0]+=u[:,0]*gate;out[:,1]-=u[:,1]*gate
    return out
nodes={n['mesh']:i for i,n in enumerate(D['nodes']) if 'mesh'in n}
def find(s):
    a=[i for i,m in enumerate(D['meshes']) if s in m['name']]
    assert len(a)==1,(s,a)
    return a[0]
def primitive(i):return D['meshes'][i]['primitives'][0]
def posed(i):return pose(nodes[i],primitive(i))[0].astype(float)
def blended(i):
    nd=D['nodes'][nodes[i]];a=primitive(i)['attributes'];n=D['accessors'][a['POSITION']]['count']
    if 'skin' not in nd:return np.broadcast_to(wm(nodes[i])[:3,:3],(n,3,3)).copy()
    B=np.zeros((n,3,3));tot=np.zeros(n)
    for k in range(3):
        if f'JOINTS_{k}' not in a:continue
        j=readacc(a[f'JOINTS_{k}'],False);w=readacc(a[f'WEIGHTS_{k}'])
        for h in range(4):
            B+=w[:,h,None,None]*skins[nd['skin']][j[:,h],:3,:3];tot+=w[:,h]
    return B/np.maximum(tot[:,None,None],1e-12)
def quality(v,d,ix):
    a=v[ix];b=(v+d)[ix];aa=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]);bb=np.cross(b[:,1]-b[:,0],b[:,2]-b[:,0])
    x=np.linalg.norm(aa,axis=1);y=np.linalg.norm(bb,axis=1);sel=(x>1e-11)&(np.max(np.linalg.norm(d[ix],axis=2),axis=1)>1e-7)
    if not sel.any():return {'tested':0,'flips':0,'p01_area_ratio':1.}
    return {'tested':int(sel.sum()),'flips':int(((aa*bb).sum(1)[sel]<0).sum()),'p01_area_ratio':float(np.percentile(y[sel]/x[sel],1))}
face_ids=[find(s) for s in ['independent adult anatomy','upper and lower lash fibers','visible-aperture eyeliner','visible-aperture upper lashes','brow hair mesh']]
F=[(i,posed(i)) for i in face_ids];st=1.
while st>=.0625:
    checks=[quality(v,(warp(v)-v)*st,readacc(primitive(i)['indices'],False).reshape(-1,3)) for i,v in F]
    if all(q['flips']==0 and q['p01_area_ratio']>.45 for q in checks):break
    st*=.5
assert st>=.0625
updates={i:(warp(v)-v)*st for i,v in F}
skirt=posed(find('fitted slit skirt'));skirt_tree=cKDTree(skirt)
veil_ids=[find('sheer silk overpanel -1'),find('sheer silk overpanel +1')]
def veilwarp(v):
    x,y,z=v.T
    t=ss((1.145-y)/.22)
    side=np.sign(x-.008)
    o=v.copy()
    o[:,0]+=side*(.005+.010*(.5+.5*np.cos(2*np.pi*2.15*t)))*t
    o[:,2]+=(.003+.003*np.sin(2*np.pi*1.75*t))*t
    return o
veil_report=[]
for i in veil_ids:
    v=posed(i);ix=readacc(primitive(i)['indices'],False).reshape(-1,3)
    dv=veilwarp(v)-v
    step=1.
    d0=skirt_tree.query(v)[0]
    while step>=.0625:
        q=quality(v,dv*step,ix);d1=skirt_tree.query(v+dv*step)[0]
        if q['flips']==0 and q['p01_area_ratio']>.5 and (d1<.001).sum()<=(d0<.001).sum():break
        step*=.5
    if step>=.0625:
        updates[i]=dv*step
        veil_report.append({'mesh':D['meshes'][i]['name'],'step':step,'max_mm':float(np.linalg.norm(dv*step,axis=1).max()*1000),'near_skirt_proxy_before':int((d0<.001).sum()),'near_skirt_proxy_after':int((d1<.001).sum()),'quality':q})
N=copy.deepcopy(D);base_len=D['buffers'][0]['byteLength'];app=str(outdir/'V812_verified_append.bin');fo=open(app,'wb')
def add(a,typ):
    a=np.ascontiguousarray(a,dtype='<f4');fo.write(b'\0'*((-fo.tell())%4))
    bv={'buffer':0,'byteOffset':base_len+fo.tell(),'byteLength':a.nbytes,'target':34962};fo.write(a.tobytes())
    vi=len(N['bufferViews']);N['bufferViews'].append(bv)
    ac={'bufferView':vi,'componentType':5126,'count':len(a),'type':typ}
    if typ=='VEC3':ac.update(min=a.min(0).tolist(),max=a.max(0).tolist())
    ai=len(N['accessors']);N['accessors'].append(ac);return ai
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
report=[]
for i,dv in updates.items():
    q=primitive(i);a=q['attributes'];qn=N['meshes'][i]['primitives'][0];v=posed(i);B=blended(i)
    sel=np.flatnonzero(np.linalg.norm(dv,axis=1)>1e-8)
    if not len(sel):continue
    loc=readacc(a['POSITION']).astype(float).copy();nr=readacc(a['NORMAL']).astype(float).copy()
    loc[sel]+=np.linalg.solve(B[sel],dv[sel,:,None])[:,:,0]
    ix=readacc(q['indices'],False).reshape(-1,3)
    vf=v[sel];h=1e-5;fun=warp if i in face_ids else veilwarp;step=st if i in face_ids else next(r['step'] for r in veil_report if r['mesh']==D['meshes'][i]['name'])
    Jw=np.stack([(fun(vf+np.eye(3)[j]*h)-fun(vf-np.eye(3)[j]*h))/(2*h) for j in range(3)],axis=-1)
    Jw=np.eye(3)+step*(Jw-np.eye(3))
    J=np.linalg.inv(B[sel])@Jw@B[sel];Jn=np.linalg.inv(J).transpose(0,2,1)
    nr[sel]=unit(np.einsum('nij,nj->ni',Jn,nr[sel]))
    qn['attributes']['POSITION']=add(loc,'VEC3');qn['attributes']['NORMAL']=add(nr,'VEC3')
    if 'TANGENT'in a:
        tg=readacc(a['TANGENT']).astype(float).copy();tv=np.einsum('nij,nj->ni',J,tg[sel,:3]);tg[sel,:3]=unit(tv-nr[sel]*(tv*nr[sel]).sum(1)[:,None]);qn['attributes']['TANGENT']=add(tg,'VEC4')
    for k,t in enumerate(q.get('targets',[])):
        for prop,mat in [('POSITION',J),('NORMAL',Jn)]:
            if prop in t:
                a0=readacc(t[prop]).astype(float).copy();a0[sel]=np.einsum('nij,nj->ni',mat,a0[sel]);qn['targets'][k][prop]=add(a0,'VEC3')
    report.append({'mesh':D['meshes'][i]['name'],'moved':int(len(sel)),'max_mm':float(np.linalg.norm(dv,axis=1).max()*1000),'min_det':float(np.linalg.det(Jw).min()),'quality':quality(v,dv,ix)})
fo.close()
assert len(report)==7 and len(veil_report)==2
assert all(r['min_det']>0 and r['quality']['flips']==0 for r in report)
N['buffers'][0]['byteLength']+=os.path.getsize(app)
N['asset'].setdefault('extras',{})['V812']={'source_sha256':'e0aebb3036eb688d504d29475f45015bb110934f48f9eeb6b8b18439b3a0e0e4','status':'DIAGNOSTIC_NOT_FINAL','operation':'Registered facial differential fit with attachments and morph linearization; outward-only sheer panel refinement after rejected drape'}
out=str(outdir/'Ariadne_V812_2D_Math_Refine_R2_NOT_FINAL.glb')
jb=json.dumps(N,separators=(',',':'),ensure_ascii=False).encode();jb+=b' '*((-len(jb))%4);bl=N['buffers'][0]['byteLength'];pad=(-bl)%4
with open(out,'wb') as w,open(src_path,'rb') as f0,open(app,'rb') as a0:
    w.write(struct.pack('<4sII',b'glTF',2,28+len(jb)+bl+pad));w.write(struct.pack('<I4s',len(jb),b'JSON'));w.write(jb);w.write(struct.pack('<I4s',bl+pad,b'BIN\0'));f0.seek(bo);left=base_len
    while left:
        block=f0.read(min(left,8*1024*1024));assert block;w.write(block);left-=len(block)
    shutil.copyfileobj(a0,w,8*1024*1024);w.write(b'\0'*pad)
(outdir/'build_report.json').write_text(json.dumps({"source_sha256":sha(p),"candidate_sha256":sha(out),"geometry":report,"veil":veil_report,"release_allowed":False},indent=2))
