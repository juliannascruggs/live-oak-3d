"""Reviewed City plan aperture selectors, for the hash-pinned Hank set only.

Use the outer jamb, not the inset glass midpoint as the start. Nominal
callouts give height; use visible elevation outer edges where registered.
"""
import math
from roof_compile import sheet_origin

# id: (outer path, inset path, nominal width/height ft, head ft)
WINDOWS = {
    'o0_17': (363, 360, 3, 5, 8),
    'o0_18': (396, 397, 3, 7, 8),
    'o1_7': (104, 105, 3, 4, 7),
    'o1_11': (563, 564, 2.5, 3.5, 8),
    'o1_12': (575, 576, 2.5, 3.5, 8),
    'o1_17': (188, 192, 2.5, 3.5, 17 + 8/12),
    'o1_18': (363, 364, 2.5, 4, 7),
}
# Ruler marks verified against the A3 and A4 finished-floor references.
# Map plan station to elevation via the same facade's repeated jambs.
ELEV = {'o0_17': (5, 2259, 1364.42, 879.53), 'o1_7': (6, 51, 1186.9, -44.31),
        'o1_12': (6, 197, 1186.9, -44.31)}
NON_APERTURE = {'o0_5': (197, 'solid shower wall'), 'o1_6': (102, 'wall between two windows'),
                'o1_13': (617, 'hatched non-glazing strip'), 'o1_14': (656, 'solid tub wall edge'),
                'o1_15': (1349, 'solid wall before attic access'), 'o1_19': (1207, 'dimension extension')}


def reviewed_openings(doc, floors, original):
    results = []
    for level, floor in enumerate(floors):
        page = level + 3
        labels = ('GARAGE','KITCHEN') if level == 0 else ('LOFT','M. BATH')
        x,y = sheet_origin(doc,dict(floor_page=page,labels=labels,sheet_delta=(0,0)),floor)
        paths = {d['seqno']:d for d in doc[page-1].get_drawings()}
        existing = {o['id']:o for o in original[level]}
        changes = {}
        for oid in sorted(WINDOWS.keys() | NON_APERTURE.keys()):
            if oid not in existing or not oid.startswith(f'o{level}_'):
                continue
            old = existing[oid]
            if oid in NON_APERTURE:
                pick,why = NON_APERTURE[oid]
                if pick not in paths:
                    raise ValueError(f'Missing reviewed non-opening path {pick}')
                changes[oid] = None
                results.append(dict(id=oid,status='not an opening',page=page,path=pick,reason=why))
                continue
            pick,glass,nominal,h,head = WINDOWS[oid]
            r,s = paths[pick]['rect'],paths[glass]['rect']
            axis = int(r.height > r.width)
            width = max(r.width,r.height)/18
            if not r.contains(s) or abs(width-nominal)>.25:
                raise ValueError(f'{oid}: jamb and glazed insert do not agree')
            p = ((r.x0+r.x1)/2,(r.y0+r.y1)/2)
            stations = (r.y0,r.y1) if axis else (r.x0,r.x1)
            ends = [((p[0]-x)/18,(y-t)/18) if axis else ((t-x)/18,(y-p[1])/18) for t in stations]
            if oid=='o0_17':
                # A1 outer face path 97 continues past the lower jamb to the
                # corner; the wall-pair solver stopped at the jamb. A6's rear
                # canopy sits on this run, so keep the drawn corner return.
                wall=next((w for w in floor['walls'] if w['id']==old['wall']),None)
                faces=[(a,b) for k,*v in paths[97]['items'] if k=='l' for a,b in [v]
                       if abs(a.x-b.x)<.01 and abs(a.x-r.x0)<.1 and min(a.y,b.y)<r.y0<r.y1<max(a.y,b.y)]
                if wall and len(faces)==1 and abs(wall['a'][0]-wall['b'][0])<.001:
                    corner=max(p.y for p in faces[0]); b=wall['b']; end=y-18*b[1]
                    if abs(end-r.y1)<.12 and 0<corner-end<30:
                        wall['b']=[b[0],(y-corner)/18]
                        wall['src']+='; pdf:p3:A1 outer face 97 to corner'
                    start=min(p.y for p in faces[0]); a=wall['a']
                    delta=y-18*a[1]-start
                    if 0<delta<8:
                        wall['a']=[a[0],(y-start)/18]
                        # Preserve the other opening on this host at the same station.
                        for op in floor['openings']:
                            if op['wall']==wall['id'] and op['id']!=oid:
                                op['at']+=delta/18
            if oid=='o1_18':
                # A2 path 87 is the exterior return; 363 is just the window.
                wall=next((w for w in floor['walls'] if w['id']==old['wall']),None)
                runs=[sorted((a.y,b.y)) for kind,*pts in paths[87]['items'] if kind=='l'
                      for a,b in [pts] if abs(a.x-b.x)<.01 and abs(a.x-r.x0)<1
                      and min(a.y,b.y)<r.y0<r.y1<max(a.y,b.y)]
                if wall and len(runs)==1 and abs(wall['a'][0]-wall['b'][0])<.001:
                    low,high=runs[0]; a,b=wall['a'],wall['b']
                    ends_y=(high,low) if a[1]<b[1] else (low,high)
                    wall['a'],wall['b']=[[a[0],(y-t)/18] for t in ends_y]
                    wall['src']+='; pdf:p4:A2 outline 87 corner return'
            if oid=='o1_17':
                # A2 explicitly draws both wall faces and the stair window at
                # the open-to-below edge. The conditioned floor perimeter is
                # not a wall perimeter here. Restore only the measured span
                # along the existing wall, never the parser's full extension.
                wall=next((w for w in floor['walls'] if w['id']==old['wall']),None)
                face=paths[189]['rect']; lower,upper=face.y0,face.y1
                if wall and abs(face.width-8.25)<.05 and lower<r.y0<r.y1<upper:
                    a,b=wall['a'],wall['b']
                    if abs(a[0]-b[0])<.001 and abs(x+18*a[0]-(face.x0+face.x1)/2)<.5 and lower<y-18*a[1]<upper<y-18*b[1]:
                        wall['a']=[a[0],(y-lower)/18]
                        wall['src']+='; pdf:p4:A2 stair-window wall faces path 189'
            candidates=[]
            for w in floor['walls']:
                if not w['exterior']:continue
                a,b=w['a'],w['b']; L=math.dist(a,b)
                if L<.1:continue
                u,v=((b[i]-a[i])/L for i in (0,1))
                q=[(px-a[0],py-a[1]) for px,py in ends]
                lo,hi=sorted(dx*u+dy*v for dx,dy in q)
                if abs((u,v)[axis])>.999 and lo>-.04 and hi<L+.04 and max(abs(dx*v-dy*u) for dx,dy in q)<=w['t']/2+.035:
                    candidates.append((w,L,lo,hi))
            if len(candidates)!=1:
                results.append(dict(id=oid,status='unresolved host',page=page,path=pick,candidates=[w['id'] for w,*_ in candidates]))
                continue
            w,L,lo,hi=candidates[0]
            head -= floors[1]['z']-floors[0]['z'] if oid=='o1_17' else 0
            sill=head-h
            source=f'pdf:p{page}:outer jamb {pick}, glazed insert {glass}; nominal window callout'
            row=dict(id=oid,status='plan matched',page=page,path=pick,host=w['id'])
            if oid in ELEV:
                ep,sel,base,dx=ELEV[oid]; station=p[axis]+dx
                path=next(d for d in doc[ep-1].get_drawings() if d['seqno']==sel)
                boxes=[pts[0] for k,*pts in path['items'] if k=='re'] or [path['rect']]
                rects=[r for r in boxes if abs((r.x0+r.x1)/2-station)<.36
                       and abs(r.width/18-nominal)<.25 and abs(r.height/18-h)<.25]
                if len(rects)!=1:
                    raise ValueError(f'{oid}: ambiguous elevation rectangle ({len(rects)})')
                e=rects[0]; eh,es=(base-e.y0)/18,(base-e.y1)/18
                if max(abs(eh-head),abs(es-sill),abs(e.width/18-width))>.25:
                    raise ValueError(f'{oid}: elevation and plan disagree')
                head,sill=eh,es
                source+=f'; pdf:p{ep}:elevation outer frame {sel}'
                row.update(status='plan and elevation matched',elevation_page=ep,elevation_path=sel)
            else:
                row['limitation']='height from explicit plan notes; elevation not independently matched'
            at=max(0,lo); width=min(hi,L)-at
            replacement={**old,'wall':w['id'],'at':at,'width':width,'head':head,'sill':sill,'src':source}
            for o in [*floor['openings'],*filter(None,changes.values())]:
                if o['id']==oid or o['id'] in NON_APERTURE or o['wall']!=w['id']:continue
                if min(at+width,o['at']+o['width'])-max(at,o['at'])>.03:
                    raise ValueError(f'{oid}: overlaps existing opening {o["id"]}')
            changes[oid]=replacement
            results.append({**row,'at_ft':at,'width_ft':width,'sill_ft':sill,'head_ft':head})
        floor['openings']=[o for o in floor['openings'] if o['id'] not in changes]+[o for o in changes.values() if o]
        if level==0:
            # A1 path 382 is the outer face of the garage return; the
            # parser extended a nearby interior wall instead of this face.
            r=paths[382]['rect']; walls={w['id']:w for w in floor['walls']}
            mid=(r.x0+r.x1)*.5
            pt=lambda u,v:[(u-x)/18,(y-v)/18]
            floor['walls'].append(dict(id='hank-garage-return',a=pt(mid,1151.418),
                b=pt(mid,r.y1),t=r.width/18,exterior=True,src='pdf:p3:A1 wall faces 378/382'))
            # The parsed partition absorbed the garage return and used the
            # wrong outer face. Keep the extent on the interior side only;
            # the measured exterior host now owns the full return.
            partition=walls.get('w0_157')
            if partition and not any(o['wall']==partition['id'] for o in floor['openings']):
                end=pt(r.x0,1151.418)[1]
                if min(p[1] for p in (partition['a'],partition['b']))<end<max(p[1] for p in (partition['a'],partition['b'])):
                    for side in ('a','b'):
                        if partition[side][1]<end:
                            partition[side]=[partition[side][0],end]
            # Drawn exterior face continues through the laundry glazing to
            # the garage return. Extend the host without shifting its first
            # opening; read the second rough jamb on A1 and heights from A4.
            w=walls.get('w0_0')
            if w:
                jamb,glass=paths[1667]['rect'],paths[1664]['rect']
                if not jamb.contains(glass):
                    raise ValueError('Laundry window jamb and glass disagree')
                elev=next(d['rect'] for d in doc[5].get_drawings() if d['seqno']==463)
                if abs(elev.width-jamb.width)>.05:
                    raise ValueError('Laundry window plan and elevation widths disagree')
                w['b']=pt(r.x0,(jamb.y0+jamb.y1)/2)
                w['t']=jamb.height/18
                w['src']='pdf:p3:A1 face 97 and laundry wall fill 1647–1650'
                floor['openings'].append(dict(id='hank-laundry-window',kind='window',wall=w['id'],
                    at=(jamb.x0-x)/18-w['a'][0],width=jamb.width/18,
                    sill=(1397.272-elev.y1)/18,head=(1397.272-elev.y0)/18,
                    src='pdf:p3:A1 laundry jamb 1667 and glazing 1664; pdf:p6:A4 outer frame 463'))
            # A black symbol printed entirely outside the measured wall
            # (A1 1700/1701) was paired as a full-height partition.
            mark=paths[1700]['rect']
            wall=walls.get('w0_125')
            if wall and not wall['exterior'] and not any(o['wall']==wall['id'] for o in floor['openings']):
                a,b=[(x+18*u,y-18*v) for u,v in (wall['a'],wall['b'])]
                lo,hi=sorted((a[0],b[0]))
                overlap=min(hi,mark.x1)-max(lo,mark.x0)
                if overlap>.85*(hi-lo) and all(abs(v-(mark.y0+mark.y1)/2)<.1 for _,v in (a,b)):
                    floor['walls'].remove(wall)
            # A1 closes both ends of the recessed double-door wall. The
            # short parsed host began and ended at the door symbol itself.
            entry=walls.get('w0_170')
            if entry:
                endcaps=[paths[i]['rect'] for i in (238,239)]
                start=min(p.y0 for p in endcaps)
                end=max(p.y1 for p in endcaps)
                delta=y-18*entry['a'][1]-start
                entry['a'][1]=(y-start)/18
                entry['b'][1]=(y-end)/18
                entry['src']+='; pdf:p3:A1 entry wall caps 238/239'
                for opening in floor['openings']:
                    if opening['wall']==entry['id']:
                        opening['at']+=delta/18
            # Complete the short ends beyond the framed centerline run.
            # The face continues across both corner joins on A1 path 237.
            w=walls.get('w0_2')
            if w and not any(o['wall']==w['id'] for o in floor['openings']):
                era=paths[237]['rect']; v=y-18*w['a'][1]
                w.update(a=pt(r.x1,v),b=pt(era.x1,v),src='pdf:p3:A1 outer wall edge 237')
        if level==1:
            # This façade is one wall, not an alternating series of short
            # walls and window symbols. A2 path 87 fixes the end stations;
            # path 561 supplies the two faces between the three jambs.
            by_id={w['id']:w for w in floor['walls']}
            if {'w1_31','w1_55','w1_56'} <= by_id.keys():
                ids={'w1_31','w1_55','w1_56'}
                host=by_id['w1_31']
                outline=paths[87]['items']
                lo,hi=next(sorted((a.x,b.x)) for k,*pts in outline if k=='l' for a,b in [pts]
                           if abs(a.y-1151.418)<.01 and abs(a.y-b.y)<.01 and a.x>1400 and b.x<1650)
                left=(lo-x)/18
                for op in floor['openings']:
                    if op['wall'] in ids:
                        op['at']+=by_id[op['wall']]['a'][0]-left
                        op['wall']=host['id']
                jamb=paths[569]['rect']; model_y=host['a'][1]
                floor['openings'].append(dict(id='hank-bay-third',wall=host['id'],kind='window',
                    at=(jamb.x0-lo)/18,width=jamb.width/18,sill=4.5,head=8,
                    src='pdf:p4:A2 third bay jamb 569 and glass 570; pdf:p6:A4 matching bay heights'))
                host.update(a=[left,model_y],b=[(hi-x)/18,model_y],src='pdf:p4:A2 outline 87 and wall faces 561')
                floor['walls']=[w for w in floor['walls'] if w['id'] not in {'w1_55','w1_56'}]
    return results
