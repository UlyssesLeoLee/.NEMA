#!/usr/bin/env python3
"""Fail-closed anatomy prerequisite. Numeric checks are not anatomical approval."""
import argparse, hashlib, json, mmap, struct
from pathlib import Path
import numpy as np

REGIONS = ('face','oral_region','eyes','nose','jaw_cheeks','neck','clavicles','shoulders','ribcage','bust','back','waist_abdomen','pelvis_hips','upper_arms','elbows','forearms_wrists','hands_fingers','thighs','knees','calves','ankles','feet_toes')
CHECKS = ('bone_landmarks','muscle_soft_tissue','shape','position','surface_continuity','reference_granularity','independent_view_review')
KNOWN = {'96209cf9c0359a86136b61ef6ce198d4a674c44ae6cf453ef0f20a480ff6e258':235}
DT={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
DIM={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}

def digest(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def inspect(source, body_node=None):
    sha=digest(source)
    with Path(source).open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:
        magic,version,size=struct.unpack_from('<4sII',mm)
        if (magic,version,size)!=(b'glTF',2,len(mm)): raise ValueError('GLB header')
        ln,kind=struct.unpack_from('<II',mm,12)
        if kind!=0x4e4f534a: raise ValueError('JSON chunk')
        j=json.loads(mm[20:20+ln]); base=28+ln
        bl,kind=struct.unpack_from('<II',mm,20+ln)
        if kind!=0x004e4942 or base+bl!=len(mm): raise ValueError('BIN chunk')
        def acc(i):
            a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];dt=np.dtype(DT[a['componentType']]);d=DIM[a['type']];n=a['count'];o=a.get('byteOffset',0);s=v.get('byteStride',d*dt.itemsize)
            if 'sparse' in a or v.get('buffer',0)!=0 or o<0 or s<d*dt.itemsize or (n and o+(n-1)*s+d*dt.itemsize>v['byteLength']) or v.get('byteOffset',0)+v['byteLength']>bl: raise ValueError('Unsupported or invalid anatomy accessor')
            x=np.ndarray((n,d),dtype=dt,buffer=mm,offset=base+v.get('byteOffset',0)+o,strides=(s,dt.itemsize)).copy()
            if a.get('normalized') and x.dtype.kind in 'iu': x=np.maximum(x.astype(float)/np.iinfo(x.dtype).max,-1)
            return x
        active=set();todo=list(j['scenes'][j.get('scene',0)].get('nodes',[]))
        while todo:
            i=todo.pop()
            if i not in active: active.add(i);todo.extend(j['nodes'][i].get('children',[]))
        ni=KNOWN.get(sha) if body_node is None else body_node
        if ni is None or ni not in active: return {'source_sha256':sha,'status':'BLOCK','reason':'No verified active body node mapping'}
        node=j['nodes'][ni];mesh=j['meshes'][node['mesh']]
        if len(mesh['primitives'])!=1 or 'skin' not in node: raise ValueError('Expected reviewed single skinned body primitive')
        p=mesh['primitives'][0];a=p['attributes'];v=acc(a['POSITION']).astype(float);n=acc(a['NORMAL']).astype(float);ix=acc(p['indices']).astype(int).reshape(-1,3)
        if p.get('mode',4)!=4 or ix.min()<0 or ix.max()>=len(v) or len(n)!=len(v): raise ValueError('Invalid body triangle/normal topology')
        w=np.asarray(node.get('weights',mesh.get('weights',[0]*len(p.get('targets',[])))),float)
        if len(w)!=len(p.get('targets',[])) or not np.isfinite(w).all():raise ValueError('Invalid morph weights')
        for weight,target in zip(w,p.get('targets',[])):
            for key,arr in [('POSITION',v),('NORMAL',n)]:
                if key in target:
                    delta=acc(target[key])
                    if delta.shape!=arr.shape or not np.isfinite(delta).all():raise ValueError('Invalid morph accessor')
                    if weight:arr+=weight*delta
        def faces(v,n):
            cross=np.cross(v[ix[:,1]]-v[ix[:,0]],v[ix[:,2]]-v[ix[:,0]]);norm=n[ix].mean(axis=1);area=np.linalg.norm(cross,axis=1);nn=np.linalg.norm(norm,axis=1);ok=(area>1e-12)&(nn>1e-12);cos=(cross[ok]*norm[ok]).sum(1)/(area[ok]*nn[ok])
            return {'triangles':len(ix),'degenerate_triangles':int((area<=1e-12).sum()),'invalid_normal_faces':int((nn<=1e-12).sum()),'opposed_normal_faces':int((cos<0).sum()),'normal_cosine_p05':float(np.percentile(cos,5)) if len(cos) else None}
        rest=faces(v,n)
        sk=j['skins'][node['skin']];joints=sk['joints'];ibm=acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
        if len(ibm)!=len(joints):raise ValueError('Invalid inverse bind count')
        parents={c:i for i in active for c in j['nodes'][i].get('children',[])};cache={}
        def world(i):
            if i in cache:return cache[i]
            b=j['nodes'][i]
            if 'matrix' in b:mat=np.array(b['matrix'],float).reshape(4,4).T
            else:
                x,y,z,q=b.get('rotation',[0,0,0,1]);mat=np.eye(4);mat[:3,:3]=np.array([[1-2*(y*y+z*z),2*(x*y-z*q),2*(x*z+y*q)],[2*(x*y+z*q),1-2*(x*x+z*z),2*(y*z-x*q)],[2*(x*z-y*q),2*(y*z+x*q),1-2*(x*x+y*y)]])@np.diag(b.get('scale',[1,1,1]));mat[:3,3]=b.get('translation',[0,0,0])
            cache[i]=world(parents[i])@mat if i in parents else mat;return cache[i]
        jm=np.array([world(i) for i in joints])@ibm
        sets=sorted(k[8:] for k in a if k.startswith('WEIGHTS_'))
        if not sets or set(sets)!={k[7:] for k in a if k.startswith('JOINTS_')}:raise ValueError('Missing weight sets')
        ww=np.concatenate([acc(a['WEIGHTS_'+s]) for s in sets],axis=1);jj=np.concatenate([acc(a['JOINTS_'+s]) for s in sets],axis=1).astype(int)
        if len(ww)!=len(v) or ww.shape!=jj.shape or not np.isfinite(ww).all() or not np.isfinite(v).all() or not np.isfinite(n).all() or np.any(ww<0) or np.any((ww>0)&((jj<0)|(jj>=len(joints)))):raise ValueError('Invalid skin data')
        err=float(np.max(abs(ww.sum(1)-1)));M=np.zeros((len(v),4,4))
        for k in range(ww.shape[1]):
            use=ww[:,k]>0;M[use]+=ww[use,k,None,None]*jm[jj[use,k]]
        posed=np.einsum('nij,nj->ni',M,np.column_stack([v,np.ones(len(v))]))[:,:3]
        # glTF skinning normal transform: inverse transpose of blended linear matrix.
        lin=M[:,:3,:3];det=np.linalg.det(lin);valid=abs(det)>1e-12;pn=np.zeros_like(n);pn[valid]=np.einsum('nij,nj->ni',np.linalg.inv(lin[valid]).transpose(0,2,1),n[valid]);pose=faces(posed,pn)
        failures=[]
        if err>0.005:failures.append('combined skin weight error')
        if not valid.all() or not np.isfinite(posed).all():failures.append('singular or invalid skin transform')
        for label,metrics in [('morph_space',rest),('posed_space',pose)]:
            if any(metrics[k] for k in ('degenerate_triangles','invalid_normal_faces','opposed_normal_faces')):failures.append(label+' topology or normal diagnostics require review')
        return {'source_sha256':sha,'status':'BLOCK' if failures else 'NUMERIC_CHECKS_PASS_ONLY','body_node':ni,'body_name':node.get('name'),'vertices':len(v),'joints':len(joints),'weight_influences':ww.shape[1],'active_morphs':int((abs(w)>1e-8).sum()),'morph_targets':len(w),'weight_sum_max_error':err,'morph_space':rest,'posed_space':pose,'failures':failures,'animations':len(j.get('animations',[]))}

def decide(numeric,review=None,root=None):
    # A review is an explicit reviewer attestation, not automatic proof of anatomy.
    reasons=[];regions={r:'BLOCK' for r in REGIONS}
    if numeric['status']!='NUMERIC_CHECKS_PASS_ONLY':reasons.append('Numeric body checks incomplete or failed')
    if not review or review.get('source_sha256')!=numeric.get('source_sha256') or not str(review.get('reviewer','')).strip() or review.get('pose')!='neutral_anatomy' or review.get('body_node')!=numeric.get('body_node'):reasons.append('Missing source-bound neutral anatomy review')
    else:
        for r in REGIONS:
            row=review.get('regions',{}).get(r,{})
            if any(row.get('checks',{}).get(c)!='PASS' for c in CHECKS):continue
            try:
                evidence=row['evidence'];kinds={e['kind'] for e in evidence}
                if not {'front','side','threequarter','held_out','geometry_report'}<=kinds:continue
                for e in evidence:
                    f=(root/e['path']).resolve()
                    if not f.is_relative_to(root.resolve()) or digest(f)!=e['sha256']:raise ValueError('Evidence mismatch')
            except (KeyError,ValueError,OSError,TypeError):continue
            regions[r]='REVIEW_ATTESTED'
        if any(v!='REVIEW_ATTESTED' for v in regions.values()):reasons.append('Incomplete or unverified regional evidence')
    passed=not reasons
    return {'anatomy_gate':'REVIEW_ATTESTED_PASS' if passed else 'BLOCK','regions':regions,'reasons':reasons,'pose_allowed':passed,'motion_allowed':False,'cloth_hair_accessory_allowed':False,'artistic_acceptance':'NOT_ACCEPTED','next_stage':'POSE_REBUILD' if passed else 'NEUTRAL_ANATOMY_RECONSTRUCTION','numeric':numeric}

def main():
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--out',required=True);p.add_argument('--body-node',type=int);p.add_argument('--review');p.add_argument('--require-ready',action='store_true');a=p.parse_args()
    try:numeric=inspect(a.source,a.body_node)
    except (ValueError,KeyError,IndexError,TypeError,OSError,np.linalg.LinAlgError) as e:numeric={'status':'BLOCK','reason':str(e),'source_sha256':digest(a.source)}
    review=Path(a.review) if a.review else None
    try:review_data=json.loads(review.read_text()) if review else None
    except (ValueError,OSError):review_data=None
    report=decide(numeric,review_data,review.parent if review else None)
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    if a.require_ready and not report['pose_allowed']:raise SystemExit(2)
if __name__=='__main__':main()
