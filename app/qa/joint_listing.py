"""Register a joint photo reconstruction to a frozen model; hand frozen cameras to strict QA."""
import argparse
import json
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image
from scipy.optimize import least_squares
from scipy.ndimage import map_coordinates

from joint_geometry import depth_xyz, native_intrinsics, place_camera, register
from joint_reconstruct import inventory
from render_localization import (Models, correspondence, distinct, dump, renderer, training_pixels)
from train_listing_cameras import holdouts, journal, sha


def collect(args, rows, recipes):
    cache = json.loads(args.seeds.read_text())
    model_hash = sha(args.glb)
    models = Models(args.matcher,retrieval=False)
    args.out.mkdir(parents=True,exist_ok=True)
    with renderer(args.glb) as render:
        for p in rows:
            pid = p['id']
            final = args.out/f'{pid}.npz'
            if final.exists():
                continue
            src = cache[pid]
            if (src['model_sha256'],src['photo_sha256']) != (model_hash,p['sha256']):
                raise ValueError(f'{pid}: cached seeds hash mismatch')
            photo = np.asarray(Image.open(args.root/p['file']).convert('RGB'))
            size = w,h = photo.shape[1::-1]
            # Reserve every recipe seed, even when its native junction measurement fails.
            recipe = recipes.get(pid,{})
            named = [dict(pixel=np.array(q['seed']),world=np.array(q['world'])) for q in recipe.get('holdouts',[])]
            seeds = ([src['best']['camera']] if src.get('best') else []) + [q['seed'] for q in src['shortlist'][:args.top]]
            candidates = []
            for seed in seeds:
                sw,sh = seed['size']; ww,hh = 640,round(640*h/w)
                cal = dict(seed,size=[ww,hh],intrinsics=(np.diag([ww/sw,hh/sh,1])@seed['intrinsics']).tolist())
                world,uv,c,layer = distinct(*correspondence(models,render([cal],True)[0],photo,p['type'],cal,named,high=True))
                keep = c>.35
                for q in named:
                    keep &= (np.linalg.norm(uv-q['pixel'],axis=1)>36) & (np.linalg.norm(world-q['world'],axis=1)>.55)
                idx = np.flatnonzero(keep)
                idx = idx[np.argsort(-c[idx])[:500]]
                candidates.append((world[idx],uv[idx],c[idx]))
            with final.with_suffix('.tmp').open('wb') as f:
                np.savez_compressed(f,model=model_hash,photo=p['sha256'],world=np.concatenate([q[0] for q in candidates]) if candidates else np.empty((0,3)),
                    uv=np.concatenate([q[1] for q in candidates]) if candidates else np.empty((0,2)),
                    confidence=np.concatenate([q[2] for q in candidates]) if candidates else np.empty(0), count=[len(q[0]) for q in candidates])
            final.with_suffix('.tmp').replace(final)
            print(pid,[len(q[0]) for q in candidates],flush=True)


def controls_at(eye,rot,k,points):
    results = []
    for point in points:
        x = rot@(np.asarray(point['world'])-eye)
        measured = np.asarray(point['pixel'])
        pix = k@x/x[2] if x[2]>0 else None
        err = pix[:2]-measured if pix is not None else None
        results.append(dict(id=point['id'],role='holdout',world=point['world'],observed_px=measured.tolist(),
            projected_px=None if pix is None else pix[:2].tolist(),error_px=None if err is None else float(np.linalg.norm(err)),
            dx_px=None if err is None else float(err[0]),dy_px=None if err is None else float(err[1]),angles=point['angles']))
    return results


def refine(eye,rot,k,world,uv,size):
    # A local correction only; preserve the global frame and photo-only intrinsics.
    def pixels(q, p):
        mat = cv2.Rodrigues(q[:3])[0] @ rot
        xyz = (p-eye-q[3:])@mat.T
        proj = xyz@k.T
        return proj[:,:2]/np.maximum(proj[:,2:],.05)
    error0 = np.linalg.norm(pixels(np.zeros(6),world)-uv,axis=1)
    good = (error0<max(10,.028*size[0])) & training_pixels(uv,size)
    if good.sum()<24 or len(np.unique(np.floor(uv[good]/size*[8,6]),axis=0))<6:
        return eye,rot,None
    spread = np.linalg.svd(world[good]-world[good].mean(0),compute_uv=False)
    if spread[-1]<.035*spread[0]:
        return eye,rot,None
    def fun(q):
        return np.r_[((pixels(q,world[good])-uv[good])).ravel(), q[:3]*125, q[3:]*7]
    bounds = np.r_[[.055]*3,[.70]*3]
    q = least_squares(fun,np.zeros(6),bounds=(-bounds,bounds),loss='soft_l1',f_scale=3,max_nfev=40).x
    if np.max(np.abs(q)/bounds)>.98:
        return eye,rot,None
    return eye+q[3:],cv2.Rodrigues(q[:3])[0]@rot,dict(fit_count=int(good.sum()),
        median_before_px=float(np.median(error0[good])),median_after_px=float(np.median(np.linalg.norm(pixels(q,world[good])-uv[good],axis=1))),
        eye_shift_ft=float(np.linalg.norm(q[3:])),rotation_shift_deg=float(np.degrees(np.linalg.norm(q[:3]))))


def align(args, rows, sizes, recipes):
    src = np.load(args.reconstruction,allow_pickle=False)
    if list(src['ids']) != [p['id'] for p in rows] or list(src['hashes']) != [p['sha256'] for p in rows] or not np.array_equal(src['sizes'],sizes):
        raise ValueError('Reconstruction inventory differs from the native photos')
    depth,confidence,affine,ext,k = (src[q] for q in ('depth','confidence','affine','ext','k'))
    model_hash = sha(args.glb)
    datasets = []
    for i,p in enumerate(rows):
        match_file = args.matches/f"{p['id']}.npz"
        if not match_file.exists() and args.allow_partial_matches:
            datasets.append((np.empty((0,3)),np.empty((0,3)),np.empty((0,2)),np.empty(0,int)))
            continue
        m = np.load(match_file, allow_pickle=False)
        if m['model'].item()!=model_hash or m['photo'].item()!=p['sha256']:
            raise ValueError('Fit points belong to different input bytes')
        uv,world = m['uv'],m['world']
        uv0 = uv + .5 # matcher arrays use index centers; VGGT uses the image corner origin
        pix = (np.c_[uv0,np.ones(len(uv0))] @ affine[i].T)[:,:2]
        coords = pix[:,::-1].T-.5
        z = map_coordinates(depth[i],coords,order=1,cval=np.nan)
        conf = map_coordinates(confidence[i],coords,order=1,cval=0)
        valid = np.isfinite(z)&(z>0)&(conf>np.nanpercentile(confidence[i],45))&np.isfinite(world).all(1)
        # Filter depth edges before comparing lifted surfaces.
        for axis in ([1.,0.],[0.,1.],[-1.,0.],[0.,-1.]):
            other = map_coordinates(depth[i],coords+np.asarray(axis)[:,None],order=1,cval=np.nan)
            valid &= np.abs(z-other)<.08*z
        cloud = depth_xyz(pix[valid],z[valid],k[i],ext[i])
        seeds = np.repeat(np.arange(len(m['count'])),m['count'])[valid]
        datasets.append((cloud,world[valid],uv[valid],seeds))
    a,b,uv,seeds = (np.concatenate([d[q] for d in datasets]) for q in range(4))
    view = np.concatenate([np.repeat(i,len(d[0])) for i,d in enumerate(datasets)])
    # Hold tiles out of every global residual; no per-photo transforms in this step.
    fit = np.concatenate([training_pixels(d[2],s) for d,s in zip(datasets,sizes)])
    args.out.mkdir(parents=True,exist_ok=True)
    git = dict(model_sha256=model_hash, reconstruction_sha256=sha(args.reconstruction),threshold_ft=args.threshold,
               input_matches=int(len(a)),fitting_matches=int(fit.sum()), diagnostic_only=args.allow_partial_matches,
               match_files=sum((args.matches/f"{p['id']}.npz").is_file() for p in rows), per_photo={})
    failure = None
    try:
        s,q,t,inlier = register(a[fit],b[fit],view[fit],args.threshold)
        dist = np.linalg.norm(s*a@q.T+t-b,axis=1)
        git.update(scale_ft=s,rotation=q.tolist(),translation_ft=t.tolist(),global_inliers=int(inlier.sum()),
                   fitting_inlier_views=[rows[i]['id'] for i in np.unique(view[fit][inlier])],
                   fit_inlier_median_ft=float(np.median(dist[fit][inlier])),fit_inlier_p90_ft=float(np.percentile(dist[fit][inlier],90)))
    except ValueError as exc:
        failure = str(exc)
        git['registration_failure'] = failure
    cameras = {}
    for i,(p,size) in enumerate(zip(rows,sizes)):
        pid = p['id']
        kn = native_intrinsics(k[i],affine[i])
        info = git['per_photo'][pid] = dict(focal_px=[float(kn[0,0]),float(kn[1,1])],input_matches=int(np.sum(view==i)))
        out = cameras[pid] = dict(model_sha256=model_hash,candidates=[],reason=failure or 'No independently verified camera')
        if failure:
            continue
        eye,rot = place_camera(ext[i],s,q,t)
        close = (view==i)&(dist<args.threshold)
        votes = [(int(np.sum(close&(seeds==j)&fit)),int(j)) for j in np.unique(seeds[view==i])]
        best_seed = max(votes)[1] if votes else -1
        selected = close&(seeds==best_seed)
        held = (view==i)&~fit&(seeds==best_seed)
        info.update(eye_global_ft=eye.tolist(),fit_support=int(np.sum(selected&fit)),held_support=int(np.sum(selected&~fit)),
                    held_seed_median_ft=float(np.median(dist[held])) if held.any() else None)
        eye,rot,delta = refine(eye,rot,kn,b[selected],uv[selected]+.5,size)
        photo = cv2.imread(str(args.root/p['file']),cv2.IMREAD_GRAYSCALE)
        named,gap = holdouts(photo,recipes.get(pid),p['sha256'])
        ctl = controls_at(eye,rot,kn,named)
        # Physical constraint and independent verification are both mandatory.
        physical = rot[1,1]<0 and (p['type']!='exterior' or eye[1]>args.exterior_min_grade_ft+1)
        valid = not args.allow_partial_matches and physical and gap is None and len(ctl)>=3 and all(c['error_px'] is not None and c['error_px']<=5 for c in ctl)
        info.update(eye_ft=eye.tolist(),local_refinement=delta,physical=bool(physical),holdout_gap=gap,controls=ctl,verified=bool(valid))
        out.update(reason='Awaiting strict raster check' if valid else ('Buried or inverted camera' if not physical else gap or 'Independent named holdouts exceeded 5 px'),
                   candidates=[dict(validated=bool(valid),round=0,sha256=p['sha256'],size_px=list(size),intrinsics=kn.tolist(),
                                    rotation=cv2.Rodrigues(rot)[0].ravel().tolist(),eye_ft=eye.tolist(),controls=ctl)])
    dump(args.out/'registration.json',git)
    dump(args.out/'cameras.json',cameras)
    if args.log:
        for pid,row in git['per_photo'].items():
            journal(args.log,dict(photo=pid,method='joint-vggt-sim3',status=cameras[pid]['reason'],model_sha256=model_hash,**row))
    print(json.dumps({k:v for k,v in git.items() if k!='per_photo'}),flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['collect','align'])
    for key in ('out','glb','matches','reconstruction','seeds','log'):
        p.add_argument('--'+key,type=Path,required=key in ('out','glb'))
    p.add_argument('--index',type=Path,default=Path('pipeline/photo_index.json'))
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--controls',type=Path,default=Path('pipeline/cameras/liveoak-render-holdouts.json'))
    p.add_argument('--matcher',choices=['roma','loftr'],default='roma')
    p.add_argument('--top',type=int,default=3)
    p.add_argument('--allow-partial-matches',action='store_true',help='Diagnostic fit only; never authorize a camera')
    p.add_argument('--threshold',type=float,default=1.1)
    p.add_argument('--exterior-min-grade-ft',type=float,default=-2.5)
    a=p.parse_args()
    cv2.setNumThreads(2)
    rows,sizes = inventory(a.index,a.root)
    controls = json.loads(a.controls.read_text())
    start = time.monotonic()
    if a.stage=='collect':
        collect(a,rows,controls)
    else:
        align(a,rows,sizes,controls)
    print(f'{a.stage}: {time.monotonic()-start:.1f}s',flush=True)


if __name__=='__main__':
    main()
