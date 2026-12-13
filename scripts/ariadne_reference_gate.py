"""Independent front/side native-information and calibrated silhouette gate.
This is a measurement gate, never an automatic claim of artistic acceptance.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion,distance_transform_edt

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def contained(root,name):
    p=(root/name).resolve()
    if not p.is_relative_to(root.resolve()):raise ValueError('reference path escapes bundle')
    return p

def mask(p):
    return np.asarray(Image.open(p).convert('L'))>127

def compare(target,current):
    if target.shape!=current.shape or not target.any() or not current.any():raise ValueError('invalid/empty calibrated mask')
    t=target&~binary_erosion(target);c=current&~binary_erosion(current)
    distances=np.r_[distance_transform_edt(~t)[c],distance_transform_edt(~c)[t]]
    yt,xt=np.where(target);yc,xc=np.where(current)
    # Shape/position remain independent: fixed-view overlap is never computed after recentering.
    return {'iou':float((target&current).sum()/(target|current).sum()),'boundary_p95_px':float(np.percentile(distances,95)),
       'centroid_error_px':float(np.hypot(xt.mean()-xc.mean(),yt.mean()-yc.mean())),
       'width_error_px':int((xc.max()-xc.min())-(xt.max()-xt.min())),'height_error_px':int((yc.max()-yc.min())-(yt.max()-yt.min()))}

def run(root,render,out):
    contract=root/'reference_contract.json';log=render/'blender_audit.json'
    report={'status':'BLOCK','artistic_acceptance':'NOT_ACCEPTED','regions':[],'reasons':[]}
    if not contract.exists() or not log.exists():
        report['reasons'].append('No calibrated reference contract or evaluated renders')
    else:
        data=json.loads(contract.read_text());views=json.loads(log.read_text())['views']
        found={(v['region'],v['azimuth'],v['elevation']):v for v in views}
        grouped={}
        for row in data.get('observations',[]):
            region=row['region'];az=int(row['azimuth']);el=int(row['elevation']);key=(region,az,el)
            if key not in found:raise ValueError('reference camera not rendered')
            v=found[key];src=contained(root,row['native_rgb'])
            if digest(src)!=row['native_sha256']:raise ValueError('native reference SHA mismatch')
            native=np.asarray(Image.open(src));features=[]
            for feature in row['features']:
                m=mask(contained(root,feature['mask']))
                if m.shape!=native.shape[:2]:raise ValueError('native semantic mask resolution mismatch')
                axis=int(feature['thickness_axis']);s=m.sum(axis=axis);s=s[s>0]
                if not len(s):raise ValueError('empty semantic feature')
                thickness=float(np.percentile(s,10))
                z=np.load(contained(root,feature['ensemble']),allow_pickle=False)
                if z.ndim!=2 or z.shape[0]<18 or z.shape[1]<8 or not np.isfinite(z).all():raise ValueError('insufficient native edge ensemble')
                spread=float(np.percentile(np.ptp(z,axis=0),95))
                features.append({'name':feature['name'],'native_p10_px':thickness,'spread_p95_px':spread,'trials':int(z.shape[0]),'pass':thickness>=8 and spread<=1})
            if not features:raise ValueError('missing semantic features')
            camera_error=float(np.max(abs(np.asarray(v['camera_world'])-np.asarray(row['camera_world']))))
            scale_error=abs(float(v['orthographic_scale'])-float(row['orthographic_scale']))
            target=mask(contained(root,row['calibrated_silhouette']))
            img=np.asarray(Image.open(render/f'{region}_{az:03d}_{el:+03d}.png').convert('RGBA'))
            current=img[:,:,3]>127
            metrics=compare(target,current)
            passed=all(f['pass'] for f in features) and camera_error<=1e-5 and scale_error<=1e-5 and metrics['iou']>=.95 and metrics['boundary_p95_px']<=2 and metrics['centroid_error_px']<=2
            result={'region':region,'azimuth':az,'elevation':el,'features':features,'camera_max_error':camera_error,'ortho_scale_error':scale_error,'metrics':metrics,'held_out':bool(row.get('held_out',False)),'pass':passed}
            report['regions'].append(result);grouped.setdefault(region,[]).append(result)
        if not grouped:report['reasons'].append('No calibrated observations')
        for region,rows in grouped.items():
            angles={(r['azimuth'],r['elevation']) for r in rows if r['pass'] and not r['held_out']}
            held={(r['azimuth'],r['elevation']) for r in rows if r['pass'] and r['held_out']}
            if not ({(0,0),(90,0),(45,0)}<=angles and held-angles and all(r['pass'] for r in rows)):
                report['reasons'].append(region+': missing/pending independent front, 3/4, side or held-out evidence')
        if not report['reasons']:report['status']='SILHOUETTE_GATE_PASS_ONLY'
    # True reference depth/normal, topology, convergence and visual acceptance are independent.
    report['geometry_write_gate']='BLOCK';report['remaining_gates']=['reviewed semantic correspondences','reference depth/normal provenance','mesh sampling convergence','visual no-regression','dynamic physics']
    out.write_text(json.dumps(report,indent=2));return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source-dir',required=True);p.add_argument('--render-dir',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    print(json.dumps(run(Path(a.source_dir),Path(a.render_dir),Path(a.out)),indent=2))
