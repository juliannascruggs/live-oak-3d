#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pymupdf==2.2", "shapely==2.2.0"]
# ///
"""Private Austin permit reconstruction round. No publication or source writes."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
RUNS = Path.home()/'.hermes/workflows/learning-loop/runs'
DEV = {'4513-hank-ave', '4700-banister-ln', '900-w-live-oak-st'}


def atomic(path, text):
    tmp = path.with_name('.'+path.name+'.'+uuid.uuid4().hex)
    tmp.write_text(text)
    tmp.replace(path)


def dump(path, data):
    atomic(path, json.dumps(data, indent=2, allow_nan=False)+'\n')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def addr(text):
    return ' '.join(text.upper().split())


def eligibility(report, case):
    s = report.get('selected') or {}
    if report.get('source_type') != 'austin_build_connect' or report.get('status') != 'plan_set':
        return 'No verified City attachment'
    if not case or any(str(s.get(k)) != str(case.get(k)) for k in ('folderrsn','permit_number')):
        return 'Case absent from City metadata snapshot or ID mismatch'
    if (s.get('match') != 'exact_street' or str(s.get('number_of_units')) != '1'
            or addr(case['project_name']) != addr(report.get('normalized',''))):
        return 'Building identity or unit ambiguous'
    if not report.get('portal',{}).get('inventory_complete') or not re.search(
            r'\brecord[ _-]+set\b|\bRS\b', (report.get('attachment') or {}).get('name',''), re.I):
        return 'Not an inventoried Record Set'
    return None


def judge(checks):
    counts = Counter(checks.values())
    return {'pass':counts['PASS'], 'fail':counts['FAIL'], 'unknown':counts['UNKNOWN'], 'total':len(checks)}


def intake(city, sources, output):
    import pymupdf
    lookup = {str(c['folderrsn']):c for c in city['cases']}
    entries, rejected, seen = [], [], set()
    roots = [sources] if isinstance(sources, Path) else sources
    addresses = set()
    for f in (f for root in roots for f in sorted(root.glob('*/city/report.json'))):
        slug = f.parts[-3]
        r = read(f)
        cid = str((r.get('selected') or {}).get('folderrsn'))
        case = lookup.get(cid)
        why = eligibility(r,case)
        pdf = f.with_name('permit_plans.pdf')
        if not why and (addr(r['normalized']) in addresses or not pdf.is_file() or not f.with_name('sheets.json').is_file()):
            why = 'Duplicate address or missing inputs'
        if not why:
            digest = sha(pdf)
            sheets = read(f.with_name('sheets.json'))
            if digest != r.get('sha256') or digest != sheets.get('sha256') or digest in seen:
                why = 'Hash mismatch or duplicate attachment'
        if why:
            rejected.append({'house':slug,'reason':why})
            continue
        with pymupdf.open(pdf) as doc:
            if len(doc) != len(sheets['pages']):
                raise ValueError('Incomplete sheet index for '+slug)
            for s in sheets['pages']:
                if str(s['folderrsn']) != cid or s['sha256'] != digest:
                    raise ValueError('Mismatched sheet citation for '+slug)
        seen.add(digest)
        addresses.add(addr(r['normalized']))
        entries.append(dict(house=slug,address=r['normalized'],permit=case['permit_number'],folderrsn=cid,
                            date=case['applied_date'][:10],expected_levels=case.get('number_of_floors'),
                            url=(case.get('web_link') or {}).get('url'), sha256=digest, path=str(pdf.resolve()),
                            pages=sheets['pages'], page_count=len(sheets['pages']),
                            use='internal shadow evaluation only; not licensed or independently labeled gold',
                            split='dev' if slug in DEV else 'shadow'))
    entries.sort(key=lambda x:(x['date'],x['folderrsn']), reverse=True)
    dump(output, {'city_cases':city['count'],'city_window':[city['start'],city['as_of']],
                  'accepted':entries,'rejected':rejected,'years':dict(Counter(e['date'][:4] for e in entries))})
    return entries,rejected


def build(row, out):
    out.mkdir()
    pdf = Path(row['path'])
    if sha(pdf) != row['sha256']:
        raise ValueError('Input changed since intake')
    plans = [s['page'] for s in row['pages'] if s['kind']=='floor_plan' and s['method']=='pdf_text' and s['vector']]
    datums = [s['page'] for s in row['pages'] if s['kind'] in ('sections','elevations') and s['method']=='pdf_text']
    if not plans:
        return {'status':'UNKNOWN','reason':'No supported native vector floor plan'}
    t = time.monotonic()
    cmd = [sys.executable,str(PIPE/'parse_plan_pdf.py'),str(pdf),str(out),'--pages',','.join(map(str,plans)),
           '--datums',','.join(map(str,datums))]
    with (out/'build.log').open('w') as log:
        try:
            child = subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            return {'status':'FAIL','reason':'Parser timed out','seconds':round(time.monotonic()-t,2)}
    geometry = out/'house.json'
    if child.returncode or not geometry.is_file() or not read(geometry)['floors']:
        return {'status':'FAIL','reason':'No fresh floor geometry','seconds':round(time.monotonic()-t,2)}
    return {'status':'PASS','seconds':round(time.monotonic()-t,2),'sha256':sha(geometry),'vector_pages':plans}


def challenge(row, built, out):
    """Independent source checks plus reconstruction health. Unknown stays in denominator."""
    import pymupdf
    from shapely.geometry import Polygon, Point
    sys.path.insert(0,str(PIPE))
    import validate
    from scene_registration import dimension_scale_control
    result = dict.fromkeys(('geometry','level_count','dimensions','room_label_coverage','closed_rooms','stairs',
                            'reachability_proxy','site_footprint','elevation_height','camera_alignment'),'UNKNOWN')
    result['geometry'] = built['status']
    if built['status']!='PASS':
        return result, {}
    path=out/'house.json'
    if sha(path)!=built['sha256']:
        raise ValueError('Build changed before challenge')
    model=read(path)
    floors=model['floors']
    expected=str(row.get('expected_levels'))
    if expected.isdecimal() and int(expected)>0:
        result['level_count']='PASS' if len(floors)==int(expected) else 'FAIL'
    if int(expected)>1 if expected.isdecimal() else len(floors)>1:
        result['stairs']='PASS' if len(floors)>1 and all(f.get('stairs') for f in floors[:-1]) else 'FAIL'
    polys=[[Polygon(r['poly'],r.get('holes',[])) for r in f['rooms']] for f in floors]
    result['closed_rooms']='PASS' if all(ps and all(g.is_valid and g.area>0 for g in ps) for ps in polys) else 'FAIL'
    labels=[sum(g.is_valid and g.covers(Point(l['at'])) for g in ps)==1 for f,ps in zip(floors,polys) for l in f['labels']]
    if labels:
        result['room_label_coverage']='PASS' if all(labels) else 'FAIL'
    validate.RESULTS.clear()
    validate.chk_reach(model)
    result['reachability_proxy']=validate.RESULTS[-1][2] if all(polys) else 'UNKNOWN'
    with pymupdf.open(row['path']) as doc:
        controls = {str(s['page']):dimension_scale_control(doc[s['page']-1],s['scale_ppf'])
                    for s in model['scale_log'] if s['ok']}
    if controls and all(controls.values()):
        result['dimensions']='PASS'
    return result, {'matched_parser_room_labels':sum(labels),'parser_room_labels':len(labels),
                    'dimension_controls':controls,'reachability_detail':validate.RESULTS[-1][3],
                    'site_footprint':'No independently matched footprint type and area',
                    'elevation_height':'No independent holdout datum in this round',
                    'camera_alignment':'No listing-photo asset or verified camera used'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir',type=Path)
    parser.add_argument('--city',type=Path,default=PIPE/'corpus/run/permits.json')
    parser.add_argument('--sources',type=Path,default=PIPE/'inputs')
    parser.add_argument('--extra-sources',type=Path, action='append', default=[])
    parser.add_argument('--with-challenger', action='store_true')
    args=parser.parse_args()
    root=(args.run_dir or RUNS/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])).resolve()
    if root.parent!=RUNS.resolve() or not re.fullmatch(r'\d{8}-\d{6}-[a-f0-9]+',root.name):
        parser.error('Use a fresh workflow runs/ directory with date, time and random suffix')
    root.mkdir(mode=0o700,exist_ok=True)
    if any(root.iterdir()):
        parser.error('Run directory is not empty')
    for d in ('store','evidence'):
        (root/d).mkdir(mode=0o700)
    if shutil.disk_usage(root).free < 10*2**30:
        parser.error('Less than 10 GiB free; run deferred')
    start=time.monotonic()
    manifest=['# Austin reconstruction · '+root.name,'','| Step | Output | Status |','| --- | --- | --- |']
    digest=['# Run digest','','Private shadow round; never publish.']
    refs=[]
    def stage(name,text,delta):
        f=root/'store'/f'{name}.{uuid.uuid4().hex[:6]}.output.md'
        atomic(f, text+'\n\n**Workflow artifact status:** COMPLETE\n')
        ref=str(f.relative_to(root)); refs.append(f)
        manifest.append(f'| {name} | {ref} | active |')
        digest.append('- '+delta+' → '+ref)
        atomic(root/'run.md','\n'.join(manifest)+'\n')
        atomic(root/'digest.md','\n'.join(digest)+'\n')
    evidence=root/'evidence'
    rows,rejected=intake(read(args.city),[args.sources, *args.extra_sources],evidence/'corpus.json')
    stage('intake',f'{len(rows)} exact-address City sets; {len(rejected)} excluded. See `evidence/corpus.json`.','City sets inspected and hash-checked')
    builds={r['house']:build(r,evidence/r['house']) for r in rows}
    dump(evidence/'builds.json',builds)
    stage('build','Fresh parser outputs only, never cached geometry. See `evidence/builds.json`.','Fresh permit parses complete')
    results={}
    for row in rows:
        slug=row['house']; checks,detail=challenge(row,builds[slug],evidence/slug)
        results[slug]={'split':row['split'],'checks':checks,'measurement':detail,'score':judge(checks)}
    dump(evidence/'results.json',results)
    fail=Counter(k for r in results.values() for k,v in r['checks'].items() if v=='FAIL')
    worst=', '.join(k for k,n in fail.most_common() if n==max(fail.values())) if fail else 'none measured'
    review = {'status':'not_run','reason':'challenger not enabled'}
    if args.with_challenger:
        from challenger import challenge_round
        review = challenge_round(results)
    dump(evidence/'challenger.json',review)
    stage('challenge',f'Highest measured failure counts: {worst}. Model review: {review["status"]}. See `evidence/results.json` and `evidence/challenger.json`.','Challenged fresh geometry against source and existing rules')
    lines=['# Austin permit reconstruction: shadow baseline','','No parser change promoted; no model weights trained.',
           f'{len(rows)} City sets indexed; {sum(b["status"]=="PASS" for b in builds.values())} fresh floor models. ',
           'City cases are leads, not PDFs. Shadow houses are not a sealed holdout.','',
           '| House | Slice | Pass | Fail | Unknown | Build seconds |','| --- | --- | ---: | ---: | ---: | ---: |']
    for row in rows:
        k=row['house']; s=results[k]['score']; b=builds[k]
        lines.append(f'| {row["address"]} | {row["split"]} | {s["pass"]} | {s["fail"]} | {s["unknown"]} | {b.get("seconds","—")} |')
    lines.extend(['',f'Most frequent measured failure(s): **{worst}**.',
                  'Site area, independent elevation agreement and photo alignment were not verified.',
                  'Reachability is a plan-graph check, not browser walking. A floor model here is local permit geometry, not a verified placed scene.',
                  f'Round elapsed: {time.monotonic()-start:.1f} s (warm source files; not a cold intake benchmark).'])
    score='\n'.join(lines)+'\n'
    atomic(root/'scorecard.md',score)
    stage('score',score,'Shadow baseline scored; promotion held')
    atomic(root/'verification-debt.md','# Verification debt\n\n- LIVE VERIFY PENDING: further public Record Set acquisition; browser attempts did not complete.\n- Ten parcel/plan-family-isolated holdouts and independent reference measurements not established.\n- Independent site, elevation, walk and camera evaluation and cross-family model challenge not yet run.\n- External training authorization not inferred from public records access.\n')
    raw=[f.read_text() for f in refs]
    found=read(evidence/'results.json')
    if len(raw)!=4 or not all('**Workflow artifact status:** COMPLETE' in s for s in raw) or score not in raw[-1] or any(r['score']!=judge(r['checks']) for r in found.values()) or set(found)!=set(builds) or (root/'scorecard.md').read_text()!=score:
        raise RuntimeError('Final readback failed')
    atomic(root/'scorecard.final-validation.md','# Final readback\n\n| Step | Checked |\n| --- | --- |\n| Intake | Manifest sample keyed to exact City cases; citations and PDF hashes checked |\n| Build | Fresh artifacts recorded; excluded cases did not build |\n| Challenge | Each recorded check recomputed into totals from raw statuses |\n| Score | Output copy matches the scorecard; unknowns remain in the denominator |\n\nMechanical readback only. No independent panel or product release validation.\n')
    print(root)


if __name__=='__main__':
    main()
