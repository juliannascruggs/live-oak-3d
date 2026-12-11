"""Read exterior opening facts, then merge them without looking at rendered pixels.

Run `python pipeline/photo_facts.py --help`. Vision is imported only for the
read phase. Merge is deterministic and requires no provider or network.
"""
import argparse
import asyncio
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
PROMPT = '''Read the exterior photograph of the subject building only. Output a JSON object, no markdown:
{"views":[{"wall":"1:5","left":"start","anchor":"what identifies wall and its left end","clear":[[0.1,0.4]],"openings":[{"kind":"window","span":[0.15,0.22],"height":[0.2,0.85],"landmark":"location relative to corners, door, trim or overhang"}]}],"notes":"obstructions, uncertain wall/openings or no house visible"}
The supplied wall map IDs are story:wall index, one-based. Match only wall planes you can identify. Use contextual labels and the ordered perimeter. `left` means which of that wall's endpoints is at image-left: start or end. All spans (including clear) are fractions along that wall FROM IMAGE-LEFT ENDPOINT toward image-right endpoint, 0 to 1, estimated using landmarks and perspective, NOT literal pixel x. Framing/panes in one continuous rough opening count once. Kinds: window, door (including sliding), unknown only when opening is clear but kind is not. Height is [sill,head] relative to this wall's floor=0 and its ceiling/parapet=1. Infer approximate height only when enough is visible, else null. Use a span for the outer jambs rather than individual panels, null when unresolvable. `clear` lists ONLY horizontal intervals where you see the full aperture-bearing height and can affirm no additional opening between observations; do not include occluded, cropped or shadowed areas. No full coverage claim without both ends and a clear wall. A small wall turn is a DIFFERENT plane. Buildings, windows or open carports not part of the subject wall are excluded. Do not infer unseen openings. Empty views is valid if no house wall is identifiable. If a strip might be glass but not confirmed, mention only in notes.'''
KINDS = {'window', 'door', 'unknown'}


def read_json(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_plan(path):
    text = path.read_text().strip()
    if 'export default ' in text:
        text = text.split('export default ', 1)[1].rstrip(';')
    return json.loads(text)


def wall_map(plan, labels):
    result = {}
    for floor, row in enumerate(plan['floors'], 1):
        outline = row['outline']
        for n, a in enumerate(outline, 1):
            if row.get('facadeDepths') and not row['facadeDepths'][n-1]:
                continue
            b = outline[n % len(outline)]
            key = f'{floor}:{n}'
            result[key] = dict(start=a, end=b, length=math.dist(a, b), label=labels.get(key, ''))
    return result


def span(value):
    return (isinstance(value, list) and len(value) == 2 and
            all(type(v) in (int, float) for v in value) and 0 <= value[0] < value[1] <= 1)


def validate(reading, walls):
    if not isinstance(reading['notes'], str) or not isinstance(reading['views'], list):
        raise ValueError('invalid photo observation')
    seen = set()
    for v in reading['views']:
        if v['wall'] in seen or v['wall'] not in walls or v['left'] not in ('start', 'end') or not v['anchor'].strip():
            raise ValueError('duplicate/unknown wall, or missing orientation or anchor')
        seen.add(v['wall'])
        if not isinstance(v['clear'], list) or not all(map(span, v['clear'])):
            raise ValueError('invalid clear interval')
        for o in v['openings']:
            if (o['kind'] not in KINDS or not o['landmark'].strip() or
                any(o[k] is not None and not span(o[k]) for k in ('span', 'height'))):
                raise ValueError('invalid opening observation')
    return reading


def context(photo, walls, orientation):
    return (PROMPT + '\nOrientation and landmarks: ' + orientation +
            '\nWall map (scene X,Z in feet; wall = from start to end): ' +
            json.dumps({k:{x:v[x] for x in ('start','end','label')} for k,v in walls.items()}, separators=(',', ':')) +
            '\nPhoto context, not an opening inventory: ' + photo.get('view','') + '; ' + photo.get('camera',''))


async def read_all(photos, walls, orientation, cache, workers):
    sys.path.insert(0, str(Path.home()/'.hermes/hermes-agent'))
    from tools.vision_tools import vision_analyze_tool
    cache.mkdir(parents=True, exist_ok=True)
    slots = asyncio.Semaphore(workers)

    async def one(photo):
        path = ROOT/photo['file']
        prompt = context(photo, walls, orientation)
        fingerprint = hashlib.sha256((photo['sha256']+'\n'+prompt).encode()).hexdigest()
        dest = cache/f"{photo['id']}-{fingerprint[:16]}.json"
        if dest.exists():
            return read_json(dest)
        async with slots:
            error = 'no valid read'
            for _ in range(2):
                try:
                    response = await asyncio.wait_for(vision_analyze_tool(str(path), prompt), 100)
                    response = json.loads(response) if isinstance(response, str) else response
                    raw = response['analysis']
                    payload = re.fullmatch(r'\s*(?:```(?:json)?\s*)?(\{.*\})(?:\s*```)?\s*', raw, re.S)
                    reading = validate(json.loads(payload[1]), walls) if payload else None
                    if reading is None:
                        raise ValueError('vision did not return JSON')
                    row = {'id':photo['id'], 'sha256':photo['sha256'], **reading}
                    dest.write_text(json.dumps(row, indent=2)+'\n')
                    print('Read', photo['id'], flush=True)
                    return row
                except (AttributeError, KeyError, TypeError, ValueError, TimeoutError) as exc:
                    error = str(exc) or type(exc).__name__
            return {'id':photo['id'], 'sha256':photo['sha256'], 'error':error}
    return await asyncio.gather(*(one(p) for p in photos))


def orient(bounds, left):
    return bounds if left == 'start' else [1-bounds[1], 1-bounds[0]]


def union(intervals):
    result = []
    for a, b in sorted(intervals):
        if result and a <= result[-1][1] + 1e-9:
            result[-1][1] = max(result[-1][1], b)
        else:
            result.append([a, b])
    return result


def merge(readings, walls, photos):
    expected = {p['id']:p['sha256'] for p in photos}
    if len(readings) != len(expected) or {r['id']:r['sha256'] for r in readings} != expected:
        raise ValueError('Missing, duplicate or stale opening facts; rerun the photo reader')
    views = {key: [] for key in walls}
    for row in readings:
        validate(row, walls)
        for v in row['views']:
            left = v['left']
            views[v['wall']].append((row['id'], [orient(s,left) for s in v['clear']], [
                {**o, 'span':orient(o['span'],left) if o['span'] is not None else None, 'photo':row['id']}
                for o in v['openings']]))
    result = {}
    for key, wall in walls.items():
        out: dict = dict(label=wall['label'], length=wall['length'], openings=[], unresolved=[], rejected=[],
                         photos=sorted(id_ for id_, _, _ in views[key]))
        result[key] = out
        clear = {id_: ranges for id_, ranges, _ in views[key]}
        # Publish coverage only where at least two photos independently see the span.
        endpoints = sorted({v for ranges in clear.values() for s in ranges for v in s})
        out['clear'] = union((a,b) for a,b in zip(endpoints,endpoints[1:])
                             if sum(any(s<=a and b<=e for s,e in ranges) for ranges in clear.values())>=2)
        clusters = []
        tolerance = min(.12, 1.25 / wall['length'])
        for _, _, observations in sorted(views[key]):
            for o in observations:
                # A reviewed landmark identity permits association even when a jamb is occluded.
                if o.get('identity'):
                    match = next((c for c in clusters if c[0].get('identity') == o['identity']), None)
                    if match is None:
                        clusters.append([o])
                    elif all(x['photo'] != o['photo'] for x in match):
                        match.append(o)
                    else:
                        raise ValueError(f"duplicate identity in {o['photo']}: {o['identity']}")
                    continue
                if o['span'] is None:
                    out['unresolved'].append({'photos':[o['photo']], 'reason':o['landmark']})
                    continue
                station = sum(o['span'])/2
                nearby = [(abs(station-median(sum(x['span'])/2 for x in c)), c) for c in clusters
                          if not c[0].get('identity') and all(x['photo'] != o['photo'] and abs(station-sum(x['span'])/2)<=tolerance for x in c)]
                if nearby:
                    min(nearby,key=lambda x:x[0])[1].append(o)
                else:
                    clusters.append([o])
        clusters.sort(key=lambda c:median([sum(o['span'])/2 for o in c if o['span']] or [2]))
        for number, cluster in enumerate(clusters, 1):
            support = {o['photo'] for o in cluster}
            spans = [o['span'] for o in cluster if o['span'] is not None]
            identity = cluster[0].get('identity')
            if not spans:
                out['unresolved'].append({'photos':sorted(support), 'identity':identity, 'reason':'no readable jamb span'})
                continue
            bounds = [median(s[i] for s in spans) for i in range(2)]
            against = sorted(id_ for id_, ranges in clear.items() if id_ not in support and
                             any(a<=bounds[0] and bounds[1]<=b for a,b in ranges))
            winner = [o for o in cluster if o['kind']=='window']
            doors = [o for o in cluster if o['kind']=='door']
            if len(doors) > len(winner):
                winner = doors
            row = dict(id=f'PHOTO-{key.replace(":", "-")}-{number}', identity=identity, span=bounds,
                       photos=sorted(support), against=against,
                       landmarks={o['photo']:o['landmark'] for o in cluster})
            if len(against) > len(support):
                out['rejected'].append(row)
                continue
            # A view of a real opening with unreadable hardware votes for its
            # existence, but abstains on whether it is a window or door.
            typed = sum(o['kind'] != 'unknown' for o in cluster)
            if len(support) < 2 or len(support) <= len(against) or len(winner)*2 <= typed:
                out['unresolved'].append({**row, 'reason':'insufficient independent agreement on location or kind'})
                continue
            height = [o['height'] for o in winner if o['height'] is not None]
            if not height:
                out['unresolved'].append({**row, 'reason':'no confirmed height band'})
                continue
            out['openings'].append({**row, 'kind':winner[0]['kind'], 'photos':sorted(o['photo'] for o in winner),
                                    'height':[median(s[i] for s in height) for i in range(2)]})
        out['complete'] = out['clear']==[[0,1]] and not out['unresolved']
    return {'version':1, 'photos':expected, 'walls':result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, default=ROOT/'app/plan-data.js')
    parser.add_argument('--index', type=Path, default=ROOT/'pipeline/photo_index.json')
    parser.add_argument('--walls', type=Path, default=ROOT/'pipeline/liveoak_wall_labels.json')
    parser.add_argument('--cache', type=Path, default=ROOT/'build/opening-cache')
    parser.add_argument('--facts', type=Path, default=ROOT/'pipeline/opening_photo_facts.json')
    parser.add_argument('--output', type=Path, default=ROOT/'pipeline/opening_inventory.json')
    parser.add_argument('--module', type=Path, help='also emit the browser JS module from the same inventory')
    parser.add_argument('--workers', type=int, default=5)
    parser.add_argument('--read', action='store_true', help='refresh facts from source photo bytes')
    parser.add_argument('--read-only', action='store_true', help='do not merge; retain all reads for review')
    args = parser.parse_args()
    plan = load_plan(args.plan)
    labels = read_json(args.walls)
    walls = wall_map(plan, labels.get('walls', {}))
    photos = exterior_index(args.index)
    if args.read:
        reads = asyncio.run(read_all(photos, walls, labels.get('orientation',''), args.cache, args.workers))
        args.facts.write_text(json.dumps(reads, indent=2)+'\n')
        if any('error' in r for r in reads):
            raise SystemExit(f'Incomplete photo reads; see {args.facts}')
    if not args.read_only:
        result = merge(read_json(args.facts), walls, photos)
        args.output.write_text(json.dumps(result, indent=2)+'\n')
        if args.module:
            model = {key:{**{field:row[field] for field in ('label','length','complete','clear')},
                          'openings':[{field:o[field] for field in ('id','identity','kind','photos','span','height')}
                                      for o in row['openings']]}
                     for key,row in result['walls'].items()}
            args.module.write_text('// Generated by pipeline/photo_facts.py; do not edit.\nexport default '+
                                   json.dumps(model, separators=(',', ':'))+';\n')
        print(f'Merged {len(photos)} exterior photos over {len(walls)} wall planes')


def exterior_index(path):
    photos = [p for p in read_json(path) if p['type']=='exterior']
    if not photos or len(photos) != len({p['id'] for p in photos}) or len(photos) != len({p['file'] for p in photos}):
        raise ValueError('empty or duplicate exterior photo inventory')
    for p in photos:
        if sha(ROOT/p['file']) != p['sha256']:
            raise ValueError(f"Stale photo index: {p['id']}")
    return photos


if __name__ == '__main__':
    main()
