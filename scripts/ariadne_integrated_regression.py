#!/usr/bin/env python3
"""Ariadne GLB regression + reversible corrective-weight experiment.
No artistic acceptance is inferred from structural metrics.
"""
import argparse, hashlib, json, mmap, re, struct
from pathlib import Path
import numpy as np

TYPES={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
DIMS={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}
KNOWN={
 '9dc957be6252aea7ab3b005c96c1cccb473cec8d56897ea9c680cc3d24099a5a':'V928',
 '96209cf9c0359a86136b61ef6ce198d4a674c44ae6cf453ef0f20a480ff6e258':'V934'}
GROUPS=[list(range(39,45))+list(range(73,83)),[103,104,105]]

def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

class GLB:
    def __init__(self,path):
        self.path=Path(path); self.f=self.path.open('rb'); self.mm=mmap.mmap(self.f.fileno(),0,access=mmap.ACCESS_READ)
        magic,version,size=struct.unpack_from('<4sII',self.mm)
        if (magic,version,size)!=(b'glTF',2,len(self.mm)): raise ValueError('GLB header/length')
        n,kind=struct.unpack_from('<II',self.mm,12)
        if kind!=0x4e4f534a or n%4: raise ValueError('JSON chunk')
        self.j=json.loads(self.mm[20:20+n]); self.bin=28+n
        m,kind=struct.unpack_from('<II',self.mm,20+n)
        if kind!=0x004e4942 or self.bin+m!=len(self.mm): raise ValueError('BIN chunk')
        self.binlen=m
        if len(self.j.get('buffers',[]))!=1 or 'uri' in self.j['buffers'][0]: raise ValueError('embedded single buffer required')
        if not 0<=m-self.j['buffers'][0]['byteLength']<=3: raise ValueError('BIN length')
        for v in self.j.get('bufferViews',[]):
            if v.get('buffer',0)!=0 or v.get('byteOffset',0)<0 or v['byteLength']<0 or v.get('byteOffset',0)+v['byteLength']>self.j['buffers'][0]['byteLength']: raise ValueError('bufferView range')
    def raw(self,view,offset,count,dim,dtype):
        b=self.j['bufferViews'][view]; dt=np.dtype(dtype); stride=b.get('byteStride',dim*dt.itemsize)
        if offset<0 or count<0 or stride<dim*dt.itemsize or (count and offset+(count-1)*stride+dim*dt.itemsize>b['byteLength']): raise ValueError('accessor range')
        return np.ndarray((count,dim),dtype=dt,buffer=self.mm,offset=self.bin+b.get('byteOffset',0)+offset,strides=(stride,dt.itemsize)).copy()
    def acc(self,i):
        a=self.j['accessors'][i]; dt=TYPES[a['componentType']]; d=DIMS[a['type']]
        if a['type'] in ('MAT2','MAT3') and np.dtype(dt).itemsize<4: raise ValueError('packed matrix unsupported')
        x=self.raw(a['bufferView'],a.get('byteOffset',0),a['count'],d,dt) if 'bufferView' in a else np.zeros((a['count'],d),dtype=dt)
        if 'sparse' in a:
            s=a['sparse']; ii=s['indices']; vv=s['values']; ids=self.raw(ii['bufferView'],ii.get('byteOffset',0),s['count'],1,TYPES[ii['componentType']]).ravel()
            if len(ids) and (int(ids.max())>=len(x) or np.any(np.diff(ids.astype('i8'))<=0)): raise ValueError('sparse indices')
            x[ids]=self.raw(vv['bufferView'],vv.get('byteOffset',0),s['count'],d,dt)
        if a.get('normalized') and x.dtype.kind in 'iu':
            info=np.iinfo(x.dtype); x=np.maximum(x.astype('f8')/info.max,-1)
        return x
    def active(self):
        todo=list(self.j['scenes'][self.j.get('scene',0)].get('nodes',[])); seen=set()
        while todo:
            i=todo.pop()
            if i in seen: continue
            seen.add(i);todo+=self.j['nodes'][i].get('children',[])
        return sorted(seen)
    def export(self,path):
        p=Path(path)
        if p.resolve()==self.path.resolve(): raise ValueError('never overwrite source')
        data=json.dumps(self.j,ensure_ascii=False,separators=(',',':')).encode()
        data+=b' '*((-len(data))%4)
        with p.open('wb') as f:
            f.write(struct.pack('<4sIIII',b'glTF',2,28+len(data)+self.binlen,len(data),0x4e4f534a));f.write(data)
            f.write(struct.pack('<II',self.binlen,0x004e4942))
            for i in range(self.bin,self.bin+self.binlen,8*1024*1024):f.write(self.mm[i:min(i+8*1024*1024,self.bin+self.binlen)])

def audit(g):
    j=g.j; errors=[]; stats={'active_nodes':len(g.active()),'meshes':len(j.get('meshes',[])),'skins':len(j.get('skins',[])),'animations':len(j.get('animations',[])),'primitives':0,'max_weight_sum_error':0.,'unbound_garment_nodes':[],'active_morph_weights':0,'degenerate_triangles':0}
    for i,a in enumerate(j.get('accessors',[])):
        x=g.acc(i)
        if not np.isfinite(x).all(): errors.append(f'accessor {i}: nonfinite')
    for ni in g.active():
        n=j['nodes'][ni]
        if 'mesh' not in n: continue
        m=j['meshes'][n['mesh']]; name=n.get('name',''); skin=n.get('skin')
        if re.search(r'bodice|neckline|princess seam|embroidery|veil|skirt',name,re.I) and skin is None:stats['unbound_garment_nodes'].append(name)
        if skin is not None:
            sk=j['skins'][skin]; nj=len(sk['joints'])
            if 'inverseBindMatrices' in sk and len(g.acc(sk['inverseBindMatrices']))!=nj:errors.append(f'{name}: inverse bind count')
        else:nj=None
        for p in m['primitives']:
            stats['primitives']+=1;a=p['attributes']; v=g.acc(a['POSITION']); count=len(v)
            for k,i in a.items():
                if len(g.acc(i))!=count:errors.append(f'{name}: {k} vertex count')
            ts=p.get('targets',[]); w=n.get('weights',m.get('weights',[0]*len(ts)))
            if len(w)!=len(ts) or not np.isfinite(w).all():errors.append(f'{name}: morph weights')
            stats['active_morph_weights']+=sum(abs(x)>1e-8 for x in w)
            for t in ts:
                for k,i in t.items():
                    if len(g.acc(i))!=count:errors.append(f'{name}: morph {k} vertex count')
            sets=sorted(int(k[8:]) for k in a if k.startswith('WEIGHTS_'))
            joints=sorted(int(k[7:]) for k in a if k.startswith('JOINTS_'))
            if sets!=joints or (nj is not None and not sets):errors.append(f'{name}: weight/joint sets')
            if sets and sets==joints:
                ww=np.concatenate([g.acc(a[f'WEIGHTS_{s}']) for s in sets],axis=1)
                jj=np.concatenate([g.acc(a[f'JOINTS_{s}']) for s in sets],axis=1)
                err=float(np.max(abs(ww.sum(1)-1),initial=0));stats['max_weight_sum_error']=max(err,stats['max_weight_sum_error'])
                if err>0.005 or np.any(ww<0):errors.append(f'{name}: invalid combined weights')
                if nj is not None and np.any((jj>=nj)&(ww>0)):errors.append(f'{name}: active joint out of range')
            if 'indices' in p:
                idx=g.acc(p['indices']).ravel().astype('i8')
                if len(idx) and (idx.min()<0 or idx.max()>=count):errors.append(f'{name}: indices');continue
            else:idx=np.arange(count)
            if p.get('mode',4)==4 and len(idx)%3==0:
                f=idx.reshape(-1,3);cross=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
                stats['degenerate_triangles']+=int((np.linalg.norm(cross,axis=1)<1e-12).sum())
    return {'stats':stats,'errors':errors,'structural_status':'PASS' if not errors else 'FAIL'}

def oral_ablation(g,digest,out):
    if digest not in KNOWN: return {'status':'NOT_APPLICABLE','reason':'Only hash-pinned V928/V934 may change defaults'}
    m=g.j['meshes'][312];p=m['primitives'][0]; names=m['extras']['targetNames']; w=np.array(m['weights'],float)
    if len(names)!=106 or len(w)!=106 or not all(('V870' in names[39],'V882' in names[73],'V928' in names[105])):raise ValueError('morph identity mismatch')
    if any('weights' in g.j['nodes'][i] for i in g.active() if g.j['nodes'][i].get('mesh')==312):raise ValueError('node override must be explicitly reviewed')
    v=g.acc(p['attributes']['POSITION']).astype('f8');n=g.acc(p['attributes']['NORMAL']).astype('f8')
    dv=np.stack([g.acc(t['POSITION']) if 'POSITION' in t else np.zeros_like(v) for t in p['targets']])
    dn=np.stack([g.acc(t['NORMAL']) if 'NORMAL' in t else np.zeros_like(n) for t in p['targets']])
    f=g.acc(p['indices']).reshape(-1,3).astype(int)
    region=np.linalg.norm(dv[GROUPS[0]+GROUPS[1]],axis=2).max(axis=0)>1e-7; ff=f[region[f].any(1)]
    if not len(ff):raise ValueError('empty region')
    scores=[]
    for a in [0,.25,.5,.75,1]:
        for b in [0,.25,.5,.75,1]:
            q=w.copy();q[GROUPS[0]]=a;q[GROUPS[1]]=b
            vv=v+np.einsum('i,ijk->jk',q,dv);nn=n+np.einsum('i,ijk->jk',q,dn)
            c=np.cross(vv[ff[:,1]]-vv[ff[:,0]],vv[ff[:,2]]-vv[ff[:,0]]);av=nn[ff].mean(1)
            denom=np.linalg.norm(c,axis=1)*np.linalg.norm(av,axis=1);ok=denom>1e-15
            cos=(c[ok]*av[ok]).sum(1)/denom[ok]
            scores.append({'legacy':a,'recent':b,'opposed_faces':int((cos<0).sum()),'degenerate_faces':int((~ok).sum()),'cosine_p05':float(np.percentile(cos,5)) if len(cos) else -1})
    # This ranking is a rest-space diagnostic, not a decision about likeness.
    scores.sort(key=lambda s:(s['degenerate_faces'],s['opposed_faces'],-s['cosine_p05']))
    # Preserve known conservative checkpoint. Do not auto-select a cosmetic winner.
    q=w.copy();q[GROUPS[0]+GROUPS[1]]=0.;g.j['meshes'][312]['weights']=q.tolist()
    candidate=out/'Ariadne_V935_MorphRegression_CANDIDATE.glb';g.export(candidate)
    a=audit(GLB(candidate))
    return {'status':'EXPORTED_DIAGNOSTIC_ONLY','trials':scores,'candidate_sha256':sha(candidate),'candidate_audit':a,'reason':'Rest-space scores do not authorize new morph weights; exported only reversible V934 reset policy.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--out',required=True);p.add_argument('--sha256');p.add_argument('--ablate',action='store_true');a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True);digest=sha(a.source)
    if a.sha256 and digest!=a.sha256.lower():raise SystemExit('source SHA mismatch')
    g=GLB(a.source);r=audit(g)
    report={'source_sha256':digest,'source_version':KNOWN.get(digest,'historical_or_other'),'audit':r,'artistic_acceptance':'NOT_ACCEPTED','dynamic_acceptance':'NOT_RUN','geometry_write_gate':'BLOCK','required_evidence':['native front/side resolution','independent camera calibration','semantic review','held-out views','multiscale convergence','signed collision and animation review']}
    if a.ablate and not r['errors']:report['morph_experiment']=oral_ablation(g,digest,out)
    (out/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    if r['errors']:raise SystemExit(2)
if __name__=='__main__':main()
