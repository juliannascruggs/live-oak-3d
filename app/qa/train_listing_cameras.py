"""Run bounded proposer/critic rounds on a frozen baked model and local listing images."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image

from camera_training import camera, criticize, look, refine
from camera_training_sources import (Matcher, Segmenter, exterior_seeds, interior_seeds,
                                     mask_for, source_lines, world_edges)
from listing_line_cameras import measure, solve_listing


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def journal(path, row):
    with path.open('a') as f:
        f.write(json.dumps(row, allow_nan=False)+'\n')


def holdouts(gray, recipe, digest):
    if not recipe or recipe.get('sha256') != digest:
        return [], 'No independently named 3D-to-photo junctions'
    points, misses = [], []
    for point in recipe['holdouts']:
        try:
            observed = measure(gray, point['seed'], point['angles'], point.get('radius',12))
            points.append({**point, **observed})
        except ValueError:
            misses.append(point['id'])
    if misses:
        return points, 'Unmeasurable junctions: '+', '.join(misses)
    if len({p['id'] for p in points}) != len(points) or len({tuple(p['world']) for p in points}) != len(points) or len(points) < 3:
        return points, 'Fewer than three distinct independent named junctions'
    return points, None


def fit_without_controls(world, points):
    """Reserve edges touching a held-out junction; don't refit its supporting lines."""
    keep = np.ones(len(world),dtype=bool)
    delta = world[:,1]-world[:,0]
    for p in points:
        off = np.asarray(p['world'])-world[:,0]
        t = (delta*off).sum(axis=1)/(delta*delta).sum(axis=1)
        d = np.linalg.norm(off-np.clip(t,0,1)[:,None]*delta,axis=1)
        keep &= d > .35
    return world[keep]


def exclude_photo_controls(lines, points):
    keep = np.ones(len(lines),dtype=bool)
    for p in points:
        for segment in p['segments']:
            a,b = np.asarray(segment)
            direction = (b-a)/np.linalg.norm(b-a)
            d = lines-a
            perp = d @ np.array([-direction[1],direction[0]])
            keep &= np.abs(perp).max(axis=1) > 5
    return lines[keep]


def attempts(size, lines, world, seeds, check_points, evidence_gap):
    if len(lines) < 6:
        return
    # Pixel-space association is a proposal, not proof of feature identity.
    matcher = Matcher(lines,size)
    coarse = world[:800]
    ranks = sorted(((matcher.match(q,coarse)[1], i) for i,q in enumerate(seeds)), reverse=True)
    winner = None
    tried = []
    last_rejected = None
    for step in range(1,6):
        if winner is None or step % 2 or last_rejected == 'wrong view':
            seed = next((seeds[i] for _,i in ranks if all(np.linalg.norm(seeds[i][3:6]-q[3:6])>2 or np.linalg.norm(seeds[i][:3]-q[:3])>.45 for q in tried)),None)
            if seed is None:
                break
            tried.append(seed)
            mode = 'alternate plan/outline seed'
        else:
            seed = winner[1]
            mode = 'tighten fitting correspondences after rejection'
        q = seed
        for limit in (.055,.025) if step % 2 else (.034,.018):
            pairs, _ = matcher.match(q,world,limit)
            if len(pairs) < 6:
                break
            i,j = np.array(pairs).T
            q,rms = refine(q,size,world[i],lines[j])
        else:
            _, support = matcher.match(q,world,.018)
            if winner is None or support > winner[0]:
                winner = (support,q)
            criticism = criticize(q,size,check_points)
            # Give the proposer the kind of objection, not the withheld coordinates.
            # For a different view try another seed, not a tighter fit to the same edges.
            last_rejected = ('wrong view' if any(p['error_px'] is None or p['error_px'] > .08*size[0]
                                                 for p in criticism) else 'local offset') if criticism else 'missing evidence'
            pass_project = evidence_gap is None and len(criticism) >= 3 and all(
                p['error_px'] is not None and p['error_px'] <= 5 for p in criticism)
            yield {'round':step,'proposal':mode,'camera':camera(q,size),'fit_rms_px':rms,
                   'fit_pairs':len(pairs),'fit_support':support,'criticism':criticism,
                   'critic_verdict': evidence_gap or ('send to raster judge' if pass_project else 'named junction exceeds 5 px'),
                   'camera_holdouts_passed':pass_project}
            continue
        yield {'round':step,'proposal':mode,'reason':'Fewer than six supported fitting lines','camera_holdouts_passed':False}


def run(args):
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory')
    args.log.parent.mkdir(parents=True,exist_ok=True)
    recipes = json.loads(args.controls.read_text()) if args.controls else {}
    plan = args.plan.read_text()
    if args.legacy:
        plan = plan.split('export default ', 1)[-1].strip().removesuffix(';')
    raw_floors = json.loads(plan)['floors']
    if args.legacy:
        for level, f in enumerate(raw_floors):
            f['z'] = (142/12)*level
    if args.index:
        rows = json.loads(args.index.read_text())
        photos = [p for p in rows if not args.prefix or p['file'].startswith(args.prefix)]
    else:
        photos = [{'id':p.stem, 'file':str(p.relative_to(args.root)), 'sha256':sha(p)}
                  for p in sorted(args.root.iterdir()) if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp')]
    if args.only and set(args.only)-{p['id'] for p in photos}:
        raise ValueError('Requested photo outside this inventory')
    if args.only:
        photos = [p for p in photos if p['id'] in args.only]
    if not photos or len({p['id'] for p in photos}) != len(photos):
        raise ValueError('Missing or duplicate photo IDs')
    segmenter = Segmenter(args.weights)
    world, vertices = world_edges(args.glb)
    seed_sets = {'exterior':list(exterior_seeds(vertices)), 'interior':list(interior_seeds(raw_floors,args.legacy))}
    model_hash, weights_hash = sha(args.glb), sha(args.weights)
    masks, results, cameras = {}, [], {}
    output_index = []
    for p in photos:
        t = time.monotonic(); id = p['id']; source = args.root/p['file']
        if sha(source) != p['sha256']:
            raise ValueError(f'{id}: source bytes changed')
        image = np.asarray(Image.open(source).convert('RGB'))
        gray = cv2.cvtColor(image,cv2.COLOR_RGB2GRAY)
        labels = segmenter.labels(image)
        kind = p.get('type') or ('exterior' if np.mean(np.isin(labels,[1,2,17,25]))>.25 else 'interior')
        output_index.append({**p,'type':kind})
        mask = mask_for(labels,kind)
        path = args.out/f'{id}-mask.png'
        Image.fromarray(mask.astype(np.uint8)*255).save(path)
        masks[id] = {'file':path.name,'photo_sha256':p['sha256'],'mask_sha256':sha(path),
                     'method':'photo-only ADE20K SegFormer', 'weights_sha256':weights_hash}
        lines = source_lines(gray,mask)
        checks, gap = holdouts(gray,recipes.get(id),p['sha256'])
        train_lines = exclude_photo_controls(lines,checks)
        train_world = fit_without_controls(world,checks)
        seeds = seed_sets[kind]
        if p.get('pose'):
            pose = p['pose']; f = gray.shape[0]/gray.shape[1]/(2*np.tan(np.radians(pose['fov'])/2))
            seeds = [look(np.array(pose['eye']),pose['target'],f),*seeds]
        baseline = solve_listing(args.root,[p],{id:recipes[id]}).get(id,{}) if id in recipes else {}
        base = {'house':args.house,'photo':id,'photo_sha256':p['sha256'],'model_sha256':model_hash}
        rounds=[]
        for attempt in attempts(gray.shape[::-1],train_lines,train_world,seeds,checks,gap):
            item = {**base,**attempt,'elapsed_s':round(time.monotonic()-t,3)}
            journal(args.log,item); rounds.append(item)
        successful = [r for r in rounds if r['camera_holdouts_passed']]
        reason = gap or ('All proposals failed the 5 px independent-junction check' if not successful else 'Awaiting frozen native render judge')
        if baseline:
            journal(args.log,{**base,'round':0,'proposal':'named line-first baseline',
                              'camera_holdouts_passed':baseline['validated'],
                              'criticism':baseline.get('controls',[])})
        journal(args.log, {**base, 'verdict':'awaiting native raster' if successful else 'unverified',
                           'reason':reason, 'attempts':len(rounds)})
        cameras[id] = {'status':'UNVERIFIED','reason':reason,'model_sha256':model_hash,'candidates':[
            {'validated':True,'sha256':p['sha256'],'size_px':a['camera']['size'],'intrinsics':a['camera']['intrinsics'],
             'rotation':a['camera']['rotation'],'eye_ft':a['camera']['eye'],'radial_k1':a['camera']['radial_k1'],
             'controls':a['criticism'],'round':a['round']}
            for a in successful]}
        if baseline.get('validated') is True:
            cameras[id]['candidates'].insert(0,{**baseline,'round':0})
        if not rounds:
            reason = 'Insufficient fitting lines; '+reason
        result = {**base,'type':kind,'reason':reason,'verified':False,'rounds':rounds,
                  'photo_mask_coverage':float(mask.mean()),'elapsed_s':round(time.monotonic()-t,3)}
        results.append(result)
        print(f'{args.house} {id} {len(rounds)} rounds {result["elapsed_s"]:.2f}s: {reason}',flush=True)
        # Save each photo before processing the next one.
        (args.out/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
        (args.out/'masks.json').write_text(json.dumps(masks,indent=2)+'\n')
        (args.out/'cameras.json').write_text(json.dumps(cameras,indent=2)+'\n')
        (args.out/'photo-index.json').write_text(json.dumps(output_index,indent=2)+'\n')
    print(Counter(r['reason'] for r in results))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('root','plan','glb','weights','out','log'):
        p.add_argument('--'+key,type=Path,required=True)
    for key in ('index','controls'):
        p.add_argument('--'+key,type=Path)
    p.add_argument('--house',required=True)
    p.add_argument('--prefix')
    p.add_argument('--only',nargs='+')
    p.add_argument('--legacy',action='store_true',help='Use existing studio room-coordinate frame')
    run(p.parse_args())
