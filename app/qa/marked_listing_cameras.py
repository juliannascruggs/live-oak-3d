"""Set-of-mark camera proposals: photo-only detections, two blind semantic reads."""
import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import math
import os
import re
from pathlib import Path
import struct
import time
from urllib.request import Request, urlopen

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

from named_listing_cameras import Segmenter, mask_for, solve_named
from named_landmark_catalog import catalog, shortlist, sketch
from train_listing_cameras import journal, sha

ROUTES = {'cc/claude-sonnet-5-5': 'claude', 'gemini': 'gemini',
          'codex/gpt-5.6-sol': 'gpt'}
BASE = 'https://omniroute.technick.ai/v1'


def corner_marks(gray, limit=110):
    """Intersect transverse native LSD segments near supported endpoints."""
    h, w = gray.shape
    raw = cv2.createLineSegmentDetector().detect(gray)[0]
    if raw is None:
        return {}
    seg = raw.reshape(-1, 2, 2).astype(float)
    d = seg[:, 1] - seg[:, 0]
    length = np.linalg.norm(d, axis=1)
    keep = np.argsort(-length, kind='stable')[:350]
    keep = keep[length[keep] >= max(9, .013*w)]
    seg, d, length = seg[keep], d[keep], length[keep]
    u = d / length[:, None]
    cross = lambda a,b: a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]
    i, j = np.triu_indices(len(seg), 1)
    det = cross(u[i], u[j])
    valid = abs(det) > .42
    i,j,det = i[valid],j[valid],det[valid]
    delta = seg[j, 0] - seg[i, 0]
    t,s = cross(delta, u[j])/det, cross(delta, u[i])/det
    gap = np.maximum.reduce([-t, t-length[i], -s, s-length[j], np.zeros_like(t)])
    endpoint = np.minimum.reduce([abs(t), abs(t-length[i]), abs(s), abs(s-length[j])])
    xy = seg[i, 0] + t[:, None]*u[i]
    x,y = xy.T
    allowed = np.flatnonzero((gap <= max(3,.008*w)) & (endpoint <= max(5,.018*w)) &
                             (x>=3) & (y>=3) & (x<w-3) & (y<h-3))
    quality = abs(det)*np.sqrt(length[i]*length[j]) / (1 + gap/3 + endpoint/15)
    # Limit crowding at a single opening without discarding spatially weaker corners.
    cells = Counter()
    selected = []
    for k in sorted(allowed, key=lambda k: (-quality[k], int(k))):
        p = xy[k]
        cell = (int(p[0]*5/w), int(p[1]*4/h))
        if cells[cell]>=10 or any(math.dist(p, a['pixel'])<max(4,.008*w) for a in selected):
            continue
        selected.append(dict(pixel=p.round(4).tolist(), segments=seg[[i[k],j[k]]].round(4).tolist(),
                             angles=np.degrees(np.arctan2(u[[i[k],j[k]],1], u[[i[k],j[k]],0])).tolist()))
        cells[cell] += 1
        if len(selected)==limit:
            break
    selected.sort(key=lambda a: (int(a['pixel'][1]//(.05*h)),a['pixel'][0],a['pixel'][1]))
    return {str(i): p for i,p in enumerate(selected, 1)}


def mark_consensus(points, marks, a, b):
    def pick(r, k):
        p = r.get(k)
        return str(p) if type(p) is int and str(p) in marks else None
    counts = [Counter(pick(r,k) for k in points) for r in (a,b)]
    rows = {}
    for k, item in points.items():
        left,right = pick(a,k),pick(b,k)
        row = rows[k] = {**item, 'picks': [left,right], 'status':'missing or invalid mark'}
        if left and right:
            if counts[0][left]>1 or counts[1][right]>1:
                row['status'] = 'reused mark'
            elif left != right:
                row['status'] = 'different marks'
            else:
                row.update(marks[left], status='agreed', mark=left)
    return rows


def view_consensus(rooms, a, b, families):
    if len(families)!=2 or len(set(families))!=2 or not all(families):
        return None
    def parse(r):
        room,walls = r.get('room'),r.get('walls')
        if (not isinstance(room,str) or room not in rooms or not isinstance(walls,list) or not walls
                or not all(isinstance(w,str) and w in rooms[room]['walls'] for w in walls)
                or len(walls)!=len(set(walls))):
            return None
        return room,tuple(sorted(walls))
    left,right = parse(a),parse(b)
    if not left or not right or left[0] != right[0]:
        return None
    shared = tuple(sorted(set(left[1]) & set(right[1])))
    return (left[0], shared) if shared else None


def decode_reply(text):
    def unique(pairs):
        result = {}
        for k,v in pairs:
            if k in result:
                raise ValueError('Duplicate response key')
            result[k] = v
        return result
    text = text.strip()
    fenced = re.search(r'```json\s*\n(.*?)\n```\s*$', text, flags=re.S)
    if fenced:
        text = fenced[1].strip()
    value = json.loads(text, object_pairs_hook=unique)
    if not isinstance(value,dict):
        raise ValueError('Expected JSON object')
    return value


def plan_map(path, room_path, points):
    with path.open('rb') as f:
        f.read(12)
        length, kind = struct.unpack('<I4s',f.read(8))
        if kind!=b'JSON':
            raise ValueError('Expected design GLB JSON')
        gltf = json.loads(f.read(length))
    nodes = gltf['nodes']
    walls = {}
    def walk(i,parent,level=0):
        node = nodes[i]
        if 'matrix' in node:
            m = np.asarray(node['matrix']).reshape(4,4).T
        else:
            m = np.eye(4)
            m[:3,:3] = Rotation.from_quat(node.get('rotation',[0,0,0,1])).as_matrix()*node.get('scale',[1,1,1])
            m[:3,3] = node.get('translation',[0,0,0])
        m = parent @ m
        e = node.get('extras',{})
        name = node.get('name','')
        if name.startswith('floor') and name[5:].isdigit():
            level = int(name[5:])
        elif name in ('Ground floor', 'Upper floor'):
            level = int(name == 'Upper floor')
        level = e.get('designLevel',level)
        wall = e.get('renderWall',{})
        if wall.get('len') and wall.get('faces'):
            seg = [((m @ [x, 0, wall['faces'][0], 1])[[0,2]] / .3048).tolist()
                   for x in (0,wall['len'])]
            walls[f'W{i}'] = dict(name=name,level=level,seg=seg,exterior='facade' in name.lower())
        for j in node.get('children',[]):
            walk(j,m,level)
    for i in gltf['scenes'][gltf.get('scene',0)]['nodes']:
        walk(i,np.eye(4))
    # GLB parent wall dimensions are in the editor's feet before the root scale.
    # If generated format has no wall parents, expose sourced opening planes instead.
    if not walls:
        for i,(group, rows) in enumerate(sorted({g:[r for r in points.values() if r['group']==g]
                                                for g in {r['group'] for r in points.values()}}.items()),1):
            if group=='kitchen island':
                continue
            xy = np.asarray([r['world'] for r in rows])[:,[0,2]]
            a,b = max(((a,b) for a in xy for b in xy),key=lambda ab: math.dist(*ab))
            walls[f'W{i}'] = dict(name=group,level=rows[0]['level'] or 0,seg=[a.tolist(),b.tolist()],exterior=True)
    rooms = {'EXT':dict(name='Outside',level=None,poly=[],walls=[k for k,w in walls.items() if w['exterior']])}
    if room_path:
        raw = room_path.read_text()
        legacy = 'export default ' in raw
        plan = json.loads(raw.split('export default ',1)[-1].strip().rstrip(';'))
        for f in plan['floors']:
            level = f.get('level',plan['floors'].index(f))
            for r in f['rooms']:
                rid = 'R'+str(len(rooms))
                poly = np.asarray(r['poly'],dtype=float)
                if not legacy:
                    poly[:,1] *= -1
                contour = poly.astype(np.float32)
                nearby = [k for k,w in walls.items() if w['level']==level and
                          max(cv2.pointPolygonTest(contour,tuple(p),True) for p in
                              (np.asarray(w['seg'][0])*(1-t)+np.asarray(w['seg'][1])*t for t in np.linspace(0,1,15))) > -1.7]
                rooms[rid] = dict(name=r['name'],level=level,poly=poly.tolist(),walls=nearby)
    return rooms,walls


def plan_images(rooms,walls,kind):
    images = []
    for level in sorted({w['level'] for w in walls.values()}):
        ws = {k:w for k,w in walls.items() if w['level']==level and (kind!='exterior' or w['exterior'])}
        rs = {k:r for k,r in rooms.items() if r['level']==level and kind!='exterior'}
        coords = [p for w in ws.values() for p in w['seg']]+[p for r in rs.values() for p in r['poly']]
        if not coords:
            continue
        lo,hi = np.min(coords,0),np.max(coords,0)
        scale = min(1100/max(1,hi[0]-lo[0]), 660/max(1,hi[1]-lo[1]))
        def uv(p): return tuple((np.asarray(p)-lo)*scale+[60,60])
        im = Image.new('RGB',(1220,max(160,int((hi[1]-lo[1])*scale)+120)),'white')
        d = ImageDraw.Draw(im); font=ImageFont.load_default(size=18)
        d.text((20,10), f'Level {level+1} | plan +X right, +Z down',font=font,fill='black')
        for k,r in rs.items():
            d.polygon([uv(p) for p in r['poly']],fill='#dcebf3',outline='#6c8996')
            p = uv(np.mean(r['poly'],0)); d.text(p,k+' '+r['name'],font=font,fill='#123254',anchor='mm',stroke_width=1,stroke_fill='white')
        for k,w in ws.items():
            d.line([uv(p) for p in w['seg']],fill='#25332e',width=3)
            d.text(uv(np.mean(w['seg'],0)),k,font=font,fill='#9e3119',anchor='mm',stroke_width=2,stroke_fill='white')
        images.append(im)
    return images


def marked_board(photo,marks):
    board = photo.copy(); board.thumbnail((1450,1450))
    sx,sy = board.width/photo.width,board.height/photo.height
    d = ImageDraw.Draw(board); font = ImageFont.load_default(size=17)
    dots = [(m['pixel'][0]*sx,m['pixel'][1]*sy) for m in marks.values()]
    boxes = []
    for (x,y),k in zip(dots,marks):
        w = d.textlength(k,font=font)+6
        for r in (8,20,36,54):
            placements = [(x+r,y-20),(x-w-r,y-20),(x+r,y+4),(x-w-r,y+4),(x-w/2,y-r-23),(x-w/2,y+r)]
            new = [(a,b,a+w,b+23) for a,b in placements if 1<=a and a+w<board.width and 1<=b and b+23<board.height]
            clear = [box for box in new if not any(box[0]<q[2] and box[2]>q[0] and box[1]<q[3] and box[3]>q[1] for q in boxes)
                     and not any(box[0]-2<=u<=box[2]+2 and box[1]-2<=v<=box[3]+2 for u,v in dots)]
            if clear:
                break
        if not clear:
            raise ValueError('Too many marks to label without occlusion')
        a,b,c,e = box = clear[0]; boxes.append(box)
        d.line([(x,y),(max(a,min(c,x)),max(b,min(e,y)))],fill='#fffa43',width=2)
        d.rectangle(box,fill='#161616',outline='#fffa43',width=1)
        d.text((a+3,b+1),k,font=font,fill='white')
    for x,y in dots:
        d.ellipse((x-3,y-3,x+3,y+3),fill='#fffa43',outline='#141414')
    return board


def read_model(model, prompt, images, key):
    def image(im):
        buf = BytesIO(); im.save(buf,'JPEG',quality=94)
        return base64.b64encode(buf.getvalue()).decode()
    anthropic = ROUTES[model]=='claude'
    try:
        if anthropic:
            content = [{'type':'image','source':{'type':'base64','media_type':'image/jpeg','data':image(im)}} for im in images]
            headers = {'x-api-key':key,'anthropic-version':'2023-06-01'}
        else:
            content = [{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+image(im)}} for im in images]
            headers = {'Authorization':'Bearer '+key}
        content.append({'type':'text','text':prompt})
        body = dict(model=model,messages=[dict(role='user',content=content)],stream=False)
        if anthropic:
            body['max_tokens'] = 2500
        request = Request(BASE+('/messages' if anthropic else '/chat/completions'),json.dumps(body).encode(),
                          {**headers,'Content-Type':'application/json'})
        with urlopen(request,timeout=95) as response:
            result = json.load(response)
        actual = result.get('model','')
        if not isinstance(actual,str) or ROUTES[model] not in actual.lower():
            raise ValueError(f'Returned model not in requested family ({actual})')
        text = (''.join(v['text'] for v in result['content'] if v.get('type')=='text') if anthropic
                else result['choices'][0]['message']['content'])
        entry = dict(model=model,actual_model=actual,family=ROUTES[model],raw=text)
        try:
            return dict(entry,reply=decode_reply(text))
        except (ValueError,AttributeError):
            return dict(entry,reply={},error='Invalid JSON response')
    except (OSError,ValueError,KeyError,IndexError,TypeError) as exc:
        return dict(model=model,error=str(exc),reply={})


def run(args):
    if len({ROUTES[m] for m in args.models}) != 2:
        raise ValueError('Use two distinct model families')
    key = os.environ['OMNIROUTE_KEY']
    args.out.mkdir(parents=True,exist_ok=True)
    if any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory')
    model_hash,design_hash = sha(args.glb),sha(args.design)
    all_points = catalog(args.design)
    rooms,walls = plan_map(args.design,args.plan,all_points)
    (args.out/'catalog.json').write_text(json.dumps(dict(landmarks=all_points,rooms=rooms,walls=walls),indent=2)+'\n')
    inventory = json.loads(args.index.read_text()) if args.index else [
        dict(id=p.stem,file=p.name,sha256=sha(p),view='listing view') for p in sorted(args.root.iterdir())
        if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp')]
    photos = [p for p in inventory if p['file'].startswith(args.prefix) and (not args.only or p['id'] in args.only)]
    if not photos or len(set(p['id'] for p in photos))!=len(photos) or set(args.only or [])-{p['id'] for p in photos}:
        raise ValueError('Invalid listing inventory')
    seg = Segmenter(args.weights)
    plans = {kind:plan_images(rooms,walls,kind) for kind in ('interior','exterior')}
    deadline = time.monotonic()+args.minutes*60

    def one(p):
        start=time.monotonic(); pid=p['id']; source=args.root/p['file']
        if start>deadline:
            return pid,dict(photo=pid,candidate=dict(reason='Run time budget expired',validated=False)),None
        if sha(source)!=p['sha256']:
            raise ValueError(f'{pid}: stale photo hash')
        original = Image.open(source).convert('RGB'); size=original.size
        native=np.asarray(original); labels=seg.labels(native)
        kind=p.get('type') or ('exterior' if np.mean(np.isin(labels,[1,2,17,25]))>.25 else 'interior')
        path=args.out/f'{pid}-mask.png'
        Image.fromarray(mask_for(labels,kind).astype(np.uint8)*255).save(path)
        mask=dict(file=path.name,photo_sha256=p['sha256'],mask_sha256=sha(path))
        photo=original.copy(); photo.thumbnail((1250,1250))
        allowed = {k:r for k,r in rooms.items() if (k=='EXT')==(kind=='exterior')}
        desc='\n'.join(f'{k} {r["name"]}: '+', '.join(r['walls']) for k,r in allowed.items())
        # Opening IDs from the existing inventory identify permanent features, not pixels or a pose.
        clues = sorted({(r['group'], r['label'].split(', ',1)[0], r['level']) for r in all_points.values()
                        if r['group'] in p.get('mapped_features', [])})
        evidence = []
        for _, feature, level in clues:
            hints = [k for k,w in walls.items() if w['level']==level and feature.endswith(' on '+w['name'])]
            if hints:
                evidence.append(f'{feature} belongs to {", ".join(hints)}')
        prompt=f'''Identify the listing view in the first image using the labeled floor plans below it. Select only the dominant wall planes you can positively identify, not small returns, occluded or behind-camera walls. Give the room from which the photo was taken, not the doorway it looks toward. The room value is the ID alone (e.g. "R1", not "R1 kitchen"). Listing caption: {p.get('view','')}. Existing opening-to-plan references (clues only; confirm visibility yourself): {'; '.join(evidence) or 'none'}. Return JSON only: {{"room":"exact room ID or null", "walls":["exact wall IDs"], "station":"rough position/orientation in the plan"}}. Return null room and empty walls if uncertain. Room IDs and their possible walls:\n{desc}'''
        views=[read_model(m,prompt,[photo,*plans[kind]],key) for m in args.models]
        (args.out/f'{pid}-views.json').write_text(json.dumps(views,indent=2)+'\n')
        view=view_consensus(allowed,*(r['reply'] for r in views),[r.get('family') for r in views])
        gray=cv2.cvtColor(native,cv2.COLOR_RGB2GRAY)
        marks=corner_marks(gray)
        while marks:
            try:
                board=marked_board(original,marks)
                break
            except ValueError:
                marks=dict(list(marks.items())[::2])
        (args.out/f'{pid}-marks.json').write_text(json.dumps(marks,indent=2)+'\n')
        if marks:
            board.save(args.out/f'{pid}-marks.jpg',quality=94)
        points={}; reads=[]; rows={}
        candidate=dict(reason='Vision families did not agree on room and visible wall IDs',validated=False)
        if view and marks:
            rid, ids=view
            # Use only compatible wall planes/levels. A nearby wall on another floor is not evidence.
            chosen=[walls[k] for k in ids]
            def belongs(row):
                if row['group']=='kitchen island':
                    return 'kitchen' in rooms[rid]['name'].lower()
                x=np.asarray(row['world'])[[0,2]]
                for wall in chosen:
                    if row['level'] is not None and row['level']!=wall['level']:
                        continue
                    a,b=np.asarray(wall['seg']); d=b-a
                    if d@d and np.linalg.norm(x-a-np.clip((x-a)@d/(d@d),0,1)*d)<1.7:
                        return True
                return False
            points=shortlist({k:r for k,r in all_points.items() if belongs(r)},p,size,kind)
            diagram=sketch(points)
            if points and time.monotonic()<deadline:
                description='\n'.join(f'{k}: {r["label"]}; floor {r["level"]+1 if r["level"] is not None else "unknown"}' for k,r in points.items())
                instructions=f'''Match the named architectural corner to a numbered yellow dot in the first image. Follow the leader line from each label to its dot. The second image shows the same photo unmarked; the third is only a plan reference. Agreed room: {rooms[rid]['name']}; visible wall IDs: {', '.join(ids)}. Only choose a mark if its dot is on that exact frame or countertop junction. A dot on a nearby object or the other face does not count. Return one JSON object with the listed landmark keys and exactly one integer mark number or null per key. Never return coordinates; never reuse a mark.\n{description}'''
                reads=[read_model(m,instructions,[board,photo,diagram],key) for m in args.models]
                rows=mark_consensus(points,marks,*(r['reply'] for r in reads))
            candidate=solve_named(rows,size,p['sha256'])
        elif view:
            candidate=dict(reason='No supported numbered native corners',validated=False)
        (args.out/f'{pid}-reads.json').write_text(json.dumps(reads,indent=2)+'\n')
        return pid,dict(house=args.house,photo=pid,photo_sha256=p['sha256'],model_sha256=model_hash,
            design_sha256=design_hash,method='dual-family numbered native corners',type=kind,view=view,
            models=args.models,detected=len(marks),shortlisted=len(points),agreed=sum('pixel' in r for r in rows.values()),
            status_counts=dict(Counter(r['status'] for r in rows.values())),candidate=candidate,landmarks=rows,
            elapsed_s=round(time.monotonic()-start,2)),mask

    args.log.parent.mkdir(parents=True,exist_ok=True)
    reports,cameras,masks={},{},{}
    from concurrent.futures import as_completed
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for job in as_completed([pool.submit(one,p) for p in photos]):
            pid,report,mask=job.result(); candidate=report['candidate']
            reports[pid]=report
            if mask:
                masks[pid]=mask
            cameras[pid]=dict(model_sha256=model_hash,reason=candidate['reason'],candidates=[dict(candidate,round=1)] if candidate['validated'] else [])
            journal(args.log,report)
            for file, data in [('results',reports),('masks',masks),('cameras',cameras)]:
                (args.out/f'{file}.json').write_text(json.dumps(data,allow_nan=False,indent=2)+'\n')
            print(pid,report.get('view'),report.get('agreed'),report.get('elapsed_s'),candidate['reason'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('root','design','glb','weights','out','log'):
        parser.add_argument('--'+k,required=True,type=Path)
    for k in ('index','plan'):
        parser.add_argument('--'+k,type=Path)
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--house',required=True)
    parser.add_argument('--prefix',default='')
    parser.add_argument('--models',nargs=2,choices=ROUTES,default=['cc/claude-sonnet-5-5','codex/gpt-5.6-sol'])
    parser.add_argument('--workers',type=int,choices=range(1,5),default=4)
    parser.add_argument('--minutes',type=float,default=42)
    run(parser.parse_args())
