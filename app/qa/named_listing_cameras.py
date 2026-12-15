"""Calibrate with blind, dual-read landmark coordinates, then hand off to the strict raster audit."""
import argparse
import base64
from collections import Counter
from io import BytesIO
import json
import math
from pathlib import Path
import re
import sys
import time
from urllib.request import Request, urlopen

import cv2
import numpy as np
from PIL import Image

from camera_training_sources import Segmenter, mask_for
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))
from measure_landmarks import measure
from camera_solve import solve_camera, solve_projective
from named_landmark_catalog import catalog, shortlist, sketch
from train_listing_cameras import journal, sha


def consensus(points, a, b, size):
    w, h = size
    def valid(p):
        return (isinstance(p,list) and len(p)==2 and
                all(type(v) in (int,float) and 0 <= v < 1000 for v in p))

    counts = [Counter(tuple(p) for key,p in r.items() if key in points and valid(p)) for r in (a,b)]
    out = {}
    for key, item in points.items():
        row = out[key] = {**item, 'status':'missing pointer'}
        xy = [r.get(key) for r in (a,b)]
        if not all(valid(p) for p in xy):
            continue
        if any(c[tuple(p)] > 1 for c,p in zip(counts,xy)):
            row['status'] = 'reused pointer coordinate'
            continue
        left,right = np.array(xy)*[w/1000,h/1000]
        distance = float(np.linalg.norm(left-right))
        row.update(pointer_a_px=left.tolist(),pointer_b_px=right.tolist(),agreement_px=distance)
        if distance > .02*w:
            row['status'] = 'pointers disagree'
        else:
            row.update(status='agreed',pixel=((left+right)*.5).tolist())
    return out


def solve_named(rows, size, digest):
    # Split before looking at the image residuals. A displaced holdout cannot tune the pose.
    picks = [(k,p) for k,p in sorted(rows.items()) if 'pixel' in p]
    world = np.asarray([p['world'] for _,p in picks])
    image = np.asarray([p['pixel'] for _,p in picks])
    answer = dict(validated=False,sha256=digest,size_px=list(size),controls=[])
    if len(picks)<9:
        return dict(answer,reason='Fewer than 6 fitting and 3 held-out named landmarks')
    if any(len(np.unique(a.round(4),axis=0)) < len(a) for a in (world,image)):
        return dict(answer,reason='Duplicate 3D junction or reused photo coordinate')
    rng = np.random.default_rng(17)
    held = set(rng.permutation(len(picks))[:math.ceil(.30*len(picks))])
    ids = [i for i in range(len(picks)) if i not in held]
    options = []
    for solver in (solve_camera, solve_projective):
        try:
            candidate = solver(world[ids], image[ids], size)
            if not options or len(candidate.inliers)>len(options[0][1].inliers) or (
                    len(candidate.inliers)==len(options[0][1].inliers) and candidate.rms_px+1 < options[0][1].rms_px):
                options.insert(0,(solver.__name__,candidate))
        except (ValueError, cv2.error):
            pass
    if not options:
        return dict(answer,reason='No noncoplanar named camera consensus within 5 px')
    lens,camera = options[0]
    uv, depth = camera.project(world)
    w,h = size
    for i, ((key,p), pred, z) in enumerate(zip(picks,uv,depth)):
        ok = z > 0 and np.isfinite(pred).all() and 0 <= pred[0] < w and 0 <= pred[1] < h
        answer['controls'].append(dict(id=key,role='holdout' if i in held else 'fit',world=p['world'],
            angles=p['angles'], observed_px=p['pixel'], projected_px=pred.tolist() if ok else None,
            error_px=float(np.linalg.norm(pred-image[i])) if ok else None))
    passed = all(c['error_px'] is not None and c['error_px']<=5 for c in answer['controls'] if c['role']=='holdout')
    return dict(answer, validated=passed, lens=lens, fit_rms_px=camera.rms_px,
        intrinsics=camera.matrix.tolist(),rotation=camera.rotation.tolist(),eye_ft=camera.eye.tolist(),
        reason='Awaiting strict raster check' if passed else 'Held-out named landmarks exceed 5 px')


def point(model, variant, photo, plan, points, view):
    def encode(im):
        buf = BytesIO(); im.save(buf,'JPEG',quality=91)
        return base64.b64encode(buf.getvalue()).decode()
    ids = {str(i): key for i,key in enumerate(points,1)}
    order = list(ids) if variant == 0 else list(reversed(ids))
    descriptions = '\n'.join(f'{i}: {points[ids[i]]["label"]}' for i in order)
    task = ('Point to each visible junction in the listing photo.' if variant == 0 else
            'For each ID, locate the intersection of the two named edges in the listing photo.')
    # One image, photo above plan: preserve the coordinate frame explicitly.
    plan = plan.copy()
    plan.thumbnail((photo.width,180))
    canvas = Image.new('RGB',(photo.width,photo.height+plan.height),'white')
    canvas.paste(photo,(0,0)); canvas.paste(plan,(0,photo.height))
    prompt = f'''{task} The photo is the top panel, width {photo.width} and height {photo.height} pixels. The diagram below it is for identification only. This view: {view}.
Return a JSON object. Use the numeric IDs as keys. Each value is either a two-element array [x,y] of integers from 0 to 999, normalized to the PHOTO PANEL ALONE, origin top left, or null if hidden, cropped, or uncertain. Report the exact corner, not a bounding box or center.
{descriptions}'''
    data = json.dumps(dict(model=model,format='json',prompt=prompt,images=[encode(canvas)],stream=False,
        keep_alive='20m', options=dict(temperature=0,num_predict=1000,num_ctx=4096))).encode()
    with urlopen(Request('http://127.0.0.1:11434/api/generate', data, {'Content-Type':'application/json'}),timeout=135) as r:
        reply = json.load(r)
    raw = reply.get('response','')
    match = re.search(r'\{.*\}',raw,re.S)
    try:
        parsed = json.loads(match[0]) if match else {}
    except ValueError:
        parsed = {}
    mapped = {ids[k]:v for k,v in parsed.items() if k in ids} if isinstance(parsed,dict) else {}
    return {'model':model,'prompt_variant':variant,'response':raw,'points':mapped,'done_reason':reply.get('done_reason')}


def run(args):
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory')
    args.log.parent.mkdir(parents=True,exist_ok=True)
    model_hash, design_hash = sha(args.glb), sha(args.design)
    all_points = catalog(args.design)
    (args.out/'catalog.json').write_text(json.dumps(all_points,indent=2)+'\n')
    inventory = json.loads(args.index.read_text()) if args.index else [
        dict(id=p.stem,file=p.name,sha256=sha(p),view='listing view') for p in sorted(args.root.iterdir())
        if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp')]
    photos = [p for p in inventory if p['file'].startswith(args.prefix) and (not args.only or p['id'] in args.only)]
    if not photos or len(set(p['id'] for p in photos))!=len(photos) or set(args.only or [])-{p['id'] for p in photos}:
        raise ValueError('Invalid listing inventory')
    segmenter = Segmenter(args.weights)
    cameras,masks,reports = {},{},{}
    for p in photos:
        start = time.monotonic()
        pid,source = p['id'],args.root/p['file']
        if sha(source)!=p['sha256']:
            raise ValueError(f'{pid}: stale photo hash')
        original = Image.open(source).convert('RGB')
        size = original.size
        native = np.asarray(original)
        labels = segmenter.labels(native)
        kind = p.get('type') or ('exterior' if np.mean(np.isin(labels,[1,2,17,25]))>.25 else 'interior')
        photo = original.copy(); photo.thumbnail((640,640))
        path = args.out/f'{pid}-mask.png'
        Image.fromarray(mask_for(labels,kind).astype(np.uint8)*255).save(path)
        masks[pid] = dict(file=path.name,photo_sha256=p['sha256'],mask_sha256=sha(path))
        points = shortlist(all_points,p,size,kind)
        diagram = sketch(points)
        diagram.save(args.out/f'{pid}-plan.jpg')
        reads = []
        for i,model in enumerate(args.models):
            try:
                reads.append(point(model,i,photo,diagram,points,p.get('view','')))
            except (OSError,ValueError) as exc:
                reads.append(dict(model=model,error=str(exc),points={}))
            (args.out/f'{pid}-reads.json').write_text(json.dumps(reads,indent=2)+'\n')
        rows = consensus(points,*(r['points'] for r in reads),size)
        gray = cv2.cvtColor(native,cv2.COLOR_RGB2GRAY)
        for row in rows.values():
            # Measure actual transverse photo edges independently near the consensus.
            if 'pixel' not in row:
                continue
            try:
                found = measure(gray,row['pixel'],row['angles'],radius=max(8,round(.012*size[0])))
                if any(math.dist(found['pixel'],row[k])>.02*size[0] for k in ('pointer_a_px','pointer_b_px')):
                    raise ValueError('Intersection outside pointer agreement radius')
                row.update(found)
            except (ValueError,cv2.error):
                row.pop('pixel'); row['status']='agreed but no native junction'
        candidate = solve_named(rows,size,p['sha256'])
        cameras[pid] = dict(model_sha256=model_hash,reason=candidate['reason'],candidates=[dict(candidate,round=1)] if candidate['validated'] else [])
        report = dict(house=args.house,photo=pid,photo_sha256=p['sha256'],model_sha256=model_hash,
            design_sha256=design_hash,method='named dual pointers',type=kind,shortlisted=len(points),
            proposed=[sum(v is not None and k in points for k,v in r['points'].items()) for r in reads],
            agreed=sum(r['status'].startswith('agreed') for r in rows.values()), measured=sum('pixel' in r for r in rows.values()),
            status_counts=dict(Counter(r['status'] for r in rows.values())),candidate=candidate,
            landmarks=rows,elapsed_s=round(time.monotonic()-start,2))
        journal(args.log,report)
        reports[pid] = report
        for file, data in [('results',reports),('masks',masks),('cameras',cameras)]:
            (args.out/f'{file}.json').write_text(json.dumps(data,allow_nan=False,indent=2)+'\n')
        print(pid,report['proposed'],report['agreed'],report['measured'],report['elapsed_s'],candidate['reason'],flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root','design','glb','weights','out','log'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--index',type=Path)
    parser.add_argument('--prefix',default='')
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--house',required=True)
    parser.add_argument('--models',nargs=2,default=['qwen2.5vl:3b','qwen2.5vl:3b'])
    run(parser.parse_args())
