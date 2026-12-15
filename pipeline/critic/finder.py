"""Read-only visual review and deterministic correction replay."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
MODELS = {'proposer': ('chatgpt', 'OpenAI', r'^(?:chatgpt$|(?:openai/)?gpt-)'),
          'challenger': ('claude-chat', 'Anthropic', r'^(?:claude-chat$|(?:anthropic/)?claude-)')}
KINDS = 'projection, finish, support, invented, access, intersection, interior_protrusion, gap, opening, proportion, other'
GUIDES = (
    'Inspect these pictures of a 3D house for visible modeling defects.',
    'Inspect each supplied view, including newly visible sides. Trace contact and continuity at base, roof, approach and wall/fixture joints. Look past the first prominent feature. Identify which edge is broken and where; distinguish intended overhangs from disconnected or protruding parts.',
    'Inspect every supplied view. Compare exterior and overhead views to distinguish intended cantilevers, trim and design features from interior elements protruding through exterior walls (interior_protrusion). Trace any stair, landing, floor or piece of furniture intersecting the outer wall outline and identify the specific part. Check grade contact, envelope, openings, access, overlap, finishes, and scale. Do not treat an intentional roof-off inspection view or overlay as a defect.',
    'Inspect the supplied model views for visible defects. Inspect close detail and overall context together. Follow the same physical edge across views. Name the physical item and its visible symptom separately; if the item is ambiguous, state the plausible alternative. Report apparent issues with enough pixel evidence for a separate geometry check rather than inferring construction from the image.'
)


def grade(key, got):
    if key.keys() != got.keys():
        raise ValueError('missing or extra replay state')
    tp = fp = fn = 0
    for state, expected in key.items():
        truth = {tuple(row) for row in expected}
        guesses = {(r['kind'],r['zone']) for r in got[state]}
        tp += len(truth & guesses)
        fp += len(guesses - truth)
        fn += len(truth - guesses)
    return dict(tp=tp, fp=fp, fn=fn, recall=tp/(tp+fn) if tp+fn else None,
                precision=tp/(tp+fp) if tp+fp else None,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)


def adjudicate(found, critiques):
    by_id = {r['id']:r for r in critiques}
    if (len(by_id) != len(critiques) or set(by_id) != {r['id'] for r in found} or
            any(r['verdict'] not in ('survives','rejected','uncertain') or not r['counter'].strip()
                or not r['reason'].strip() for r in critiques)):
        raise ValueError('challenger did not provide one substantive verdict per finding')
    return [r for r in found if by_id[r['id']]['verdict']=='survives']


def choose(parent, child):
    return (child['recall'] is not None and parent['recall'] is not None and
            child['recall'] > parent['recall'] and child['precision'] is not None and
            (parent['precision'] is None or child['precision'] >= parent['precision']))


def image_part(path):
    from PIL import Image
    with Image.open(path) as im:
        im.thumbnail((1120, 900)); b = BytesIO()
        im.convert('RGB').save(b, format='JPEG', quality=90)
    return {'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()}}


def model_call(role, prompt, images):
    from agent.auxiliary_client import resolve_provider_client
    model, company, expected = MODELS[role]
    client, route = resolve_provider_client('custom:omniroute', model=model, is_vision=True, api_mode='anthropic_messages')
    if not client or route != model:
        raise RuntimeError(f'{role}: could not resolve pinned route {model}')
    parts = [{'type':'text','text':prompt}]
    for label, image in images.items():
        parts.extend(({'type':'text','text':f'View {label}'},image_part(image)))
    response = client.chat.completions.create(model=route, messages=[{'role':'user','content':parts}], max_tokens=6500, timeout=105)
    served = str(response.model)
    if not re.search(expected, served, re.I):
        raise RuntimeError(f'{role}: returned {served}, not the pinned company route')
    return {'company_route':company,'requested':model,'returned':served,'text':response.choices[0].message.content}


def payload(response):
    text = response['text'].strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text)
    parsed = json.loads(text)
    if not isinstance(parsed,list) or any(not isinstance(r,dict) for r in parsed):
        raise ValueError('expected list of objects')
    return parsed


def write(path, obj):
    tmp = path.with_suffix('.part')
    tmp.write_text(json.dumps(obj,indent=2)+'\n'); tmp.replace(path)


def inspect(images, version, out, call=model_call, *, photo=None):
    if not images:
        raise ValueError('no input images')
    model_views = set(images)
    if photo is not None:
        if len(images) != 1 or 'real-photo' in images or version < 3:
            raise ValueError('photo review needs one render and version 3 or later')
        images = dict(images, **{'real-photo': photo})
    out.mkdir(parents=True, exist_ok=True)
    hashes = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k,p in images.items()}
    prompt = GUIDES[version] + f'''
Return a JSON array (or []) of at most 8 distinct, concrete findings. Do not name the property. Input is private; use only supplied visuals, not web or tools. Each row has: kind (choose {KINDS}), zone (one concise lowercase word: roof, upper, base, site, arrival, primary, stairs, kitchen, living, bath, or other), view (an exact view ID), detail (what is wrong, where, and what pixels support it), and location [x,y] (approximate percentages from top left, 0–100). Be precise about which feature is at fault. Do not treat absent visual evidence, style preference, purposeful details, or editor cutaways as a defect. Photo mismatches or real dimensions require independent evidence; do not guess. A feature may be an apparent model defect even if its true geometry still needs checking.'''
    if version >= 3:
        prompt += '\nAlso include element: a short, specific physical object name (not a defect category); place location on that object, not on an adjacent wall or room.'
    if photo is not None:
        prompt += '''\nCompare the actual reference labeled real-photo to the model render. The pose is approximate. First locate the same named physical feature on both; do not compare image coordinates directly. Inspect visible finish/cladding, frame and glass, fixed fixtures, and continuity of the envelope and site elements. Ignore staging, shadows, sky, vegetation and photographic exposure as defects. Do not count an occluded or out-of-frame feature as missing. Give location on the render and photo_location on the real-photo (both percent pairs), basis (appearance for material/color/detail; geometry for count/size/height/position/support), and include what each image actually shows in detail. Do not claim absolute measurements. If the paired areas cannot be identified with confidence, return [].'''
    proposed = call('proposer',prompt,images)
    write(out/'proposer.json',proposed)
    findings = payload(proposed)
    if len(findings) > 8:
        raise ValueError('excess findings')
    for i,r in enumerate(findings,1):
        if (r['view'] not in images or r['kind'] not in KINDS.split(', ') or not r['zone'].strip()
            or not r['detail'].strip() or len(r['location']) != 2 or not all(0 <= x <= 100 for x in r['location'])):
            raise ValueError('invalid finding')
        if photo is not None:
            point = r.get('photo_location')
            if (r['view'] not in model_views or not isinstance(point,list) or len(point) != 2
                or not all(type(x) in (int,float) and 0 <= x <= 100 for x in point)
                or r.get('basis') not in ('appearance','geometry') or not r.get('element','').strip()):
                raise ValueError('invalid photo evidence')
        r['id'] = f'F{i}'
    challenged = None; critiques = []
    if findings:
        challenge = '''Try to falsify each proposed 3D model defect, individually, from the supplied images. Give the strongest plausible counterargument (occlusion, editor viewing mode, perspective, intentional construction, or unsupported assumption). Return one JSON array row per input ID with strings id, counter, reason, verdict. Verdict: survives only when the specific claimed defect is actually visible and counterevidence fails; rejected if the claim is contradicted or is a normal feature; uncertain if the evidence cannot decide. Do not invent other findings or infer inches, true construction, or material provenance from images alone. Use only these images; property is private. Proposed rows:\n'''
        if photo is not None:
            challenge = '''The model camera is approximate. Check each claim against the real-photo and render independently at the two points. Are they the same physical feature? Could angle, shadow, foliage, reflection, exposure or framing explain the claim? Do not infer placement or dimensions. Supply one JSON array row per ID: id, counter, reason, verdict (survives, rejected, uncertain), correspondence (same-feature, different-feature, uncertain). Only say survives for a clear visible difference in the same feature; keep uncertain views or unlocatable objects unverified. Use only the private supplied images. Claims:\n'''
        challenged = call('challenger', challenge+json.dumps(findings),images)
        write(out/'challenger.json',challenged)
        if proposed['company_route']==challenged['company_route'] or proposed['returned']==challenged['returned']:
            raise ValueError('same model family route')
        critiques = payload(challenged)
    result = dict(version=version, images=hashes, findings=findings, challenges=critiques,
                  surviving=adjudicate(findings,critiques),
                  routes=[{k:v for k,v in r.items() if k!='text'} for r in (proposed,challenged) if r])
    if photo is not None:
        if any(c.get('correspondence') not in ('same-feature','different-feature','uncertain') for c in critiques):
            raise ValueError('missing photo correspondence verdict')
        paired = {c['id'] for c in critiques if c['correspondence']=='same-feature'}
        result['surviving'] = [r for r in result['surviving'] if r['id'] in paired]
        result['photo_pose'] = 'approximate'
        result['photo_appearance'] = [r for r in result['surviving'] if r['basis']=='appearance']
        result['photo_needs_geometry'] = [r for r in result['surviving'] if r['basis']=='geometry']
    evidence_path = next(iter(images.values())).parent/'geometry.json'
    if evidence_path.is_file():
        from rescore import classify
        from geometry_judge import reconcile
        evidence = json.loads(evidence_path.read_text())
        result['geometry'] = reconcile(list(map(classify, findings)), evidence)
        result['geometry_sha256'] = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
    write(out/'result.json',result)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path, required=True)
    ap.add_argument('--images',type=Path,required=True)
    ap.add_argument('--version',type=int,choices=range(len(GUIDES)),required=True)
    ap.add_argument('--split',choices=['tune','holdout'])
    ap.add_argument('--only',nargs='+',help='Select replay cases; do not use a subset as a full-split score')
    ap.add_argument('--views',nargs='+')
    ap.add_argument('--focused',action='store_true',help='Use detail views from a focused replay')
    ap.add_argument('--workers',type=int,default=3,choices=range(1,7))
    ap.add_argument('--baseline',type=Path,help='Compare with score.json from the frozen split; never promotes by itself')
    args = ap.parse_args()
    if args.baseline and not args.split:
        ap.error('--baseline requires --split')
    args.output.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(Path.home()/'.hermes/hermes-agent'))
    if not args.split:
        selected = args.views or sorted(p.stem for p in args.images.glob('*.png'))
        r = inspect({v:args.images/f'{v}.png' for v in selected},args.version,args.output)
        print(json.dumps(r,indent=2)); return
    key_path = HERE/'answer_key.json'
    key_bytes = key_path.read_bytes()
    config = json.loads(key_bytes)
    items = [r for r in config['cases'] if r['split']==args.split and not r.get('unscored')]
    if args.only:
        requested = set(args.only)
        if not requested <= {r['id'] for r in items}:
            ap.error('--only must name cases in the selected split')
        items = [r for r in items if r['id'] in requested]
    jobs = []
    for row in items:
        for state in ('bad','control'):
            rid = row['id']+'-'+state
            views = row['views'][:1] if args.version==0 else row['views']
            if args.version>=2: views = list(dict.fromkeys(views+row.get('extra_views',[])))
            if args.focused:
                from replay import FOCUSED
                views = list(dict.fromkeys(FOCUSED[row['id']] + views))
            jobs.append((row,state,rid,{v:args.images/rid/f'{v}.png' for v in views}))
    def job(entry):
        row, state, rid, images = entry
        result = inspect(images,args.version,args.output/rid)
        expected = [row['key']] if state=='bad' else []
        return rid, expected, result
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        completed = list(ex.map(job,jobs))
    truth = {rid:key for rid,key,_ in completed}
    r = dict(timestamp=datetime.now(timezone.utc).isoformat(), version=args.version, split=args.split,
             answer_key_sha256=hashlib.sha256(key_bytes).hexdigest(),
             split_sha256=hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest(),
             raw=grade(truth,{rid:v['findings'] for rid,_,v in completed}),
             reviewed=grade(truth,{rid:v['surviving'] for rid,_,v in completed}),
             per_state={rid:grade({rid:key},{rid:v['surviving']}) for rid,key,v in completed},
             misses=[rid for rid,key,v in completed if key and not {(p['kind'],p['zone']) for p in v['surviving']}.intersection(map(tuple,key))])
    if args.baseline:
        base = json.loads(args.baseline.read_text())
        if base.get('split_sha256') != r['split_sha256'] or base['split'] != r['split']:
            raise ValueError('baseline must use the identical frozen split')
        r['improved_over_baseline'] = choose(base['reviewed'], r['reviewed'])
    write(args.output/'score.json',r)
    with (args.output.parent/'scoreboard.jsonl').open('a') as fp: fp.write(json.dumps(r)+'\n')
    print(json.dumps(r,indent=2))

if __name__ == '__main__':
    main()
