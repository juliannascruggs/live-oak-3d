#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pymupdf==2.2", "shapely==2.2.0", "opencv-python-headless==5.1.0.95", "playwright==1.66.0", "pillow==13.0.0"]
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
    if report.get('source_type') != 'austin_build_connect' or report.get('status') not in ('plan_set','unverified_sheets'):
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
                            pages=sheets['pages'], page_count=len(sheets['pages']), intake_status=r['status'],
                            use='internal shadow evaluation only; not licensed or independently labeled gold',
                            split='dev' if slug in DEV else 'shadow'))
    entries.sort(key=lambda x:(x['date'],x['folderrsn']), reverse=True)
    dump(output, {'city_cases':city['count'],'city_window':[city['start'],city['as_of']],
                  'accepted':entries,'rejected':rejected,'years':dict(Counter(e['date'][:4] for e in entries))})
    return entries,rejected


def build(row, out, paired=False, partial_raster=False, deadline=float("inf")):
    out.mkdir()
    pdf = Path(row['path'])
    if sha(pdf) != row['sha256']:
        raise ValueError('Input changed since intake')
    plans = [s['page'] for s in row['pages'] if s['kind']=='floor_plan' and s['method']=='pdf_text' and s['vector']]
    datums = [s['page'] for s in row['pages'] if s['kind'] in ('sections','elevations') and s['method']=='pdf_text']
    raster_pages = [s for s in row['pages'] if s['kind']=='floor_plan' and s['page'] not in plans]
    t = time.monotonic()
    raster = []
    discovery = []
    if len(plans)>1:
        import pymupdf
        from native_discovery import architectural_pages
        with pymupdf.open(pdf) as doc:
            selected = architectural_pages(doc, [s for s in row['pages'] if s['page'] in plans])
        if selected != plans:
            dump(out/'architectural-pages.json', dict(selected=selected, excluded=sorted(set(plans)-set(selected))))
            plans = selected
    if any(s.get('method')=='ocr' for s in raster_pages) and str(row.get('expected_levels'))=='2':
        import pymupdf
        sys.path.insert(0,str(PIPE))
        from native_discovery import discover_dimensioned_pair
        with pymupdf.open(pdf) as doc:
            pair = discover_dimensioned_pair(doc, raster_pages)
        if pair:
            dump(out/'dimensioned-pair.json', dict(selected=pair, superseded=[*plans,*(s['page'] for s in raster_pages)]))
            plans, raster_pages = pair, []
    if not plans and not raster_pages and row.get('intake_status') == 'unverified_sheets':
        import pymupdf
        sys.path.insert(0, str(PIPE))
        from native_discovery import discover_native
        with pymupdf.open(pdf) as doc:
            native, native_audit = discover_native(doc)
        dump(out/'native-discovery.json', native_audit)
        if native:
            plans = [s['page'] for s in native]
    if raster_pages or (not plans and row.get('intake_status') == 'unverified_sheets'):
        import pymupdf
        sys.path.insert(0, str(PIPE))
        from raster import extract
        from outlined_reader import extract as extract_outlined
        from scan_answer_key import discover, metric_floor, native_ocr, scan_model, scan_page
        from raster_plan import confirm_scan_resize
        from tempfile import TemporaryDirectory
        with pymupdf.open(pdf) as doc, TemporaryDirectory() as temp:
            scratch=Path(temp)
            local_deadline = min(deadline,t+145)
            outlined_native=None
            if row.get('intake_status')=='unverified_sheets':
                # The PDF identity was verified at intake; the collector did not certify any floor.
                outlined_native=native_ocr(scratch) or False
                found,discovery=discover(doc,outlined_native or None,scratch,deadline=min(local_deadline,t+75))
                dump(out/'scan-discovery.json',discovery)
                indexed={s['page']:s for s in row['pages']}
                for sheet in found:
                    if sheet['page'] not in {*plans,*(s['page'] for s in raster_pages)}:
                        raster_pages.append(indexed[sheet['page']] | sheet | {'kind':'floor_plan'})
            scans=[]
            for sheet in raster_pages:
                if time.monotonic()>local_deadline:
                    raster.append(dict(page=sheet['page'], status='UNKNOWN', reason='Per-house raster budget'))
                    continue
                page=doc[sheet['page']-1]
                if scan_page(page):
                    if outlined_native is None:
                        outlined_native=native_ocr(scratch) or False
                    try:
                        model,meta=scan_model(page,sheet,out,outlined_native or None,scratch)
                    except (OSError, subprocess.SubprocessError) as exc:
                        raster.append(dict(page=sheet['page'],level=sheet.get('level'),status='UNKNOWN',
                                           source_geometry='scan',reason=type(exc).__name__))
                        continue
                    name=f'page-{sheet["page"]}-pixel-model.json'
                    dump(out/name,model)
                    meta=sheet | meta | dict(pixel_model=name,source_geometry='scan',
                        labels=[l | {'candidate_cell':next((i for i,c in enumerate(model['cells']) if l['text'] in c['labels']),None)}
                                for l in model['labels']])
                    raster.append(meta)
                    scans.append((model,meta))
                    continue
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
            levels=[s.get('level') for _,s in scans]
            if levels and None not in levels and len(set(levels))==len(scans):
                for (_,meta),scale in zip(scans,confirm_scan_resize([s['scale_control'] for _,s in scans])):
                    if scale.get('resize_ratio'):
                        scale['floor_frame_px_per_ft']=scale['px_per_ft']*meta['zoom']/scale['measurement_zoom']
                        meta.update(scale_control=scale,scale_verified=True)
            for model,meta in scans:
                meta.update(closed_proposal=bool(model['outline'] and model['cells']),
                            room_candidates=len(model['cells']),metric_floor=None)
                floor=metric_floor(model,meta)
                if floor and floor['walls'] and any(c['labels'] for c in floor['rooms']):
                    meta['metric_floor']=f'page-{meta["page"]}-metric.json'
                    dump(out/meta['metric_floor'],floor)
                else:
                    # Keep the existing OCR overlay and partial-wall diagnostics.
                    if time.monotonic()>=local_deadline:
                        continue
                    legacy=extract(doc[meta['page']-1],meta,out,paired=paired)
                    for key in ('overlay','wall_candidate_count','wall_candidates','partial_floor'):
                        meta[key]=legacy.get(key)
                    if legacy.get('labels'):
                        meta.update(labels=legacy['labels'],status=legacy['status'])
    measured = [read(out/s['metric_floor']) for s in raster if s.get('metric_floor')]
    partials = [read(out/s['partial_floor']) for s in raster if s.get('partial_floor')] if partial_raster else []
    if not plans and (measured or partials):
        # Local floor frames only. Never estimate story elevations or registration here.
        geometry = out/'house.json'
        dump(geometry, dict(source=pdf.name, source_sha256=row['sha256'], units_per_ft=12,
                            floors=sorted(measured+partials, key=lambda f:f['raster_page']),
                            carport=None, answer_key=[], scale_log=[], raster_local_only=True))
        return dict(status='PASS' if raster_complete(row, raster) else 'PARTIAL',
                    seconds=round(time.monotonic()-t,2), sha256=sha(geometry), raster=raster)
    if not plans:
        return {'status':'UNKNOWN','reason':'No verified metric reconstruction from raster',
                'discovery_attempted':row.get('intake_status')=='unverified_sheets',
                'seconds':round(time.monotonic()-t,2),'raster':raster}
    extra = {'raster':raster} if raster else {}
    t = time.monotonic()
    cmd = [sys.executable,str(HERE/'native_scale_build.py'),str(pdf),str(out),'--pages',','.join(map(str,plans)),
           '--datums',','.join(map(str,datums))]
    with (out/'build.log').open('w') as log:
        try:
            child = subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=max(1,min(180,deadline-time.monotonic())))
        except subprocess.TimeoutExpired:
            return extra | {'status':'FAIL','reason':'Parser timed out','seconds':round(time.monotonic()-t,2)}
    geometry = out/'house.json'
    if child.returncode or not geometry.is_file() or not read(geometry)['floors']:
        return extra | {'status':'FAIL','reason':'No fresh floor geometry','seconds':round(time.monotonic()-t,2)}
    import pymupdf
    artwork = []
    with pymupdf.open(pdf) as doc:
        for p in sorted(plans):
            # Native paths exclude searchable address text. Restrict to the
            # selected sheets, not the cover or other repeated PDF contents.
            digest = hashlib.sha256()
            for drawing in doc[p-1].get_cdrawings():
                digest.update(repr(drawing['items']).encode())
                digest.update(b'\n')
            artwork.append(digest.hexdigest())
    return extra | {'status':'PASS','seconds':round(time.monotonic()-t,2),'sha256':sha(geometry),
                    'vector_pages':plans, 'artwork':artwork}


def raster_complete(row, sheets):
    expected = {s['page'] for s in row['pages'] if s['kind']=='floor_plan'}
    measured = [s for s in sheets if s.get('metric_floor') and s.get('scale_verified')]
    if not sheets or len(sheets)!=len(measured) or not expected<={s['page'] for s in measured}:
        return False
    levels = [s.get('level') for s in measured]
    count = str(row.get('expected_levels'))
    if count.isdecimal() and int(count)>0:
        return sorted(s for s in levels if isinstance(s,int)) == list(range(1,int(count)+1))
    return bool(expected) and len(set(levels))==len(levels) and None not in levels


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
        complete = raster_complete(row,raster) and all(f['outline'] and f['rooms'] for f in floors)
        dimensions = complete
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
    scale_receipt = out/'native-scale.json'
    native_scale = read(scale_receipt) if scale_receipt.is_file() else {}
    with pymupdf.open(row['path']) as doc:
        controls = {}
        for s in model['scale_log']:
            key = str(s['page'])
            if not s['ok']:
                continue
            if s.get('viewport_pt'):
                key += f":{s['level']}"
            evidence = native_scale.get(key, {})
            if evidence.get('status') == 'PASS' and evidence['pt_per_ft'] == s['scale_ppf']:
                controls[key] = evidence['controls']
            elif s.get('viewport_pt'):
                controls[key] = None  # Another floor's dimensions cannot verify this viewport.
            else:
                controls[key] = dimension_scale_control(doc[s['page']-1],s['scale_ppf'])
    if controls and all(controls.values()):
        result['dimensions']='PASS'
    return result, detail | {'matched_parser_room_labels':sum(labels),'parser_room_labels':len(labels),
                    'room_label_audit':room_audit, 'reach_audit':reach_audit,
                    'dimension_controls':controls,'reachability_detail':reach[3],
                    'site_footprint':'No independently matched footprint type and area',
                    'elevation_height':'No independent holdout datum in this round',
                    'camera_alignment':'No listing-photo asset or verified camera used'}


def unique_local_sets(results):
    groups={}
    for k,v in results.items():
        detail=v['measurement']
        if not detail.get('all_floor_sheets_measured') or detail.get('automatic_eligible') is False:
            continue
        sheets=sorted(detail['raster'],key=lambda s:s['level'])
        keys=tuple(s.get('artwork_sha256') for s in sheets)
        groups.setdefault(keys if all(keys) else (k,),[]).append(k)
    return list(groups.values())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir',type=Path)
    parser.add_argument('--city',type=Path,default=PIPE/'corpus/run/permits.json')
    parser.add_argument('--sources',type=Path,default=PIPE/'inputs')
    parser.add_argument('--extra-sources',type=Path, action='append', default=[])
    parser.add_argument('--with-challenger', action='store_true')
    parser.add_argument('--baseline-run', type=Path, help='Compare against a finished private Austin run on identical City PDFs')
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
    if args.scheduled:
        # Work the least recently attempted records first so the tail is not
        # permanently starved by the bounded tick. Only completed runs count.
        progress_file=RUNS.parent/'austin-build-progress.json'
        progress=read(progress_file) if progress_file.is_file() else {}
        def priority(row):
            gid=row['sha256']
            nonvector=row.get('intake_status')=='unverified_sheets' or any(
                s['kind']=='floor_plan' and not (s['method']=='pdf_text' and s['vector']) for s in row['pages'])
            return (progress.get(gid,''), not nonvector)
        build_rows=sorted(rows,key=priority)
    else:
        build_rows=rows
    build_deadline=start+655 if args.scheduled else float('inf')
    for row in build_rows:
        slug = row['house']
        if time.monotonic()>=build_deadline-10:
            builds[slug] = {'status':'UNKNOWN','reason':'Round time budget; not built','deferred':True}
        else:
            builds[slug] = build(row,evidence/slug,deadline=build_deadline)
    dump(evidence/'builds.json',builds)
    stage('build','Fresh parser outputs only, never cached geometry. See `evidence/builds.json`.','Fresh permit parses complete')
    results={}
    from local_walk import WHOLE_HOUSE_TIMEOUT, walk_preview, walk_sheet
    walk_deadline=start+775 if args.scheduled else float('inf')
    for row in build_rows:
        slug=row['house']; checks,detail=challenge(row,builds[slug],evidence/slug)
        out=evidence/slug
        for sheet in detail.get('raster',[]):
            name=sheet.get('metric_floor')
            key=str(sheet['page'])
            detail['raster_evidence_checks'][key]['browser_floor_walk'] = (
                walk_sheet(out/name,out/f'walk-p{key}',walk_deadline) if name and time.monotonic()<walk_deadline
                else dict(status='UNKNOWN',reason='No metric floor or round browser budget'))
        ready = all(checks[k]=='PASS' for k in ('dimensions','closed_rooms','level_count'))
        if not args.scheduled and ready and builds[slug].get('vector_pages'):
            from local_walk import preview
            detail['native_floor_walks'] = [walk_preview(
                preview(floor | {'raster_page': i + 1}), out/f'walk-native-floor-{i+1}',
                walk_deadline, 'isolated native floor, no story registration')
                for i, floor in enumerate(read(out/'house.json')['floors'])]
        preview_path = out/'whole-house-preview.json'
        if ready and preview_path.is_file():
            detail['reviewed_house_walk'] = walk_preview(
                read(preview_path), out/'walk-whole-house', walk_deadline,
                'source-reviewed stairs; not an automatic or release-ready house', timeout_cap=WHOLE_HOUSE_TIMEOUT)
        elif (not args.scheduled and builds[slug].get('vector_pages') and
              all(checks[k]=='PASS' for k in ('dimensions','closed_rooms','level_count')) and
              checks['stairs'] != 'FAIL'):
            house = read(out/'house.json')
            detail['native_house_walk'] = walk_preview(
                house | dict(roofless_preview=True, release_ready=False), out/'walk-native-house',
                walk_deadline, 'native model; not a release-ready house', timeout_cap=WHOLE_HOUSE_TIMEOUT)
        walk = detail.get('reviewed_house_walk') or detail.get('native_house_walk') or {}
        checks['whole_house_walk'] = ('PASS' if walk.get('strict_verified') else
                                      'FAIL' if walk.get('status') in {'PASS', 'FAIL'} else 'UNKNOWN')
        results[slug]={'split':row['split'],'checks':checks,'measurement':detail,'score':judge(checks)}
    dump(evidence/'results.json',results)
    fail=Counter(k for r in results.values() for k,v in r['checks'].items() if v=='FAIL')
    worst=', '.join(k for k,n in fail.most_common() if n==max(fail.values())) if fail else 'none measured'
    review = {'status':'not_run','reason':'challenger not enabled'}
    if args.with_challenger or args.scheduled or args.self_fix:
        from challenger import challenge_round
        review = challenge_round(results) if not args.scheduled or time.monotonic()<start+780 else {'status':'not_run','reason':'round time budget'}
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
    local = unique_local_sets(results)
    local_records = sum(map(len,local))
    dump(evidence/'local-artwork-groups.json',local)
    paired_line = None
    if args.baseline_run:
        baseline=args.baseline_run.resolve()
        if baseline.parent!=RUNS.resolve() or not (baseline/'scorecard.final-validation.md').is_file():
            raise ValueError('Baseline must be a finished private Austin run')
        prior=read(baseline/'evidence/results.json')
        hashes={r['house']:r['sha256'] for r in read(baseline/'evidence/corpus.json')['accepted']}
        paired={r['house'] for r in rows if hashes.get(r['house'])==r['sha256']}
        wins=[g for g in local if any(k in paired for k in g)
              and not any(prior.get(k,{}).get('measurement',{}).get('all_floor_sheets_measured') for k in g if k in paired)]
        losses=sorted(k for k in paired if prior[k]['measurement'].get('all_floor_sheets_measured')
                      and not results[k]['measurement'].get('all_floor_sheets_measured'))
        new_records=[g for g in local if not set(g)&paired]
        dump(evidence/'baseline-comparison.json',dict(baseline=baseline.name, paired=len(paired),
            new_on_paired=wins,lost_records=losses,newly_admitted_complete=new_records))
        paired_line=(f'Against {baseline.name}: {len(paired)} identical PDFs paired; {len(wins)} more distinct '
                     f'local metric sets, {len(losses)} lost records; {len(new_records)} complete sets newly admitted.')
    walks = [v['browser_floor_walk'] for r in results.values() for v in
             r['measurement'].get('raster_evidence_checks',{}).values()]
    whole = Counter(r['checks']['whole_house_walk'] for r in results.values())
    lines.append(f'Whole-house Chromium walks (records): **{whole["PASS"]} strict pass**, '
                 f'{whole["FAIL"]} fail, {whole["UNKNOWN"]} unverified. See `funnel.md` for distinct plan counts.')
    walk_counts = Counter(v['status'] for v in walks)
    from walk_funnel import funnel
    walk_report = funnel(rows, builds, results, evidence)
    atomic(root/'funnel.md', walk_report)
    label_rows = [l for r in results.values() for l in r['measurement'].get('room_label_audit', {}).get('labels', [])]
    misses = [l for l in label_rows if l['polygon_hits'] != 1]
    lines.extend(['',f'Most frequent measured failure(s): **{worst}**.',
                  f'Raster: {sum(s["status"]=="READ" for s in scans)}/{len(scans)} sheets yielded label evidence; '
                  f'{sum(len(s.get("labels", [])) for s in scans)} OCR label candidates; '
                  f'{sum(bool(s.get("scale_verified")) for s in scans)} scales verified; '
                  f'{sum(bool(s.get("metric_floor")) for s in scans)} local metric floor sheets.',
                  f'Whole local metric sets: {len(local)} distinct across {local_records} City records; '
                  f'native or other automatic sets: {automatic_count-local_records}.',
                  f'Builds deferred by round budget: {sum(bool(b.get("deferred")) for b in builds.values())}.',
                  f'Chromium floor walks: {walk_counts["PASS"]} pass, {walk_counts["FAIL"]} fail, '
                  f'{walk_counts["UNKNOWN"]} unknown. Separate floor previews do not establish stairs or full-house reach.',
                  f'Self-fix: **{fix["status"]}** — {fix["reason"]}.',
                  f'Legacy label misses: {len(misses)}; {sum(l["kind"]=="outdoor_scope" for l in misses)} are explicitly outdoor labels. '
                  'This diagnostic does not change scores.',
                  f'Claude review: {review["status"]} ({review.get("effective_model") or review.get("reason", "unknown model")}).',
                  'Site area, independent elevation agreement and photo alignment were not verified.',
                  'Reachability is a plan-graph check, not browser walking. A floor model here is local permit geometry, not a verified placed scene.',
                  f'Round elapsed: {time.monotonic()-start:.1f} s (warm source files; not a cold intake benchmark).'])
    if paired_line:
        lines.append(paired_line)
    lines += ['', '| Local plan | PDF page | Scale | Closed proposal | Rooms reached / proposed | Chromium |',
              '| --- | ---: | --- | --- | --- | --- |']
    for row in rows:
        detail=results[row['house']]['measurement']
        for s in detail.get('raster',[]):
            w=detail['raster_evidence_checks'][str(s['page'])]['browser_floor_walk']
            rooms=f'{w["reached"]}/{w["total"]}' if 'reached' in w else str(s.get('room_candidates','—'))+' proposed'
            lines.append(f'| {row["address"]} | {s["page"]} | {"verified" if s.get("scale_verified") else "unknown"} | '
                         f'{"yes" if s.get("closed_proposal") or s.get("metric_floor") else "unknown"} | {rooms} | {w["status"]} |')
    score='\n'.join(lines)+'\n'
    atomic(root/'scorecard.md',score)
    stage('score',score,'Shadow baseline scored; promotion held')
    atomic(root/'verification-debt.md', '# Verification debt\n\n'
           f'- Acquisition: {acquisition["status"]}; see the intake receipt and collector ledger.\n'
           f'- {split_status}.\n'
           '- Uncorroborated raster scales and unsupported geometry remain unknown. Independent room recall, site, elevation, and camera evaluation were not established. Whole-house browser evidence is limited to recorded private preview routes. Per-sheet Chromium routes are diagnostic only.\n'
           f'- Claude review: {review["status"]}; advisory only.\n'
           '- External training authorization not inferred from public records access.\n')
    raw=[f.read_text() for f in refs]
    found=read(evidence/'results.json')
    if len(raw)!=5 or read(evidence/'self-fix.json') != fix or not all('**Workflow artifact status:** COMPLETE' in s for s in raw) or score not in raw[-1] or any(r['score']!=judge(r['checks']) for r in found.values()) or set(found)!=set(builds) or (root/'scorecard.md').read_text()!=score:
        raise RuntimeError('Final readback failed')
    atomic(root/'scorecard.final-validation.md','# Final readback\n\n| Step | Checked |\n| --- | --- |\n| Intake | Manifest sample keyed to exact City cases; citations and PDF hashes checked |\n| Build | Fresh artifacts recorded; excluded cases did not build |\n| Challenge | Each recorded check recomputed into totals from raw statuses |\n| Self-fix | Decision matches the saved evidence receipt |\n| Score | Output copy matches the scorecard; unknowns remain in the denominator |\n\nMechanical readback only. No independent panel or product release validation.\n')
    if args.scheduled:
        progress={row['sha256']: root.name if not builds[row['house']].get('deferred') else progress.get(row['sha256'],'')
                  for row in rows}
        dump(progress_file, progress)
        # Counts only: no private plan, address, or free-form provider output in Git.
        with (HERE/'REPORT.md').open('a') as log:
            log.write(f'\n- `{root.name}`: {len(rows)} verified City sets, '
                      f'{automatic_count} fresh automatic floor models, {reference_count} references excluded; '
                      f'{len(local)} distinct complete local metric sets across {local_records} records; '
                      f'{sum(s["status"]=="READ" for s in scans)}/{len(scans)} raster sheets read; '
                      f'acquisition {acquisition["status"]}; Claude review {review["status"]}; '
                      f'{len(misses)} legacy label misses; no promotion.\n')
    print(root)


if __name__=='__main__':
    main()
