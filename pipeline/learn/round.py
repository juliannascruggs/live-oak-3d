#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pymupdf==2.2", "shapely==2.2.0", "opencv-python-headless==5.1.0.95"]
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
RUNS = Path(os.environ.get('HERMES_HOME') or Path.home()/'.hermes')/'workflows/learning-loop/runs'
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


def build(row, out, paired=False, partial_raster=False):
    out.mkdir()
    pdf = Path(row['path'])
    if sha(pdf) != row['sha256']:
        raise ValueError('Input changed since intake')
    plans = [s['page'] for s in row['pages'] if s['kind']=='floor_plan' and s['method']=='pdf_text' and s['vector']]
    datums = [s['page'] for s in row['pages'] if s['kind'] in ('sections','elevations') and s['method']=='pdf_text']
    raster_pages = [s for s in row['pages'] if s['kind']=='floor_plan' and s['page'] not in plans]
    t = time.monotonic()
    raster = []
    if raster_pages:
        import pymupdf
        sys.path.insert(0, str(PIPE))
        from raster import extract
        from outlined_reader import extract as extract_outlined
        from scan_answer_key import native_ocr
        from tempfile import TemporaryDirectory
        with pymupdf.open(pdf) as doc, TemporaryDirectory() as temp:
            scratch=Path(temp)
            outlined_native=None
            for sheet in raster_pages:
                if time.monotonic()-t > 90:
                    raster.append(dict(page=sheet['page'], status='UNKNOWN', reason='Per-house raster budget'))
                    continue
                page=doc[sheet['page']-1]
                outlined=None
                if sheet.get('method')=='ocr' and not page.get_image_info():
                    if outlined_native is None:
                        outlined_native=native_ocr(scratch) or False
                    try:
                        outlined=extract_outlined(page,sheet,out,outlined_native or None,scratch)
                    except (OSError, subprocess.SubprocessError) as exc:
                        outlined=dict(page=sheet['page'],status='UNKNOWN',source_geometry='outlined-vector',
                                      reason=type(exc).__name__)
                raster.append(outlined if outlined is not None else extract(page,sheet,out,paired=paired))
    measured = [read(out/s['metric_floor']) for s in raster if s.get('metric_floor')]
    partials = [read(out/s['partial_floor']) for s in raster if s.get('partial_floor')] if partial_raster else []
    if not plans and (measured or partials):
        # Local floor frames only. Never estimate story elevations or registration here.
        geometry = out/'house.json'
        dump(geometry, dict(source=pdf.name, source_sha256=row['sha256'], units_per_ft=12,
                            floors=sorted(measured+partials, key=lambda f:f['raster_page']),
                            carport=None, answer_key=[], scale_log=[], raster_local_only=True))
        return dict(status='PASS' if len(measured)==len(raster_pages) else 'PARTIAL',
                    seconds=round(time.monotonic()-t,2), sha256=sha(geometry), raster=raster)
    if not plans:
        return {'status':'UNKNOWN','reason':'No verified metric reconstruction from raster',
                'seconds':round(time.monotonic()-t,2),'raster':raster}
    extra = {'raster':raster} if raster else {}
    t = time.monotonic()
    cmd = [sys.executable,str(PIPE/'parse_plan_pdf.py'),str(pdf),str(out),'--pages',','.join(map(str,plans)),
           '--datums',','.join(map(str,datums))]
    with (out/'build.log').open('w') as log:
        try:
            child = subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            return extra | {'status':'FAIL','reason':'Parser timed out','seconds':round(time.monotonic()-t,2)}
    geometry = out/'house.json'
    if child.returncode or not geometry.is_file() or not read(geometry)['floors']:
        return extra | {'status':'FAIL','reason':'No fresh floor geometry','seconds':round(time.monotonic()-t,2)}
    return extra | {'status':'PASS','seconds':round(time.monotonic()-t,2),'sha256':sha(geometry),'vector_pages':plans}


def challenge(row, built, out):
    """Independent source checks plus reconstruction health. Unknown stays in denominator."""
    import pymupdf
    from shapely.geometry import Polygon, Point
    sys.path.insert(0,str(PIPE))
    import validate
    from scene_registration import dimension_scale_control
    result = dict.fromkeys(('geometry','level_count','dimensions','room_label_coverage','closed_rooms','stairs',
                            'reachability_proxy','site_footprint','elevation_height','camera_alignment'),'UNKNOWN')
    result['geometry'] = 'UNKNOWN' if built['status']=='PARTIAL' else built['status']
    raster = built.get('raster', [])
    detail = {'raster': raster} if raster else {}
    # Separate raster evidence checks from the legacy geometry benchmark.
    detail['raster_evidence_checks'] = {str(s['page']): {
        'label_read': 'PASS' if s['status']=='READ' else 'UNKNOWN',
        'label_ink_association': ('PASS' if any(l['candidate_cell'] is not None for l in s.get('labels', []))
                                  else 'FAIL' if s['status']=='READ' else 'UNKNOWN'),
        'metric_scale': 'PASS' if s.get('scale_verified') else 'UNKNOWN',
    } for s in raster}
    if built['status'] not in {'PASS','PARTIAL'}:
        return result, detail
    path=out/'house.json'
    if sha(path)!=built['sha256']:
        raise ValueError('Build changed before challenge')
    model=read(path)
    if row.get('reference') or built.get('reference') or model.get('reference') or model.get('reviewed_scan'):
        return dict.fromkeys(result, 'UNKNOWN'), {'automatic_eligible': False,
            'provenance': 'reference (hand-traced)'}
    floors=model['floors']
    if model.get('raster_local_only'):
        expected_pages = [s['page'] for s in row['pages'] if s['kind']=='floor_plan']
        closed_pages = [f['raster_page'] for f in floors if f['outline'] and f['rooms']]
        complete = sorted(expected_pages)==sorted(closed_pages)
        dimensions = sorted(expected_pages)==sorted(s['page'] for s in raster if s.get('scale_verified'))
        measured = [Polygon(r['poly'],r.get('holes',[])) for f in floors for r in f['rooms']]
        result['geometry'] = 'PASS' if complete else 'UNKNOWN'
        result['dimensions'] = 'PASS' if complete and dimensions else 'UNKNOWN'
        result['closed_rooms'] = ('PASS' if all(g.is_valid and g.area>0 for g in measured) else 'FAIL') if measured else 'UNKNOWN'
        levels = {f['level'] for f in floors}
        if complete and str(row.get('expected_levels')).isdecimal() and all(s.get('level') for s in raster):
            result['level_count'] = 'PASS' if len(levels)==len(floors)==int(row['expected_levels']) else 'FAIL'
        return result, detail | {'raster_walls':sum(len(f['walls']) for f in floors),
                                 'raster_rooms':len(measured), 'all_floor_sheets_measured':complete}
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
    from room_audit import audit_labels
    indoor_verdict, room_audit = audit_labels(floors)
    room_audit['indoor_diagnostic'] = indoor_verdict
    if room_audit['legacy_matched'] != sum(labels):
        raise RuntimeError('Audit disagrees with legacy label predicate')
    validate.RESULTS.clear()
    validate.chk_reach(model)
    reach = validate.RESULTS[-1]
    result['reachability_proxy']=reach[2] if all(polys) else 'UNKNOWN'
    # An ID bijection must leave the graph result unchanged. Also check wall
    # references separately; a mismatched wall key would drop a real opening.
    renamed = json.loads(json.dumps(model))
    for fl in renamed['floors']:
        for i, room in enumerate(fl['rooms']):
            room['id'] = f'audit-{i}'
    validate.RESULTS.clear()
    validate.chk_reach(renamed)
    reach_audit = dict(verdict=reach[2], invariant_under_room_id_rename=(reach[2]==validate.RESULTS[-1][2]),
        room_count=sum(len(f['rooms']) for f in floors),
        duplicate_room_ids=sum(len(f['rooms'])-len({r['id'] for r in f['rooms']}) for f in floors),
        dangling_opening_wall_refs=sum(o['wall'] not in {w['id'] for w in f['walls']} for f in floors for o in f['openings']))
    with pymupdf.open(row['path']) as doc:
        controls = {str(s['page']):dimension_scale_control(doc[s['page']-1],s['scale_ppf'])
                    for s in model['scale_log'] if s['ok']}
    if controls and all(controls.values()):
        result['dimensions']='PASS'
    return result, detail | {'matched_parser_room_labels':sum(labels),'parser_room_labels':len(labels),
                    'room_label_audit':room_audit, 'reach_audit':reach_audit,
                    'dimension_controls':controls,'reachability_detail':reach[3],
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
    parser.add_argument('--scheduled', action='store_true', help='Ingest collector output and perform bounded acquisition/review')
    parser.add_argument('--self-fix', action='store_true', help='Try one bounded fix; requires a sealed split')
    args=parser.parse_args()
    os.environ['PATH'] = '/opt/homebrew/bin:'+os.environ.get('PATH','/usr/bin:/bin')
    os.umask(0o077)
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
    bulk = PIPE/'corpus/data'
    acquisition = {'status':'disabled'}
    if args.scheduled:
        from acquire import acquire
        acquisition = acquire(PIPE, args.city.resolve(), bulk, evidence/'acquisition.log')
    dump(evidence/'acquisition.json', acquisition)
    rows,rejected=intake(read(args.city),list(dict.fromkeys([args.sources, *([bulk] if args.scheduled else []), *args.extra_sources])),evidence/'corpus.json')
    roster = RUNS.parent/'austin-reviewed-split.json'
    split_status = 'No reviewed, never-exposed parcel/plan-family roster; shadow only'
    sealed = None
    if roster.is_file():
        from split import seal_assignments
        try:
            sealed = seal_assignments(rows, read(roster))
        except ValueError as exc:
            # An incomplete/stale roster must not leak potentially reserved houses.
            for row in rows:
                row['split'] = 'unreviewed'
            split_status = 'Roster rejected; challenger excludes unreviewed cases: '+str(exc)
        else:
            dump(evidence/'split.json', sealed)
            for row, assignment in zip(sorted(rows, key=lambda r:r['house']), sealed['assignments'], strict=True):
                row['split'] = assignment['split']
            split_status = 'Reviewed split sealed for this corpus; independent gold still pending'
        updated = read(evidence/'corpus.json')
        updated['accepted'] = rows
        dump(evidence/'corpus.json', updated)
    stage('intake',f'{len(rows)} exact-address City sets; {len(rejected)} excluded. Acquisition: {acquisition["status"]}. See `evidence/corpus.json`.','City sets inspected and hash-checked')
    builds={}
    for row in rows:
        slug = row['house']
        if args.scheduled and time.monotonic()-start > 650:
            builds[slug] = {'status':'UNKNOWN','reason':'Round time budget; not built'}
        else:
            builds[slug] = build(row,evidence/slug)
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
    if args.with_challenger or args.scheduled or args.self_fix:
        from challenger import challenge_round
        review = challenge_round(results)
    dump(evidence/'challenger.json',review)
    stage('challenge',f'Highest measured failure counts: {worst}. Model review: {review["status"]}. See `evidence/results.json` and `evidence/challenger.json`.','Challenged fresh geometry against source and existing rules')
    from self_fix import experiment
    fix = experiment(rows, builds, results, evidence, args.self_fix, sealed, review,
                     build, challenge, read, dump, time.monotonic()+max(0, 790-(time.monotonic()-start)))
    dump(evidence/'self-fix.json',fix)
    stage('self-fix', f'{fix["status"]}: {fix["reason"]}. See `evidence/self-fix.json`.',
          'Self-fix decision recorded; no production changes')
    reference_count = sum(r['measurement'].get('automatic_eligible') is False for r in results.values())
    automatic_count = sum(b['status']=='PASS' and results[k]['measurement'].get('automatic_eligible', True)
                          for k,b in builds.items())
    lines=['# Austin permit reconstruction: shadow baseline','','No parser change promoted; no model weights trained.',
           f'{len(rows)} City sets indexed; {automatic_count} fresh automatic floor models. ',
           f'{reference_count} reference (hand-traced) artifacts excluded from automatic success.',
           'City cases are leads, not PDFs. Shadow houses are not a sealed holdout.','',
           '| House | Slice | Pass | Fail | Unknown | Build seconds |','| --- | --- | ---: | ---: | ---: | ---: |']
    for row in rows:
        k=row['house']; s=results[k]['score']; b=builds[k]
        lines.append(f'| {row["address"]} | {row["split"]} | {s["pass"]} | {s["fail"]} | {s["unknown"]} | {b.get("seconds","—")} |')
    scans = [scan for b in builds.values() for scan in b.get('raster', [])]
    label_rows = [l for r in results.values() for l in r['measurement'].get('room_label_audit', {}).get('labels', [])]
    misses = [l for l in label_rows if l['polygon_hits'] != 1]
    lines.extend(['',f'Most frequent measured failure(s): **{worst}**.',
                  f'Raster: {sum(s["status"]=="READ" for s in scans)}/{len(scans)} sheets yielded label evidence; '
                  f'{sum(len(s.get("labels", [])) for s in scans)} OCR label candidates; '
                  f'{sum(bool(s.get("scale_verified")) for s in scans)} scales verified; '
                  f'{sum(bool(s.get("metric_floor")) for s in scans)} local metric floor sheets.',
                  f'Self-fix: **{fix["status"]}** — {fix["reason"]}.',
                  f'Legacy label misses: {len(misses)}; {sum(l["kind"]=="outdoor_scope" for l in misses)} are explicitly outdoor labels. '
                  'This diagnostic does not change scores.',
                  f'Claude review: {review["status"]} ({review.get("effective_model") or review.get("reason", "unknown model")}).',
                  'Site area, independent elevation agreement and photo alignment were not verified.',
                  'Reachability is a plan-graph check, not browser walking. A floor model here is local permit geometry, not a verified placed scene.',
                  f'Round elapsed: {time.monotonic()-start:.1f} s (warm source files; not a cold intake benchmark).'])
    score='\n'.join(lines)+'\n'
    atomic(root/'scorecard.md',score)
    stage('score',score,'Shadow baseline scored; promotion held')
    atomic(root/'verification-debt.md', '# Verification debt\n\n'
           f'- Acquisition: {acquisition["status"]}; see the intake receipt and collector ledger.\n'
           f'- {split_status}.\n'
           '- Uncorroborated raster scales and unsupported geometry remain unknown. Independent room recall, site, elevation, browser walk and camera evaluation were not established by the Austin score.\n'
           f'- Claude review: {review["status"]}; advisory only.\n'
           '- External training authorization not inferred from public records access.\n')
    raw=[f.read_text() for f in refs]
    found=read(evidence/'results.json')
    if len(raw)!=5 or read(evidence/'self-fix.json') != fix or not all('**Workflow artifact status:** COMPLETE' in s for s in raw) or score not in raw[-1] or any(r['score']!=judge(r['checks']) for r in found.values()) or set(found)!=set(builds) or (root/'scorecard.md').read_text()!=score:
        raise RuntimeError('Final readback failed')
    atomic(root/'scorecard.final-validation.md','# Final readback\n\n| Step | Checked |\n| --- | --- |\n| Intake | Manifest sample keyed to exact City cases; citations and PDF hashes checked |\n| Build | Fresh artifacts recorded; excluded cases did not build |\n| Challenge | Each recorded check recomputed into totals from raw statuses |\n| Self-fix | Decision matches the saved evidence receipt |\n| Score | Output copy matches the scorecard; unknowns remain in the denominator |\n\nMechanical readback only. No independent panel or product release validation.\n')
    if args.scheduled:
        # Counts only: no private plan, address, or free-form provider output in Git.
        with (HERE/'REPORT.md').open('a') as log:
            log.write(f'\n- `{root.name}`: {len(rows)} verified City sets, '
                      f'{automatic_count} fresh automatic floor models, {reference_count} references excluded; '
                      f'{sum(s["status"]=="READ" for s in scans)}/{len(scans)} raster sheets read; '
                      f'acquisition {acquisition["status"]}; Claude review {review["status"]}; '
                      f'{len(misses)} legacy label misses; no promotion.\n')
    print(root)


if __name__=='__main__':
    main()
