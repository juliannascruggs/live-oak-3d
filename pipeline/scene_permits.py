"""City permit evidence and placement for address scenes."""
from argparse import Namespace
from copy import deepcopy
import json
import math
import re
from pathlib import Path

import pymupdf
from shapely.geometry import Polygon
from city_plans import run, address, sha, split_address
from scene_registration import SITE, FFE, lot_on_sheet, site_footprints, fit_footprint, story_rise, grade_contact


def load_permit(value, out, *, cached=False):
    if cached:
        folder = Path(__file__).resolve().parent/'inputs'/out.name/'city'
        report = json.loads((folder/'report.json').read_text())
        if report.get('normalized') != address(value):
            raise ValueError('Cached City report belongs to another address')
    else:
        folder = out/'city'
        folder.mkdir(exist_ok=True)
        (folder/'house.json').unlink(missing_ok=True)
        report = run(Namespace(address=value, permit=None, lookup_only=False, local_pdf=None,
                               refresh=True, no_ocr=False, no_parse=False),folder)
    if report.get('source_type')=='supplied_local_pdf':
        raise ValueError('Only a local permit copy is available; AB+C freshness is unverified')
    if report.get('status')!='plan_set' or report.get('source_type')!='austin_build_connect':
        raise ValueError('Verified AB+C plans unavailable: '+str(report.get('status')))
    if not (report.get('selected') or {}).get('status_current','').lower().startswith(('approved','closed','final')):
        raise ValueError('No approved Plan Review case confirmed for this address')
    if not report.get('portal',{}).get('inventory_complete'):
        raise ValueError('AB+C attachment inventory incomplete; cannot establish latest sheets')
    if split_address(address(value))[1] or (report.get('selected') or {}).get('match')!='exact_street':
        raise ValueError('Shared or parent permit needs building identification')
    return report,folder


def candidates(report, folder):
    """Index every stamped asset retained by the verified folder fetch."""
    found = []
    for row in report.get('indexed_attachments',[]):
        if row.get('rank',0)<100:
            continue
        if row.get('index_error') or not row.get('sha256'):
            raise ValueError('An approved attachment is unreadable; cannot verify revision scope')
        file = folder/'attachments'/report['selected']['folderrsn']/Path(row['source_path']).name
        if sha(file)!=row['sha256']:
            raise ValueError('City attachment changed since download')
        found.append((row,file))
    if not found:
        raise ValueError('No verified stamped Record Set')
    return found


def register_site(topo, permit, out):
    report,folder = permit
    selections = []
    for row,file in candidates(report,folder):
        rank=row['rank']
        with pymupdf.open(file) as doc:
            for page in doc:
                text=page.get_text()
                if not SITE.search(text) or text.count('°')<3:
                    continue
                # Linked parcel needs surveyed courses and true drawing geometry, not a title in a sheet index.
                selections.append((rank,row,file,page.number+1))
    if not selections:
        raise ValueError('No vector survey/site sheet found in verified City attachments')
    rank=max(s[0] for s in selections)
    # A newer approved attachment without a readable site view might be a delta
    # or a scan; don't silently make the older sheet authoritative.
    if any(row['rank'] > rank for row,_ in candidates(report,folder)):
        raise ValueError('A newer approved attachment has no verified site sheet; revision scope needs review')
    results=[]
    failures=[]
    for _,row,file,pno in (s for s in selections if s[0]==rank):
        with pymupdf.open(file) as doc:
            page=doc[pno-1]
            try:
                error, transform, ppf, sheet_lot, edges = lot_on_sheet(page,topo['lot'],topo.get('frontage'),topo['address'])
                footprints=site_footprints(page,sheet_lot,ppf)
            except ValueError as exc:
                failures.append(str(exc))
                continue
            structures=[]
            for label,poly in footprints:
                ffe=FFE.findall(label)
                structures.append(dict(name=label, footprint=[transform(p) for p in list(poly.exterior.coords)[:-1]],
                                       ground_ffe_ft=float(ffe[0]) if len(set(ffe))==1 else None,
                                       src=f'{row["name"]}#page={pno}'))
            benchmark = next((' '.join(b[4].split()) for b in page.get_text('blocks')
                              if re.search(r'\b(?:SITE )?BENCHMARK\b', b[4], re.I)
                              and re.search(r'\bNAVD\s*88\b', b[4], re.I)
                              and re.search(r'\b(?:US SURVEY (?:FEET|FOOT)|FTUS)\b', b[4], re.I)),None)
            lot_sheet_sqft=Polygon(sheet_lot).area/ppf**2
            if abs(lot_sheet_sqft/topo['lot_area_sqft']-1)>.07:
                failures.append('Permit and GIS parcel areas disagree by more than 7%')
                continue
            results.append(dict(status='ready' if structures else 'partial', structures=structures,
                reason=None if structures else 'Parcel and sheet aligned, but complete building footprints could not be isolated',
                site_page=pno, attachment=row['name'],
                permit_number=report['selected']['permit_number'], permit_url=report['selected']['portal_url'],
                permit_sha256=row['sha256'], source_file=str(file), city_dir=str(folder), topo_generated_at=topo['generated_at'],
                parcel_fit_max_ft=round(error,4), dimensioned_edges=edges, sheet_points_per_ft=ppf,
                permit_lot_sqft=round(lot_sheet_sqft,2), gis_lot_sqft=topo['lot_area_sqft'],
                benchmark_navd88=f'{row["name"]}#page={pno}: {benchmark}' if benchmark else None,
                permit_retrieved_at=report['retrieved_at'], freshness='cached' if folder!=out/'city' else 'live folder',
                sheet_to_local=[transform(p) for p in [(0,0),(1,0),(0,1)]],
                coverage='Only unambiguous labeled vector footprints. Paving, setbacks and trees are not modeled.',
                caveat='Registered permit intent; GIS parcel is not a legal survey and this is not as-built geometry.'))
    if len(results)!=1:
        raise ValueError(f'Expected one registered site sheet, found {len(results)}: '+('; '.join(dict.fromkeys(failures)) or 'competing sheets'))
    return results[0]


def place_floors(topo,site,out):
    folder=Path(site['city_dir'])
    report=json.loads((folder/'report.json').read_text())
    if (report.get('parser') or {}).get('status')!='provisional':
        raise ValueError('No current verified vector floor-plan parse')
    house=json.loads((folder/'house.json').read_text())
    if house.get('permit_source',{}).get('sha256')!=report.get('sha256'):
        raise ValueError('Floor geometry does not match City source hash')
    found=candidates(report,folder)
    if len(found)!=1 or found[0][0]['sha256']!=site['permit_sha256']:
        raise ValueError('Mixed or revised floor/elevation sheets need verified revision reconciliation')
    parsed=house.get('floors',[])
    if not parsed or any(not x.get('ok') or x['scale_src'].startswith('ASSUMED') for x in house['scale_log']):
        raise ValueError('No usable plans with confirmed sheet scale')
    manifest=json.loads((folder/'sheets.json').read_text())
    result={'status':'blocked', 'reason':'No safely registered floor plan', 'permit_number':site['permit_number'],
            'site_generated_at':site['generated_at'],'checks':{}}
    with pymupdf.open(found[0][1]) as doc:
        elev=[p['page'] for p in manifest['pages'] if p['kind'] in ('elevations','sections')]
        if len(parsed)==2:
            if parsed[1].get('datum_src'):
                result['checks']['rise']={'rise_ft':parsed[1]['z'],'src':parsed[1]['datum_src']}
            else:
                result['checks']['rise']=story_rise(doc,elev)
    if len(site['structures'])!=1:
        return {**result,'reason':'Multiple building footprints; floor-to-building attribution not verified'}
    structure=site['structures'][0]
    ffe=structure['ground_ffe_ft']
    if ffe is not None:
        result['checks']['design_ffe_ft_sheet']=ffe
        result['checks']['grade_if_same_datum']=grade_contact(topo['terrain'], structure['footprint'],ffe)
        result['checks']['grade_if_same_datum']['datum_verified']=False
    try:
        shape=Polygon(structure['footprint'])
        transform,error=fit_footprint(parsed[0]['outline'],shape)
    except ValueError as exc:
        return {**result,'reason':str(exc),'floor_outline_sqft':round(Polygon(parsed[0]['outline']).area,2),
                'site_footprint_sqft':round(Polygon(structure['footprint']).area,2)}
    result['checks']['floor_to_site_max_in']=round(error*12,2)
    result['ground_preview']={'outline':[transform(p) for p in parsed[0]['outline']],
                              'source':parsed[0]['outline_src']}
    if any(not level.get('registration_src') for level in parsed[1:]):
        return {**result,'reason':'Upper-floor horizontal registration is not independently supported; parser may center upper floors provisionally'}
    if any(not level.get('datum_src') for level in parsed[1:]):
        return {**result,'reason':'Not all upper floors have a source-backed vertical datum'}
    if ffe is None:
        return {**result,'reason':'No written finished floor elevation tied to the site footprint'}
    if not site.get('benchmark_navd88'):
        return {**result,'reason':'Permit benchmark not verified relative to NAVD88; cannot claim foundation contact'}
    if result['checks']['grade_if_same_datum']['below_grade']:
        return {**result,'reason':'Design finished floor falls below surveyed terrain at the perimeter'}
    result['checks']['grade_if_same_datum']['datum_verified']=True
    floors=deepcopy(parsed)
    for fl in floors:
        fl['outline']=[transform(p) for p in fl['outline']]
        for wall in fl['walls']:
            wall['a'],wall['b']=transform(wall['a']),transform(wall['b'])
        for key in ('rooms','fixtures','stairs','stair_openings'):
            for obj in fl.get(key,[]):
                for part in (obj,*obj.get('flights',[]),*obj.get('landings',[])):
                    if 'poly' in part:
                        part['poly']=[transform(p) for p in part['poly']]
                    if 'run_dir' in part:
                        zero, end=transform((0,0)), transform(part['run_dir'])
                        part['run_dir']=[b-a for a,b in zip(zero,end)]
                    if 'rot' in part:
                        a,b=transform((0,0)),transform((10,0))
                        part['rot']+=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        for label in fl.get('labels',[]):
            label['at']=transform(label['at'])
        fl['z']+=ffe-topo['terrain']['origin_elevation_ft']
    floors[0]['datum_src']=site['benchmark_navd88']
    return {**result,'status':'ready','reason':None,'house':{**house,'floors':floors},
            'foundation_status':'Not modeled; permit FFE and terrain are in the same datum, not foundation bottom verification'}
