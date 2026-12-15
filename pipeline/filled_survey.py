"""Recover straight survey courses printed as narrow filled vector bands."""
from itertools import combinations, product
from math import dist, hypot, prod
from statistics import median

from shapely.geometry import LineString, Point, Polygon


def band_runs(page):
    for draw in page.get_drawings():
        if draw['type'] != 'f' or draw.get('fill') != (0,0,0):
            continue
        sides=[]
        for item in draw['items']:
            if item[0]=='re':
                r=item[1]; q=[r.tl,r.tr,r.br,r.bl,r.tl]
                sides.extend(zip(q,q[1:]))
            elif item[0]=='l':
                sides.append(item[1:])
        for (a,b),(c,d) in combinations(sides,2):
            length=dist(a,b)
            if length<3 or abs(dist(c,d)-length)>max(1.1,length*.02):
                continue
            if dist(a,c)>dist(a,d):
                c,d=d,c
            dx,dy=(b.x-a.x)/length,(b.y-a.y)/length
            w0=(c.x-a.x)*dy-(c.y-a.y)*dx
            w1=(d.x-b.x)*dy-(d.y-b.y)*dx
            if not (.55<=abs(w0)<=3 and abs(w0-w1)<.23 and abs((c.x-a.x)*dx+(c.y-a.y)*dy)<1.3):
                continue
            yield LineString(((a+c)/2,(b+d)/2))


def course_polygon(runs,hints):
    """Use independent nearby length labels, corner closure, and one common scale."""
    runs=list(runs)
    if len(hints)!=4 or any(not 15<=feet<=500 for _,feet in hints):
        raise ValueError('Expected four independently read course lengths')
    options=[]
    for xy,feet in hints:
        label=Point(xy); choices={}
        for seed in runs:
            if seed.length<12 or seed.distance(label)>32:
                continue
            (x,y),(u,v)=seed.coords
            dx,dy=(u-x)/seed.length,(v-y)/seed.length
            def pr(a,b):return ((a-x)*dx+(b-y)*dy,(b-y)*dx-(a-x)*dy)
            ranges=[]
            for line in runs:
                (a,c),(b,d)=[pr(*p) for p in line.coords]
                if max(abs(c),abs(d))<.55:
                    ranges.append(sorted((a,b)))
            merged=[]
            for a,b in sorted(ranges):
                if merged and a<=merged[-1][1]+15:
                    merged[-1][1]=max(merged[-1][1],b)
                else:
                    merged.append([a,b])
            t,_=pr(*xy)
            for a,b in merged:
                if a+.10*(b-a)<t<b-.10*(b-a) and 1.8<=(b-a)/feet<=36:
                    q=tuple(sorted(((x+a*dx,y+a*dy),(x+b*dx,y+b*dy))))
                    choices[tuple(round(k,1) for p in q for k in p)] = q
        options.append(list(choices.values()))
    if any(not a for a in options):
        raise ValueError(f'No filled course at length label(s) {[i+1 for i,a in enumerate(options) if not a]}')
    if prod(map(len,options))>20000:
        raise ValueError('Too many competing filled courses')
    fits=[]
    for lines in product(*options):
        # For each successive course, cut the shared corner at the nearby line intersection.
        corners=[]
        for l,m in zip(lines,lines[1:]+lines[:1]):
            (a,b),(c,d)=min(((l[::i],m[::j]) for i in (1,-1) for j in (1,-1)),key=lambda k:dist(k[0][0],k[1][0]))
            if dist(a,c)>3:
                break
            u,v=b[0]-a[0],b[1]-a[1]; e,f=d[0]-c[0],d[1]-c[1]; det=u*f-v*e
            if abs(det)<.1*hypot(u,v)*hypot(e,f):
                break
            t=((c[0]-a[0])*f-(c[1]-a[1])*e)/det
            corners.append((a[0]+t*u,a[1]+t*v))
        if len(corners)!=4:
            continue
        poly=Polygon(corners)
        if not poly.is_valid:
            continue
        scales=[dist(a,b)/feet for a,b,(_,feet) in zip(corners[-1:]+corners[:-1],corners,hints)]
        scale=median(scales); error=max(abs(s/scale-1) for s in scales)
        if error<=.01:
            fits.append((error,poly,scale,scales))
    if not fits:
        raise ValueError('Filled courses do not close at one written scale')
    fits.sort(key=lambda r:r[0]); _,poly,scale,scales=fits[0]
    if any(p.boundary.hausdorff_distance(poly.boundary)>1 for _,p,_,_ in fits[1:]):
        raise ValueError('Multiple closed filled course candidates')
    return poly,scale,scales
