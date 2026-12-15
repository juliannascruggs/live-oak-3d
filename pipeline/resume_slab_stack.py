"""Private second-stage replay of a placed setback slab; never fetches or publishes."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

import pymupdf
from shapely.geometry import LineString, Polygon

from parse_plan_pdf import (classify_floor_inventory, garage_schedule, parse_sheet,
                            rooms_with_bypass, segments)
from scene_bundle import editor_bundle
from scene_registration import terrain_perimeter
from permit_stairs import cut_room_void, preview_cap_faces, reconcile_stair_ink
from witnessed_stack import numbered_flight, overall_axes, slab_fit, story_fit, window


def ring(poly):
    return list(poly.exterior.coords)[:-1]


def relative_plates(doc, pages, rise):
    found=[]
    for page in pages:
        numbers={(int(a)+int(b)/12) for a,b in re.findall(r'''(\d+)'-([0-9]+)"\s+HGT\. [O0]F PLT\.''',doc[page-1].get_text())}
        if any(abs(h-rise)<.02 for h in numbers) or any(abs(h-rise-l)<.02 for h in numbers for l in numbers if 8<l<10<h):
            found.append((page,numbers))
    if len(found)<2:
        raise ValueError('Stair rise not corroborated by two elevation sheets')
    counts={h:sum(h in nums for _,nums in found) for h in set.union(*(nums for _,nums in found))}
    lower=max((h for h in counts if 8<h<10 and counts[h]>=2),key=counts.get)
    upper=min(h for h in counts if 8<h-rise<11 and counts[h]>=2)
    return lower,upper-rise,'pdf:'+','.join(f'p{p}' for p,_ in found)+':typical elevation plates, corroborated stair rise'


def restrict_to_slab(floor, intersect):
    """Exclude unhosted wall pairs outside the physical slab in this preview."""
    hosts={o['wall'] for o in floor['openings']}
    keep=[]; discarded=[]
    for w in floor['walls']:
        line=LineString([w['a'],w['b']]); cut=line.intersection(intersect)
        pieces=sorted((s for s in getattr(cut,'geoms',[cut]) if s.geom_type=='LineString' and s.length>.2),key=lambda s:-s.length)
        if cut.length>=line.length-.08:
            keep.append(w);continue
        if w['id'] in hosts:
            # Preserve aperture coordinates rather than clipping the host.
            if all(intersect.buffer(.15).covers(line.interpolate(o['at']+o['width']/2)) for o in floor['openings'] if o['wall']==w['id']):
                keep.append(w);continue
        discarded.append(w['id'])
        if pieces and w['id'] not in hosts and pieces[0].length>.65*line.length:
            p=pieces[0]; keep.append({**w,'a':list(p.coords[0]),'b':list(p.coords[-1])})
    floor['walls']=keep
    ids={w['id'] for w in keep}
    floor['openings']=[o for o in floor['openings'] if o['wall'] in ids]
    return discarded


def map_floor(floor, fn, phase, spin, z):
    out={k:v for k,v in floor.items() if not k.startswith('_') and k not in ('dims_key','stair_candidates')}
    dest=lambda p:fn([p[i]+phase[i] for i in (0,1)])
    out['outline']=[dest(p) for p in out['outline']]
    for w in out['walls']:
        w['a'],w['b']=dest(w['a']),dest(w['b'])
    for k in ('rooms','uncounted_floor_faces','stairs','stair_openings','preview_cap_faces','fixtures'):
        for row in out.get(k, []):
            for part in (row,*row.get('flights', []),*row.get('landings', [])):
                part['poly']=[dest(p) for p in part['poly']]
                if 'holes' in part:
                    part['holes']=[[dest(p) for p in inner] for inner in part['holes']]
                if part.get('run_dir') is not None:
                    a,b=fn((0,0)),fn(part['run_dir']); part['run_dir']=[v-u for u,v in zip(a,b)]
                if 'rot' in part:
                    part['rot']+=spin
    for k in ('labels','labeled_spaces','nonwalkable_labels'):
        out[k]=[{**l,'at':dest(l['at'])} for l in out.get(k, [])]
    def map_void(r):
        return {**r,'poly':[dest(p) for p in r['poly']], 'edge':[dest(p) for p in r['edge']]}
    out['open_to_below']=[map_void(r) for r in out.get('open_to_below', [])]
    out['floor_voids']=[*out.get('stair_openings', []), *out['open_to_below']]
    out['preview_slab_faces']=[{**r,'poly':[dest(p) for p in r['poly']], 'holes':[[dest(p) for p in h] for h in r['holes']]} for r in out['preview_slab_faces']]
    out['z']=z
    return out


def replay(doc, topo, site, floor_pages, note_pages, elevation_pages):
    from learn.native_scale import check
    from witnessed_stack import double_fragmented_portals, fragmented_swings
    class SwingView:
        def __init__(self, view, ppf):
            self.view=view
            h,v,*_=segments(view,ppf,keep_annotations=True)
            from parse_plan_pdf import swing_jambs
            fragments = fragmented_swings(view, ppf)
            self.extra=[{**d,'type':'s','fill':None,'width':.24,'dashes':'[] 0'}
                        for d in fragments if swing_jambs(d['rect'],h,v,ppf,finish_offset=True)]
            self.measured_double_swings = list(double_fragmented_portals([d['rect'] for d in fragments], h, v, ppf))

        def __getattr__(self, name):
            return getattr(self.view,name)

        def get_drawings(self, *args, **kwargs):
            return self.view.get_drawings(*args,**kwargs)+self.extra

    rows=[]; floors=[]; schedule=garage_schedule(doc)
    slash_legend = any(re.search(r'DOOR TAGS ARE READ IN\s+FEET/INCHES X FEET/INCHES',
                                 doc[n-1].get_text(), re.I) for n in floor_pages)
    for i,n in enumerate(floor_pages):
        p=doc[n-1]; scale=check(p,18,False)
        if scale['status']!='PASS':
            raise ValueError(f'p{n}: scale still unverified')
        sc=scale['pt_per_ft']; rows.append(dict(page=n,ppf=sc,controls=scale['controls']))
        view=window(p,sc)
        if view is None:
            raise ValueError(f'p{n}: no dimension-supported view')
        view = SwingView(view, sc)
        view.slash_door_legend = slash_legend
        floor=parse_sheet(view,n-1,sc,i,schedule,unit='VIEWPORT')
        if floor is None or not floor['labels']:
            raise ValueError(f'p{n}: no spatially supported room inventory')
        from learn.native_label_ink import false_label_pairs
        from learn.noted_leaf_ink import remove_leaf_pairs
        from learn.noted_room_portals import recover_clipped_portals
        from learn.noted_room_support import offplan_room_leaders
        from learn.noted_room_text import annotate_option_references, base_room_labels
        from learn.painted_room_faces import backed_partitions
        outline = Polygon(floor['outline'])
        origin = (0, 0)  # parse_sheet has not translated out of the native frame
        floor['labels'] = base_room_labels(view, floor['labels'], origin, sc, outline)
        annotate_option_references(p, floor, origin, sc)
        protected = {o['wall'] for o in floor['openings']}
        rejected = false_label_pairs(view, floor['walls'], sc, origin, protected)
        floor['walls'] = [w for w in floor['walls'] if w['id'] not in rejected]
        h,v,_,arcs = segments(view, sc, keep_annotations=True)
        remove_leaf_pairs(view, floor, origin, sc, arcs, (h, v))
        floor['_room_leaders'] = offplan_room_leaders(view, floor, origin, sc, outline)
        floor['walls'].extend(backed_partitions(view, origin, sc, outline, floor['walls'], shade=(.50,.75)))
        old_count = len(floor['openings'])
        recover_clipped_portals(view, floor, origin, sc, (h,v))
        for index, opening in enumerate(floor['openings'][old_count:], old_count):
            opening['id'] = f'o{i}_{index}'
        floors.append(floor)
    lo,hi=floors
    structure,=site['structures']; slab=Polygon(structure['footprint']).buffer(0)
    if 'setback_placement' not in structure:
        raise ValueError('Input is not a checked setback slab')
    fn,audit=slab_fit(lo,slab,overall_axes(doc[floor_pages[0]-1],lo['_ppf']),topo['frontage']['paths'][0])
    x0,y0=fn((0,0)); a,b=fn((1,0)); c,s=a-x0,b-y0
    inverse=lambda p:[c*(p[0]-x0)+s*(p[1]-y0),-s*(p[0]-x0)+c*(p[1]-y0)]
    local=Polygon([inverse(p) for p in ring(slab)])
    shift,matches=story_fit(lo,hi)
    stair,rise=numbered_flight(*(doc[n-1] for n in note_pages),lo,hi,shift)
    ground_plate,upper_plate,src=relative_plates(doc,elevation_pages,rise)
    lo['ceiling']=ground_plate; hi['ceiling']=upper_plate
    hi.update(datum_src=src+';'+stair['src'],registration_src='native wall overlaps with independent numbered stair station check')
    audit['wall_pairs_restricted']=restrict_to_slab(lo,local.buffer(.65))
    if slash_legend:
        from sectional_garage import restore_sectional_bays
        view = window(doc[floor_pages[0]-1], lo['_ppf'])
        h,v,*_ = segments(view,lo['_ppf'],keep_annotations=True)
        restore_sectional_bays(view, lo, local, h, v, lo['_ppf'])
    lo['outline']=ring(local)
    lo['outline_src']=structure['src']+'; mixed covered slab, not conditioned perimeter'
    for floor in floors:
        outline=Polygon(floor['outline'])
        floor['rooms']=rooms_with_bypass(outline,floor['walls'],floor['_bypass_room_barriers'],floor['labels'],floor['dims_key'],floor['_page'],floor['level'])
    unshift=lambda p:[p[i]-shift[i] for i in (0,1)]
    hole=[unshift(p) for p in stair['poly']]
    hi['stair_openings']=[dict(poly=hole,src=stair['src'])]
    lo['stairs']=[stair]
    hi['stairs']=[]
    hi['z']=rise
    # The note sheet shows the continuation above the lower ceiling. In
    # this view a real paired lower wall may cross under the projected flight.
    # Require a native face pair and project ink on either side before clipping.
    from permit_under_stairs import clip_under_stair
    flight=stair['flights'][0]
    lower_note=doc[note_pages[0]-1]
    horizontal,_,_,_=segments(lower_note,lo['_ppf'],keep_annotations=True)
    projected=[]
    for d in lower_note.get_drawings():
        for op,*pts in d['items']:
            if op=='l' and abs(pts[0].y-pts[1].y)<.02 and 2<abs(pts[0].x-pts[1].x)<2.5:
                projected.append((pts[0].y,min(p.x for p in pts),max(p.x for p in pts)))
    for w in lo['walls']:
        ppf=lo['_ppf']; a,b=sorted(p[0]*ppf for p in (w['a'],w['b'])); y=-w['a'][1]*ppf
        if abs(w['a'][1]-w['b'][1])>.002:
            continue
        faces=[at for at,l,r,_ in horizontal if l<a+.12 and r>b-.12]
        half=w['t']*ppf/2
        if not all(any(abs(t-v)<.15 for t in faces) for v in (y-half,y+half)):
            continue
        sides=[{round(at,1) for at,l,r in projected if a<l<r<b and 2<(at-y)*sign<20} for sign in (-1,1)]
        if all(len(t)>=2 for t in sides):
            clip_under_stair(lo,hi,stair,w,flight,stair['src']+'; projected nosings above retained partition')
    for f,assembly,upper in ((lo,stair,False),(hi,{**stair,'poly':hole,'flights':[{**stair['flights'][0],'poly':[unshift(p) for p in stair['flights'][0]['poly']]}]},True)):
        if rejected:=reconcile_stair_ink(f,assembly,upper):
            f['rooms']=rooms_with_bypass(Polygon(f['outline']),f['walls'],f['_bypass_room_barriers'],f['labels'],f['dims_key'],f['_page'],f['level'])
    from permit_void_edge import labelled_void
    hi['open_to_below'] = labelled_void(window(doc[hi['_page']], hi['_ppf']), hi, hi['_ppf'])
    from shapely.ops import unary_union
    void = unary_union([Polygon(hole), *(Polygon(row['poly']) for row in hi['open_to_below'])])
    cut_room_void(hi,void)
    cuts = [stair, *[{**row,'poly':[[x+shift[0],y+shift[1]] for x,y in row['poly']]} for row in hi['open_to_below']]]
    lo['preview_cap_faces']=preview_cap_faces(lo['outline'],cuts)
    from learn.floor_support import complete_support
    for floor in floors:
        from learn.noted_room_support import bind_closet_leaders, bind_offplan_leaders
        page = doc[floor['_page']]
        bind_closet_leaders(page, floor, (0, 0), floor['_ppf'])
        bind_offplan_leaders(floor, floor['_room_leaders'])
        void_labels = []
        for row in floor.get('open_to_below', []):
            from shapely.geometry import Point
            shape = Polygon(row['poly'])
            for label in floor['labels']:
                if not shape.covers(Point(label['at'])):
                    continue
                x,y = label['at']; ppf = floor['_ppf']
                nearby = page.get_text(clip=pymupdf.Rect(x*ppf-65,-y*ppf-23,x*ppf+65,-y*ppf+23))
                if re.search(r'\b2[- ]STORY\s+' + re.escape(label['text']) + r'\b', nearby, re.I):
                    void_labels.append(label)
        floor['labels'] = [label for label in floor['labels'] if label not in void_labels]
        floor['nonwalkable_labels'] = [{**label,'status':'open to below'} for label in void_labels]
        classify_floor_inventory(floor)
        floor['raster_page']=floor['_page']+1
        floor['floor_voids']=[*floor.get('stair_openings', []), *floor.get('open_to_below', [])]
        floor.update(complete_support(floor))
        floor['preview_slab_faces'] = preview_cap_faces(floor['outline'], floor['floor_voids']) or [dict(poly=floor['outline'], holes=[])]
    samples=terrain_perimeter(topo['terrain'],ring(slab));origin=topo['terrain']['origin_elevation_ft']
    base=max(z for _,_,z in samples)
    spin=math.degrees(math.atan2(s,c))
    from roof_reference_alignment import register_framing_reference
    try:
        shared_view = (window(doc[floor_pages[0]-1], rows[0]['ppf']).rect |
                       window(doc[floor_pages[1]-1], rows[1]['ppf']).rect)
        roof_reference = register_framing_reference(doc, floor_pages[1], shared_view,
            rows[1]['ppf'], lambda p: fn([p[i]+shift[i] for i in (0,1)]), site['permit_sha256'])
    except ValueError as exc:
        roof_reference = dict(status='unverified', reason=str(exc))
    mapped=[map_floor(lo,fn,(0,0),spin,base-origin),map_floor(hi,fn,shift,spin,base-origin+rise)]
    from framed_roof import install
    house=dict(source=site['permit_sha256'],units_per_ft=12,floors=mapped,carport=None)
    roof=install(doc, house, roof_reference, elevation_pages)
    if roof['accepted']:
        roof_reference['height_status']='Height-checked subset installed; full shell unverified'
    foundation=dict(perimeter=[[x,y,z-origin] for x,y,z in samples],top_ft=base-origin,src=structure['src']+' + '+topo['terrain']['src'])
    return dict(status='preview',reason=('Ground height estimated without a surveyed tie; garage floor drop and exterior unverified. '
                                        + ('Partial permit roof; flat caps are temporary.' if roof['accepted'] else 'Full roof unverified.')),
                address=site['address'],site_generated_at=site['generated_at'],foundation=foundation,
                foundation_status='Preview contact envelope only',house=house,
                checks=dict(scale=rows,floor_to_slab=audit,roof_reference_alignment=roof_reference,roof=roof,story=dict(xy_shift_ft=shift,shared_wall_runs=matches,rise_ft=rise,typical_plates_ft=[ground_plate,upper_plate],src=src),
                            terrain_grade=dict(estimated=True,datum_verified=False,floor_elevation_ft=base,method='highest sampled bare-earth slab perimeter',terrain_z_range_ft=[min(z for _,_,z in samples),base])))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('placed',type=Path); cli.add_argument('pdf',type=Path); cli.add_argument('out',type=Path)
    cli.add_argument('--floors',nargs=2,type=int,required=True);cli.add_argument('--stair-notes',nargs=2,type=int,required=True)
    cli.add_argument('--elevations',nargs='+',type=int,required=True)
    a=cli.parse_args(); topo,site=[json.loads((a.placed/f'{name}.json').read_text()) for name in ('topo','site-plan')]
    with a.pdf.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=site['permit_sha256']:
            raise ValueError('Permit bytes differ from placed setback slab')
    with pymupdf.open(a.pdf) as doc:
        result=replay(doc,topo,site,a.floors,a.stair_notes,a.elevations)
    a.out.mkdir(parents=True,exist_ok=True)
    bundle=editor_bundle(topo,site,result)
    if not bundle:
        raise ValueError('Placement did not qualify for private editor preview')
    for k,v in {**bundle,'placement':result}.items():
        (a.out/f'{k}.json').write_text(json.dumps(v))
    print(json.dumps({k:v for k,v in result['checks'].items() if k!='scale'},indent=2))


if __name__=='__main__':
    main()
