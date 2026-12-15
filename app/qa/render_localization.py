"""Localize native listing photos against RGB/depth renders of a frozen bake."""
import argparse
from base64 import b64decode
from contextlib import contextmanager
from io import BytesIO
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time

import cv2
import numpy as np
from PIL import Image
from scipy.optimize import least_squares

from camera_training import camera, criticize, look
from camera_training_sources import Segmenter, mask_for
from train_listing_cameras import holdouts, sha

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))
from camera_solve import Camera


MIN_INLIERS = 200


def room_views(poly, level, step=1.5, yaw_step=15):
    poly = np.asarray(poly, np.float32)
    lo, hi = poly.min(0), poly.max(0)
    stations = [(x,z) for x in np.arange(lo[0]+step/2,hi[0],step)
                for z in np.arange(lo[1]+step/2,hi[1],step)
                if cv2.pointPolygonTest(poly,(x,z),True)>.42]
    if not stations:
        x,z = poly.mean(0)
        if cv2.pointPolygonTest(poly,(float(x),float(z)),True)>0:
            stations = [(x,z)]
    for (x,z), yaw, f in itertools.product(stations, np.arange(0,360,yaw_step), (.45,.64)):
        a = math.radians(yaw)
        q = look(np.array([x,level+5.1,z]),[x+math.cos(a),level+5.1,z+math.sin(a)],f)
        q[7] = -.055 if f < .5 else .035
        yield q


def training_pixels(pixels, size):
    """Reserve whole image tiles before matching residuals or fitting any pose."""
    xy = np.floor(pixels / np.asarray(size) * [12,8]).astype(int)
    rng = np.random.default_rng(17)
    held = rng.random((12,8)) < .30
    return ~held[np.clip(xy[:,0],0,11), np.clip(xy[:,1],0,7)]


def spatial(x):
    s = np.linalg.svd(x-x.mean(0), compute_uv=False)
    return s[-1] > .014*s[0] > 0


def robust_pose(world, uv, size, initial, minimum=MIN_INLIERS, *, exterior_grade=None):
    world, uv = np.ascontiguousarray(world,float), np.ascontiguousarray(uv,float)
    w,h = size
    if len(world)<minimum or not spatial(world):
        raise ValueError('Fewer than 200 unique fitting matches or degenerate geometry')
    def matrix(p):
        f = w*np.exp(p[6]); return np.array([[f,0,w*.5],[0,f,h*p[7]],[0,0,1.]])
    best = None
    rejected_physical = False
    for f in sorted(set([initial[0,0],.45*w,.61*w,.86*w,1.18*w])):
        p = np.r_[np.zeros(6),np.log(f/w),initial[1,2]/h]
        fit = cv2.solvePnPRansac(world,uv,matrix(p),None,iterationsCount=450,
            reprojectionError=max(7,w*.014),flags=cv2.SOLVEPNP_EPNP)
        ok,r,t,ids = fit
        if not ok or ids is None or len(ids)<max(24,minimum//3):
            continue
        p[:6] = np.r_[r.ravel(),t.ravel()]
        def residual(q, i):
            return (cv2.projectPoints(world[i],q[:3],q[3:6],matrix(q),None)[0][:,0]-uv[i]).ravel()
        ids = ids[:,0]
        for limit in (max(7,w*.010),5,5):
            if len(ids)<max(24,minimum//3):
                break
            p = least_squares(residual,p,args=(ids,),loss='soft_l1',f_scale=3,
                bounds=([-np.inf]*6+[np.log(.28),.20],[np.inf]*6+[np.log(2.4),.8]),max_nfev=40).x
            err = np.linalg.norm(residual(p,slice(None)).reshape(-1,2),axis=1)
            ids = np.flatnonzero(err<=limit)
        if len(ids)<minimum or not spatial(world[ids]):
            continue
        coverage = np.ptp(uv[ids],axis=0)/[w,h]
        tiles = np.unique(np.int32(uv[ids]/[w,h]*[8,6]),axis=0)
        if min(coverage)<.26 or len(tiles)<8:
            continue
        rms = float(np.sqrt(np.mean(err[ids]**2)))
        c = Camera(matrix(p),p[:3],p[3:6],tuple(map(int,ids)),rms)
        if min(c.project(world[ids])[1])<=0:
            continue
        if exterior_grade is not None:
            # World +Y must be above the camera's horizontal axis on an upright
            # architectural photo (OpenCV camera +Y points down). A fit below
            # the documented minimum grade cannot describe a street photograph.
            if c.eye[1] <= exterior_grade + 1. or cv2.Rodrigues(c.rotation)[0][1,1] >= 0:
                rejected_physical = True
                continue
        if best is None or (-len(ids),rms)<(-len(best.inliers),best.rms_px):
            best = c
    if best is None:
        if rejected_physical:
            raise ValueError('Rejected buried or inverted exterior camera despite low fit residuals')
        raise ValueError(f'No spatially distributed consensus of {minimum} matches at 5 native pixels')
    return best


def camera_row(c, size):
    return dict(eye=c.eye.tolist(),rotation=c.rotation.tolist(),intrinsics=c.matrix.tolist(),size=list(size))


def decode(raw):
    return np.array(Image.open(BytesIO(b64decode(raw))))


@contextmanager
def renderer(glb):
    from playwright.sync_api import sync_playwright
    from design_tool_outdoor import serve, editor, APP
    script = Path(__file__).with_suffix('.mjs').read_text()
    with sync_playwright() as pw, serve(APP) as url:
        flags = ['--enable-unsafe-swiftshader']
        if os.getenv('QA_SOFTWARE'):
            flags += ['--use-angle=swiftshader']
        browser = pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=flags)
        with editor(browser,url) as page:
            page.locator('#baked-file').set_input_files(glb)
            page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=90000)
            page.evaluate('async url=>{const T=await import(url);'+script+'}',
                          'https://cdn.jsdelivr.net/npm/three@0.169.0/build/three.module.js')
            yield lambda rows, depth=False: page.evaluate('([rows,depth])=>qaLocalization(rows,depth)',[rows,depth])
        browser.close()


def lift(depth_pass, render_px, calibration):
    """Decode linear camera depth; reject mixed pixels at occlusion boundaries."""
    pix = np.asarray(render_px)
    h,w = depth_pass.shape[:2]
    ix,iy = np.rint(pix).astype(int).T
    inside = (ix>0)&(iy>0)&(ix<w-1)&(iy<h-1)
    ix,iy = np.clip(ix,1,w-2),np.clip(iy,1,h-2)
    depth = (depth_pass[:,:,:3].astype(np.float64) @ [65536,256,1])/16384
    z = depth[iy,ix]
    spread = np.maximum.reduce([np.abs(depth[iy+dy,ix+dx]-z) for dy,dx in ((-1,0),(1,0),(0,-1),(0,1))])
    ok = inside & (z>.12) & (z<330) & (spread<np.maximum(.08,.021*z))
    k = np.asarray(calibration['intrinsics'])
    ray = np.c_[pix+.5,np.ones(len(pix))] @ np.linalg.inv(k).T
    rot = cv2.Rodrigues(np.asarray(calibration['rotation'], dtype=float))[0]
    return (ray*z[:,None]) @ rot + calibration['eye'],ok


class Models:
    def __init__(self, matcher='loftr'):
        import torch
        from transformers import Dinov2Model
        self.matcher = matcher
        from kornia.feature import LoFTR
        self.torch = torch
        torch.set_num_threads(5)
        self.device = 'mps' if torch.backends.mps.is_available() else 'cpu'
        self.dino = Dinov2Model.from_pretrained('facebook/dinov2-small',local_files_only=True).eval().to(self.device)
        if matcher == 'roma':
            from romatch import roma_outdoor
            self.roma = roma_outdoor(device=self.device, coarse_res=392, upsample_res=(448,672),
                symmetric=False, amp_dtype=torch.float32, use_custom_corr=False)
        else:
            self.matchers = {key:LoFTR(key).eval().to(self.device) for key in ('indoor','outdoor')}

    def embed(self, images):
        t = self.torch
        x = np.stack([cv2.resize(im[:,:,:3],(224,154),interpolation=cv2.INTER_AREA) for im in images])
        x = ((x/255.-[.485,.456,.406])/[.229,.224,.225]).astype(np.float32)
        with t.inference_mode():
            X = t.from_numpy(np.ascontiguousarray(x.transpose(0,3,1,2))).to(self.device)
            y = self.dino(pixel_values=X).last_hidden_state
            cls = t.nn.functional.normalize(y[:,0])
            patches = y[:,1:].reshape(len(x),11,16,-1).permute(0,3,1,2)
            pooled = t.nn.functional.adaptive_avg_pool2d(patches.cpu(),(2,3)).flatten(2).transpose(1,2)
            flat = t.nn.functional.normalize(pooled,dim=-1).flatten(1)
            return t.cat([cls.cpu()*.65,flat*(.76/math.sqrt(6))],dim=1).numpy()

    def pairs(self, render, photo, kind, shift=False):
        t = self.torch
        h,w = photo.shape[:2]
        if self.matcher == 'roma':
            # Sample the confidence field rather than treating all interpolated pixels as evidence.
            with t.inference_mode():
                warp, certainty = self.roma.match(Image.fromarray(render[:,:,:3]),Image.fromarray(photo),device=self.device)
            t.manual_seed(17)
            matches, confidence = self.roma.sample(warp.cpu(),certainty.cpu(),num=5500)
            a,b = self.roma.to_pixel_coordinates(matches,*render.shape[:2],h,w)
            return a.numpy()-.5,b.numpy()-.5,confidence.numpy()
        rw,rh = (640, round(h/w*640/8)*8) if not shift else (800, round(h/w*800/8)*8)
        def preprocess(im):
            gray = cv2.cvtColor(im[:,:,:3],cv2.COLOR_RGB2GRAY)
            return t.from_numpy(cv2.resize(gray,(rw,rh))).to(self.device).float()[None,None]/255.
        batch = {'image0':preprocess(render),'image1':preprocess(photo)}
        model = self.matchers['indoor' if kind=='interior' else 'outdoor']
        try:
            with t.inference_mode():
                result = model(batch)
        except (NotImplementedError, RuntimeError) as exc:
            if self.device != 'mps' or 'out of memory' in str(exc).lower():
                raise
            model = self.matchers['indoor' if kind=='interior' else 'outdoor'] = model.cpu()
            with t.inference_mode():
                result = model({k:v.cpu() for k,v in batch.items()})
        a,b,c = (result[k].cpu().numpy() for k in ('keypoints0','keypoints1','confidence'))
        # OpenCV coordinates refer to pixel centers; correct scale for resized images.
        return ((a+.5)*np.array(render.shape[1::-1])/[rw,rh]-.5,
                (b+.5)*[w/rw,h/rh]-.5,c)


def correspondence(models, rendered, photo, kind, cal, named, high=False):
    rgb,depth,ids = (decode(raw) for raw in rendered)
    a,b,c = models.pairs(rgb,photo,kind,high)
    world,in_mesh = lift(depth,a,cal)
    x,y = np.clip(np.rint(a).astype(int),0,np.array(rgb.shape[1::-1])-1).T
    layer = ids[y,x,:3].astype(int) @ [65536,256,1]
    keep = in_mesh & (layer>0) & (c>.18)
    for point in named:
        keep &= np.linalg.norm(b-point['pixel'],axis=1)>22
        keep &= np.linalg.norm(world-point['world'],axis=1)>.30
    return world[keep],b[keep],c[keep],layer[keep]


def distinct(world,uv,confidence,layers):
    used3,used2 = set(),set()
    keep = []
    for i in np.argsort(-confidence,kind='stable'):
        xyz,xy = tuple(np.round(world[i]/.045)),tuple(np.floor(uv[i]/4))
        if xyz not in used3 and xy not in used2:
            keep.append(i); used2.add(xy); used3.add(xyz)
    return world[keep],uv[keep],confidence[keep],layers[keep]


def verified(c, named, size, gap):
    q = np.r_[c.rotation,c.eye,np.log(c.matrix[0,0]/size[0]),c.matrix[1,2]/size[1]-.5,0.]
    controls = criticize(q,size,named)
    ok = not gap and len(controls)>=3 and all(p['error_px'] is not None and p['error_px']<=5 for p in controls)
    return ok,controls


def residual_regions(world, uv, layers, c, size, object_names):
    if not len(world):
        return []
    pred,_ = c.project(world)
    delta = uv-pred
    rows = []
    bins = np.floor(uv/size*[4,3]).astype(int)
    for bx,by,layer in np.unique(np.c_[bins,layers],axis=0):
        selected = np.all(bins==[bx,by],axis=1)&(layers==layer)
        d = delta[selected]
        if len(d)<12:
            continue
        shift = np.median(d,axis=0)
        magnitude = np.linalg.norm(shift)
        aligned = d@shift > .6*np.linalg.norm(d,axis=1)*magnitude
        spread = np.median(np.linalg.norm(d-shift,axis=1))
        if magnitude > max(5, size[0]*.007) and aligned.mean()>.72 and spread < magnitude*.72:
            rows.append(dict(layer=object_names.get(str(layer),str(layer)),photo_xy_px=np.median(uv[selected],axis=0).round(1).tolist(),
                world_ft=np.median(world[selected],axis=0).round(2).tolist(),observed_minus_render_px=shift.round(1).tolist(),
                support=len(d),median_spread_px=round(float(spread),1),classification='candidate only; wrong correspondence, lens or geometry'))
    return rows


def poses(args, rooms, item, agreement):
    p = item['pose']
    eye,target = np.array(p['eye']),np.array(p['target'])
    center = target-eye
    fallback = look(eye,target,.65)
    kind = item['type']
    if kind=='interior':
        prior = agreement.get(item['id'],{}).get('view')
        requested = prior[0] if prior and prior[0] in rooms and prior[0]!='EXT' else None
        # When room recognition disagrees, search all occupied plan rooms. Cache is shared across photos.
        yield from ((r,q) for r,room in rooms.items() if requested in (None,r)
                    for q in room_views(room['poly'],room['level']*142/12,args.step,args.yaw))
        return
    for dx,dz,az,scale,offset in itertools.product((-7,0,7),(-7,0,7),(-18,0,18),(.85,1.12),(-.07,.05)):
        at = eye+[dx,0,dz]
        a = math.radians(az)
        d = np.r_[np.cos(a)*center[0]-np.sin(a)*center[2],center[1],np.sin(a)*center[0]+np.cos(a)*center[2]]
        q = look(at,at+d,(.5/(math.tan(math.radians(p['fov']/2))*1.5))*scale)
        q[7] = offset
        yield 'EXT',q
    yield 'EXT',fallback


def dump(path, data):
    tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n'); tmp.replace(path)


def run(args):
    if args.out.exists() and any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory')
    args.out.mkdir(parents=True,exist_ok=True)
    plan = json.loads(args.plan.read_text().split('export default ',1)[-1].strip().removesuffix(';'))
    rooms = {f'R{i}':{**r,'level':l} for i,(l,r) in enumerate(((l,r) for l,f in enumerate(plan['floors']) for r in f['rooms']),1)}
    inventory = [p for p in json.loads(args.index.read_text()) if p['file'].startswith('photos/mls/')]
    photos = [p for p in inventory if not args.only or p['id'] in args.only]
    if not photos or len({p['id'] for p in photos})!=len(photos) or set(args.only or ())-{p['id'] for p in photos}:
        raise ValueError('Invalid listing selection')
    exterior_grade = getattr(args, 'exterior_min_grade_ft', None)
    if any(p['type']=='exterior' for p in photos) and (exterior_grade is None or not math.isfinite(exterior_grade)):
        raise ValueError('Exterior photos require a documented --exterior-min-grade-ft in scene coordinates')
    agreement = json.loads(args.prior.read_text())
    probes = json.loads(args.controls.read_text())
    models,seg = Models(args.matcher),Segmenter(args.weights)
    model_hash = sha(args.glb)
    reports,cameras,masks = {},{},{}
    cache = {}
    cv2.setNumThreads(2)
    print(f'{models.device}: processing {len(photos)}/{len(inventory)} photos',flush=True)
    with renderer(args.glb) as render:
        names = render([],True)
        for item in photos:
            start = time.monotonic()
            pid,kind = item['id'],item['type']
            source = args.root/item['file']
            if sha(source)!=item['sha256']:
                raise ValueError(f'{pid}: photo changed on disk')
            photo = np.asarray(Image.open(source).convert('RGB'))
            w,h = size = photo.shape[1::-1]
            rgb_render = (320,max(8,round(h/w*320/8)*8))
            fine_render = (800,max(8,round(h/w*800/8)*8))
            labels = seg.labels(photo)
            mask = args.out/f'{pid}-mask.png'
            Image.fromarray(mask_for(labels,kind).astype(np.uint8)*255).save(mask)
            masks[pid] = dict(file=mask.name,photo_sha256=item['sha256'],mask_sha256=sha(mask),method='independent photo-only ADE20K SegFormer estimate')
            named,gap = holdouts(cv2.cvtColor(photo,cv2.COLOR_RGB2GRAY),probes.get(pid),item['sha256'])
            # Journal every photo even if no pose can be fit.
            q0 = models.embed([photo])[0]
            room = list(poses(args,rooms,item,agreement))
            mats, changed, rank = [],[],[]
            similar_aspect = (320, round(h/w*320/16)*16)
            for rid,q in room:
                key = (rid,similar_aspect,tuple(q))
                if key not in cache:
                    changed.append((key,q))
            for i in range(0,len(changed),32):
                batch = changed[i:i+32]
                out = render([camera(q,similar_aspect) for _,q in batch])
                for (key,_),emb in zip(batch,models.embed([decode(raw) for raw in out]),strict=True):
                    cache[key] = emb.astype(np.float16)
            for rid,q in room:
                mats.append(cache[(rid,similar_aspect,tuple(q))])
            if mats:
                similarity = np.asarray(mats,np.float32)@q0
                for i in np.argsort(-similarity):
                    rid,q = room[i]
                    if any(np.linalg.norm(q[3:6]-other[1][3:6])<1.4 and np.linalg.norm(q[:3]-other[1][:3])<.22 for other in rank):
                        continue
                    rank.append((rid,q,float(similarity[i])))
                    if len(rank)>=args.top:
                        break
            r = reports[pid] = dict(photo=pid,photo_sha256=item['sha256'],model_sha256=model_hash,view=item['view'],
                candidate_renders=len(room),new_renders=len(changed),shortlist=[],independent_landmarks=len(named),landmark_gap=gap)
            print(f'{pid}: {len(room)} candidate views, {len(changed)} new renders, {len(rank)} short-listed ({time.monotonic()-start:.1f}s)',flush=True)
            chosen = None
            for rid,q,score in rank:
                row = dict(room=rid,similarity=score,seed=camera(q,rgb_render),iterations=[])
                r['shortlist'].append(row)
                cal = camera(q,fine_render)
                c = None
                for iteration in range(3):
                    batch = correspondence(models,render([cal],True)[0],photo,kind,cal,named,high=True)
                    a,b,conf,parts = distinct(*batch)
                    fit = training_pixels(b,size)
                    native_k = np.diag([w/cal['size'][0],h/cal['size'][1],1]) @ cal['intrinsics']
                    entry = dict(matches=len(a),fitting_matches=int(fit.sum()),held_matches=int((~fit).sum()))
                    row['iterations'].append(entry)
                    try:
                        pose = robust_pose(a[fit],b[fit],size,native_k, minimum=40 if iteration<2 else MIN_INLIERS,
                                           exterior_grade=exterior_grade if rid=='EXT' else None)
                    except (ValueError,cv2.error) as exc:
                        entry['rejected'] = str(exc)
                        break
                    if rid!='EXT':
                        rr = rooms[rid]
                        inside = cv2.pointPolygonTest(np.float32(rr['poly']),tuple(pose.eye[[0,2]]),True)
                        if inside<0 or not 3.5 <= pose.eye[1]-rr['level']*142/12 <= 6.5:
                            entry['rejected'] = 'Camera outside candidate room or plausible eye height'
                            entry['diagnostic_inliers'] = len(pose.inliers)
                            break
                    c = pose
                    entry.update(inliers=len(c.inliers),fit_rms_px=c.rms_px,camera=camera_row(c,size))
                    d = np.linalg.norm(c.project(a[~fit])[0]-b[~fit],axis=1)
                    if len(d):
                        entry.update(held_median_px=float(np.median(d)),held_p90_px=float(np.percentile(d,90)),
                            held_max_px=float(np.max(d)),held_within_5_px=int((d<=5).sum()))
                    entry['regions'] = residual_regions(a[~fit],b[~fit],parts[~fit],c,np.asarray(size),names)
                    valid,checks = verified(c,named,size,gap)
                    entry['named_controls'] = checks
                    entry['camera_verified'] = bool(len(c.inliers)>=MIN_INLIERS and valid and len(d)>=70 and np.median(d)<=5)
                    # Only fitting data select a proposal or iteration, never the held-out measurements.
                    rank_fit = (-len(c.inliers),c.rms_px)
                    if chosen is None or rank_fit<chosen[0]:
                        chosen = (rank_fit,c,entry,rid)
                    cal = camera_row(c,fine_render)
                    cal['intrinsics'] = (np.diag([fine_render[0]/w,fine_render[1]/h,1]) @ c.matrix).tolist()
            r['elapsed_s'] = round(time.monotonic()-start,2)
            if chosen:
                _,c,entry,rid = chosen
                r['best'] = {**entry,'room':rid}
                if entry['camera_verified']:
                    reason = 'Awaiting strict raster check'
                elif len(c.inliers)<MIN_INLIERS:
                    reason = 'Preliminary fit only: fewer than 200 inliers'
                else:
                    reason = gap or 'Independent named holdouts or dense spatial holdout did not pass'
                # Dense matches alone cannot be represented as independent named junctions in the strict checker.
                candidates = [dict(validated=bool(entry['camera_verified']),round=0,sha256=item['sha256'],size_px=list(size),
                    intrinsics=c.matrix.tolist(),rotation=c.rotation.tolist(),eye_ft=c.eye.tolist(),controls=entry['named_controls'])]
                if len(c.inliers)>=MIN_INLIERS:
                    (args.out/f'{pid}-diagnostic.jpg').write_bytes(b64decode(render([calibration(c,size,fine_render)])[0]))
            else:
                if kind == 'exterior':
                    reasons = {i.get('rejected') for row in r['shortlist'] for i in row['iterations']}
                    reason = ('No usable exterior pose; buried or inverted candidate rejected'
                              if any(s and 'buried or inverted' in s for s in reasons)
                              else 'No usable exterior pose')
                else:
                    reason = 'No room-consistent pose fit'
                candidates = []
            cameras[pid] = dict(model_sha256=model_hash,candidates=candidates,reason=reason)
            dump(args.out/'results.json',reports); dump(args.out/'cameras.json',cameras); dump(args.out/'masks.json',masks)
            print(f'{pid}: {reason}; {r["elapsed_s"]:.1f}s; '+str({k:r.get('best',{}).get(k) for k in ('inliers','held_median_px','held_p90_px')}),flush=True)


def calibration(c,size,res):
    row = camera_row(c,res)
    row['intrinsics'] = (np.diag([res[0]/size[0],res[1]/size[1],1]) @ c.matrix).tolist()
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.'))
    for name in ('plan','index','prior','glb','out','weights','controls'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--only',nargs='+')
    p.add_argument('--exterior-min-grade-ft', type=float,
                   help='Documented conservative minimum exterior grade in the model frame (required for exterior photos)')
    p.add_argument('--step',type=float,default=1.5)
    p.add_argument('--yaw',type=int,default=15)
    p.add_argument('--top',type=int,default=8)
    p.add_argument('--matcher',choices=('loftr','roma'),default='loftr')
    args=p.parse_args()
    if min(args.step,args.yaw,args.top)<=0:
        p.error('Sampling step, yaw and shortlist size must be positive')
    run(args)


if __name__=='__main__':
    main()
