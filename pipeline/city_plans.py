#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf", "playwright==1.66.0", "curl-cffi", "shapely"]
# ///
"""Retrieve and index Austin permit plans. See CITY-PLANS.md."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
PR = 'n8ck-xkda'
BP = '3syk-w9eu'
FIELDS = {
    PR: 'project_name,permit_number,folderrsn,sub_type,work_class,status_current,applied_date,number_of_units,folder_description',
    BP: 'original_address1,permit_number,masterpermitnum,project_id,permit_class,work_class,status_current,permittype,issue_date,housing_units',
}
ALIASES = dict(zip('NORTH SOUTH EAST WEST STREET AVENUE ROAD DRIVE LANE COURT CIRCLE PLACE TERRACE BOULEVARD WAY TRAIL PARKWAY APARTMENT UNIT BUILDING'.split(),
                   'N S E W ST AVE RD DR LN CT CIR PL TER BLVD WAY TRL PKWY APT APT BLDG'.split()))
SUFFIXES = set('ST AVE RD DR LN CT CIR PL TER BLVD WAY TRL PKWY CV PASS LOOP PATH ROW BND WALK RUN VW'.split())
QUALIFIER = re.compile(r'\b(?:APT|BLDG|STE|LOT) [A-Z0-9-]+$')
HOME = re.compile(r'\bR\s*-\s*(?:10[1-4]|4\d\d)\b', re.I)
WORK = {'new': 4, 'addition and remodel': 3, 'addition': 3, 'remodel': 2}
REJECT = {'withdrawn', 'void', 'cancelled', 'canceled', 'denied', 'rejected'}
SCALE = re.compile(r'''\b\d+(?:[- ]\d+)?(?:/\d+)?\s*["″]\s*=\s*\d+\s*['′](?:\s*-?\s*\d+\s*["″])?''')
LEVEL = r'(?:LEVEL\s*[1-4]|(?:LOWER|UPPER)(?: LEVEL)?|GROUND|MAIN|ENTRY|BASEMENT|FIRST|SECOND|THIRD|FOURTH|[1-4](?:ST|ND|RD|TH))'
FLOOR = re.compile(rf'^(?:(?:UNIT|BLDG|BUILDING) [A-Z0-9]+[ -]+)?(?:(?:{LEVEL})[ -]+)?FLOOR PLANS?(?:[ -]+(?:{LEVEL}))?$|^(?:{LEVEL})[ -]+PLAN$', re.I)
ROOM = re.compile(r'\b(?:KITCHEN|BED(?:ROOM|RM)?|BATH(?:ROOM|RM)?|DINING|LIVING|CARPORT|PANTRY|GARAGE)\b')


def normalize(value):
    value = value.upper().replace('.', '').replace('#', ' APT ').replace("'", '')
    return ' '.join(ALIASES.get(word, word) for word in re.findall('[A-Z0-9-]+', value))


def address(value):
    raw = re.sub(r'\s+AUSTIN(?:\s*,?\s*(?:TX|TEXAS))?(?:\s+\d{5}(?:-\d{4})?)?$', '', value.strip(), flags=re.I)
    street, *locality = raw.rstrip(', ').split(',')
    # Allow a comma before a unit marker, not a different mailing city.
    if locality and re.match(r'\s*(#|APT\b|UNIT\b|BLDG\b)', locality[0], re.I):
        street += ' ' + locality.pop(0)
    if locality:
        raise ValueError('Use an Austin street address (for example 4513 Hank Ave, Austin, TX).')
    norm = normalize(re.sub(r'\s+(?:TX\s+)?\d{5}(?:-\d{4})?$', '', street, flags=re.I))
    if not re.fullmatch(r'\d+[A-Z]? [A-Z0-9][A-Z0-9 -]+', norm):
        raise ValueError('Enter a street number and street name.')
    return norm


def split_address(value):
    qualifier = QUALIFIER.search(value)
    if qualifier:
        return value[:qualifier.start()].strip(), qualifier.group().split()[-1]
    tokens = value.split()
    if len(tokens) > 3 and tokens[-2] in SUFFIXES and re.fullmatch(r'[A-Z]|[0-9]+[A-Z]?', tokens[-1]):
        return ' '.join(tokens[:-1]), tokens[-1]
    return value, None


def street_match(wanted, actual, *, family=False):
    left, lu = split_address(wanted)
    right, ru = split_address(normalize(actual))
    if left != right:
        words = right.split()
        if words[-1:] and words[-1] in SUFFIXES and left == ' '.join(words[:-1]):
            pass
        else:
            return False
    return lu == ru or (family and not lu)


def match_cases(wanted, reviews, issued):
    matching_bp = [row for row in issued if row.get('permittype') == 'BP'
                   and street_match(wanted, row.get('original_address1', ''), family=True)
                   and HOME.search(row.get('permit_class', '')) and row.get('work_class', '').lower() in WORK
                   and row.get('status_current', '').lower() not in REJECT]
    masters = {r.get('masterpermitnum'): r for r in matching_bp if r.get('masterpermitnum')}
    candidates = []
    for r in reviews:
        rsn, number = r.get('folderrsn', ''), r.get('permit_number', '')
        if (not rsn.isdigit() or not re.fullmatch(r'\d{4}-\d+ PR', number)
                or not HOME.search(r.get('sub_type', '')) or r.get('work_class', '').lower() not in WORK
                or r.get('status_current', '').lower() in REJECT):
            continue
        direct = street_match(wanted, r.get('project_name', ''))
        supporting = masters.get(rsn)
        if direct or supporting:
            candidates.append({**r, 'match': 'exact_street' if direct else 'issued_bp_master',
                               'building_permit': supporting,
                               'portal_url': f'https://abc.austintexas.gov/web/permit/public-search-other?t_detail=1&t_selected_folderrsn={rsn}'})
    return sorted(candidates, key=lambda c: (
        c.get('status_current', '').lower().startswith(('approved', 'closed', 'final')),
        WORK[c['work_class'].lower()] >= 3, c.get('applied_date', ''), c['folderrsn']), reverse=True)


def query(dataset, where):
    rows = []
    for offset in range(0, 1000, 200):
        params = urlencode({'$where': where, '$select': FIELDS[dataset], '$order': ':id',
                            '$limit': 200, '$offset': offset})
        url = f'https://data.austintexas.gov/resource/{dataset}.json?{params}'
        # System curl uses the machine's trusted roots on macOS (uv Python's bundle can differ).
        result = subprocess.run(['curl', '--fail', '--silent', '--show-error', '--max-time', '30',
                                 '--header', 'Accept: application/json', '--user-agent', 'house-to-3d/1.0', url],
                                capture_output=True, timeout=35)
        if result.returncode:
            raise RuntimeError(f'City Open Data ({dataset}): {result.stderr.decode().strip()}')
        page = json.loads(result.stdout)
        if not isinstance(page, list):
            raise RuntimeError(f'Invalid City Open Data response ({dataset})')
        rows.extend(page)
        if len(page) < 200:
            return rows
    raise RuntimeError('Address query exceeded 1,000 rows; supply a complete street address.')


def discover(wanted):
    street, _ = split_address(wanted)
    words = street.split()
    # Retrieve variations in street suffix/direction; local comparisons still verify boundaries.
    stem = words[:-1] if words[-1] in SUFFIXES else words
    phrase = ' '.join(stem)
    swapped = ' '.join({'N': 'NORTH', 'S': 'SOUTH', 'E': 'EAST', 'W': 'WEST'}.get(w, w) for w in stem)
    def clause(field):
        return '(' + ' OR '.join(f"upper({field}) like '{v}%'" for v in sorted({phrase, swapped})) + ')'
    issued = [r for r in query(BP, clause('original_address1') + " AND permittype='BP'")
              if street_match(wanted, r.get('original_address1', ''), family=True)]
    ids = sorted({r['masterpermitnum'] for r in issued if r.get('masterpermitnum', '').isdigit()
                  and HOME.search(r.get('permit_class', '')) and r.get('work_class', '').lower() in WORK})
    where = clause('project_name') + (f" OR folderrsn in ({','.join(ids)})" if ids else '')
    reviews = query(PR, where)
    return match_cases(wanted, reviews, issued), issued


def attachment_rank(name):
    name = re.sub(r'[^a-z0-9]+', ' ', name.lower()).strip()
    if re.search(r'\b(?:support(?:ing)?|application form|deed|comment|receipt|site plan|bspa|spv)\b', name):
        return 0
    revision = re.search(r'\b(?:rv|rev(?:ision)?)\s*(\d+)\b', name)
    approved = re.search(r'\b(?:record set|rs rv\d+|approved plans|stamped plans)\b', name)
    if approved:
        return 100 + (int(revision[1]) if revision else 0)
    if re.search(r'\b(?:architectural|floor plans|building plans|construction plans)\b', name):
        return 40
    if 'initial app' in name or re.search(r'\brevision\s*\d+\b', name):
        return 15
    return 0


SITE_TITLE = re.compile(
    r'(?:ARCHITECTURAL |PROPOSED |COMPOSITE )?(?:SITE(?: LAYOUT)?|PLOT) PLAN'
    r'(?: & [A-Z &]+|\s*-\s*LOT \d+[A-Z]?|\s+SCALE:\s*[\d\s/"“”°=\'’.-]+)?'
    r'|(?:SITE|PLOT) PLAN FOR\s*:'
    r'|PL(?:O)?T[ _-]PLAN\s*-\s*\d+', re.I)


def classify(text, vector):
    if not text:
        text = ''
    lines = [' '.join(s.upper().split()) for s in text.splitlines() if s.strip()]
    clean = [re.sub(r'^(?:\d+\s+)?(?:[A-Z]\d+[.\d]*\s+)?', '', s).strip() for s in lines]
    fused = clean + [' '.join(pair) for pair in zip(clean, clean[1:])]
    dimensions = re.compile(rf'^(?:A\s*-\s*)?DIMENSIONS? PLAN[ -]+{LEVEL}$')
    scanned_floor = re.compile(rf'^{LEVEL} FLOOR\s+["“][A-Z0-9]+["”]$')
    title = next((s for s in fused if FLOOR.fullmatch(s) or dimensions.fullmatch(s) or
                  (not vector and scanned_floor.fullmatch(s))), None)
    level = None
    overall = ' '.join(lines)
    if any(s in ('COVER SHEET', 'SHEET INDEX', 'DRAWING INDEX', 'INDEX OF DRAWINGS') for s in clean):
        kind = 'cover'
    elif title and not any(re.fullmatch(r'.*(?:ELECTRICAL|FRAMING|FOUNDATION|BRACING|REFLECTED CEILING|DEMOLITION|VISITABILITY).*PLAN[S]?', s) for s in clean):
        kind = 'floor_plan'
        if re.search(r'GROUND|LOWER|MAIN|ENTRY|FIRST|1ST|LEVEL ?1', title): level = 1
        elif re.search(r'UPPER|SECOND|2ND|LEVEL ?2', title): level = 2
        elif re.search(r'THIRD|3RD|LEVEL ?3', title): level = 3
        elif re.search(r'FOURTH|4TH|LEVEL ?4', title): level = 4
        elif 'BASEMENT' in title: level = 0
    elif any(SITE_TITLE.fullmatch(s) for s in fused) or (
            re.search(r'\bLOT\s*[:#]?\s*\d+[A-Z]?\b', overall)
            and re.search(r'\b(?:PROPERTY|BOUNDARY) LINES?\b', overall)
            and len(re.findall(r'''[NS$]\s*\d{1,3}\s*[°º]\s*\d{1,2}\s*['’]''', overall)) >= 2):
        # Titleless builder plots still carry a lot identifier, course
        # captions, and a property-line legend. This only nominates a sheet.
        kind = 'site_plan'
    elif any(re.fullmatch(r'(?:COMPOSITE |PROPOSED )?ROOF (?:PLAN|LAYOUT)', s) for s in fused):
        kind = 'roof_plan'
    elif any(re.fullmatch(r'(?:EXTERIOR )?ELEVATIONS?|(?:FRONT|REAR|LEFT|RIGHT|NORTH|SOUTH|WEST|EAST) ELEVATION', s) for s in clean):
        kind = 'elevations'
    elif any(re.fullmatch(r'(?:BUILDING |WALL |CROSS )?SECTIONS?(?: [A-Z0-9-]+)?', s) for s in clean):
        kind = 'sections'
    elif any(re.fullmatch(r'(?:(?:WINDOW|DOOR|FINISH) )?SCHEDULES?', s) for s in clean):
        kind = 'schedules'
    else:
        kind = 'unclassified'
    scale = SCALE.search(' '.join(text.split()))
    return dict(kind=kind, title=title if kind == 'floor_plan' else None, level=level,
                scale_text=scale[0] if scale else None, vector=vector,
                drawing_labels=len(set(ROOM.findall(overall))))


def index_pdf(path, *, ocr=False):
    import pymupdf
    pages = []
    pending = []
    def read_ocr(images, fallback):
        result, method, rotation = fallback
        for angle, image in images:
            try:
                read = subprocess.run(['tesseract', 'stdin', 'stdout', '--psm', '11'], input=image,
                                      capture_output=True, timeout=12, check=True).stdout.decode('utf-8', 'replace')
            except (OSError, subprocess.SubprocessError):
                return result,'ocr_failed',rotation
            found = classify(read, False)
            if rotation == 0 or found['kind'] != 'unclassified':
                result, method, rotation = found, 'ocr', angle
            if found['kind'] != 'unclassified':
                break
        return result,method,rotation
    def finish(task):
        position,future=task
        result,method,rotation=future.result()
        pages[position].update(result,method=method,ocr_rotation=rotation)
    # Render on the document thread; only independent Tesseract processes overlap.
    with ThreadPoolExecutor(max_workers=3) as workers, pymupdf.open(path) as doc:
        if not doc.is_pdf or not len(doc) or doc.needs_pass or doc.is_repaired:
            raise ValueError('Not an intact, readable PDF')
        for page in doc:
            text = page.get_text()
            vectors = len(page.get_cdrawings()) >= 30
            image = any(i['bbox'][2] - i['bbox'][0] > page.rect.width * 0.45
                        and i['bbox'][3] - i['bbox'][1] > page.rect.height * 0.45
                        for i in page.get_image_info())
            result = classify(text, vectors and bool(text.strip()))
            method = 'pdf_text' if text.strip() else 'none'
            rotation = 0
            if result['kind'] == 'unclassified' and (image or vectors) and ocr:
                # Architectural lettering may be traced into vector paths, not PDF text.
                zoom = min(3, 2500 / max(page.rect.width, page.rect.height))
                portrait = page.rect.height > 1.2 * page.rect.width
                passes = [(0, zoom)]
                if portrait:
                    passes.extend([(0, 2), (270, zoom), (90, zoom)])
                if len(pending) == 3:
                    finish(pending.pop(0))
                images = [(angle, page.get_pixmap(matrix=pymupdf.Matrix(factor, factor).prerotate(angle),
                           colorspace=pymupdf.csGRAY).tobytes('png')) for angle, factor in passes]
                pending.append((len(pages),workers.submit(read_ocr,images,(result,method,rotation))))
            pages.append(dict(page=page.number + 1, method=method, ocr_rotation=rotation, image=image, **result))
        for task in pending:
            finish(task)
    return pages


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, indent=2) + '\n')
    temp.replace(path)


def run(args, out):
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    report: dict[str, Any] = dict(address=args.address, retrieved_at=now, status='error', timings_s={})
    files: list[dict[str, Any]] = []
    tick = perf_counter()
    def timed(key, func, *a, **kw):
        start = perf_counter()
        try:
            return func(*a, **kw)
        finally:
            report['timings_s'][key] = round(perf_counter() - start, 3)
    try:
        wanted = report['normalized'] = address(args.address)
        snapshot_case = getattr(args, 'snapshot_case', None)
        if snapshot_case is not None:
            if address(snapshot_case['project_name']) != wanted or str(snapshot_case['number_of_units']) != '1':
                raise ValueError('Snapshot must identify an exact single-unit address')
            candidates, issued = [{**snapshot_case, 'match': 'exact_street'}], []
        else:
            candidates, issued = timed('discover', discover, wanted)
        report.update(candidates=candidates, issued_building_permits=issued)
        matched = [c for c in candidates if not args.permit or c['permit_number'] == args.permit.upper()]
        selected = matched[0] if matched else None
        report['selected'] = selected
        if args.lookup_only:
            report['status'] = 'lookup_only' if selected else 'no_plan_review'
            return report
        if args.local_pdf:
            if not args.local_pdf.is_file():
                raise ValueError('Local plan file does not exist.')
            report['source_type'] = 'supplied_local_pdf'
            record = dict(name=args.local_pdf.name, source_path=str(args.local_pdf.resolve()))
        elif not selected:
            report['status'] = 'no_plan_review'
            return report
        else:
            report['source_type'] = 'austin_build_connect'
            from city_portal import fetch_record_set
            stage = out / 'attachments' / selected['folderrsn']
            stage.mkdir(parents=True, exist_ok=True)
            checkpoint = stage / 'download.json'
            record = None
            if checkpoint.exists() and not args.refresh:
                try:
                    cached = json.loads(checkpoint.read_text())
                    if cached['files'] and all(re.fullmatch(r'attachment-\d+\.pdf', f['file'])
                            and (stage / f['file']).is_file() and sha(stage / f['file']) == f['sha256']
                            for f in cached['files']):
                        record = cached
                except (ValueError, KeyError, TypeError):
                    pass
            report['cache_hit'] = bool(record)
            if not record:
                record = timed('portal', fetch_record_set, selected, stage, attachment_rank)
                if not record.get('files'):
                    report.update(status=record['status'], portal=record)
                    return report
                for f in record['files']:
                    f['sha256'] = sha(stage / f['file'])
                record['downloaded_at'] = now
                write_json(checkpoint, record)
            report['portal'] = record
            files = [{**f, 'source_path': str(stage / f['file']), 'downloaded_at': record['downloaded_at']}
                     for f in record['files']]
        if args.local_pdf:
            files = [record]
        def index_all():
            results = []
            for candidate in files:
                try:
                    sheets = index_pdf(Path(candidate['source_path']), ocr=not args.no_ocr and bool(shutil.which('tesseract')))
                except (ValueError, RuntimeError, OSError) as exc:
                    candidate['index_error'] = str(exc)
                    continue
                floor_sheets = [s for s in sheets if s['kind'] == 'floor_plan' and s['drawing_labels'] >= 2]
                candidate['page_count'] = len(sheets)
                candidate['floor_pages'] = [s['page'] for s in floor_sheets]
                coverage = len({s['level'] for s in floor_sheets if s['level'] is not None}) or len(floor_sheets)
                results.append(((bool(floor_sheets), candidate.get('rank', 0) >= 100, coverage,
                                 candidate.get('rank', 0)), candidate, sheets))
            if not results:
                raise ValueError('No intact, readable plan PDF in the downloaded attachments.')
            return max(results, key=lambda row: row[0])[1:]
        report['indexed_attachments'] = files
        record, pages = timed('index', index_all)
        report['attachment'] = record
        source = Path(record['source_path'])
        digest = sha(source)
        date = record.get('downloaded_at', now)
        # A user-provided PDF is useful but its city folder identity has not been independently verified.
        cited = None if args.local_pdf else selected
        file = out / 'permit_plans.pdf'
        temp = out / '.permit_plans.tmp'
        if source.resolve() != file.resolve():
            shutil.copyfile(source, temp)
            temp.replace(file)
        for page in pages:
            page.update(source_file=file.name, source_attachment=record['name'], sha256=digest,
                        source_date=date, permit_number=cited['permit_number'] if cited else None,
                        folderrsn=cited['folderrsn'] if cited else None)
        counts = dict(Counter(page['kind'] for page in pages))
        evidence = dict(address=wanted, source_type=report['source_type'], sha256=digest, pages=pages,
                        page_count=len(pages), counts=counts, caveat='Permit drawings may differ from as-built conditions.')
        write_json(out / 'sheets.json', evidence)
        verified = any(p['kind'] == 'floor_plan' and p['drawing_labels'] >= 2 for p in pages)
        report.update(status='plan_set' if verified else 'unverified_sheets', page_count=len(pages), counts=counts,
                      sheets_file=str(out / 'sheets.json'), plan_file=str(file), sha256=digest)
        units = selected.get('number_of_units') if selected else None
        shared = bool(selected and (selected['match'] == 'issued_bp_master' or units not in (None, '', '1')
                                    or 'R- 103' in selected.get('sub_type', '')))
        floors = [p['page'] for p in pages if p['kind'] == 'floor_plan' and p['vector'] and p['method'] == 'pdf_text']
        if args.no_parse or shared or not floors or not verified or args.local_pdf:
            report['parser'] = {'status': 'skipped', 'reason': ('shared/parent permit: verify unit before geometry' if shared
                                else 'no verified vector floor sheet' if not floors or not verified
                                else 'local source folder not verified' if args.local_pdf else 'disabled')}
        else:
            def parse():
                with TemporaryDirectory(dir=out) as tmp:
                    datum_pages = [p['page'] for p in pages if p['kind'] in ('elevations', 'sections') and p['method'] == 'pdf_text']
                    result = subprocess.run([sys.executable, str(HERE / 'parse_plan_pdf.py'), str(file), tmp,
                                             '--pages', ','.join(map(str, floors)), '--datums', ','.join(map(str, datum_pages))],
                                            capture_output=True, text=True, timeout=180)
                    (out / 'parser.log').write_text(result.stdout + result.stderr)
                    if result.returncode:
                        return {'status': 'error', 'exit_code': result.returncode, 'log': 'parser.log'}
                    house = json.loads((Path(tmp) / 'house.json').read_text())
                    fs = house.get('floors', [])
                    if not fs:
                        return {'status': 'no_geometry', 'log': 'parser.log'}
                    house['permit_source'] = dict(permit_number=selected['permit_number'], folderrsn=selected['folderrsn'],
                                                  sha256=digest, source_date=date, candidate_pages=floors)
                    write_json(out / 'house.json', house)
                    return {'status': 'provisional', 'floors': len(fs), 'walls': [len(f['walls']) for f in fs],
                            'openings': [len(f['openings']) for f in fs], 'house_file': str(out / 'house.json')}
            report['parser'] = timed('parse', parse)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        report.update(status='error', error=str(exc))
    finally:
        report['seconds'] = round(perf_counter() - tick, 3)
        write_json(out / 'report.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('address')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--permit', help='Select a specific matched Plan Review case')
    parser.add_argument('--lookup-only', action='store_true')
    parser.add_argument('--refresh', action='store_true', help='Check AB+C for new attachments instead of using the cached download')
    parser.add_argument('--local-pdf', type=Path, help='Explicit fallback for a previously obtained plan')
    parser.add_argument('--no-ocr', action='store_true')
    parser.add_argument('--no-parse', action='store_true')
    args = parser.parse_args()
    try:
        slug = re.sub(r'[^a-z0-9]+', '-', address(args.address).lower()).strip('-')
    except ValueError as exc:
        parser.error(str(exc))
    out = (args.out or HERE / 'inputs' / slug / 'city').resolve()
    out.mkdir(parents=True, exist_ok=True)
    # A report is authoritative per attempt; don't leave a stale model or plan at the stable paths.
    if not args.lookup_only:
        for name in ('house.json', 'sheets.json', 'permit_plans.pdf', 'parser.log'):
            (out / name).unlink(missing_ok=True)
    report = run(args, out)
    print(json.dumps(report, indent=2))
    return {'plan_set': 0, 'lookup_only': 0, 'no_plan_review': 2, 'no_plan_attachment': 2,
            'unverified_sheets': 2}.get(report['status'], 1)


if __name__ == '__main__':
    raise SystemExit(main())
