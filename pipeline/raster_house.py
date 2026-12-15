"""Raster topology proposals; virtual opening seals are never physical walls."""
from itertools import combinations

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union


def band(run):
    ax,a,b,m,t = run
    return box(m-t/2,a,m+t/2,b) if ax else box(a,m-t/2,b,m+t/2)


def opening_ink(gray, ax, a, b, m, t, ppf):
    """Require multiple distinct stroke stations aligned within the wall band."""
    im = gray.T if ax else gray
    a,b = round(a+.12*ppf),round(b-.12*ppf)
    lo,hi = max(0,round(m-t/2-.35*ppf)),min(im.shape[0],round(m+t/2+.35*ppf+1))
    roi = im[lo:hi,a:b] < 185
    if not roi.size:
        return False
    rows = np.flatnonzero(roi.mean(axis=1) > .82)
    return len(np.split(rows,np.flatnonzero(np.diff(rows)>1)+1)) >= 2


def swing_ink(gray, ax, a, b, mid):
    """Look for a jamb-hinged leaf and a curved quarter-circle swing."""
    image = gray.T if ax else gray
    radius = b-a
    theta = np.linspace(.22, 1.35, 18)
    steps = np.linspace(.2,.8,14)
    h,w = image.shape
    def supported(x,y):
        x,y = np.broadcast_arrays(x,y)
        for dx,dy in ((0,0),(-2,0),(2,0),(0,-2),(0,2)):
            xx,yy = np.rint(x+dx).astype(int),np.rint(y+dy).astype(int)
            if min(xx)>=0 and min(yy)>=0 and max(xx)<w and max(yy)<h:
                yield image[yy,xx]<170

    def support(x,y):
        votes = list(supported(x,y))
        return np.logical_or.reduce(votes).mean() if votes else 0
    for hinge, along in ((a,1),(b,-1)):
        for face in (-1,1):
            for dx in (-.04,0,.04):
                for dy in (-.06,0,.06):
                    x,y=hinge+dx*radius,mid+dy*radius
                    if support(np.full_like(steps,x),y+face*radius*steps)<.72:
                        continue
                    if any(support(x+along*r*np.cos(theta), y+face*r*np.sin(theta))>=.72
                           for r in radius*np.array([.94,1.,1.06])):
                        return True
    return False


def opening_bridges(gray, runs, ppf, allow_swing=False):
    for first, second in combinations(runs,2):
        ax,a,b,m,t = first
        other,c,d,n,s = second
        if ax!=other or abs(m-n)>.11*ppf or abs(s-t)>.25*ppf:
            continue
        if c<a:
            a,b,c,d = c,d,a,b
        if not 2*ppf<=c-b<=16*ppf:
            continue
        if any(o==ax and abs(mid-m)<.12*ppf and min(c,end)-max(b,start)>.25*ppf
               for o,start,end,mid,_ in runs):
            continue
        mid = (m+n)/2
        if (opening_ink(gray,ax,b,c,mid,max(t,s),ppf) or
                (allow_swing and c-b<=5*ppf and swing_ink(gray,ax,b,c,mid))):
            yield (ax,b,c,mid,min(t,s))


def corner_bridges(gray, runs, ppf):
    """Reconnect short perpendicular junctions only where a stroke spans the gap."""
    horiz=[r for r in runs if r[0]==0]
    vert=[r for r in runs if r[0]==1]
    for _,a,b,m,t in horiz:
        for _,c,d,n,s in vert:
            x,y=max(a,min(n,b)),max(c,min(m,d))
            distances=(abs(x-n),abs(y-m))
            if not .04*ppf<max(distances)<=1.5*ppf:
                continue
            legs=[]
            for ax,start,end,mid,thick,peer_thick in ((0,x,n,m,t,s),(1,y,m,n,s,t)):
                if abs(start-end)<=max(.04*ppf,peer_thick/2):
                    continue
                im=gray.T if ax else gray
                lo,hi=map(round,sorted((start,end)))
                l,h=max(0,round(mid-thick/2)),min(im.shape[0],round(mid+thick/2)+1)
                patch=im[l:h,lo:hi+1]
                if not patch.size or np.max((patch<185).mean(axis=1))<.85:
                    break
                legs.append((ax,min(start,end),max(start,end),mid,thick))
            else:
                yield from legs


def assemble(gray, runs, ppf, anchors, reviewed_seals=(), *, allow_swing=False, site_area_sf=None):
    """Find a supported shell. Unbounded or ambiguous anchor networks abstain."""
    bridges = list(opening_bridges(gray,runs,ppf,allow_swing)) + list(reviewed_seals)
    if allow_swing:
        bridges.extend(corner_bridges(gray,runs,ppf))
    bridges = list(dict.fromkeys(bridges))
    joint = .105*ppf
    solids = unary_union([band(r).buffer(joint,join_style='mitre') for r in (*runs,*bridges)])
    shapes = list(getattr(solids,'geoms',[solids]))
    shells = [Polygon(p.exterior) for p in shapes if isinstance(p,Polygon) and p.interiors and
              p.area>0 and Polygon(p.exterior).area>=120*ppf**2 and
              (not anchors or any(Polygon(p.exterior).covers(Point(a)) for a in anchors))]
    outer = [p for p in shells if not any(q is not p and q.covers(p) for q in shells)]
    if len(outer)!=1:
        return None
    shell = outer[0].buffer(-joint,join_style='mitre')
    if (not isinstance(shell,Polygon) or not shell.is_valid or
            (site_area_sf is not None and (not np.isfinite(site_area_sf) or site_area_sf<=0 or
             abs(shell.area/ppf**2/site_area_sf-1)>.15)) or
            not all(shell.covers(Point(a)) for a in anchors)):
        return None
    cells=[]
    for p in shapes:
        if not isinstance(p,Polygon) or not outer[0].covers(p):
            continue
        for ring in p.interiors:
            cell = Polygon(ring).difference(solids).buffer(joint,join_style='mitre').intersection(shell)
            for c in getattr(cell,'geoms',[cell]):
                if isinstance(c,Polygon) and c.area>=12*ppf**2 and c.is_valid:
                    cells.append(c)
    return dict(shell=shell,cells=cells,bridges=bridges) if cells else None


def register(lower, upper, ground_ppf, *, require_holdout=True):
    """Isotropic, no rotation: three matched corners fit, remaining corners test."""
    a,b = np.asarray(lower,dtype=float),np.asarray(upper,dtype=float)
    if (a.shape!=b.shape or a.ndim!=2 or a.shape[1]!=2 or
            len(a)<(4 if require_holdout else 3) or not np.isfinite([a,b]).all() or not np.isfinite(ground_ppf) or ground_ppf<=0):
        return None
    fa,fb=a[:3],b[:3]
    if np.linalg.matrix_rank(fb-fb.mean(0))<2:
        return None
    x,y=fb-fb.mean(0),fa-fa.mean(0)
    factor = float((x*y).sum()/(x*x).sum())
    offset = fa.mean(0)-factor*fb.mean(0)
    errors = np.linalg.norm(factor*b+offset-a,axis=1)*12/ground_ppf
    if not .5<=factor<=2 or max(errors)>2:
        return None
    return dict(factor=factor,offset_px=offset.tolist(),fit_in=errors[:3].tolist(),
                holdout_in=errors[3:].tolist(),px_per_ft=ground_ppf/factor)
