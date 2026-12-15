"""City permit evidence and placement for address scenes."""
from argparse import Namespace
from copy import deepcopy
import json
import math
import re
from pathlib import Path

import pymupdf
from shapely.geometry import Point, Polygon
from city_plans import run, address, sha, split_address
from scene_registration import SITE, FFE, lot_on_sheet, site_footprints, fit_footprint, fit_floor_walls, dimension_scale_control, story_rise, grade_contact, terrain_floor, terrain_perimeter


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
        status=report.get('status')
        detail={'error':'City lookup or document processing failed',
                'portal_timeout':'City permit portal timed out',
                'portal_blocked':'City permit portal stopped public access',
                'no_plan_review':'No matching City plan review case'}.get(status,str(status))
        raise ValueError('Verified AB+C plans unavailable: '+detail)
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


def site_view_kind(page):
    kinds = set()
    for *_, text, _index, _type in page.get_text('blocks'):
        title = ' '.join(text.upper().split())
        match = re.fullmatch(r'(PROPOSED|EXISTING(?: DEMO)?|DEMOLITION|CONSTRUCTION) SITE PLAN',title)
        if match:
            kind = match[1].split()[0].lower()
            kinds.add('existing' if kind == 'demolition' else kind)
    return next(iter(kinds)) if len(kinds) == 1 else 'unknown'


def site_artwork(page):
    """Fingerprint visible permit artwork, not PDF encoding/object numbers."""
    from hashlib import sha256
    pix = page.get_pixmap(alpha=False)
    text = ' '.join(page.get_text().split())
    return ((pix.width,pix.height),sha256(pix.samples).digest(),text)


def distinct_site_views(results):
    """A duplicate within the same stamped attachment is one candidate."""
    distinct = {}
    for kind, result, artwork in results:
        if isinstance(artwork, pymupdf.Page):
            artwork = site_artwork(artwork)
        key = (kind,result['permit_sha256'],artwork)
        if key in distinct:
            distinct[key][1].setdefault('duplicate_site_pages',[]).append(result['site_page'])
        else:
            distinct[key] = (kind,result)
    return list(distinct.values())


def select_site_view(results):
    design = [result for kind,result in results if kind == 'proposed']
    if len(design) == 1 and all(kind != 'unknown' for kind,_ in results):
        return design[0]
    if len(results) == 1 and results[0][0] == 'unknown':
        return results[0][1]  # Preserve legacy single-sheet layouts without a qualifier.
    return None


def register_site(topo, permit, out, *, paving=None):
    from design_frontage import design_view
    from scene_pipeline import driveway_evidence
    report,folder = permit
    selections = []
    for row,file in candidates(report,folder):
        rank=row['rank']
        with pymupdf.open(file) as doc:
            outlined=set()
            index=folder/'sheets.json'
            if index.exists():
                outlined={p['page'] for p in json.loads(index.read_text()).get('pages',[])
                          if p.get('kind')=='site_plan' and (p.get('method')=='ocr' or p.get('vector'))
                          and p.get('sha256')==row['sha256'] and not p.get('image')}
            for page in doc:
                text=page.get_text()
                native=bool(SITE.search(text) and text.count('°')>=3)
                if native or page.number+1 in outlined:
                    selections.append((rank,row,file,page.number+1,native))
    if not selections:
        raise ValueError('No vector survey/site sheet found in verified City attachments')
    rank=max(s[0] for s in selections)
    # A newer approved attachment without a readable site view might be a delta
    # or a scan; don't silently make the older sheet authoritative.
    if any(row['rank'] > rank for row,_ in candidates(report,folder)):
        raise ValueError('A newer approved attachment has no verified site sheet; revision scope needs review')
    results=[]
    failures=[]
    audits=[]
    for _,row,file,pno,native in (s for s in selections if s[0]==rank):
        with pymupdf.open(file) as doc:
            page=doc[pno-1]
            registration_audit={}
            try:
                if paving is None and design_view(page) and topo.get('frontage'):
                    paving=driveway_evidence(topo)
                if native:
                    error, transform, ppf, sheet_lot, edges = lot_on_sheet(
                        page,topo['lot'],topo.get('frontage'),topo['address'],
                        paving=paving,origin=topo['origin_xy'],audit=registration_audit)
                else:
                    from outlined_survey import register_outlined_lot
                    error, transform, ppf, sheet_lot, edges, registration_audit = register_outlined_lot(
                        page,topo['lot'],topo.get('frontage'),topo['address'])
                from scene_registration import numbered_house_footprints, proposed_site_unit, site_outline_diagnostics
                unit = proposed_site_unit(doc,page,Polygon(sheet_lot),ppf)
                numbered = numbered_house_footprints(doc,page,Polygon(sheet_lot),ppf) if not unit else []
                footprints = [(unit['label'],unit['polygon'])] if unit else (
                    [(r['label'],r['polygon']) for r in numbered] if numbered else site_footprints(page,sheet_lot,ppf))
                outline_audit = None if footprints else site_outline_diagnostics(page,sheet_lot,ppf,geometry=True)
                mixed = None
                if outline_audit and (ring := outline_audit.pop('polygon',None)) is not None:
                    from mixed_site_shape import recover_mixed_outline
                    parsed_file = folder/'house.json'
                    if parsed_file.exists():
                        parsed = json.loads(parsed_file.read_text())
                        if parsed.get('permit_source',{}).get('sha256') == row['sha256']:
                            try:
                                mixed = recover_mixed_outline(doc,parsed,ring,ppf,outline_audit,pno)
                            except ValueError as exc:
                                outline_audit['reconstruction_error'] = str(exc)
            except ValueError as exc:
                if registration_audit:
                    audits.append(dict(page=pno, **registration_audit))
                failures.append(str(exc))
                continue
            structures=[]
            numbered_by_label = {d['label']:d for d in numbered}
            for label,poly in footprints:
                ffe=FFE.findall(label)
                evidence = unit or numbered_by_label.get(label)
                structures.append(dict(name=label, footprint=[transform(p) for p in list(poly.exterior.coords)[:-1]],
                                       ground_ffe_ft=evidence['ffe'] if label in numbered_by_label else
                                           (float(ffe[0]) if len(set(ffe))==1 else None),
                                       src=f'{row["name"]}#page={pno}',
                                       **({'attribution':{k:v for k,v in evidence.items() if k not in ('polygon','label','ffe')}} if evidence else {})))
            if not structures:
                from setback_site import slab_candidate
                setback = slab_candidate(page,sheet_lot,ppf)
                if setback:
                    slab, evidence = setback
                    structures.append(dict(name='Permit slab including attached covered areas',
                        footprint=[transform(p) for p in list(slab.exterior.coords)[:-1]],
                        ground_ffe_ft=None, src=f'{row["name"]}#page={pno}: slab and lot-line dimensions',
                        setback_placement=evidence))
            benchmark = next((' '.join(b[4].split()) for b in page.get_text('blocks')
                              if re.search(r'\b(?:SITE )?BENCHMARK\b', b[4], re.I)
                              and re.search(r'\bNAVD\s*88\b', b[4], re.I)
                              and re.search(r'\b(?:US SURVEY (?:FEET|FOOT)|FTUS)\b', b[4], re.I)),None)
            normalized=' '.join(page.get_text().split())
            if mixed:
                p = mixed['conditioned']
                def to_native(q):
                    x,y = mixed['fit'](q)
                    return x*ppf,-y*ppf
                def mapped(poly):
                    return [transform(to_native(q)) for q in list(poly.exterior.coords)[:-1]]
                from auto_permit_roof import center, text_rows
                marks = {float(m[1]) for t,r in text_rows(page)
                         if (m := re.fullmatch(r'(?:F\.?\s*F\.?|FINISHED FLOOR)\s*=\s*(\d+(?:\.\d+)?)\s*\'?',t))
                         and ring.covers(Point(center(r)))}
                avg = {float(v) for other in doc for v in re.findall(r'\bAVG(?:\.|ERAGE)?\s+GRADE\s*=\s*(\d{3,4}\.\d+)\b',
                         ' '.join(other.get_text().split()), re.I)}
                ffe = next(iter(marks)) if len(marks)==1 else None
                audit = mixed['audit']
                structure = dict(name='House excluding the open carport', footprint=mapped(p), ground_ffe_ft=ffe,
                                 src=f'{row["name"]}#page={audit["slab_page"]}: slab joint; site p{pno}',
                                 carport_footprint=mapped(mixed['carport']),
                                 porch_footprints=[dict(poly=mapped(p['polygon']), src=p['src']) for p in mixed['porches']],
                                 floor_frame_to_local=[transform(to_native(q)) for q in ((0,0),(1,0),(0,1))])
                if ffe is not None and len(avg)==1 and 0<ffe-next(iter(avg))<=6:
                    structure['average_clearance_ft']=round(ffe-next(iter(avg)),3)
                structures.append(structure)
                outline_audit.update(shape_check=audit, status='verified combined outline; conditioned and carport joint are preview geometry')
            for structure in structures:
                ffe=structure['ground_ffe_ft']
                average=re.findall(r'\b(?:AAG\s*=|AVERAGE ADJACENT GRADE)\s*([\d.]+)', structure['name']+' '+normalized,re.I)
                freeboards={round(ffe-float(v),3) for v in average if ffe is not None}
                if len(freeboards)==1 and 0<next(iter(freeboards))<=6:
                    structure['average_clearance_ft']=freeboards.pop()
                minima=re.findall(r'(?:MINIMUM OF|IF NECESSARY TO GET)\s*(\d+(?:\.\d+)?)"\s+ABOVE (?:FINISHED )?GRADE',normalized,re.I)
                if len(set(minima))==1 and 0<float(minima[0])<=36:
                    structure['minimum_clearance_ft']=float(minima[0])/12
            lot_sheet_sqft=Polygon(sheet_lot).area/ppf**2
            if abs(lot_sheet_sqft/topo['lot_area_sqft']-1)>.07:
                failures.append('Permit and GIS parcel areas disagree by more than 7%')
                continue
            kind = site_view_kind(page)
            results.append((kind, dict(status='ready' if structures else 'partial', structures=structures,
                reason=None if structures else 'Parcel and sheet aligned, but complete building footprints could not be isolated',
                site_page=pno, attachment=row['name'],
                permit_number=report['selected']['permit_number'], permit_url=report['selected']['portal_url'],
                permit_sha256=row['sha256'], source_file=str(file), city_dir=str(folder), topo_generated_at=topo['generated_at'],
                parcel_fit_max_ft=round(error,4), dimensioned_edges=edges, sheet_points_per_ft=ppf,
                **({'frontage_registration':registration_audit} if registration_audit else {}),
                **({'outline_diagnostics':outline_audit} if outline_audit else {}),
                permit_lot_sqft=round(lot_sheet_sqft,2), gis_lot_sqft=topo['lot_area_sqft'],
                benchmark_navd88=f'{row["name"]}#page={pno}: {benchmark}' if benchmark else None,
                permit_retrieved_at=report['retrieved_at'], freshness='cached' if folder!=out/'city' else 'live folder',
                sheet_to_local=[transform(p) for p in [(0,0),(1,0),(0,1)]],
                coverage='Unambiguous permit footprints, including a setback-checked slab when available. Not a paving, zoning or tree inventory.',
                caveat='Registered permit intent; GIS parcel is not a legal survey and this is not as-built geometry.'), site_artwork(page)))
    results = distinct_site_views(results)
    selected = select_site_view(results)
    if selected is None:
        reason=f'Expected one registered site sheet, found {len(results)}: '+('; '.join(dict.fromkeys(failures)) or 'competing sheets')
        if audits:
            return dict(status='blocked',reason=reason,registration_attempts=audits)
        raise ValueError(reason)
    return selected


def place_floors(topo,site,out):
    if len(site['structures']) > 1:
        from multi_building import place_buildings
        folder=Path(site['city_dir'])
        report=json.loads((folder/'report.json').read_text())
        found=candidates(report,folder)
        if len(found)!=1 or found[0][0]['sha256']!=site['permit_sha256']:
            raise ValueError('Multiple building sheets need verified revision reconciliation')
        return place_buildings(topo, site, out, found[0][1])
    folder=Path(site['city_dir'])
    report=json.loads((folder/'report.json').read_text())
    if len(site['structures']) == 1 and 'setback_placement' in site['structures'][0]:
        found = candidates(report, folder)
        if len(found) != 1 or found[0][0]['sha256'] != site['permit_sha256']:
            raise ValueError('Checked slab and floor plans need the same verified Record Set')
        from resume_slab_stack import replay
        from witnessed_stack import discover_stack
        with pymupdf.open(found[0][1]) as doc:
            sheets = discover_stack(doc)
            result = replay(doc, topo, site, sheets['floors'], sheets['stair_notes'], sheets['elevations'])
        result['checks']['sheet_selection'] = sheets
        return result
    if (report.get('parser') or {}).get('status')!='provisional':
        raise ValueError('No current verified vector floor-plan parse')
    house=json.loads((folder/'house.json').read_text())
    if house.get('permit_source',{}).get('sha256')!=report.get('sha256'):
        raise ValueError('Floor geometry does not match City source hash')
    found=candidates(report,folder)
    if len(found)!=1 or found[0][0]['sha256']!=site['permit_sha256']:
        raise ValueError('Mixed or revised floor/elevation sheets need verified revision reconciliation')
    parsed=house.get('floors',[])
    if not parsed or any(not x.get('ok') for x in house['scale_log']):
        raise ValueError('No usable floor plan')
    manifest=json.loads((folder/'sheets.json').read_text())
    result={'status':'blocked', 'reason':'No safely registered floor plan', 'address':topo['address'], 'permit_number':site['permit_number'],
            'site_generated_at':site['generated_at'],'checks':{}}
    with pymupdf.open(found[0][1]) as doc:
        for row in house['scale_log']:
            controls = dimension_scale_control(doc[row['page']-1], row['scale_ppf'])
            if row['scale_src'].startswith('ASSUMED') and not controls:
                raise ValueError(f'No dimension-verified scale for floor sheet p{row["page"]}')
            if controls:
                row['dimension_controls'] = controls
                if row['scale_src'].startswith('ASSUMED'):
                    row['scale_src'] = f'pdf:p{row["page"]}:written dimensions on both axes'
        result['checks']['scale'] = house['scale_log']
        elev=[p['page'] for p in manifest['pages'] if p['kind'] in ('elevations','sections')]
        if len(parsed)==2:
            if parsed[1].get('datum_src'):
                result['checks']['rise']={'rise_ft':parsed[1]['z'],'src':parsed[1]['datum_src']}
            else:
                result['checks']['rise']=story_rise(doc,elev)
    if not site['structures']:
        # Preserve locally measured source checks even when the global site
        # transform cannot be applied to the building shell.
        from roof_compile import compile_permit_roof
        result['checks']['story_registration'] = [dict(level=f['level'],source=f.get('registration_src')) for f in parsed[1:]]
        result['checks']['stairs'] = [dict(level=f['level'],built=len(f.get('stairs',[])),
            candidate_count=len(f.get('stair_candidates',[])), assemblies=[
                dict(risers=s.get('risers'), flights=len(s.get('flights',[])),
                     landings=len(s.get('landings',[])), source=s.get('src')) for s in f.get('stairs',[])]) for f in parsed]
        try:
            roof = compile_permit_roof(found[0][1], house)
            if roof:
                result['checks']['unplaced_roof'] = dict(errors=roof['errors'], facets=len(roof['facets']),
                                                         method=roof.get('method'), audit=roof.get('audit'))
        except ValueError as exc:
            result['checks']['unplaced_roof'] = dict(errors=[str(exc)])
        return {**result,'reason':'No verified building footprint on the registered site sheet'}
    structure=site['structures'][0]
    # Legacy mixed-site receipts retained the slab cut IDs but not the porch
    # polygons. Rehydrate from the same verified vector evidence, not room ink.
    audit = site.get('outline_diagnostics', {}).get('shape_check', {})
    if 'porch_footprints' not in structure and audit.get('porch_paths'):
        from mixed_site_shape import recover_cached_porches
        with pymupdf.open(found[0][1]) as doc:
            structure = {**structure, 'porch_footprints':recover_cached_porches(doc, site, audit, structure)}
    ffe=structure['ground_ffe_ft']
    if ffe is not None:
        result['checks']['design_ffe_ft_sheet']=ffe
        result['checks']['grade_if_same_datum']=grade_contact(topo['terrain'], structure['footprint'],ffe)
        result['checks']['grade_if_same_datum']['datum_verified']=False
    shape=Polygon(structure['footprint'])
    floor_area=Polygon(parsed[0]['outline']).area
    result.update(floor_outline_sqft=round(floor_area,2),site_footprint_sqft=round(shape.area,2))
    wall_fit=False
    try:
        if frame := structure.get('floor_frame_to_local'):
            origin_xy, x_axis, y_axis = frame
            def transform(p):
                return [origin_xy[i]+p[0]*(x_axis[i]-origin_xy[i])+p[1]*(y_axis[i]-origin_xy[i]) for i in (0,1)]
            wall_fit = True
            result['checks']['footprint_categories'] = site['outline_diagnostics']
        else:
            transform,error=fit_footprint(parsed[0]['outline'],shape)
            result['checks']['floor_to_site_max_in']=round(error*12,2)
    except ValueError as exc:
        if 'ambiguous' in str(exc):
            return {**result,'reason':str(exc)}
        try:
            transform,audit=fit_floor_walls(parsed[0]['walls'],shape)
        except ValueError as wall_error:
            return {**result,'reason':str(wall_error)}
        wall_fit=True
        xy=Polygon([transform(p) for p in parsed[0]['outline']])
        result['checks']['shell_disagreement']={'extra_sqft':round(xy.difference(shape).area,2),
                                               'missing_sqft':round(shape.difference(xy).area,2)}
        result['checks']['floor_to_site_wall_faces']=audit
    from roof_compile import compile_permit_roof, place_roof, reconcile_ground
    from permit_windows import audit_banister_elevations, reconcile_windows
    from roof_record_sets import HANK
    with pymupdf.open(found[0][1]) as doc:
        if house['permit_source']['sha256']==HANK:
            from roof_compile import sheet_origin
            from hank_upper_envelope import source_envelopes, restrict_upper_ink
            upper=parsed[1]
            x,y=sheet_origin(doc,dict(floor_page=4, labels=('LOFT','M. BATH'), sheet_delta=(0,0)),upper)
            conditioned,balcony=source_envelopes(doc[3],lambda u,v:((u-x)/18,(y-v)/18),(87,89))
            from hank_opening_audit import reviewed_openings
            original=[list(f['openings']) for f in parsed]
            result['checks']['upper_envelope']=restrict_upper_ink(upper,conditioned,balcony)
            audit=reviewed_openings(doc,parsed,original)
            closed={r['id'] for r in audit if r['status']!='unresolved host'}
            result['checks']['hank_openings']=audit
            pending=result['checks']['upper_envelope']['unresolved_opening_ids']
            result['checks']['upper_envelope']['unresolved_opening_ids']=[o for o in pending if o not in closed]
        try:
            window_audit = reconcile_windows(doc, house['permit_source']['sha256'], house)
        except ValueError as exc:
            window_audit = {'error': str(exc)}
        if isinstance(window_audit,list):
            result['checks']['window_elevations'] = audit_banister_elevations(doc, house)
    if window_audit is not None:
        result['checks']['windows'] = window_audit
    roof = None
    try:
        roof = compile_permit_roof(found[0][1], house)
        if roof:
            result['checks']['roof'] = dict(errors=roof['errors'], limitations=roof['limitations'],
                                            facets=len(roof['facets']), walls=len(roof['walls']))
            if roof.get('method'):
                result['checks']['roof'].update(method=roof['method'], audit=roof['audit'],
                                                status='unverified' if roof['errors'] else 'preview')
    except ValueError as exc:
        result['checks']['roof'] = dict(errors=[str(exc)])
    ground_outline = structure['footprint'] if wall_fit else [transform(p) for p in parsed[0]['outline']]
    ground_source = structure['src'] if wall_fit else parsed[0]['outline_src']
    if roof and roof['areas']:
        try:
            reconciled = reconcile_ground(roof['areas'], parsed[0], transform, shape)
            if reconciled:
                shape, result['checks']['footprint_categories'] = reconciled
                ground_outline = list(shape.exterior.coords)[:-1]
                ground_source = 'pdf:p3:conditioned plus garage area diagram'
                wall_fit = True
        except ValueError as exc:
            result['checks']['footprint_categories'] = dict(error=str(exc))
    result['ground_preview']={'outline':ground_outline,'source':ground_source}
    outline_fallback = site.get('placement_route') == 'city_building_outline'
    if outline_fallback:
        result['checks']['city_footprint'] = site['footprint_fit']
    if any(not level.get('registration_src') for level in parsed[1:]):
        return {**result,'reason':'Upper-floor horizontal registration is not independently supported; parser may center upper floors provisionally'}
    if any(not level.get('datum_src') for level in parsed[1:]):
        return {**result,'reason':'Not all upper floors have a source-backed vertical datum'}
    if ffe is None and not (outline_fallback and structure.get('clearance_src')):
        return {**result,'reason':'No written finished floor elevation or documented clearance tied to the footprint'}
    datum=site.get('benchmark_navd88')
    perimeter=result['ground_preview']['outline']
    floor, grade=terrain_floor(topo['terrain'],perimeter,ffe,datum,
                               structure.get('average_clearance_ft'),structure.get('minimum_clearance_ft'))
    if floor is None:
        return {**result,'reason':'No verified datum or documented relative clearance to place the floor'}
    if grade['below_grade']:
        return {**result,'reason':'Design finished floor falls below LiDAR ground at the perimeter'}
    grade['source']=datum if grade['datum_verified'] else structure.get('clearance_src',structure['src'])
    result['checks']['terrain_grade']=grade
    origin=topo['terrain']['origin_elevation_ft']
    foundation={'perimeter':[[x,y,z-origin] for x,y,z in terrain_perimeter(topo['terrain'],perimeter)],
                'top_ft': floor-origin, 'src':' + '.join(dict.fromkeys((structure['src'],grade['source'],topo['terrain']['src'])))}
    floors=deepcopy(parsed)
    for fl in floors:
        fl['outline']=[transform(p) for p in fl['outline']]
        for wall in fl['walls']:
            wall['a'],wall['b']=transform(wall['a']),transform(wall['b'])
        for key in ('rooms','fixtures','stairs','local_steps','stair_openings','preview_cap_faces','uncounted_floor_faces'):
            for obj in fl.get(key,[]):
                for part in (obj,*obj.get('flights',[]),*obj.get('landings',[])):
                    if 'poly' in part:
                        part['poly']=[transform(p) for p in part['poly']]
                    if support := part.get('exterior_support'):
                        support['poly']=[transform(p) for p in support['poly']]
                    if 'holes' in part:
                        part['holes']=[[transform(p) for p in ring] for ring in part['holes']]
                    if 'run_dir' in part:
                        zero, end=transform((0,0)), transform(part['run_dir'])
                        part['run_dir']=[b-a for a,b in zip(zero,end)]
                    if 'rot' in part:
                        a,b=transform((0,0)),transform((10,0))
                        part['rot']+=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        for key in ('labels','labeled_spaces'):
            for label in fl.get(key,[]):
                label['at']=transform(label['at'])
        fl['z']+=floor-origin-parsed[0]['z']
    if wall_fit:
        from shapely.geometry import LineString
        ground=floors[0]
        ground['outline']=ground_outline
        ground['outline_src']=ground_source+':building footprint'
        ground['walls']=[w for w in ground['walls'] if shape.buffer(.8).covers(LineString([w['a'],w['b']]))]
        wall_ids={w['id'] for w in ground['walls']}
        ground['openings']=[o for o in ground['openings'] if o['wall'] in wall_ids]
        rooms=[]
        for room in ground['rooms']:
            clipped=Polygon(room['poly'],room.get('holes',[])).buffer(0).intersection(shape)
            for i,p in enumerate(getattr(clipped,'geoms',[clipped])):
                if p.geom_type=='Polygon' and p.area>1:
                    rooms.append({**room,'id':room['id'] if not i else f'{room["id"]}-site-{i}',
                                  'poly':list(p.exterior.coords)[:-1], 'holes':[list(r.coords)[:-1] for r in p.interiors]})
        # Retain separately drawn porch slabs without treating them as conditioned
        # outline or moving the foundation. A nominal level is preview only.
        for index, row in enumerate(structure.get('porch_footprints', [])):
            slab = Polygon(row['poly'])
            hits = [label for label in ground.get('labeled_spaces', [])
                    if re.fullmatch(r'(?:FRONT |REAR |COVERED )?PORCH', label['text'], re.I)
                    and slab.covers(Point(label['at']))]
            if not slab.is_valid or len(hits) > 1:
                continue
            label = hits[0] if hits else None
            room = dict(id=f'permit-porch-{index}', name='porch', poly=row['poly'],
                        area_sf=round(slab.area,2), src=row['src'], labels=[label['text']] if label else [],
                        datum_status='preview only: porch finish datum not independently verified')
            if label:
                label.update(room_id=room['id'], status='assigned')
                rooms.append(room)
            else:
                ground.setdefault('uncounted_floor_faces', []).append(room)
        ground['rooms']=rooms
        ground['fixtures']=[f for f in ground['fixtures'] if shape.covers(Polygon(f['poly']).representative_point())]
    floors[0]['datum_src']=datum or f'{grade["source"]}: permit clearance applied to LiDAR terrain'
    shell = {**house, 'floors':floors}
    if frame and len(floors)==2:
        from roof_compile import story_band
        shell['story_bands'] = [story_band(floors[0], floors[1], Polygon(floors[1]['outline']),
                                            floors[1]['registration_src'])]
    upper_rows = [r for r in (roof or {}).get('areas', []) if r['kind']=='upper_conditioned' and r['outline']]
    if len(floors)==2 and len(upper_rows)==1:
        from roof_compile import registered_area, story_band
        row = upper_rows[0]
        try:
            rim, audit = registered_area(row, parsed[1])
            mapped = Polygon([transform(p) for p in rim.exterior.coords])
            shell['story_bands'] = [story_band(floors[0],floors[1],mapped,row['src'])]
            result['checks']['story_band'] = {**audit,'outline_sqft':round(mapped.area,2),
                                              'depth_in':round((floors[1]['z']-floors[0]['z']-floors[0]['ceiling'])*12,2)}
        except ValueError as exc:
            result['checks']['story_band'] = dict(error=str(exc))
    if 'upper_envelope' in result['checks']:
        from roof_compile import story_band
        upper_outline=Polygon(floors[1]['outline'])
        shell['story_bands']=[{**story_band(floors[0],floors[1],upper_outline,'pdf:p4:upper enclosed perimeter'),
                               'align_wall_faces':True}]
    roof_errors = result['checks'].get('roof',{}).get('errors',[])
    if roof and not roof_errors:
        placed=place_roof(roof,transform,floor-origin-parsed[0]['z'])
        shell.update(roof_facets=placed['facets'],roof_walls=placed['walls'])
        if placed.get('story_bands'):
            shell['story_bands']=placed['story_bands']
        if placed.get('members'):
            shell['roof_members']=placed['members']
        if placed.get('details'):
            shell['roof_details']=placed['details']
        if placed.get('exterior_slabs'):
            shell['exterior_slabs']=placed['exterior_slabs']
        if house['permit_source']['sha256']==HANK:
            from permit_envelope import cut_assembled_glazing
            cut_assembled_glazing(floors[1], [row for row in placed['walls']
                                   if row.get('material')=='glass' and row['name'].startswith('Dormer window')])
        if len(upper_rows)==1 and result['checks'].get('story_band',{}).get('wall_supported_fraction')==1:
            # The independently registered conditioned perimeter includes
            # exterior runs omitted by the paired-wall parser. Use it for
            # the wall above the plate as well, not just the slab edge.
            from permit_envelope import facade_skin, trim_skin
            from shapely.geometry.polygon import orient
            upper=floors[1]
            attics={**upper,'z':upper['z']+upper['ceiling'],'openings':[]}
            registered_roofs=[f for f in placed['facets'] if f['name'].startswith('Upper hip')]
            if registered_roofs:
                ridge=max(p[2] for f in registered_roofs for p in f['vertices'])
                ring=list(orient(mapped).exterior.coords)
                source=upper_rows[0]['src']+'; '+registered_roofs[0]['src']
                placed['walls'].extend(trim_skin(facade_skin(ring,attics,ridge,source),
                                                 registered_roofs,require_roof=True))
        from stepped_permit_roof import apply_wall_exclusions
        for fl in floors:
            exclusions = apply_wall_exclusions(fl, roof)
            if exclusions:
                result['checks'].setdefault('excluded_preview_walls', {})[fl['level']] = exclusions
            skins=[f for f in placed['facets'] if
                   (f['wall_level']==fl['level'] if 'wall_level' in f else (
                       max(v[2] for v in f['vertices']) >= fl['z'] and
                       (fl is floors[-1] or max(v[2] for v in f['vertices']) <= floors[fl['level']+1]['z'])))]
            if skins:
                from roof_wall_clip import clip_story_walls
                enclosure = None
                contain_exterior = False
                if fl['level'] in roof.get('envelopes', {}):
                    from shapely.geometry import shape as geo_shape
                    from shapely.ops import transform as geo_transform
                    enclosure = geo_transform(lambda xs, ys: tuple(zip(*(transform(p) for p in zip(xs,ys)))),
                                              geo_shape(roof['envelopes'][fl['level']]))
                    contain_exterior = True
                if house['permit_source']['sha256']==HANK:
                    if fl['level']==0:
                        with pymupdf.open(found[0][1]) as doc:
                            x,y=sheet_origin(doc,{'floor_page':3,'labels':('GARAGE','KITCHEN'),'sheet_delta':(0,0)},parsed[0])
                            enclosure,=source_envelopes(doc[2],lambda u,v:transform(((u-x)/18,(y-v)/18)),(97,))
                        # Match the base to the drawn wall face, not the adjacent site-plan stroke.
                        foundation['perimeter']=[[x,y,z-origin] for x,y,z in terrain_perimeter(topo['terrain'],list(enclosure.exterior.coords)[:-1])]
                    else:
                        enclosure=Polygon(fl['outline'])
                if enclosure is not None and not contain_exterior:
                    # Conditioned finish slabs must not peek through the face
                    # or show below the foundation; preserve the open balcony.
                    for room in fl['rooms']:
                        if room['id']=='permit-balcony':
                            continue
                        poly=Polygon(room['poly'],room.get('holes',[]))
                        clipped=poly.intersection(enclosure.buffer(-.004,join_style=2))
                        if clipped.geom_type=='Polygon' and not clipped.is_empty:
                            room.update(poly=list(clipped.exterior.coords)[:-1],holes=[list(h.coords)[:-1] for h in clipped.interiors])
                result['checks'].setdefault('roof_clipped_walls',{})[fl['level']]=clip_story_walls(
                    fl,skins,enclosure,contain_exterior=contain_exterior)
    unresolved = list(result['checks'].get('upper_envelope',{}).get('unresolved_opening_ids',[]))
    for fl in floors:
        lengths = {w['id']:math.dist(w['a'],w['b']) for w in fl['walls']}
        for opening in fl['openings']:
            length = lengths.get(opening['wall'])
            if length is None or opening['at']<-.001 or opening['width']<=0 or opening['at']+opening['width']>length+.001:
                unresolved.append(opening['id'])
    result['checks']['unresolved_opening_hosts'] = unresolved
    notes = list(filter(None, (
        f'{len(unresolved)} opening spans need permit jamb reconciliation' if unresolved else None,
        'Permit window schedule unresolved' if isinstance(window_audit,dict) else None,
        'Permit window elevation check unresolved' if any(r['status'] not in ('pass','rejected: continuous wall')
            for r in result['checks'].get('window_elevations',[])) else None,
        'Interstory band unresolved' if 'error' in result['checks'].get('story_band',{}) else None,
        'Grade estimated from terrain' if grade['estimated'] else None,
        'Porch finish datum not independently verified' if structure.get('porch_footprints') else None,
        'Floor shell differs from the site footprint' if wall_fit and ground_source == structure['src'] else None,
        'Permit roof reconstruction incomplete' if roof_errors or (roof and roof['limitations']) else None,
    )))
    reason='; '.join(notes) or None
    return {**result,'status':'ready' if reason is None else 'preview','reason':reason,'house':shell,
            'foundation':foundation,'foundation_status':'Terrain-contact envelope, not structural or as-built verification',
            'shell_source':ground_source}
