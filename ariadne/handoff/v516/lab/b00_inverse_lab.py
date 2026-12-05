"""B00 CPU numerical capability test. Synthetic geometry only, never art credit."""
import json
import numpy as np
from scipy.optimize import least_squares
from scipy.linalg import null_space


def solve(x0, basis, faces, observations, levels, holdout):
    # x0: Nx3; basis: Nx3xK, orthographic cameras with calibrated 3x3 rotation.
    # Observations: (R, vertex IDs, target Nx3, uncertainty Nx3).
    # Missing depth represented by inf uncertainty, never filled as ground truth.
    k = basis.shape[-1]
    c = np.zeros(k)
    tri0 = x0[faces]
    n0 = np.cross(tri0[:,1]-tri0[:,0], tri0[:,2]-tri0[:,0])
    def geometry(p): return x0 + np.einsum('nck,k->nc',basis,p)
    def residual(p, views):
        x = geometry(p)
        return np.concatenate([((x[ids]@R.T-y)/sigma).ravel() for R,ids,y,sigma in views])
    def feasible(p):
        tri = geometry(p)[faces]
        n = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        return bool(np.all(np.einsum('ij,ij->i',n,n0)>0.10*np.einsum('ij,ij->i',n0,n0)))
    def rmse(p, views): return float(np.sqrt(np.mean(residual(p,views)**2)))
    log = []
    start = rmse(c,holdout)
    for width in levels:
        for t in (.25,.5,.75,1.):
            prev = c.copy()
            # Coarse-to-target homotopy; Tikhonov prior decreases with t.
            def f(z):
                p=prev.copy();p[:width]=z
                return np.r_[np.sqrt(t)*residual(p,observations), np.sqrt((1-t)*2+.01)*z]
            fit=least_squares(f,c[:width],loss='huber',f_scale=2.,bounds=(-3,3),max_nfev=80)
            delta=fit.x-c[:width]
            for scale in (1.,.5,.25,.125,.0625):
                p=c.copy();p[:width]+=scale*delta
                if feasible(p) and rmse(p,observations)<rmse(c,observations)-1e-9:
                    c=p;accepted=True;break
            else: accepted=False
            log.append(dict(width=width,t=t,accepted=accepted,fit=rmse(c,observations)))
    # No holdout-guided candidate choice: evaluate once at end.
    return c,dict(holdout_before=start,holdout_after=rmse(c,holdout),fit_after=rmse(c,observations),orientation_proxy=feasible(c),steps=log)


def fixture():
    u,v=np.meshgrid(np.linspace(-1,1,21),np.linspace(-1,1,21));u=u.ravel();v=v.ravel()
    x=np.c_[u,v,.25*np.exp(-2*(u*u+v*v))]
    faces=np.array([[a,a+1,a+21] if j==0 else [a+1,a+22,a+21] for i in range(20) for h in range(20) for a in [i*21+h] for j in range(2)])
    # Spatial modes: synthetic smooth shape family, not a human scan or learned human model.
    raw=[]
    for cx,cy,w in [(0,0,.8),(0,-.5,.4),(-.45,.3,.25),(.45,.3,.25),(-.35,-.3,.22),(.35,-.3,.22),(0,.1,.18),(0,-.65,.15)]:
        g=np.exp(-((u-cx)**2+(v-cy)**2)/w**2)
        raw.extend([np.c_[.025*g,np.zeros_like(g),.045*g],np.c_[np.zeros_like(g),.025*g,-.035*g]])
    B=np.stack(raw,axis=-1)
    rng=np.random.default_rng(517)
    truth=rng.uniform(-.9,.9,B.shape[-1]);target=x+np.einsum('nck,k->nc',B,truth)
    def view(a,depth=False):
        a=np.deg2rad(a);R=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
        ids=np.arange(len(x));sig=np.tile([.002,.002,.004 if depth else np.inf],(len(x),1))
        y=target@R.T+rng.normal(0,.0003,target.shape)
        return R,ids,y,sig
    train=[view(-40),view(0,True),view(40)];hold=[view(70),view(-70)]
    return x,B,faces,train,hold


def main():
    x,B,F,T,H=fixture()
    _,limited=solve(x,B[:,:,:4],F,T,[4],H)
    _,rich=solve(x,B,F,T,[4,8,16],H)
    # Negative control: missing depth cannot create a constraint.
    R,ids,y,sigma=T[0]; altered=y.copy();altered[:,2]+=1e6
    T2=[(R,ids,altered,sigma),*T[1:]]
    _,masked=solve(x,B,F,T2,[4,8,16],H)
    checks={'rich_beats_limited_holdout':rich['holdout_after']<limited['holdout_after'], 'rich_improves_holdout':rich['holdout_after']<rich['holdout_before'], 'missing_depth_invariant':abs(masked['holdout_after']-rich['holdout_after'])<1e-10,'orientation_proxy':rich['orientation_proxy']}
    print(json.dumps(dict(scope='SYNTHETIC_ORTHOGRAPHIC_CORRESPONDENCE_ONLY',formal_react_credit=0,release_allowed=False,B00_CAPABILITY='BLOCKED',limited=limited,rich=rich,checks=checks),indent=2))
    assert all(checks.values()),checks
if __name__=='__main__': main()
