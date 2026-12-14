#!/usr/bin/env python3
"""read_photos.py: listing photos -> out/<house>/facades.json (schema: SCHEMA.md).
One vision call per photo (strict JSON), thread pool (4), cached by sha1 in pipeline/cache/.
Run: ~/.hermes/hermes-agent/venv/bin/python pipeline/read_photos.py [house_dir] [--out DIR]"""
import sys, os, re, json, glob, hashlib, asyncio, time, argparse, collections, concurrent.futures as cf
sys.path.insert(0, os.path.expanduser('~/.hermes/hermes-agent'))
from tools.vision_tools import vision_analyze_tool
from PIL import Image
from pathlib import Path
from facade_evidence import apply_reviewed_finishes

HERE = os.path.dirname(os.path.abspath(__file__))
PALETTE = ["stucco_white", "cmu_gray", "wood_black", "wood_light", "glass", "metal_black"]
PROMPT_VERSION = "v4"

PROMPT = """You are reading ONE listing photo of a house for a 3D-model pipeline. Reply with ONLY a JSON object, no prose, no markdown fences.
Context: the house is on a corner lot; one street (W Live Oak St) runs along the lot's south edge, the other (Bouldin Ave) along its east edge. True compass: north is up on a map.
Schema:
{"kind":"exterior"|"interior"|"other",
 "room":"kitchen|living|dining|entry|bedroom|bath|powder|den|office|laundry|stair|hall|closet|carport|other|null",
 "hints":["layout hints for interior photos: where island/cabinets/fireplace/windows/doors/stairs are, with relative positions; [] for exterior"],
 "views":[ /* exterior only: one entry per distinct house side visible (1-2) */
  {"side":"north|south|east|west",   /* compass side of the HOUSE this wall faces */
   "side_evidence":"why (street visible, carport, which neighbor)",
   "street_in_view":"live_oak|bouldin|none|unknown",
   "extent":[a,b],   /* fraction (0-1) of that whole side's length shown in this photo, left->right as seen from outside */
   "floors":{"0":{"zones":[{"material":"stucco_white|cmu_gray|wood_black|wood_light|glass|metal_black|other","from":0.0,"to":1.0,"note":""}],
                  "openings":<int windows+doors+sliders visible>,"sconces":<int wall lights visible>},
             "1":{ same shape }},
   "ledges":[{"z_ft":<height above ground floor level; ground floor ceiling is ~10 ft>,"depth_ft":<projection>,"from":0.0,"to":1.0,"where":"e.g. above black siding / below upper windows"}],
   "projections":[{"kind":"fireplace|bay|other","from":0.0,"to":1.0,"depth_ft":<ft>,"floor":0,"material":"palette name","note":""}],
   "upper_overhangs_lower":true|false|null,
   "confidence":0.0-1.0}
 ]}
Rules: zone "from"/"to" are fractions of the VISIBLE wall in the photo (0=left, 1=right), covering 0..1 without gaps. Materials ONLY from the palette (stucco_white = smooth painted white/off-white stucco, cmu_gray = gray concrete block/brick, wood_black = dark/black wood siding, wood_light, glass = sliders/storefront, metal_black). Report only colors you actually see. Count what is visible; do not guess hidden parts. For interior photos set views to [].
Material tips: stucco = flat smooth plaster with no joints; cmu_gray = concrete block / gray brick (visible grid of joints, gray); wood siding = horizontal boards. Never output "other": choose the nearest palette entry (a pale blue-gray painted block or panel is still cmu_gray, report it as cmu_gray). Open air (carport, gap) is not a zone: leave it out of zones. Split zones wherever the finish changes along the wall, per floor; check the strip just under the upper floor for a different finish than the wall below it.
Look hard for: (1) a ground-floor box-shaped mass whose finish differs from the wall behind it (e.g. a white stucco block standing in front of a gray block wall, even if it only sticks out 1-2 ft, or a chimney) = projection; use kind \"fireplace\" for a solid chimney-like mass with no window in it, \"bay\" if it has windows; give its from/to along the side and depth_ft; and do NOT list it again as a wall zone of the wall behind; (2) horizontal bands/soffits/roof edges that stick out = ledges, one entry per band with its own height (ground floor ~0-10 ft, upper floor ~10-20 ft), e.g. one above the upper-floor siding and one at the floor line below the upper windows; (3) wall lights next to doors = sconces; (4) whether the upper floor sticks out past the ground floor wall plane. If an open carport shows walls inside it, report those walls' material under the side they face. Count every window, door and slider separately."""


def sha1(p):
    return hashlib.sha1(open(p, 'rb').read()).hexdigest()


def parse_json(txt):
    txt = re.sub(r'^```(?:json)?|```$', '', txt.strip(), flags=re.M).strip()
    s = txt.find('{')
    if s < 0:
        raise ValueError('no json: ' + txt[:200])
    depth = 0
    for i in range(s, len(txt)):
        depth += txt[i] == '{'
        depth -= txt[i] == '}'
        if depth == 0:
            return json.loads(txt[s:i + 1])
    raise ValueError('unterminated json')


def shrink(path, cache_dir, h):
    out = os.path.join(cache_dir, h + '.small.jpg')
    if not os.path.exists(out):
        im = Image.open(path).convert('RGB')
        im.thumbnail((1280, 1280))
        im.save(out, quality=88)
    return out


def read_one(path, cache_dir, generic=False):
    h = sha1(path)
    version = 'generic-v1' if generic else PROMPT_VERSION
    prompt = PROMPT if not generic else PROMPT.replace(PROMPT.splitlines()[1],
        'Only identify compass direction if actually supported; use null otherwise. Do not assume any address or lot orientation.').replace('live_oak|bouldin|none|unknown','none|unknown')
    cf_ = os.path.join(cache_dir, f'{h}.{version}.json')
    if os.path.exists(cf_):
        return json.load(open(cf_)), True
    small = shrink(path, cache_dir, h)
    err = None
    for _ in range(3):
        try:
            txt = json.loads(asyncio.run(vision_analyze_tool(small, prompt)))['analysis']
            d = parse_json(txt)
            d['_photo'] = os.path.relpath(path)
            json.dump(d, open(cf_, 'w'))
            return d, False
        except Exception as e:
            err = e
    return {'kind': 'error', '_photo': os.path.relpath(path), '_err': str(err)[:200]}, False


def short(p):
    b = os.path.basename(p)
    m = re.search(r'(img\d+)', b)
    return ('site_' if '/site/' in p else 'mls_') + (m.group(1) if m else b)


def snap(mat, note=''):
    """Force every material into the fixed palette (R4). 'other' is resolved from the model's own note;
    blue-gray panels are the palette's cmu_gray (no blue in the palette); open/void zones are dropped."""
    if mat in PALETTE:
        return mat
    n = (note or '').lower() + ' ' + str(mat or '').lower()
    if any(k in n for k in ('open', 'carport', 'void', 'sky', 'opening')):
        return None
    if any(k in n for k in ('gray', 'grey', 'blue', 'block', 'cmu', 'panel', 'brick', 'concrete', 'slate')):
        return 'cmu_gray'
    if 'stucco' in n or 'white' in n:
        return 'stucco_white'
    if 'wood' in n or 'siding' in n:
        return 'wood_black' if any(k in n for k in ('dark', 'black', 'char')) else 'wood_light'
    return None


def merge(reads, N=20):
    acc = collections.defaultdict(lambda: {'cells': collections.defaultdict(lambda: collections.defaultdict(float)),
                                           'open': collections.defaultdict(list), 'sc': collections.defaultdict(list),
                                           'ledges': [], 'proj': [], 'over': [], 'photos': []})
    for r in reads:
        if r.get('kind') != 'exterior':
            continue
        ph = r['_name']
        for v in r.get('views') or []:
            s = v.get('side')
            if s not in ('north', 'south', 'east', 'west'):
                continue
            try:
                conf = float(v.get('confidence') or .5)
                a, b = (v.get('extent') or [0, 1])[:2]
                a, b = max(0, min(1, float(a))), max(0, min(1, float(b)))
            except Exception:
                conf, a, b = .5, 0, 1
            if b - a < .05:
                a, b = 0, 1
            A = acc[s]
            A['photos'].append(ph)
            mp = lambda f: a + (b - a) * max(0, min(1, float(f)))
            for fl, d in (v.get('floors') or {}).items():
                zs = []
                for z in d.get('zones') or []:
                    try:
                        z = dict(z, material=snap(z.get('material'), z.get('note', '')))
                        if z['material'] is None:
                            continue
                        zs.append({'material': z['material'], 'from': mp(z['from']), 'to': mp(z['to'])})
                    except Exception:
                        pass
                for bn in range(N):
                    c = (bn + .5) / N
                    if a <= c <= b:
                        for z in zs:
                            if z['from'] <= c <= z['to']:
                                A['cells'][(fl, bn)][z['material']] += conf
                A['open'][fl].append(d.get('openings') or 0)
                A['sc'][fl].append(d.get('sconces') or 0)
            for l in v.get('ledges') or []:
                try:
                    A['ledges'].append({'z': float(l['z_ft']), 'depth': float(l.get('depth_ft') or 0), 'from': mp(l.get('from', 0)),
                                        'to': mp(l.get('to', 1)), 'where': l.get('where', ''), 'src': f'photo:{ph}'})
                except Exception:
                    pass
            for p in v.get('projections') or []:
                try:
                    A['proj'].append({'kind': p['kind'], 'from': mp(p.get('from', 0)), 'to': mp(p.get('to', 1)),
                                      'depth': float(p.get('depth_ft') or 0), 'floor': int(p.get('floor', 0)),
                                      'material': p.get('material'), 'src': f'photo:{ph}'})
                except Exception:
                    pass
            if v.get('upper_overhangs_lower') is not None:
                A['over'].append(bool(v['upper_overhangs_lower']))
    sides = {}
    for s, A in acc.items():
        floors = {}
        for fl in sorted({k[0] for k in A['cells']} | set(A['open'])):
            seq = []
            for bn in range(N):
                votes = {m: w for m, w in A['cells'].get((fl, bn), {}).items() if m in PALETTE}
                seq.append(max(votes, key=votes.get) if votes else None)
            zones, i = [], 0
            while i < N:
                if seq[i] is None:
                    i += 1
                    continue
                j = i
                while j + 1 < N and seq[j + 1] == seq[i]:
                    j += 1
                zones.append({'material': seq[i], 'from': round(i / N, 3), 'to': round((j + 1) / N, 3),
                              'src': 'photo:' + ','.join(sorted(set(A['photos'])))})
                i = j + 1
            scs = sorted(A['sc'][fl])
            floors[fl] = {'zones': zones, 'openings_seen': max(A['open'][fl] or [0]),
                          'sconces': scs[len(scs) // 2] if scs else 0, 'sconces_max': max(scs or [0])}
        ledges = []
        for l in sorted(A['ledges'], key=lambda x: x['z']):
            for c in ledges:
                if abs(c['z'] - l['z']) < 1.6 and l['from'] < c['to'] + .15 and l['to'] > c['from'] - .15:
                    c['_m'].append(l)
                    break
            else:
                ledges.append({**l, '_m': [l]})
        L = []
        for c in ledges:
            m = c['_m']
            L.append({'z': round(sum(x['z'] for x in m) / len(m), 1), 'depth': round(sum(x['depth'] for x in m) / len(m), 2),
                      'from': round(min(x['from'] for x in m), 3), 'to': round(max(x['to'] for x in m), 3),
                      'votes': len({x['src'] for x in m}), 'where': m[0]['where'], 'src': ','.join(sorted({x['src'] for x in m}))})
        prj = []
        for p in A['proj']:
            for c in prj:
                if c['kind'] == p['kind'] and c['floor'] == p['floor'] and p['from'] < c['to'] and p['to'] > c['from']:
                    c['_m'].append(p)
                    break
            else:
                prj.append({**p, '_m': [p]})
        P = []
        for c in prj:
            m = c['_m']
            P.append({'kind': c['kind'], 'from': round(min(x['from'] for x in m), 3), 'to': round(max(x['to'] for x in m), 3),
                      'depth': round(sum(x['depth'] for x in m) / len(m), 2), 'floor': c['floor'],
                      'material': collections.Counter(x['material'] for x in m).most_common(1)[0][0],
                      'votes': len({x['src'] for x in m}), 'src': ','.join(sorted({x['src'] for x in m}))})
        sides[s] = {'floors': floors, 'ledges': L, 'projections': P,
                    'upper_overhangs_lower': (sum(A['over']) > len(A['over']) / 2) if A['over'] else None,
                    'photos': sorted(set(A['photos']))}
    return sides


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('house_dir', nargs='?', default=os.path.dirname(HERE))
    ap.add_argument('--out', default=None)
    ap.add_argument('--generic', action='store_true')
    a = ap.parse_args()
    t0 = time.time()
    root = a.house_dir
    out = a.out or os.path.join(HERE, 'out', 'liveoak')
    cache = os.path.join(HERE, 'cache')
    os.makedirs(out, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    photos = sorted(glob.glob(f'{root}/photos/site/*.jpg')) + sorted(glob.glob(f'{root}/photos/mls/*.jpg'))
    if a.generic:
        photos += sorted(glob.glob(f'{root}/photos/*.jpg'))
    if not photos:
        ap.error(f'No source photos under {root}/photos')
    print(f'{len(photos)} photos', flush=True)
    reads, hits = [], 0
    with cf.ThreadPoolExecutor(4) as ex:
        futs = {ex.submit(read_one, p, cache, a.generic): p for p in photos}
        for f in cf.as_completed(futs):
            d, hit = f.result()
            d['_name'] = short(futs[f])
            hits += hit
            reads.append(d)
            print(f"  {d['_name']}: {d.get('kind')} {d.get('room') or [v.get('side') for v in d.get('views') or []]}", flush=True)
    reads.sort(key=lambda d: d['_photo'])
    sides = merge(reads)
    evidence = Path(root) / 'pipeline' / 'facade_evidence.json'
    if evidence.is_file():
        apply_reviewed_finishes(sides, json.loads(evidence.read_text()), {r['_name'] for r in reads})
    interior = [{'photo': d['_name'], 'room': d.get('room'), 'hints': d.get('hints', [])} for d in reads if d.get('kind') == 'interior']
    st = collections.defaultdict(list)
    for d in reads:
        if d.get('kind') == 'exterior':
            for v in d.get('views') or []:
                if v.get('street_in_view') in ('live_oak', 'bouldin'):
                    st[v['street_in_view']].append(v.get('side'))
    orient = {'street_front': None,
              'streets_seen_from_sides': {k: sorted(set(x for x in v if x)) for k, v in st.items()},
              'notes': ('Facade compass registration unverified; photo reads are appearance evidence only.' if a.generic else
                        'TCAD lot 834380: W Live Oak St along the lot short (south) edge, Bouldin Ave along the long east edge. '
                        'Per-photo side = compass side the visible wall faces.'),
              'per_photo': {d['_name']: [{'side': v.get('side'), 'evidence': v.get('side_evidence'), 'street': v.get('street_in_view')}
                                         for v in d.get('views') or []] for d in reads if d.get('kind') == 'exterior'}}
    if st.get('live_oak'):
        orient['street_front'] = collections.Counter(x for x in st['live_oak'] if x).most_common(1)[0][0]
    res = {'sides': sides, 'interior': interior, 'orientation': orient,
           'meta': {'photos': len(photos), 'exterior': sum(d.get('kind') == 'exterior' for d in reads),
                    'interior': len(interior), 'errors': [d['_photo'] for d in reads if d.get('kind') == 'error'],
                    'cache_hits': hits, 'seconds': round(time.time() - t0, 1)}}
    json.dump(res, open(os.path.join(out, 'facades.json'), 'w'), indent=1)
    json.dump(reads, open(os.path.join(out, 'photo_reads_raw.json'), 'w'), indent=1)
    print(f"done {res['meta']} -> {out}/facades.json")


if __name__ == '__main__':
    main()
