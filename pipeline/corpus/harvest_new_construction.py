"""Join a reviewed, search-index-only discovery list to public City case metadata.

No builder, MLS, or AB+C requests. Existing document inventories are candidates,
not training licenses. This discovery stage deliberately emits no trainer inputs.
"""
import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUFFIX = dict(zip('STREET AVENUE ROAD DRIVE LANE COURT PLACE BOULEVARD TRAIL COVE'.split(),
                  'ST AVE RD DR LN CT PL BLVD TRL CV'.split()))


def address_key(value):
    value = re.sub(r'\s*\*PRODUCTION BUILDER\*\s*$', '', value.upper().strip())
    value = re.sub(r'\s+(?:UNIT\s+|#\s*)([A-Z0-9]+)$', r' UNIT \1', value)
    unit = re.search(r' UNIT ([A-Z0-9]+)$', value)
    if unit:
        value = value[:unit.start()]
    inline = re.match(r'^(\d+)([A-Z])(?=\s)', value)
    if inline:
        if unit:
            return ''  # overlapping address and unit identifiers require review
        value = inline[1] + value[inline.end():]
    terms = re.sub(r'[^A-Z0-9 ]', ' ', value).split()
    if len(terms) < 2 or not terms[0].isdigit():
        return ''
    terms[-1] = SUFFIX.get(terms[-1],terms[-1])
    qualifier = unit[1] if unit else inline[2] if inline else ''
    return ' '.join(terms) + (' UNIT '+qualifier if qualifier else '')


def local_sets(pipeline, cases):
    by_id = {str(c['folderrsn']):c for c in cases}
    sets = {}
    for report in sorted((pipeline/'inputs').glob('*/city/report.json')):
        info = json.loads(report.read_text())
        selected = info.get('selected') or {}
        rsn = str(selected.get('folderrsn',''))
        pdf = report.with_name('permit_plans.pdf')
        att = info.get('attachment') or {}
        if (rsn not in by_id or by_id[rsn]['permit_number'] != selected.get('permit_number')
                or info.get('source_type') != 'austin_build_connect'
                or info.get('status') != 'plan_set' or not pdf.is_file()
                or not att.get('floor_pages')):
            continue
        with pdf.open('rb') as stream:
            if stream.read(5) != b'%PDF-':
                continue
            stream.seek(0)
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024*1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != info.get('sha256') or digest.hexdigest() != att.get('sha256'):
            continue
        sheets = json.loads(report.with_name('sheets.json').read_text())
        if sheets.get('sha256') != digest.hexdigest():
            continue
        sets[rsn] = {'attachment_name':att.get('name'), 'sha256': digest.hexdigest(),
                     'attachment_floor_pages':att['floor_pages'],'page_count':info.get('page_count'),
                     'sheet_counts':info.get('counts'), 'provenance':str(report.relative_to(pipeline)),
                     'training_rights':'not_cleared'}
    return sets


def join(leads, cases, sets):
    by_key = defaultdict(list)
    for c in cases:
        key = address_key(c['project_name'])
        if key:
            by_key[key].append(c)
    results = []
    for lead in leads:
        key = address_key(lead['address'])
        hits = by_key.get(key, [])
        hit = hits[0] if len(hits) == 1 else None
        status = ('no_exact_case' if not hits else 'ambiguous_case_or_unit' if not hit or
                  str(hit.get('number_of_units')) != '1' else 'exact_single_case')
        aset = sets.get(str(hit['folderrsn'])) if hit and status == 'exact_single_case' else None
        results.append({**lead,'address_key':key,'join_status':status,
                        'permit_cases':hits,'indexed_permit_set':aset,
                        'joined_reference':bool(aset and lead.get('graphic_evidence')),
                        'training_eligible':False,'gold':False})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--discovery', type=Path, required=True)
    parser.add_argument('--permits', type=Path, required=True)
    parser.add_argument('--portal-checks', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    leads = json.loads(args.discovery.read_text())
    city = json.loads(args.permits.read_text())
    sets = local_sets(HERE.parent, city['cases'])
    rows = join(leads, city['cases'], sets)
    checks = json.loads(args.portal_checks.read_text()) if args.portal_checks else {}
    for row in rows:
        row['portal_attachment_checks'] = [checks[str(c['folderrsn'])] for c in row['permit_cases']
                                           if str(c['folderrsn']) in checks]
    metrics = {'discovery_rows':len(rows), 'search_index_graphic_evidence':sum(bool(r.get('graphic_evidence')) for r in rows),
               'city_review_cases':city['count'],'city_cases_by_application_year':city['by_year'],
               'join_status':dict(Counter(r['join_status'] for r in rows)),
               'joined_references':sum(r['joined_reference'] for r in rows), 'gold':0,
               'cached_city_sets':len(sets)}
    args.out.mkdir(parents=True,exist_ok=True)
    payload = {'window':{k:city[k] for k in ('start','as_of')},'metrics':metrics,
               'city_query_urls':city['query_urls'],'candidates':rows,'gold_examples':[],
               'cached_plan_inventory':sets}
    (args.out/'index.json').write_text(json.dumps(payload,indent=2)+'\n')
    fields = 'address zip publisher plan graphic_evidence join_status permit_numbers joined_reference gold evidence'.split()
    with (args.out/'candidates.csv').open('w', newline='') as stream:
        out = csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore')
        out.writeheader()
        for row in rows:
            out.writerow({**row,'permit_numbers':'; '.join(c['permit_number'] for c in row['permit_cases'])})
    print(json.dumps(metrics,indent=2))


if __name__ == '__main__':
    main()
