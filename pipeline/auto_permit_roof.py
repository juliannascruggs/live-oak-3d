"""Conservative roof reconstruction from architectural vector sheets.

No per-address data. A closed ink shape alone is not a roof: it must have
an attached pitch arrow, an unambiguous wall registration, and independent
height controls in a side drawing. Unsupported sheets remain unverified.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from math import dist
import re
from statistics import median

import pymupdf
from shapely import constrained_delaunay_triangles, set_precision
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from permit_roof import check_shell, height

SCALE = re.compile(r'(\d+/\d+)\s*["”]\s*=\s*1\s*[\'’]\s*[-–]?\s*0\s*["”]')
DIM = re.compile(r"(-?\d+)\s*'\s*-?\s*(\d+)?\s*(\d+/\d+)?\s*\"")
PITCH = re.compile(r"(\d+(?:\.\d+)?(?:\s+\d+/\d+)?|\d+/\d+)\s*(?:[:/]\s*12|\"\s*/\s*1'\s*-\s*0\")")
ROOF_TITLE = re.compile(r'(?:\d+\s+)?(?:[A-Z]\s*-\s*)?(?:COMPOSITE\s+)?ROOF (?:PLAN|LAYOUT)$')
GROUND = re.compile(r'(?:LEVEL\s*1|FIRST FLOOR|(?:GROUND|1ST|FIRST)[ .-]+F(?:IN(?:ISHED)?)?[ .-]*F(?:LOOR)?\.?|F\.?F\.?E\.?)$')
PLATE = re.compile(r'(?:T\.?O\.?P\.?|TOP OF PLATE|LEVEL \d+ TOP|PLATE HEIGHT)(?:\s*L?\d+)?$')
EAVE = re.compile(r'(?:T\.?O\.?\s*)?(?:ROOF\s+)?EAVES?(?: HEIGHT)?$')
RIDGE = re.compile(r'(?:T\.?O\.?\s*)?(?:ROOF\s+)?RIDGE(?: HEIGHT)?$')


def text_rows(page):
    for block in page.get_text('dict', flags=pymupdf.TEXTFLAGS_TEXT)['blocks']:
        for row in block.get('lines', ()):
            yield ' '.join(''.join(s['text'] for s in row['spans']).upper().split()), row['bbox']


def center(box):
    return ((box[0]+box[2])/2, (box[1]+box[3])/2)


def segments(path):
    for op, *items in path['items']:
        if op == 'l':
            yield tuple(items[0]), tuple(items[1])
        elif op in ('re','qu'):
            r = items[0]
            ring = [tuple(p) for p in ((r.tl,r.tr,r.br,r.bl) if op=='re' else (r.ul,r.ur,r.lr,r.ll))]
            yield from zip(ring, ring[1:]+ring[:1])


def loops(path, grid=.04):
    lines = [set_precision(LineString((a,b)),grid) for a,b in segments(path) if dist(a,b)>grid/2]
    if not lines:
        return []
    return list(polygonize(unary_union(lines)))


def printed_scales(rows):
    return {float(Fraction(m[1]))*72 for t,_ in rows for m in SCALE.finditer(t)}


def ppf(rows):
    scales = printed_scales(rows)
    if len(scales) == 1:
        return scales.pop()
    raise ValueError('Roof or elevation drawing has no unique printed scale')


def floor_frame(doc, house, floor):
    """Recover PDF-to-floor translation with text controls not used by the roof fit."""
    rec = [r for r in house.get('scale_log',[]) if r.get('level')==floor['level'] and r.get('ok') and
           not r.get('scale_src','ASSUMED').upper().startswith('ASSUMED')]
    if len(rec)!=1:
        raise ValueError('Ground floor lacks verified sheet and scale')
    n,scale=rec[0]['page'],rec[0]['scale_ppf']
    page=doc[n-1]
    labels=Counter(l['text'] for l in floor.get('labels',[]))
    rows=defaultdict(list)
    for text,bbox in text_rows(page):
        at=center(bbox)
        if not any(dist(at,p)<.1 for p in rows[text]):
            rows[text].append(at)
    controls=[]
    for l in floor.get('labels',[]):
        t=l['text']; xy=rows[' '.join(t.upper().split())]
        if labels[t]!=1 or len(xy)!=1:
            continue
        x,y=xy[0]; u,v=l['at']
        controls.append((x-u*scale,y+v*scale))
    best=max(([q for q in controls if dist(p,q)<.12*scale] for p in controls),key=len,default=[])
    if len(best)<3 or len(best)<len(controls)*.7:
        raise ValueError('Floor sheet origin failed independent label agreement')
    return n, scale, tuple(map(median,zip(*best)))


def arrow_controls(drawings, rows, scale):
    stems=[(a,b) for d in drawings if d['type']=='s' and len(d['items'])==1
           for a,b in segments(d) if .7*scale < dist(a,b) < 6*scale]
    heads=[]
    for d in drawings:
        if d['type'] not in ('f','fs') or d.get('fill') is None or max(d['fill'])>.2:
            continue
        if len(d['items']) not in (2,3,4):
            continue
        a=[tuple(p) for ab in segments(d) for p in ab]; unique=[]
        for p in a:
            if not any(dist(p,q)<.05 for q in unique):
                unique.append(p)
        if len(unique)!=3:
            continue
        for p,q in stems:
            for tip,tail in ((p,q),(q,p)):
                if not any(dist(tip,r)<.15 for r in unique):
                    continue
                edge=[r for r in unique if dist(tip,r)>=.15]
                mid=tuple(map(median,zip(*edge)))
                dx,dy=(tip[i]-tail[i] for i in (0,1)); run=dist(tip,tail)
                u,v=dx/run,dy/run
                ax,ay=tip[0]-mid[0],tip[1]-mid[1]
                if ax*u+ay*v < .1*scale or abs(ax*v-ay*u)>.035*scale:
                    continue
                heads.append((LineString((tip,tail)),(-u,-v),d['seqno']))
    heads.extend(open_chevrons(drawings, stems, scale))
    out=[]
    for t,box in rows:
        p=PITCH.fullmatch(t)
        if not p:
            continue
        value=sum(float(Fraction(part)) for part in p[1].split())/12
        x=Point(center(box))
        candidates=sorted((line.distance(x),i) for i,(line,_,_) in enumerate(heads) if line.distance(x)<2*scale)
        if not candidates or (len(candidates)>1 and candidates[1][0]-candidates[0][0]<.08*scale):
            continue
        line,(u,v),seq=heads[candidates[0][1]]
        out.append((line.interpolate(.5,normalized=True),(u*value,v*value),seq))
    return out


def open_chevrons(drawings, stems, scale):
    """Match a symmetric open arrowhead to the end of its actual shaft."""
    from math import hypot

    arms=defaultdict(dict)
    for d in drawings:
        if d['type']!='s':
            continue
        for a,b in segments(d):
            if .35*scale < dist(a,b) < 1.5*scale:
                for tip,tail in ((a,b),(b,a)):
                    arms[tuple(round(v,2) for v in tip)].setdefault(tail,d['seqno'])
    out=[]
    tips=[(p,edges) for p,edges in arms.items() if len(edges)==2]
    for end,start in (pair for a,b in stems for pair in ((a,b),(b,a))):
        run=dist(start,end)
        u,v=((end[i]-start[i])/run for i in (0,1))
        matches=[]
        for tip,edges in tips:
            dx,dy=(tip[i]-end[i] for i in (0,1))
            if abs(dx*v-dy*u)>.025*scale or abs(dx*u+dy*v)>.12*scale:
                continue
            back,cross=zip(*[((tip[0]-x)*u+(tip[1]-y)*v,(tip[0]-x)*v-(tip[1]-y)*u) for x,y in edges])
            if (min(back)<.15*scale or abs(back[0]-back[1])>.05*scale or
                    cross[0]*cross[1]>=0 or min(map(abs,cross))<.25*scale or abs(sum(cross))>.05*scale):
                continue
            matches.append((hypot(dx,dy),tip,min(edges.values())))
        if matches:
            _,tip,seq=min(matches)
            out.append((LineString((tip,start)),(-u,-v),seq))
    return out


def stroke_roof_candidates(drawings, arrows, scale):
    """Polygonize line-only candidates without treating them as height-verified faces."""
    lines = [set_precision(LineString((a,b)),scale/150) for d in drawings
             if d['type']=='s' and d.get('color')==(0,0,0) and .03*scale <= (d.get('width') or 0) <= .10*scale
             and d.get('dashes') in (None,'','[] 0')
             for a,b in segments(d) if dist(a,b)>=.7*scale]
    if not lines:
        return []
    out=[]
    for p in polygonize(unary_union(lines)):
        hits=[g for point,g,_ in arrows if p.contains(point)]
        if p.area>=12*scale**2 and hits and all(dist(hits[0],g)<.005 for g in hits):
            out.append(p)
    return out


def roof_cells(page, rows, scale, drawings):
    """Use filled face loops; arrows must be inside their own bounded face."""
    arrows=arrow_controls(drawings,rows,scale)
    cells=[]
    for d in drawings:
        if d.get('fill') is None or min(d['fill'])<.55 or d['rect'].width<2*scale or d['rect'].height<2*scale:
            continue
        for poly in loops(d):
            if poly.area < 12*scale**2:
                continue
            hits=[(g,k) for pt,g,k in arrows if poly.covers(pt)]
            if not hits or any(dist(hits[0][0],g)>.005 for g,k in hits):
                continue
            if any(poly.symmetric_difference(existing).area < .03*scale**2 for existing,*_ in cells):
                continue
            cells.append((poly,hits[0][0],d['seqno'],[k for _,k in hits]))
    if not cells:
        raise ValueError(f'pdf:p{page.number+1}: no closed vector faces with attached slope arrows')
    return cells


def plan_skylights(cells, rows):
    """Match unambiguous SKYLIGHT labels to holes, without filling other voids."""
    labels=[Point(center(b)) for t,b in rows if t=='SKYLIGHT']
    candidates=[(i,Polygon(ring)) for i,(poly,*_) in enumerate(cells) for ring in poly.interiors]
    matches=defaultdict(list)
    for point in labels:
        hits=[idx for idx,(_,hole) in enumerate(candidates) if hole.contains(point)]
        if len(hits)==1:
            i,hole=candidates[hits[0]]
            if not any(hole.equals(other) for other in matches[i]):
                matches[i].append(hole)
    return matches


def register_roof(cells, origin, scale, plan_scale, roof_ink, floor_ink):
    """Fit translated homologous lines and verify distinct held-out runs."""
    def axial(lines):
        out=[{},{}]
        for a,b in lines:
            for i in (0,1):
                j=1-i
                if abs(a[i]-b[i])<.025 and abs(a[j]-b[j])>=5:
                    k=tuple(round(z,2) for z in ((a[i]+b[i])/2,*sorted((a[j],b[j]))))
                    out[i][k]=k
        return [sorted(g.values(), key=lambda v: (-(v[2]-v[1]),v))[:100] for g in out]
    def converted(paths,s):
        return [((a[0]/s,-a[1]/s),(b[0]/s,-b[1]/s)) for p in paths
                if p['type']=='s' and len(p['items'])<80 and p.get('color') and max(p['color'])<.8
                for a,b in segments(p)]
    roof=unary_union([p for p,*_ in cells]); x0,y0,x1,y1=roof.bounds
    src=axial([(a,b) for a,b in converted(roof_ink,plan_scale)
               if all(x0-plan_scale<a[0]*plan_scale<x1+plan_scale and -y1-plan_scale<a[1]*plan_scale<-y0+plan_scale for a in (a,b))])
    target=axial(converted(floor_ink,scale))
    # Reserve spatially distinct source stations, not duplicate overprints.
    fit, held = [], []
    for axis in src:
        stations = sorted({round(run[0]*4) for run in axis})
        withheld = set(stations[1::3])
        held.append([r for r in axis if round(r[0]*4) in withheld])
        fit.append([r for r in axis if round(r[0]*4) not in withheld])
    shifts=[]
    for j in (0,1):
        votes=Counter()
        for a,l,h in fit[j]:
            for b,u,v in target[j]:
                # Complete same-length wall-line witnesses, not eave extrema.
                if abs((h-l)-(v-u)) < .12:
                    diff=(b-a,(u+v-h-l)/2) if j==0 else ((u+v-h-l)/2,b-a)
                    votes[tuple(round(x*20) for x in diff)]+=1
        shifts.append(votes)
    candidates={(x+i,y+j) for vs in shifts for x,y in vs for i in (-1,0,1) for j in (-1,0,1)}
    def counts(runs,x,y):
        hits=[]
        for j in (0,1):
            a,b=(x/20,y/20) if j==0 else (y/20,x/20)
            hits.append(len({round(k*4) for k,l,h in runs[j] if any(
                max(abs(k+a-r),abs(l+b-u),abs(h+b-v))<.09 for r,u,v in target[j])}))
        return hits
    ranks=[]
    for x,y in candidates:
        hits=counts(fit,x,y)
        if min(hits)>=1:
            ranks.append((sum(hits),x,y))
    ranks.sort(reverse=True)
    if not ranks:
        raise ValueError('Roof registration lacks homologous wall witnesses on both axes')
    count,x,y=ranks[0]
    if any(count-n<2 and dist((x,y),(a,b))>4 for n,a,b in ranks):
        raise ValueError('Roof-to-floor wall alignment is ambiguous')
    validation=counts(held,x,y)
    if min(validation)<1 or count+sum(validation)<4:
        raise ValueError('Withheld roof-to-floor runs do not agree on both axes')
    delta=(x/20-origin[0]/scale,y/20+origin[1]/scale)
    tx,ty=delta
    return lambda p:(p[0]/plan_scale+tx,-p[1]/plan_scale+ty), dict(
        wall_stations=count, withheld_stations_per_axis=validation, offset_ft=delta)


def side_controls(doc, excluded):
    """Require explicitly named datums, with a scaled vertical agreement check."""
    out=[]
    for p in doc:
        if p.number in excluded:
            continue
        rows=list(text_rows(p))
        if not any('ELEVATION' in t and len(t)<60 for t,_ in rows):
            continue
        scales=printed_scales(rows)
        if any('SCALE IS 1/2 OF WHAT IS NOTED' in t for t,_ in rows):
            scales |= {s/2 for s in scales}
        for scale in sorted(scales):
            vals=defaultdict(list)
            for t,r in rows:
                kind=next((k for k,p in [('ground',GROUND),('plate',PLATE),('eave',EAVE),('ridge',RIDGE)] if p.fullmatch(t)),None)
                if not kind:
                    continue
                matches=[(abs(center(b)[1]-center(r)[1]),m,center(b)[1]) for s,b in rows if (m:=DIM.fullmatch(s))
                         and abs(b[0]-r[0])<scale*.35 and 0<center(b)[1]-center(r)[1]<scale*1.15]
                if matches:
                    _,m,y=min(matches,key=lambda item:item[0]); f,i,fr=m.groups()
                    vals[kind].append((int(f)+(int(i or '0')+float(Fraction(fr or '0')))/12,y,r[0]))
            for f,y,x in vals['ground']:
                z={k:sorted({round(v-f,6) for v,r,u in vs if abs(u-x)<scale*.35
                             and abs((y-r)/scale-(v-f))<.25}) for k,vs in vals.items()}
                if all(z.get(k) for k in ('plate','eave','ridge')) and (p.number+1,z) not in out:
                    out.append((p.number+1,z))
    if not out:
        raise ValueError('Elevation sheets lack matched floor, plate, eave and ridge controls')
    return out


def solve_cells(cells, source, controls, datum, glazing=None):
    """Solve continuity across drawn shared edges, then bind to elevation eave(s)."""
    graph=defaultdict(list)
    for i,(a,eq,*_) in enumerate(cells):
        for j in range(i):
            b,other,*_=cells[j]
            if a.intersection(b).area>.035:
                raise ValueError('Roof plan has overlapping or ambiguous face ownership')
            edge=a.boundary.intersection(b.boundary)
            for line in getattr(edge,'geoms',[edge]):
                if line.geom_type!='LineString' or line.length<.1:
                    continue
                offsets=[height((*eq,0),p)-height((*other,0),p) for p in line.coords]
                if max(offsets)-min(offsets)>.055:
                    raise ValueError('Drawn ridge/valley is inconsistent with the pitch arrows')
                d=median(offsets); graph[i].append((j,d)); graph[j].append((i,-d))
    solved={0:0.}; todo=[0]
    while todo:
        i=todo.pop()
        for j,d in graph[i]:
            z=solved[i]+d
            if j not in solved:
                solved[j]=z; todo.append(j)
            elif abs(solved[j]-z)>.065:
                raise ValueError('Roof planes do not close consistently around a junction')
    if len(solved)!=len(cells):
        raise ValueError('Separate roof tiers need their own elevation and attachment controls')
    extent=[height((*g,solved[i]),p) for i,(poly,g,*_) in enumerate(cells) for p in poly.exterior.coords]
    rise=max(extent)-min(extent)
    options={(e,r) for _,z in controls for e in z['eave'] for r in z['ridge'] if abs(e+rise-r)<.25}
    if len(options)!=1:
        raise ValueError(f'Roof rise {rise:.2f} ft does not match a unique elevation eave/ridge pair within 3 in')
    eave,_=options.pop(); base=eave+datum-min(extent)
    facets=[]
    for i,(poly,g,path,arrows) in enumerate(cells):
        eq=(*g,solved[i]+base)
        # Glaze only explicitly labeled skylights; leave other holes in the skin.
        parts=constrained_delaunay_triangles(poly).geoms if poly.interiors else [poly]
        provenance=f'{source}; roof face path {path}; slope arrows {arrows}'
        for part in parts:
            facets.append(dict(name='Permit roof face',src=provenance,
                               pitch=dist(g,(0,0)),vertices=[(*p,round(height(eq,p),7)) for p in list(part.exterior.coords)[:-1]]))
        for part in (glazing or {}).get(i,()):
            facets.append(dict(name='Permit skylight',src=f'{provenance}; SKYLIGHT label',material='glass',
                               pitch=dist(g,(0,0)),vertices=[(*p,round(height(eq,p),7)) for p in list(part.exterior.coords)[:-1]]))
    return facets


def compile_auto_roof(doc, house):
    from roof_compile import roof_closures
    def result(*, error=None, facets=(), walls=(), audit=None):
        return dict(facets=list(facets),walls=list(walls),members=[],areas=[],errors=[error] if error else [],
                    method='automatic vector permit', audit=audit,
                    limitations=[] if error else ['Automatic permit roof; exterior sightline and secondary assembly checks required'])
    audit={}
    try:
        pages=[(p.number,list(text_rows(p))) for p in doc]
        titled=[(n,r) for n,r in pages if any(ROOF_TITLE.fullmatch(t) for t,_ in r)]
        audit['roof_candidate_pages']=[n+1 for n,_ in titled]
        plans=[(n,r) for n,r in titled if any(PITCH.fullmatch(t) for t,_ in r)]
        if not plans:
            raise ValueError('No architectural roof sheet with readable pitch callouts')
        if len(plans)!=1:
            raise ValueError('Multiple architectural roof drawings require building/assembly attribution')
        n,rows=plans[0]; audit['roof_page']=n+1
        plan_scale=ppf(rows); drawings=doc[n].get_drawings()
        try:
            cells=roof_cells(doc[n],rows,plan_scale,drawings)
        except ValueError:
            arrows=arrow_controls(drawings,rows,plan_scale)
            audit['pitch_arrows']=len(arrows)
            audit['line_only_face_candidates']=len(stroke_roof_candidates(drawings,arrows,plan_scale))
            from projected_roof_tiers import projection_preview, tier_candidates
            audit['projected_tiers']=projection_preview(doc,n+1,drawings,arrows,plan_scale)
            candidates=[(polygon,) for polygon,_ in tier_candidates(drawings,arrows,plan_scale)]
            audit['projected_floor_registration']=[]
            for floor in house.get('floors', []) if candidates else ():
                try:
                    page,scale,origin=floor_frame(doc,house,floor)
                    _,fit=register_roof(candidates,origin,scale,plan_scale,drawings,doc[page-1].get_drawings())
                    row=dict(page=page,fit=fit)
                except ValueError as exc:
                    row=dict(error=str(exc))
                audit['projected_floor_registration'].append(dict(level=floor['level'],**row))
            raise
        audit['candidate_faces']=len(cells)
        registrations=[]
        for floor in house['floors']:
            if floor['level'] and not floor.get('registration_src'):
                continue
            try:
                floor_page,scale,origin=floor_frame(doc,house,floor)
                xy,reg=register_roof(cells,origin,scale,plan_scale,drawings,doc[floor_page-1].get_drawings())
                registrations.append((xy,{**reg,'floor_page':floor_page}))
            except ValueError:
                continue
        if not registrations:
            raise ValueError('Roof registration lacks unambiguous wall witnesses on both axes')
        xy,reg=max(registrations,key=lambda row:row[1]['wall_stations'])
        if any(dist(xy((0,0)),other((0,0)))>.25 for other,_ in registrations):
            raise ValueError('Roof registration disagrees between floor sheets')
        audit['registration']=reg
        tx,ty=xy((0,0))
        to_floor=[1/plan_scale,0,0,-1/plan_scale,tx,ty]
        mapped=[(affine_transform(p,to_floor),(g[0],-g[1]),k,a) for p,g,k,a in cells]
        glazing={i:[affine_transform(p,to_floor) for p in holes]
                 for i,holes in plan_skylights(cells,rows).items()}
        audit['skylights']=sum(map(len,glazing.values()))
        coverage=unary_union([p for p,*_ in mapped]+[p for holes in glazing.values() for p in holes]); floors=house['floors']
        if any(not f.get('registration_src') or not f.get('datum_src') for f in floors[1:]):
            raise ValueError('Roof coverage cannot be checked across unregistered story geometry')
        missing=[]
        for f in floors:
            rooms=unary_union([Polygon(r['poly'],r.get('holes',[])).buffer(0) for r in f.get('rooms',[])
                               if not (r.get('outdoor') or re.match(r'^(BALCONY|DECK|PATIO|PORCH|OUTDOOR)\b',
                                   r.get('name','').strip(),re.I))])
            if rooms.is_empty:
                raise ValueError('No enclosed room geometry to check roof coverage')
            missing.append(round(rooms.difference(coverage.buffer(1/12)).area,3))
        audit['uncovered_room_sqft']=missing
        if any(a>.25 for a in missing):
            raise ValueError('Registered roof plan does not cover all parsed enclosed room areas')
        controls=side_controls(doc,{n,*[s['page']-1 for s in house['scale_log'] if s.get('ok')]})
        audit['elevation_pages']=[p for p,_ in controls]
        source=f'pdf:p{n+1}:roof plan; pdf:p{",".join(str(p) for p,_ in controls)}:elevation controls'
        facets=solve_cells(mapped,source,controls,floors[0]['z'],glazing)
        # A single solved assembly must be above the upper plate; do not
        # apply it to lower floors or close over an open deck/porch.
        plate=floors[-1]['z']+floors[-1]['ceiling']-floors[0]['z']
        if not any(abs(p-plate)<.25 for _,z in controls for p in z['plate']):
            raise ValueError('Modeled top plate does not match an elevation datum within 3 in')
        if min(v[2] for f in facets for v in f['vertices']) < floors[0]['z']+plate-.25:
            raise ValueError('Roof eave is below its supported story plate; tier attribution unresolved')
        for facet in facets:
            facet['wall_level']=floors[-1]['level']
        walls,_=roof_closures(facets,[0]*len(facets),[floors[-1]],split_wall_runs=True)
        if coverage.geom_type != 'Polygon':
            raise ValueError('Roof plan has disconnected assemblies')
        # Use the source-cell union (before tessellation) for the mesh comparison.
        errors=check_shell(coverage,walls=walls,facets=facets)
        if errors:
            raise ValueError('; '.join(errors))
        return result(facets=facets,walls=walls,audit=audit)
    except ValueError as exc:
        return result(error=str(exc),audit=audit)
