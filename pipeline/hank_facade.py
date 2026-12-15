"""Recover Hank's continuous enclosure from the approved A1/A2 vectors."""
from hank_upper_envelope import source_envelopes
from math import dist
from permit_envelope import facade_skin, trim_skin


def compile_hank_facades(doc, floors, facets, dormer_glazing=()):
    # A1/A2 outer faces are independently registered. Unlike the paired
    # partitions, the two paths include short returns and continuous jambs.
    # These opening symbols were not parsed as exterior apertures. Retain the
    # vector rough spans. Heights below are provisional nominal values, not
    # individually verified outer-frame matches.
    specs = [
        [(240,0,8,'glass',True), (313,3,8,'glass',True),
         (113,0,8,'garage',False),  # 275 encloses three existing jamb cuts; it is not a fourth window.
         (331,0,8,'glass',False), (330,0,7,'glass',False),
         (260,2,7,'glass',True)],
        [(147,2,7,'glass',True), (532,2,7,'glass',True),
         (142,0,7,'glass',False), (134,3,7,'glass',False)],
    ]
    output=[]
    from roof_compile import sheet_origin
    for level,(floor,selector,labels) in enumerate(zip(floors,(97,87),(('GARAGE','KITCHEN'),('LOFT','M. BATH')))):
        page=doc[2+level]
        x,y=sheet_origin(doc,dict(floor_page=3+level,labels=labels,sheet_delta=(0,0)),floor)
        convert=lambda u,v:((u-x)/18,(y-v)/18)
        paths={p['seqno']:p['rect'] for p in page.get_drawings()}
        outer,=source_envelopes(page,convert,[selector]); ring=list(outer.exterior.coords)
        if not outer.exterior.is_ccw:
            ring.reverse()  # exterior normals agree with the wall mesh ownership pass
        # Match actual jamb symbols to the nearest parallel source run. A
        # catch-all visual opening is never used to make the leak check pass.
        explicit,panels=[],[]
        for mark,sill,head,material,vertical in specs[level]:
            r=paths[mark]
            p,q=(convert(r.x0,r.y0),convert(r.x0,r.y1)) if vertical else (convert(r.x0,r.y0),convert(r.x1,r.y0))
            matches=[]
            for a,b in zip(ring,ring[1:]):
                length=dist(a,b); u,v=((b[i]-a[i])/length for i in (0,1))
                station=lambda z:(z[0]-a[0])*u+(z[1]-a[1])*v
                normal=lambda z:(z[0]-a[0])*v-(z[1]-a[1])*u
                lo,hi=sorted((station(p),station(q)))
                if abs(hi-lo-dist(p,q))<.01 and lo>=-.02 and hi<=length+.02 and abs(normal(p))<.65:
                    matches.append((abs(normal(p)),a,u,v,lo,hi))
            if not matches:
                continue  # not on this independently measured envelope
            _,a,u,v,lo,hi=min(matches)
            p,q=((a[0]+s*u,a[1]+s*v) for s in (lo,hi))
            source=f'pdf:p{3+level}:rough jamb {mark}; provisional nominal sill/head'
            explicit.append((p,q,sill,head,source))
            z=floor['z']
            panels.append(dict(name='Reconciled exterior opening',src=source,material=material if material=='glass' else 'metal_black',
                               vertices=[(*p,z+sill),(*q,z+sill),(*q,z+head),(*p,z+head)]))
        if level:
            for pane in dormer_glazing:
                a,b,c,_=pane['vertices']
                explicit.append((a[:2],b[:2],a[2]-floor['z'],c[2]-floor['z'],pane['src']))
        source=f'pdf:p{3+level}:A{1+level} outer wall path {selector}; pdf:p8:A6 roof and pdf:p5/p6 elevations'
        # Upper attic faces already verified where the gable runs beyond the
        # normal wall plate. Fill only up to the plate here, or the earlier
        # roof where it crosses the wall before the plate.
        top=floors[1]['z'] if level==0 else floor['z']+floor['ceiling']
        skin = facade_skin(ring,floor,top,source,explicit)
        output.extend(trim_skin(skin,facets))
        # Continue source walls into the attic only where the roof crosses
        # the measured face. A lower story wrapped by a higher roof can
        # expose the partition caps even after the story rim is installed.
        attic = {**floor, 'z':top, 'openings':[]}
        ridge = max(v[2] for f in facets for v in f['vertices'])
        attic_rows = facade_skin(ring,attic,ridge,source)
        if not level:
            from shapely.geometry import LineString
            ux,uy=sheet_origin(doc,dict(floor_page=4,labels=('LOFT','M. BATH'),sheet_delta=(0,0)),floors[1])
            upper,=source_envelopes(doc[3],lambda x,y:((x-ux)/18,(uy-y)/18),[87])
            # Never put a second wall in a window belonging to the upper
            # facade. Only the parts outside the upper enclosure are exposed.
            exposed=[]
            for row in attic_rows:
                a,b=row['vertices'][:2]
                parts=LineString([a[:2],b[:2]]).difference(upper.buffer(.05))
                for part in getattr(parts,'geoms',[parts]):
                    if part.geom_type=='LineString' and part.length>.001:
                        p,q=part.coords[0],part.coords[-1]
                        exposed.append({**row,'vertices':[(*p,top),(*q,top),(*q,ridge),(*p,ridge)]})
            attic_rows=exposed
        output.extend(trim_skin(attic_rows,facets,require_roof=True))
        output.extend(panels)
    return output
