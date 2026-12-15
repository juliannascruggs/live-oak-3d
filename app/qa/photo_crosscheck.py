"""Capture every indexed view and fail closed on stale or incomplete evidence."""
import argparse
from collections import Counter
import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'app/qa'


def aggregate(expected, verdicts):
    if any(verdicts.get(p) == 'FAIL' for p in expected):
        return 'FAIL'
    if expected and all(verdicts.get(p) == 'PASS' for p in expected):
        return 'PASS'
    return 'UNVERIFIED'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(app):
    photos = json.loads((ROOT/'pipeline/photo_index.json').read_text())
    ids = {p['id'] for p in photos}
    expected = {str(p.relative_to(ROOT)) for folder in ('site', 'mls')
                for p in (ROOT/'photos'/folder).rglob('*')
                if p.is_file() and p.suffix.lower() in {'.jpg','.jpeg','.webp','.png','.heic'}
                and p.name != 'site_doc0.png'}
    if not expected or ids == set() or len(photos) != len(ids) or len(photos) != len(expected) or {p['file'] for p in photos} != expected:
        raise ValueError('Photo inventory drift: reconcile missing, added or duplicate paths')
    for p in photos:
        if digest(ROOT/p['file']) != p['sha256']:
            raise ValueError(f"{p['id']} source bytes changed; reclassify the photo")
    items = {}
    for line in (ROOT/'CHECKLIST.md').read_text().splitlines():
        if re.match(r'^\| [A-Z]\d\d \|', line):
            key, text, source, scene, refs = [x.strip() for x in line.strip('|').split('|')]
            refs = [] if refs == '—' else refs.split(',')
            if key in items or set(refs)-ids or len(refs)!=len(set(refs)):
                raise ValueError(f'Duplicate checklist row/ref or unknown photo: {line}')
            items[key] = {'text':text, 'source':source, 'scene':scene, 'views':refs}
    owner = json.loads((ROOT/'tests/liveoak_acceptance.json').read_text())
    if not {f"O{r['id']:02}" for r in owner} <= set(items) or set().union(*(set(i['views']) for i in items.values())) != ids:
        raise ValueError('Checklist is missing owner requirements or photos')
    mapping=json.loads((ROOT/'pipeline/photo_map.json').read_text())
    if not mapping or len(mapping)!=len({r['opening_id'] for r in mapping}):
        raise ValueError('Missing or duplicate opening map records')
    for row in mapping:
        key=row['opening_id']; ext=row['exterior_photos']; inside=row['interior_photos']
        for side, refs in [('exterior',ext),('interior',inside)]:
            if set(refs)-{p['id'] for p in photos if p['type']==side and key in p['mapped_features']}:
                raise ValueError(f'{key}: invalid reverse photo mapping')
        pos = row['plan_position']
        if pos['source'] == 'Permit plan':
            citation = Path(pos.get('citation', ''))
            if citation.parent != Path('source/pages') or not (ROOT/citation).is_file():
                raise ValueError(f'{key}: missing permit floor-plan sheet')
        items[key]={'text':f"{row['kind']} at {row['facade']} / {row['room']}; plan evidence: {pos}. Match the same aperture, proportions, position, frame, glass or feature in both images.",
                    'views':ext+inside,'map_block':row['conflict'] or ('Opening lacks sufficient room or two-sided photo evidence' if row['kind']!='feature' and (not ext or not inside or 'candidate' in row['room'] or 'unresolved' in row['room']) else None)}
    files = [p for p in app.rglob('*') if p.is_file() and 'qa' not in p.relative_to(app).parts and p.suffix in {'.js','.json','.html','.css'}]
    files += [ROOT/r['plan_position']['citation'] for r in mapping if r['plan_position']['source']=='Permit plan']
    files += [QA/n for n in ('photo_crosscheck.py','photo_views.py','photo_vision_worker.py')]
    files += [ROOT/n for n in ('CHECKLIST.md','pipeline/photo_index.json','pipeline/photo_map.json','tests/liveoak_acceptance.json')]
    snapshot = {str(p.relative_to(app) if app in p.parents else p.relative_to(ROOT)):digest(p) for p in files}
    return photos,items,snapshot


def witnessed_item(app, report_path, key):
    """Require the current build and every applicable view, never a saved summary flag."""
    if not report_path.is_file():
        return False
    _, items, snapshot = inputs(app)
    try:
        saved = json.loads(report_path.read_text())
        if saved['snapshot'] != snapshot or set(saved['items']) != set(items):
            return False
        views = items[key]['views']
        records = saved['items'][key]['results']
        return bool(views) and not items[key].get('map_block') and all(
            records[p]['status'] == 'PASS' and records[p]['reason'].strip() for p in views)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def verdicts(raw, needed, photo_type):
    match = re.fullmatch(r'\s*(?:```(?:json)?\s*)?(\{.*\})(?:\s*```)?\s*', raw, re.S)
    if not match: raise ValueError('Expected a JSON object')
    result = json.loads(match[1])
    checks = result['checks']
    if set(checks) != needed or result['pose'] not in ('MATCH','MISMATCH','UNCERTAIN'):
        raise ValueError('Missing checklist item or invalid pose in review')
    for v in checks.values():
        if v['status'] not in ('PASS','FAIL','UNVERIFIED') or not isinstance(v['reason'],str) or not v['reason'].strip():
            raise ValueError('Invalid verdict or missing observation')
        # Poor pose may reveal known mismatches, but not reliably prove one.
        if result['pose'] != 'MATCH':
            v['status'] = 'UNVERIFIED'
        if photo_type == 'exterior' and v['status'] == 'PASS' and (type(result.get('score')) is not int or not 8 <= result['score'] <= 10):
            v['status'] = 'UNVERIFIED'
            v['reason'] += ' (exterior match below 8/10 or score missing)'
    return checks


def report(photos, items, snapshot, rows):
    for id_,item in items.items():
        item['results']={p:rows.get(p,{}).get(id_,{'status':'UNVERIFIED','reason':'missing review'}) for p in item['views']}
        item['status'] = aggregate(set(item['views']), {p:v['status'] for p,v in item['results'].items()}) if item['views'] else 'PLAN_ONLY'
        if item.get('map_block') and item['status']!='FAIL': item['status']='UNVERIFIED'
    return {'snapshot':snapshot,'photos':len(photos),'counts':dict(Counter(i['status'] for i in items.values())), 'items':items}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def run(app, output, photos, items):
    from PIL import Image, ImageDraw
    from playwright.sync_api import sync_playwright
    from photo_views import capture
    jobs=[]
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=app)) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page=browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
            page.locator('[data-ready=true]').wait_for()
            for photo in photos:
                id_=photo['id']; spec=photo['pose']
                with Image.open(ROOT/photo['file']) as source:
                    h=580; w=max(360,round(source.width/source.height*h))
                    page.set_viewport_size({'width':w,'height':h})
                    source=source.convert('RGB').resize((w,h))
                page.evaluate("inside => qaFloor(inside ? 'cut' : 'both')",photo['type']=='interior')
                render=Image.open(BytesIO(capture(page,spec['eye'],spec['target'],spec['fov']))).convert('RGB')
                if render.convert('L').getextrema()[1]-render.convert('L').getextrema()[0]<40:
                    print(f'{id_}: blank render',flush=True); continue
                pair=Image.new('RGB',(2*w+8,h+28),'#202020'); d=ImageDraw.Draw(pair)
                d.text((10,7),f'{id_} SOURCE PHOTO',fill='white'); d.text((w+18,7),'DEFAULT EDITOR MODEL',fill='white'); pair.paste(source,(0,28)); pair.paste(render.resize((w,h)),(w+8,28))
                path=output/f'{id_}.jpg';pair.save(path,quality=86)
                checks={k:i['text'] for k,i in items.items() if id_ in i['views']}
                prompt=('Compare the house reference (left) and real model render (right). Ignore loose furniture. '
                        'Return only JSON {"pose":"MATCH|MISMATCH|UNCERTAIN","score":0,"checks":{"ID":{"status":"PASS|FAIL|UNVERIFIED","reason":"specific feature visible in each image, or why not verifiable"}}}. '
                        'Give score as integer 1–10 for the architectural match. Pose MATCH only if architectural landmarks confirm the same angle and room/facade. Never assume the render is correct. '
                        'For each listed ID: PASS only if the aspect visible in this photo agrees, FAIL only for a visible contradiction, UNVERIFIED if hidden/cropped/unclear. Do not infer dimensions from the photo. '
                        f'Photo context: {photo["view"]}. Checklist IDs: {json.dumps(checks)}')
                jobs.append({'id':id_,'pair':str(path),'prompt':prompt})
            browser.close()
    worker=Path.home()/'.hermes/hermes-agent/venv/bin/python'
    result=subprocess.run([str(worker),str(QA/'photo_vision_worker.py')],input=json.dumps(jobs),text=True,capture_output=True,timeout=1050)
    (output/'vision.jsonl').write_text(result.stdout)
    rows={}; types={p['id']:p['type'] for p in photos}
    for line in result.stdout.splitlines():
        try:
            row=json.loads(line); id_=row['id']; needed={k for k,i in items.items() if id_ in i['views']}
            if id_ not in types or id_ in rows or not row['result'].get('success'): continue
            rows[id_]=verdicts(row['result']['analysis'],needed,types[id_])
        except (KeyError,ValueError,TypeError,IndexError): continue
    print(f'Valid visual comparisons: {len(rows)}/{len(photos)} (includes uncertain poses)',flush=True)
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',type=Path,default=ROOT/'app')
    parser.add_argument('--output',type=Path,default=ROOT/'build/crosscheck')
    parser.add_argument('--gate',action='store_true',help='Verify existing evidence, do not call vision')
    a=parser.parse_args(); app=a.app.resolve(); output=a.output.resolve()
    photos,items,snapshot=inputs(app)
    if a.gate:
        if not (output/'report.json').is_file(): raise SystemExit('Photo release gate: no report for this build')
        saved=json.loads((output/'report.json').read_text())
        if saved.get('snapshot')!=snapshot or set(saved.get('items',{}))!=set(items):
            raise SystemExit('Photo release gate: stale/incomplete report')
        blockers=[]
        for k,v in items.items():
            if v.get('map_block'): blockers.append(k); continue
            if not v['views']: continue  # existing owner/plan scene gate handles plan-only rows
            witnessed=saved['items'][k]['results']
            statuses={p:r.get('status') for p,r in witnessed.items() if r.get('reason')}
            if aggregate(set(v['views']),statuses) != 'PASS': blockers.append(k)
        if blockers: raise SystemExit(f'Photo release gate: not all applicable photos passed for {", ".join(blockers)}')
        print('PASS all-photo release gate'); return
    output.mkdir(parents=True,exist_ok=True)
    rows=run(app,output,photos,items)
    if inputs(app)[2]!=snapshot: raise SystemExit('Inputs changed during review; no report written')
    data=report(photos,items,snapshot,rows)
    temp=output/'report.json.tmp'; temp.write_text(json.dumps(data,indent=2)+'\n'); temp.replace(output/'report.json')
    summary=[f'# All-photo cross-check — {len(photos)} source views', '', str(data['counts']), '',
             'PLAN_ONLY rows still require scene checks. UNVERIFIED includes mismatched camera poses and unavailable evidence.', '']
    for k,r in items.items():
        summary += [f"## {k} {r['status']} — {r['text']} ({len(r['views'])} views)", '',
                    *(f"- [{p}]({p}.jpg) **{v['status']}**: {v['reason']}" for p,v in r['results'].items()),'']
    (output/'report.md').write_text('\n'.join(summary));print(data['counts'],flush=True)


if __name__=='__main__':
    main()
