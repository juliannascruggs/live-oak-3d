"""Audit a tagged permit window schedule against independently drawn plan vectors."""
import math
import re
from statistics import mean

from roof_compile import sheet_origin
from roof_record_sets import BANISTER

# A0.2 tags cross-referenced to A2.0/A2.1 glazing-symbol strokes. B and N
# are each one scheduled assembly with two drawn lights and a common mullion.
BANISTER_TAGS = (
    (5, ('DINING','OFFICE'), dict(A=(498,), B=(1042,1045), C=(997,), C2=(1000,), D=(971,),
        E=(538,), F=(519,), G=(624,), H=(1056,), I=(975,))),
    (6, ('LAUNDRY','MASTER BEDRM'), dict(J=(145,), K=(656,), L=(653,), M=(695,), M2=(585,),
        M3=(692,), N=(441,444), O=(446,), O2=(701,), P=(662,), Q=(675,), R=(667,),
        S=(671,), T=(289,), U=(147,))),
)


def schedule(page):
    words = page.get_text('words')
    out = {}
    measure = r"(\d+)'(\d+)\""
    for x,y,_,_,tag,*_ in words:
        if not (811<x<831 and 770<y<1370 and re.fullmatch('[A-Z]2?|M3',tag)):
            continue
        row = ' '.join(w[4] for w in sorted(words) if 850<w[0]<1200 and abs(w[1]-y)<3)
        match = re.match(rf'{measure}X{measure}\s+{measure}\s+(FIXED|CASEMENT)',row)
        if match:
            a,b,c,d,e,f = map(int,match.groups()[:6]); head=e+f/12
            out[tag] = dict(width=a+b/12, head=head, sill=head-c-d/12, style=match[7].lower())
    return out


def reconcile_windows(doc, digest, house):
    if digest != BANISTER:
        return None
    sched = schedule(doc[1]); checks=[]; revisions=[]
    if set(sched) != {tag for _,_,group in BANISTER_TAGS for tag in group}:
        raise ValueError('A0.2 schedule and reviewed plan inventory differ')
    for floor,(page,labels,selectors) in zip(house['floors'],BANISTER_TAGS,strict=True):
        pg=doc[page-1]; x,y=sheet_origin(doc,dict(floor_page=page,labels=labels,sheet_delta=(0,0)),floor)
        to_plan=lambda x0,y0: ((x0-x)/18,(y-y0)/18)
        ds={r['seqno']:r for r in pg.get_drawings()}; old=[o for o in floor['openings'] if o['kind']=='window']; installed=[]
        for tag,paths in selectors.items():
            spec=sched[tag]; lines=[(a,b) for s in paths for k,*pts in ds[s]['items'] if k=='l' for a,b in [pts] if abs(a-b)>40]
            a,b=lines[0]; axis=int(abs(a.y-b.y)>abs(a.x-b.x)); points=[p for line in lines for p in line]
            lo,hi=min(p[axis] for p in points),max(p[axis] for p in points); station=mean(p[1-axis] for p in points)
            ends=[to_plan(station,u) if axis else to_plan(u,station) for u in (lo,hi)]
            mark=[w for w in pg.get_text('words') if w[4]==tag]
            midpoint=[mean(p[i] for p in points) for i in (0,1)]
            if not any(math.dist(midpoint,((w[0]+w[2])/2,(w[1]+w[3])/2))<25 for w in mark) or abs((hi-lo)/18-spec['width'])>.25:
                raise ValueError(f'A2 plan and A0.2 schedule conflict for {tag}')
            candidates=[]
            for w in floor['walls']:
                a,b=w['a'],w['b']; L=math.dist(a,b); ux,uy=((b[i]-a[i])/L for i in (0,1))
                if abs((ux,uy)[axis])<.999:continue
                d=[(p[0]-a[0],p[1]-a[1]) for p in ends]; u,v=sorted(px*ux+py*uy for px,py in d)
                off=max(abs(px*uy-py*ux) for px,py in d)
                if u>=-.015 and v<=L+.015 and off<=w['t']/2+.035:
                    candidates.append((off,w,L,u,v))
            if len(candidates)!=1:
                raise ValueError(f'Window {tag}: expected one measured host, found {len(candidates)}')
            _,w,L,u,v=candidates[0]; width=min(v,L)-max(u,0); at=max(u,0)
            if abs(width-spec['width'])>.25:
                raise ValueError(f'Window {tag}: measured aperture differs from schedule')
            row=dict(tag=tag,wall=w['id'],kind='window',at=at,**spec); row['width']=width
            row.update(id=f"window-{floor['level']}-{tag}",src=f'pdf:p{page}:vector glazing {tag} ({",".join(map(str,paths))}); pdf:p2:A0.2 schedule {tag}')
            for o in [*installed,*(o for o in floor['openings'] if o['kind']!='window')]:
                if o['wall']==w['id'] and min(at+width,o['at']+o['width'])-max(at,o['at'])>.02:
                    raise ValueError(f'Window {tag}: overlaps opening {o["id"]}')
            prior=[o for o in old if o['wall']==w['id'] and abs(o['at']-(at+width/2))<.08]
            checks.append(dict(tag=tag,source=row['src'],wall=w['id'],at=at,width=width,head=row['head'],sill=row['sill'],previous=[o['id'] for o in prior],
                               status='misplaced and wrong heights' if prior else 'missing'))
            installed.append(row)
        used={o for row in checks for o in row['previous']}
        checks.extend(dict(tag=None,previous=[o['id']],status='no matching tagged window') for o in old if o['id'] not in used)
        revisions.append((floor,[o for o in floor['openings'] if o['kind']!='window']+installed))
    for floor,openings in revisions:
        floor['openings']=openings
    return checks
