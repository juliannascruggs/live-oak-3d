"""Recover separate-sheet permit stacks without using the parser's bbox centering."""
from collections import Counter
import math
import re
from statistics import median

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union


def station_fit(training, holdouts, tolerance=.25):
    """Use identified homologous stations only; keep independent checks out of fit."""
    offsets = [median([target-source for axis,source,target in training if axis==i]) for i in (0,1)]
    if {axis for axis,_,_ in holdouts} != {0,1}:
        raise ValueError('Missing holdout axis')
    err=max(abs(target-source-offsets[axis]) for axis,source,target in holdouts)
    if err>tolerance:
        raise ValueError('Station holdout disagrees')
    return tuple(offsets),err


def sheet_rows(page):
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            yield ' '.join(''.join(s['text'] for s in l['spans']).split()), l['bbox']


def overall_axes(page, ppf):
    from permit_annotations import DIMENSION
    from learn.native_scale import controls_for
    class OverallText:
        def get_drawings(self):
            return page.get_drawings()

        def get_text(self, mode):
            data=page.get_text(mode)
            for block in data['blocks']:
                for line in block.get('lines', []):
                    for span in line['spans']:
                        span['text']=re.sub(r'\s+[O0]VERALL$', '', span['text'], flags=re.I)
            return data

    controls=[c for c in controls_for(OverallText()) if abs(c['pt_per_ft']/ppf-1)<.01]
    axes={}
    for text, r in sheet_rows(page):
        text=re.sub(r'\s+[O0]VERALL$', '', text, flags=re.I)
        if not DIMENSION.fullmatch(text):
            continue
        for c in controls:
            if max(abs(a-b) for a,b in zip(c['bbox_pt'],r))<.7:
                axis=c['axis']; a,b=c['endpoints_pt']; i='xy'.index(axis)
                span=sorted([a[i]/ppf,b[i]/ppf] if i==0 else [-a[i]/ppf,-b[i]/ppf])
                if axis not in axes or span[1]-span[0]>axes[axis][1]-axes[axis][0]:
                    axes[axis]=span
    return axes


def fragmented_swings(page, ppf):
    """Reassemble isolated quarter-circle paths exported as separate strokes."""
    from collections import defaultdict
    import pymupdf
    from parse_plan_pdf import is_poly_arc
    graph=defaultdict(set)
    for d in page.get_drawings():
        for op,*ps in d['items']:
            if op!='l' or not .13*ppf<ps[0].distance_to(ps[1])<.58*ppf:
                continue
            a,b=(tuple(round(v,2) for v in p) for p in ps)
            if min(abs(a[i]-b[i]) for i in (0,1))<.08:
                continue
            graph[a].add(b);graph[b].add(a)
    hits={}
    for start in sorted(graph):
        if len(graph[start])>3:
            continue
        for first in graph[start]:
            path=[start,first]
            while len(path)<16:
                if len(path)>=7:
                    pts=[pymupdf.Point(p) for p in path]
                    rect=pymupdf.Rect(*(fn(p[i] for p in path) for fn in (min,max) for i in (0,1)))
                    row={'items':[('l',a,b) for a,b in zip(pts,pts[1:])],'rect':rect}
                    if is_poly_arc(row,ppf):
                        hits[tuple(round(q) for q in rect)]=row
                prev,last=path[-2:]; ux,uy=(last[i]-prev[i] for i in (0,1)); candidates=[]
                for p in graph[last]-set(path):
                    vx,vy=(p[i]-last[i] for i in (0,1)); turn=abs(math.atan2(ux*vy-uy*vx,ux*vx+uy*vy))
                    if .04<turn<.45:
                        candidates.append((abs(turn-.22),p))
                if not candidates:
                    break
                path.append(min(candidates)[1])
    return list(hits.values())


def window(page, ppf):
    from floor_viewports import Viewport
    from learn.native_scale import check
    controls=check(page,ppf,False)['controls']
    if {c['axis'] for c in controls} != {'x','y'}:
        return None
    ends=[p for r in controls for p in r['endpoints_pt']]
    rows=[r['bbox_pt'] for r in controls]
    margin=2.5*ppf
    return Viewport(page,(max(0,min(min(p[0] for p in ends),min(r[0] for r in rows))-margin),
                          max(0,min(min(p[1] for p in ends),min(r[1] for r in rows))-margin),
                          min(page.rect.width,max(max(p[0] for p in ends),max(r[2] for r in rows))+margin),
                          min(page.rect.height,max(max(p[1] for p in ends),max(r[3] for r in rows))+margin)))


def slab_fit(floor, slab, axes, front):
    """Align the witnessed overall axes to dominant slab runs, not parser bounds."""
    edges=[(a,b,math.dist(a,b)) for a,b in zip(slab.exterior.coords,list(slab.exterior.coords)[1:])]
    a,b,_=max(edges,key=lambda e:e[2]); angle=math.atan2(b[1]-a[1],b[0]-a[0]); hits=[]
    garages=[l['at'] for l in floor['labels'] if re.search(r'\bGARAGE\b',l['text'])]
    if len(garages)!=1 or set(axes)!={'x','y'} or front is None:
        raise ValueError('Need a unique plan garage and witnessed overall dimensions on both axes')
    for k in range(4):
        theta=angle+k*math.pi/2; c,s=math.cos(theta),math.sin(theta)
        inv=lambda p:(c*p[0]+s*p[1],-s*p[0]+c*p[1])
        p,q=[inv(t) for t in front]
        rotated=[(inv(u),inv(v),length) for u,v,length in edges]
        sides=[]
        for i in (0,1):
            stations=[(u[i]+v[i])/2 for u,v,l in rotated if l>(2 if i==0 else 12) and abs(u[i]-v[i])<.24]
            if len(stations)<2:
                break
            sides.append((min(stations),max(stations)))
        if len(sides)!=2:
            continue
        train=[(i,axes[key][j],sides[i][j]) for i,key,j in [(0,'x',0),(1,'y',1)]]
        test=[(i,axes[key][j],sides[i][j]) for i,key,j in [(0,'x',1),(1,'y',0)]]
        try:
            shift,err=station_fit(train,test)
        except ValueError:
            continue
        def move(pt,c=c,s=s,t=shift):
            x,y=pt[0]+t[0],pt[1]+t[1]
            return [c*x-s*y,s*x+c*y]
        g=Point([garages[0][i]+shift[i] for i in (0,1)])
        midpoint=Point([(r[0]+r[1])/2 for r in sides]); street=LineString((p,q))
        if street.distance(g)>street.distance(midpoint)-5:
            continue
        # Exact exterior perimeter runs away from the two stations used to fit.
        solids=unary_union([LineString([move(w['a']),move(w['b'])]).buffer(w['t']/2,cap_style=2) for w in floor['walls']])
        unsupported=solids.difference(slab.buffer(.65)).area
        hits.append((unsupported,err,move,solids.area))
    hits.sort(key=lambda t:t[:2])
    if not hits or (len(hits)>1 and hits[1][0]-hits[0][0]<5):
        raise ValueError(f'No unique street-facing slab orientation: {[h[:2] for h in hits]}')
    area,err,move,total=hits[0]
    return move,dict(held_out_overall_max_in=round(err*12,3), wall_area_outside_slab_tolerance_sqft=round(area,2),
                     wall_support_fraction=round(1-area/total,4),
                     method='independently witnessed overall stations and garage facing mapped street')


def story_fit(lo, hi):
    """Infer translation by shared native wall faces plus an independent stair side."""
    proposals=[]
    for i in (0,1):
        rows=[]
        for a in lo['walls']:
            for b in hi['walls']:
                j=1-i
                if max(abs(w['a'][i]-w['b'][i]) for w in (a,b))>.015:
                    continue
                ranges=[sorted([w['a'][j],w['b'][j]]) for w in (a,b)]
                overlap=min(r[1] for r in ranges)-max(r[0] for r in ranges)
                delta=a['a'][i]-b['a'][i]
                if overlap>=7 and abs(delta)<=.25 and abs(a['t']-b['t'])<.13:
                    rows.append((delta,overlap))
        if not rows:
            raise ValueError('No common wall plane at native sheet positions')
        # Architectural plans share a layout grid. Reject alternate shifts,
        # but account for smoothed thin-vs-thick paired wall centers.
        candidate=max(rows,key=lambda row:sum(length for d,length in rows if abs(d-row[0])<.085))[0]
        matches=[d for d,_ in rows if abs(d-candidate)<.085]
        if len(matches)<2:
            raise ValueError('Insufficient distinct shared runs')
        proposals.append((median(matches),len(matches)))
    return tuple(r[0] for r in proposals),[r[1] for r in proposals]


def numbered_flight(low, high, lower, upper, shift):
    """Use native tread stations and their numbered companion sections."""
    src=f'pdf:p{low.number+1},p{high.number+1}:numbered stair and matching native nosings'
    pat=r'''(\d+) RISERS\s+(\d+) (\d+)/(\d+)" HIGH\s+(\d+)" TREADS'''
    notes=[re.findall(pat,' '.join(p.get_text().split())) for p in (low,high)]
    if len(notes[0])!=1 or notes[0]!=notes[1]:
        raise ValueError('No repeated stair rise/pitch schedule')
    count,whole,num,den,depth=map(int,notes[0][0]); riser=whole+num/den
    if not 6<=riser<=8 or not 12<=count<=21:
        raise ValueError('Nonconforming riser schedule')
    ppf=upper['_ppf']; pitch=depth*ppf/12
    candidates=[]
    for axis,bank in upper['_stair_ink']['runs']:
        if axis!='h':
            continue
        for axis2,bank2 in upper['_stair_ink']['runs']:
            if axis2!=axis or bank[0][0]>=bank2[0][0] or len(bank)+len(bank2)!=count-1:
                continue
            run=bank+bank2
            if any(abs(b[0]-a[0]-pitch)>.04*ppf for a,b in zip(run,run[1:])):
                continue
            if max(x[1] for x in run)-min(x[1] for x in run)>.07*ppf:
                continue
            left=median(r[1] for r in run); right=min(r[2] for r in run)
            top=run[0][0]-pitch; foot=run[-1][0]
            # The upper bank includes the top threshold among the detected
            # strokes: verify its preceding tread and the marked top/foot.
            end=run[0][0]-pitch
            common=next((r for o,r in lower['_stair_ink']['runs'] if o==axis and len(r)>=5),None)
            if not common or any(min(abs(t[0]/lower['_ppf']-v[0]/ppf+shift[1]) for v in run)>.10 for t in common):
                continue
            words=high.get_text('words')
            numbers={int(w[4]) for w in words if w[4].isdigit() and left<w[0]<right and top<=w[1]<=foot+pitch}
            if not set(range(2,count))<=numbers:
                # Number 15 is above the first tread stroke.
                numbers={int(w[4]) for w in words if w[4].isdigit() and left<w[0]<right and top-pitch<=w[1]<=foot+pitch}
            if not set(range(2,count))<=numbers:
                continue
            # Terminal and opposite closure bound the hole; upper treads and
            # projected lower treads share the left cheek, with a jog on right.
            if not any(abs(y-end)<.07*ppf and abs(a-left)<.07*ppf and b>=right for y,a,b,_ in upper['_stair_ink']['axes']['h'][0]):
                continue
            candidates.append((run,left,right,end,foot))
    if len(candidates)!=1:
        raise ValueError('No unique witnessed numbered flight')
    run,l,r,top,foot=candidates[0]; bottom=foot
    # Native tread number 1 lies behind its first riser. The lowest step
    # begins at the last station and the top slab begins 15 pitches uphill.
    rect=lambda a,b,c,d:[[(x/ppf)+shift[0],(-y/ppf)+shift[1]] for x,y in ((a,b),(c,b),(c,d),(a,d))]
    rise=count*riser/12
    flight=rect(l,top,r,bottom)
    if abs((bottom-top)/ppf-(count-1)*depth/12)>.05:
        raise ValueError('Numbered flight disagrees with written depth')
    void=rect(l,top,r,foot)
    return dict(id='numbered-stair',poly=void,up_to=1,risers=count,flights=[dict(poly=flight,run_dir=[0,1],steps=count,base_step=0)],landings=[],src=src),rise
