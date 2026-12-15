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
    return bool(len(rows) and np.any(np.diff(rows)>1))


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


def scanned_swing(gray, ax, a, b, mid, ppf, *, hinge_end=None):
    """Match the leaf and arc together; scanned leaves need not be at 90°."""
    image = gray.T if ax else gray
    radius = b-a
    shifts = np.arange(-3,4)*.08*ppf
    ds, dn = (v.reshape(-1,1) for v in np.meshgrid(shifts,shifts))
    tol = max(1,round(.055*ppf))
    dx,dy = np.array([(0,0),(tol,0),(-tol,0),(0,tol),(0,-tol)]).T
    def coverage(x,y):
        x=np.rint(x).astype(int)[...,None]+dx
        y=np.rint(y).astype(int)[...,None]+dy
        valid=(x>=0)&(x<image.shape[1])&(y>=0)&(y<image.shape[0])
        return (valid & (image[y.clip(0,image.shape[0]-1),x.clip(0,image.shape[1]-1)]<185)).any(-1).mean(-1)
    steps = np.linspace(.16,.86,16)*radius
    for idx, (jamb,direction) in enumerate(((a,1),(b,-1))):
        if hinge_end is not None and idx != hinge_end:
            continue
        for side in (-1,1):
            x,y=jamb+ds,mid+dn
            for angle in (np.pi/4,np.pi/3,5*np.pi/12,np.pi/2):
                leaf=coverage(x+direction*steps*np.cos(angle),y+side*steps*np.sin(angle))>=.84
                if not leaf.any():
                    continue
                theta=np.linspace(.19,angle-.12,18)
                for r in radius*np.array([.90,.96,1.,1.05,1.11]):
                    if np.any(coverage(x[leaf]+direction*r*np.cos(theta),y[leaf]+side*r*np.sin(theta))>=.79):
                        return True
    return False


def opening_bridges(gray, runs, ppf, allow_swing=False, scan_repairs=False):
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
        glazing = opening_ink(gray,ax,b,c,mid,max(t,s),ppf)
        swing = allow_swing and c-b<=5*ppf and (
            scanned_swing(gray,ax,b,c,mid,ppf) if scan_repairs else swing_ink(gray,ax,b,c,mid))
        if glazing or swing:
            yield (ax,b,c,mid,min(t,s))


def measured_openings(gray, runs, ppf):
    """Measured wall ends plus visible jamb caps, not a blank topology seal."""
    for left, right in combinations(sorted(set(map(tuple, runs))), 2):
        ax, _, a, m, t = left
        o, b, _, n, s = right
        if (o != ax or abs(n-m) > .09*ppf or abs(t-s) > .11*ppf or
            not 1.8*ppf <= b-a <= 10*ppf or not .25*ppf <= min(t,s) <= .8*ppf):
            continue
        mid = (m+n)/2
        thickness = min(t,s)
        aperture = band((ax,a+.12*ppf,b-.12*ppf,mid,thickness*.75))
        if any(aperture.intersection(band(r)).area > .02*aperture.area for r in runs):
            continue
        im = gray.T if ax else gray
        k = max(1,round(.07*ppf))
        def cap(end, center, depth):
            x,y,Y=round(end),round(center-depth*.42),round(center+depth*.42)+1
            q=im[max(0,y):Y,max(0,x-k):x+k+1]<180
            return q.size and q.any(axis=1).mean()>=.86
        if not (cap(a,m,t) and cap(b,n,s)):
            continue
        if 1.9*ppf <= b-a < 3.5*ppf and scanned_swing(gray,ax,a,b,mid,ppf):
            yield (ax,a,b,mid,thickness,'swing-and-jamb-gap')
            continue
        c=(a+b)/2
        # Require two actual leaves/arcs, not one small swing plus whitespace.
        if b-a>=3.8*ppf:
            halves = [scanned_swing(gray,ax,l,h,mid,ppf,hinge_end=i)
                      for i,(l,h) in enumerate(((a,c),(c,b)))]
            if all(halves):
                yield (ax,a,b,mid,thickness,'double-swing')
            if any(halves):
                continue
        q=im[max(0,round(mid-thickness*.5)):round(mid+thickness*.5)+1,
             round(a+.13*ppf):round(b-.13*ppf)]<175
        if b-a>=3.5*ppf and q.size and q.mean()<.04 and q.mean(axis=1).max()<.25:
            yield (ax,a,b,mid,thickness,'cased-gap')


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


def scan_bands(gray, runs):
    """Reject white-core line pairs in scans drawn with hatched/filled walls."""
    result = []
    for ax,a,b,m,t in runs:
        im = gray.T if ax else gray
        radius = max(1,round(t*.27))
        q = im[max(0,round(m)-radius):round(m)+radius+1,round(a)+3:round(b)-3]
        if q.size and (q<180).mean() >= .028:
            result.append((ax,a,b,m,t))
    return result


def stitch_scan_bands(runs, ppf):
    """Combine overlapping duplicate detections at a single wall station."""
    groups = []
    for ax,a,b,m,t in sorted(runs,key=lambda r:r[1]-r[2]):
        for i,(o,c,d,n,s) in enumerate(groups):
            if ax==o and abs(m-n)<.17*ppf and max(a-d,c-b)<=0:
                groups[i]=(o,min(a,c),max(b,d),n,s)
                break
        else:
            groups.append((ax,a,b,m,t))
    return groups


def scan_junctions(gray, runs, ppf):
    """Topology only. Carry an ink-backed stroke to a nearby orthogonal wall."""
    for ax,a,b,m,t in runs:
        im=gray.T if ax else gray
        lo,hi=max(0,round(m-t/2)-2),min(im.shape[0],round(m+t/2)+3)
        for end,direction in ((a,-1),(b,1)):
            candidates=[]
            for o,c,d,n,s in runs:
                gap=(n-end)*direction
                if o==ax or not .04*ppf<gap<=3*ppf or not c-.3*ppf<=m<=d+.3*ppf:
                    continue
                l,h=sorted((round(end),round(n)))
                patch=im[lo:hi,l:h+1]<185
                if patch.size and (patch.mean(axis=1).max()>=.72 or
                                   (gap<=.35*ppf and patch.any(axis=0).mean()>=.65)):
                    candidates.append((gap,n))
            if candidates:
                _,n=min(candidates)
                yield (ax,min(end,n),max(end,n),m,t)


def perpendicular_swings(gray, runs, ppf):
    """A door can terminate against a crossing wall rather than a second stub."""
    for ax,a,b,m,t in runs:
        for end,sign in ((a,-1),(b,1)):
            for o,c,d,n,s in runs:
                gap=(n-end)*sign
                if o==ax or not 1.8*ppf<gap<4.8*ppf or not c-.25*ppf<m<d+.25*ppf:
                    continue
                lo,hi=sorted((n,end))
                if scanned_swing(gray,ax,lo,hi,m,ppf):
                    yield (ax,lo,hi,m,t)


def assemble(gray, runs, ppf, anchors, reviewed_seals=(), *, allow_swing=False, site_area_sf=None, scan_repairs=False, min_cell_sf=12):
    """Find a supported shell. Unbounded or ambiguous anchor networks abstain."""
    bridges = list(opening_bridges(gray,runs,ppf,allow_swing,scan_repairs)) + list(reviewed_seals)
    if allow_swing:
        bridges.extend(corner_bridges(gray,runs,ppf))
    if scan_repairs:
        bridges.extend(scan_junctions(gray,runs,ppf))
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
                if isinstance(c,Polygon) and c.area>=min_cell_sf*ppf**2 and c.is_valid:
                    cells.append(c)
    return dict(shell=shell,cells=cells,bridges=bridges) if cells else None


def staggered_scan_swings(gray, runs, ppf):
    """A jamb can be offset from its wall and terminate along a cross wall."""
    for ax,a,b,m,t in runs:
        if not .24*ppf <= t <= .62*ppf:
            continue
        for end,sign in ((a,-1),(b,1)):
            for o,c,d,n,s in runs:
                if o==ax or not 1.8*ppf<(n-end)*sign<4.1*ppf:
                    continue
                # A jog may have a short return at either jamb. Limit the
                # search to crossing-wall support plus a nearby parallel face.
                if not any(q==ax and min(abs(f-end),abs(h-end),abs(f-n),abs(h-n))<.6*ppf and
                           .20*ppf<abs(j-m)<1.8*ppf for q,f,h,j,_ in runs):
                    continue
                lo,hi=sorted((end,n))
                for shift in (.25,-.25,.45,-.45,.65,-.65,.85,-.85):
                    mid=m+shift*ppf
                    if not c-.3*ppf<=mid<=d+.3*ppf:
                        continue
                    for da,db in ((0,0),(.24,0),(0,-.35),(.24,-.35),(.35,-.52),(.24,-.85)):
                        if scanned_swing(gray,ax,lo+da*ppf,hi+db*ppf,mid,ppf):
                            yield ax,lo,hi,mid,t
                            break


def split_scan_rooms(result, gray, runs, ppf, labels, *, circulation=False):
    """Test crossing-wall door seals against existing room topology."""
    if result is None:
        return None
    def assignments(cells):
        groups = [{l['text'] for l in labels if cell.covers(Point(l['at']))} for cell in cells]
        return set().union(*groups), {frozenset(p) for group in groups for p in combinations(group,2)}

    # Different functions can share one open-plan cell; a kitchen and dining
    # label by themselves are not evidence for a missing partition.
    kinds = {'bedroom'} if circulation else {'bedroom','bath','garage','closet','office','laundry'}
    private = [l for l in labels if l.get('name') in kinds]
    if len(private) < (1 if circulation else 2):
        return result
    cells, seals = result['cells'], list(result['bridges'])
    circulation_cells = []
    candidates = perpendicular_swings(gray,runs,ppf)
    if circulation:
        candidates = staggered_scan_swings(gray,runs,ppf)
    for door in dict.fromkeys(candidates):
        line=run_line(door)
        hosts=[c for c in cells if c.intersects(line) and any(c.covers(Point(l['at'])) for l in private)]
        if len(hosts)!=1:
            continue
        host=hosts[0]
        proposal=assemble(gray,runs,ppf,[],[*seals,door],allow_swing=True,scan_repairs=True)
        if proposal is None or not proposal['shell'].equals(result['shell']):
            continue
        labels_before, merged_before = assignments(cells)
        labels_after, merged_after = assignments(proposal['cells'])
        children=[c for c in proposal['cells'] if host.intersection(c).area>.9*c.area]
        unlabeled=[c for c in children if not any(c.covers(Point(l['at'])) for l in labels)]
        labeled=[c for c in children if any(c.covers(Point(l['at'])) for l in private)]
        hall = (len(children)==2 and len(unlabeled)==len(labeled)==1 and
                unlabeled[0].area>=15*ppf**2 and len(proposal['cells'])==len(cells)+1)
        if labels_before <= labels_after and (merged_after < merged_before or (circulation and hall and merged_after==merged_before)):
            cells=proposal['cells']
            seals.append(door)
            if circulation and hall:
                circulation_cells.append(unlabeled[0])
    return result | dict(cells=cells,bridges=seals,circulation=circulation_cells)


def run_line(run):
    from shapely.geometry import LineString
    ax,a,b,m,_=run
    return LineString([(m,a),(m,b)] if ax else [(a,m),(b,m)])


def recover_clear_scan_bands(gray, runs, raw, ppf):
    """White-core paired faces with a tied end are not the same as empty ink."""
    recovered=[]
    for r in raw:
        ax,a,b,m,t=r
        if not (.27*ppf<=t<=.60*ppf and b-a>=2*ppf):
            continue
        if any(o==ax and abs(m-n)<.38*ppf and min(b,d)-max(a,c)>.65*(b-a)
               for o,c,d,n,_ in runs):
            continue
        if not any(o!=ax and min(abs(n-a),abs(n-b))<.32*ppf and c-.15*ppf<=m<=d+.15*ppf
                   for o,c,d,n,_ in runs):
            continue
        im=gray.T if ax else gray
        k=max(1,round(.045*ppf))
        l,h=round(a+.12*ppf),round(b-.12*ppf)
        faces=[im[max(0,y-k):y+k+1,l:h]<185 for y in map(round,(m-t/2,m+t/2))]
        mid=im[max(0,round(m)-k):round(m)+k+1,l:h]
        if all(f.size and f.any(0).mean()>=.92 for f in faces) and mid.size and (mid<185).mean()<.028:
            recovered.append(r)
    return recovered


def prune_scan_artifacts(runs, ppf, *, topology=None):
    """Withhold isolated broad pairs and uncorroborated interior symbol ink."""
    if topology:
        from raster_plan import _tread_bands
        treads=set(_tread_bands(runs,ppf))
        edges=unary_union([topology['shell'].boundary, *(c.exterior for c in topology['cells'])])
        def supported(r):
            ax,a,b,m,t=r
            line=run_line(r)
            if r in treads:
                return False
            if edges.buffer(t/2+.11*ppf).intersection(line).length >= .49*line.length:
                return True
            # A short wall between a crossing face and an ink-witnessed
            # gap can survive even if the whole room did not polygonize.
            for end,far in ((a,b),(b,a)):
                joined=any(o==ax and abs(m-n)<=.08*ppf and abs(t-s)<=.2*ppf and
                           min(abs(end-c),abs(end-d))<=.10*ppf and
                           (end-far)*((c+d)/2-end)>0
                           for o,c,d,n,s in topology.get('bridges',()))
                crossed=any(o!=ax and c-.12*ppf<=m<=d+.12*ppf and
                            a-.12*ppf<=n<=b+.12*ppf for o,c,d,n,_ in runs)
                if .24*ppf<=t<=.52*ppf and joined and crossed:
                    return True
            # An interior wall stub can border a small closet omitted by the
            # cell area cutoff; keep its measurable orthogonal junction.
            return t<=.55*ppf and any(o!=ax and s<=.64*ppf and
                min(abs(n-a),abs(n-b)) <= (s+t)/2+.12*ppf and c-.12*ppf<=m<=d+.12*ppf
                for o,c,d,n,s in runs)
        runs=[r for r in runs if supported(r)]
    return [r for r in runs if r[4]<=.72*ppf or any(
        o!=r[0] and min(abs(n-r[1]),abs(n-r[2]))<.48*ppf and c-.2*ppf<r[3]<d+.2*ppf
        for o,c,d,n,_ in runs)]


def recover_scan_partition(result, gray, runs, ppf, labels):
    """Retry faint paired faces only inside a cell with conflicting bedrooms."""
    import cv2
    from raster_plan import wall_runs, _tread_bands

    if result is None:
        return result,runs
    def groups(cells, labels):
        return [{i for i,l in enumerate(labels) if c.covers(Point(l['at']))} for c in cells]
    beds=[l for l in labels if l['name']=='bedroom']
    merged=[c for c,g in zip(result['cells'],groups(result['cells'],beds)) if len(g)>1]
    if not merged:
        return result,runs
    zone=unary_union(merged).buffer(.22*ppf)
    x,y,X,Y=zone.bounds
    x,y=max(0,int(x)),max(0,int(y))
    X,Y=min(gray.shape[1],int(X)+1),min(gray.shape[0],int(Y)+1)
    local=gray[y:Y,x:X]
    if not local.size:
        return result,runs
    candidates=wall_runs((local<245).astype(np.uint8),ppf)
    treads=set(_tread_bands(candidates,ppf))
    extra=[]
    for ax,a,b,m,t in candidates:
        if (ax,a,b,m,t) in treads or t>.56*ppf:
            continue
        if ax:
            a,b,m=a+y,b+y,m+x
        else:
            a,b,m=a+x,b+x,m+y
        r=(ax,a,b,m,t); line=run_line(r)
        if zone.intersection(line).length<.60*line.length or any(
                ax==o and abs(m-n)<.13*ppf and min(b,d)-max(a,c)>.85*(b-a) for o,c,d,n,_ in runs):
            continue
        # Require two continuous faces, not a single broad blur from the retry.
        im=gray.T if ax else gray
        votes=(im[max(0,round(m-t/2)-2):round(m+t/2)+3,round(a):round(b)]<245).mean(1)
        faces=np.flatnonzero(votes>=.85)
        if len(faces)>=2 and np.ptp(faces)>=.80*t and np.min(votes[faces[0]:faces[-1]+1])<.85:
            extra.append(r)
    def coverage(cells):
        g=groups(cells,beds)
        return set().union(*g), sum(len(c)*(len(c)-1)//2 for c in g)
    known,pairs=coverage(result['cells'])
    anchor_set=set().union(*groups(result['cells'],labels))
    # A retry may suggest a smaller partition but may not move the shell,
    # consume an already assigned label, or close a doorway as a solid.
    best=None
    for r in extra:
        proposal=assemble(gray,[*runs,r],ppf,[l['at'] for l in labels],allow_swing=True,scan_repairs=True)
        proposal=split_scan_rooms(proposal,gray,[*runs,r],ppf,labels)
        if proposal is None or not proposal['shell'].equals(result['shell']):
            continue
        covered,count=coverage(proposal['cells'])
        if known<=covered and count<pairs and anchor_set<=set().union(*groups(proposal['cells'],labels)):
            if best is not None:
                # Competing source bands: don't select a partition by label score alone.
                return result,runs
            best=(proposal,[*runs,r])
    return best or (result,runs)


def recover_scan_compartments(result, gray, runs, raw, ppf, labels):
    """Find small ink-enclosed storage spaces; shelving notes alone cannot divide a floor."""
    if result is None:
        return result, runs
    markers=[Point(l['at']) for l in labels if l['name'] in ('closet','powder') and result['shell'].covers(Point(l['at']))]
    if not markers:
        return result,runs
    expanded=list(runs)
    for r in raw:
        axis,a,b,m,t=r
        line=run_line(r)
        if not .23*ppf<=t<=.64*ppf or not 1.1*ppf<=b-a<=10*ppf or not any(line.distance(p)<3*ppf for p in markers):
            continue
        if any(q[0]==axis and abs(q[3]-m)<.16*ppf and min(b,q[2])-max(a,q[1])>.7*(b-a) for q in expanded):
            continue
        im=gray.T if axis else gray
        k=max(1,round(.055*ppf)); start,stop=round(a),round(b)
        faces=[im[max(0,face-k):face+k+1,start:stop]<215 for face in map(round,(m-t/2,m+t/2))]
        if all(f.size and f.any(0).mean()>=.86 for f in faces):
            expanded.append(r)
    trial=assemble(gray,expanded,ppf,[],result['bridges'],allow_swing=True,scan_repairs=True,min_cell_sf=6)
    if not trial or not trial['shell'].equals(result['shell']):
        return result,runs
    cells=list(result['cells']); accepted=[]
    for c in trial['cells']:
        if not 6<=c.area/ppf**2<=65 or not any(c.covers(p) for p in markers):
            continue
        if any(old.intersection(c).area>.9*c.area and old.area<1.25*c.area for old in cells):
            continue
        # Require a real cell, not an overlap with two existing rooms.
        if sum(old.intersection(c).area>.15*c.area for old in cells)>1:
            continue
        accepted.append(c)
        cut=[]
        for old in cells:
            diff=old.difference(c)
            cut.extend(p for p in getattr(diff,'geoms',[diff]) if isinstance(p,Polygon) and p.area>=6*ppf**2)
        cells=[*cut,c]
    if not accepted:
        return result,runs
    keep=[r for r in expanded[len(runs):] if any(c.boundary.buffer(r[4]/2+.14*ppf).intersection(run_line(r)).length>=.45*run_line(r).length for c in accepted)]
    return result | dict(cells=cells, bridges=trial['bridges']), [*runs,*keep]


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
