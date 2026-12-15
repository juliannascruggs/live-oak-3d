"""Read faceted swings at true gaps in gray-filled native permit walls."""
from collections import defaultdict
from math import hypot


def faceted_garage_gaps(ink, ppf):
    """Horizontal wall gaps only; keep the classifier scoped to the tested ink."""
    bands=defaultdict(set)
    curves,leaves,caps=[],[],[]
    for d in ink:
        r, fill=d['rect'],d.get('fill')
        if fill and .15<min(fill)<=max(fill)<.86 and max(fill)-min(fill)<.01:
            if .25*ppf<=r.height<=.75*ppf and r.width>=1.5*ppf:
                bands[round(r.y0,2),round(r.y1,2)].add((round(r.x0,2),round(r.x1,2)))
        if d['type']!='s' or not all(i[0]=='l' for i in d['items']): continue
        ls=[(a,b) for _,a,b in d['items']]
        if len(ls)>=3 and all(a[1]==b[0] for a,b in zip(ls,ls[1:])):
            curves.append([ls[0][0],*[b for _,b in ls]])
        for a,b in ls:
            if 1.9*ppf<=hypot(a.x-b.x,a.y-b.y)<=4*ppf and abs(a.y-b.y)>.55*ppf and abs(a.x-b.x)>.35*ppf:
                leaves.extend(((a,b),(b,a)))
            if abs(a.x-b.x)<.05 and .25*ppf<=abs(a.y-b.y)<=.9*ppf: caps.append((a.x,*sorted((a.y,b.y))))
    out=set()
    for (top,bottom),intervals in bands.items():
        for a,lo in intervals:
            for hi,b in intervals:
                width=hi-lo
                if not 2.3*ppf<=width<=3.5*ppf: continue
                if any(max(x,lo+.1)<min(y,hi-.1) for x,y in intervals): continue
                if not all(any(abs(x-e)<.1 and u<=top+.1 and v>=bottom-.1 for x,u,v in caps) for e in (lo,hi)): continue
                for hinge,free in ((lo,hi),(hi,lo)):
                    for y in (top,bottom):
                        near=lambda p,x,v: hypot(p.x-x,p.y-v)<.10*ppf
                        for leaf,end in leaves:
                            if not near(leaf,hinge,y) or abs(hypot(end.x-hinge,end.y-y)-width)>.08*ppf: continue
                            if any((near(c[0],free,y) and near(c[-1],end.x,end.y) or near(c[-1],free,y) and near(c[0],end.x,end.y))
                                   and all(abs(hypot(p.x-hinge,p.y-y)-width)<.08*ppf for p in c) for c in curves):
                                out.add((lo,hi,top,bottom))
    return out


def open_garage_passage(page, floor, offset, ppf):
    """Cut only the exact witnessed aperture, leaving other wall runs intact."""
    from shapely.geometry import Point, Polygon
    garage=[Polygon(r['poly'],r.get('holes',[])) for r in floor['rooms']
            if any('GARAGE' in t.upper() for t in r.get('labels',[]))]
    if not garage: return None
    x,y=offset
    matches=[]
    for lo,hi,top,bottom in sorted(faceted_garage_gaps(page.get_drawings(),ppf)):
        lo,hi=x+lo/ppf,x+hi/ppf
        mid=y-(top+bottom)/(2*ppf)
        near=[Point((lo+hi)/2,mid+s*.85) for s in (-1,1)]
        if sum(any(g.covers(p) for g in garage) for p in near)!=1: continue
        walls=[]
        for w in floor['walls']:
            a,b=w['a'],w['b']
            if max(a[0],b[0])<=lo or min(a[0],b[0])>=hi: continue
            if abs(a[1]-b[1])<.001 and abs(mid-a[1])<w['t']/2:
                walls.append(w)
        if any(not w['src'].endswith(':pairs') or any(o['wall']==w['id'] for o in floor['openings']) for w in walls): continue
        matches.append((lo,hi,mid,(bottom-top)/ppf,walls))
    if len(matches)!=1: return None
    lo,hi,mid,t,walls=matches[0]
    for w in walls:
        floor['walls'].remove(w)
        low,high=sorted((w['a'][0],w['b'][0]))
        yy=w['a'][1]
        for k,a,b in [('left',low,lo),('right',hi,high)]:
            a,b=max(a,low),min(b,high)
            if b-a>.001: floor['walls'].append(w | dict(id=f"{w['id']}-{k}",a=[a,yy],b=[b,yy]))
    src=f'pdf:p{page.number+1}:gray-caps+faceted-swing+leaf'
    wid='garage-passage'
    floor['walls'].append(dict(id=wid,a=[lo,mid],b=[hi,mid],t=t,exterior=False,src=src))
    floor['openings'].append(dict(id=wid,wall=wid,kind='opening',at=0,width=hi-lo,sill=0,head=6.67,src=src))
    floor['garage_datum_status']='local preview only: garage datum not applied'
    return dict(src=src,width_ft=hi-lo,trimmed=[w['id'] for w in walls])
