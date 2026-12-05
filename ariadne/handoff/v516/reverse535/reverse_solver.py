"""Calibrated 3D -> 2D correction -> 3D numerical core. No art credit for synthetic data."""
import argparse, hashlib, itertools, json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares

def cameras():
    result=[]
    for d in itertools.product((-1,0,1),repeat=3):
        if not any(d): continue
        n=np.asarray(d,float);n/=np.linalg.norm(n)
        up=np.array([0.,1.,0.]) if abs(n[1])<.99 else np.array([0.,0.,1.])
        r=np.cross(up,n);r/=np.linalg.norm(r)
        u=np.cross(n,r)
        result.append({'id':f'C{len(result)+1:02}','direction':n.tolist(),'right':r.tolist(),'up':u.tolist()})
    return result

def solve(vertices,faces,basis,obs,max_mm=5.):
    """obs = list of (camera id, vertex index, pixel_delta[2], confidence, span_m, size_px).
    Fixed orthographic camera and neutral source geometry; no depth invented.
    Basis represents displacement in meters; held-out records must not enter this function.
    """
    cam={x['id']:x for x in cameras()}
    A=[];y=[];w=[];groups=[]
    for o in obs:
        c=cam[o['camera']]; i=int(o['vertex'])
        if not 0<=i<len(vertices): raise ValueError('vertex out of bounds')
        scale=float(o['size_px'])/float(o['span_m'])
        confidence=float(o['confidence'])
        if not 0<confidence<=1 or scale<=0: raise ValueError('invalid weight or scale')
        a=np.array([c['right'],-np.array(c['up'])])@basis[i]*scale
        A.append(a);y.extend(o['delta_px']);w.extend([confidence]*2);groups.extend([o['camera']]*2)
    A=np.vstack(A);y=np.array(y,float);w=np.sqrt(w)
    if not np.isfinite(A).all() or not np.isfinite(y).all(): raise ValueError('nonfinite observation')
    k=A.shape[1];coef=np.zeros(k);logs=[]
    t0=vertices[faces];n0=np.cross(t0[:,1]-t0[:,0],t0[:,2]-t0[:,0])
    norms=np.sum(n0*n0,axis=1); valid=norms>1e-22
    def geom(c): return vertices+np.einsum('nck,k->nc',basis,c)
    def feasible(c):
        q=geom(c);t=q[faces];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        if np.max(np.linalg.norm(q-vertices,axis=1))>max_mm/1000.: return False
        if np.any(np.sum(n*n0,axis=1)[valid]<.1*norms[valid]): return False
        return True
    def score(c):
        e=(A@c-y)*w
        return {g:float(np.sqrt(np.mean(e[np.array(groups)==g]**2))) for g in sorted(set(groups))}
    initial=score(coef)
    for t in (.25,.5,.75,1.):
        fit=least_squares(lambda c:np.r_[np.sqrt(t)*(A@c-y)*w,np.sqrt((1-t)*2+.02)*c],coef,bounds=(-3.,3.),loss='huber',f_scale=1.,max_nfev=100)
        before=score(coef);accepted=False
        for s in (1.,.5,.25,.125,.0625):
            candidate=coef+s*(fit.x-coef);after=score(candidate)
            if feasible(candidate) and all(after[g]<=before[g]+.01 for g in before) and sum(after.values())<sum(before.values())-1e-8:
                coef=candidate;accepted=True;break
        logs.append({'t':t,'accepted':accepted,'fit':score(coef)})
    return geom(coef),coef,{'before':initial,'after':score(coef),'steps':logs,'orientation_proxy_pass':feasible(coef),'formal_react_credit':0}

def fixture():
    u,v=np.meshgrid(np.linspace(-.06,.06,19),np.linspace(-.07,.07,19));u=u.ravel();v=v.ravel()
    x=np.c_[u,v,.025*np.exp(-((u/.05)**2+(v/.055)**2))]
    f=np.array([[a,a+1,a+19] if t==0 else [a+1,a+20,a+19] for i in range(18) for j in range(18) for a in [i*19+j] for t in (0,1)])
    basis=[]
    for cx,cy,s in [(-.032,0,.026),(.032,0,.026),(0,-.045,.027),(0,.03,.035)]:
        g=.002*np.exp(-((u-cx)**2+(v-cy)**2)/s**2)
        for dim in range(3):
            a=np.zeros_like(x);a[:,dim]=g;basis.append(a)
    b=np.stack(basis,axis=-1);rng=np.random.default_rng(535)
    truth=rng.uniform(-.5,.5,b.shape[-1]);delta=np.einsum('nck,k->nc',b,truth)
    obs=[];hold=[]
    for n,c in enumerate(cameras()):
        R=np.array([c['right'],-np.array(c['up'])]);dest=hold if n%5==0 else obs
        for i in range(0,len(x),5):
            dest.append({'camera':c['id'],'vertex':i,'delta_px':(R@delta[i]*2048).tolist(),'confidence':1.,'span_m':.25,'size_px':512})
    q,coef,report=solve(x,f,b,obs)
    def holdout(d):
        return float(np.sqrt(np.mean([np.sum((np.array([next(c['right'] for c in cameras() if c['id']==o['camera']),-np.array(next(c['up'] for c in cameras() if c['id']==o['camera']))])@d[o['vertex']]*2048-np.array(o['delta_px']))**2) for o in hold])))
    report.update(scope='SYNTHETIC_ONLY_KNOWN_CORRESPONDENCES',heldout_before_px=holdout(np.zeros_like(x)),heldout_after_px=holdout(q-x),fit_camera_count=len(set(o['camera'] for o in obs)),holdout_camera_count=len(set(o['camera'] for o in hold)),release_allowed=False)
    assert report['heldout_after_px']<report['heldout_before_px'] and report['orientation_proxy_pass']
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    Path(a.out).write_text(json.dumps(fixture(),indent=2))
