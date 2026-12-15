"""Match noted quarter/return stair banks in a shared native sheet frame."""
from statistics import median

from shapely.geometry import box
from shapely.ops import unary_union


def turn_layout(ground, upper, up, down, pitch, treads):
    """Find one complete directional pair with independent landing enclosure ink.

    Input banks are sheet points (Y down), in horizontal/vertical line order.
    A station is a boundary, not an interval. Each platform consumes one level.
    A split return is plan evidence, not an accepted shared flat landing.
    """
    eps = .32
    sides_eps = .65
    matches = {}

    def row_hit(rows, at, lo, hi, tol=eps, trim=2.7):
        return any(w >= .2 and abs(c-at)<=tol and a<=lo+trim and b>=hi-trim
                   and min(hi,b)-max(lo,a) >= .85*(hi-lo) for c,a,b,w in rows)

    def covered(rows, at, a, b, tol=sides_eps):
        left,right=sorted((a,b))
        for x,y in sorted((x,y) for c,x,y,w in rows if w>=.2 and abs(c-at)<=tol):
            if x<=left+sides_eps:
                left=max(left,y)
            if left>=right-sides_eps:
                return True
        return False

    def banks(rows):
        # Anchor to a long full-width stroke, and enumerate only maximal
        # pitch chains for each pair of tread ends (including stepped trim).
        strokes = sorted(set((c,a,b) for c,a,b,w in rows
                             if w>=.2 and 4*pitch<=b-a<=5.15*pitch))
        out={}
        for c,a,b in strokes:
            line=[q for q in strokes if abs(q[1]-a)<=1.65 and abs(q[2]-b)<=1.65]
            if any(abs(q[0]-(c-pitch))<=eps for q in line):
                continue
            seq=[]
            while hits := [q for q in line if abs(q[0]-c-len(seq)*pitch)<=eps]:
                seq.append(min(hits,key=lambda q:abs(q[0]-c-len(seq)*pitch)))
            if len(seq)<3:
                continue
            for edge, sign in ((0,-1),(-1,1)):
                station=seq[edge][0]+sign*pitch
                ends=[(c,x,y) for c,x,y,w in rows if w>=.2 and abs(c-station)<=eps
                      and abs(x-a)<=1.65 and abs(y-b)<=1.65 and y-x>=.92*(b-a)]
                if ends:
                    seq=sorted([*seq,min(ends,key=lambda q:abs(q[0]-station))])
            key=tuple(round(q[0],1) for q in seq)
            out[key]=(seq[0][0],seq[-1][0],median(q[1] for q in seq),median(q[2] for q in seq),len(seq))
        return list(out.values())

    def rect(axis, a,b,c,d):
        l,r=sorted((a,b)); u,v=sorted((c,d))
        return (l,u,r,v) if axis==1 else (u,l,v,r)

    def vec(axis, sign):
        return (sign,0) if axis==1 else (0,sign)

    def uv(axis, xy):
        return xy if axis==1 else xy[::-1]

    upper_banks=[banks(r) for r in upper]
    for axis, first in enumerate(upper_banks):
        for a,b,lo,hi,n in first:
            for sign,start,end in ((1,a,b),(-1,b,a)):
                # A trimmed foot station can exist only on the ground sheet.
                foot = start-sign*pitch
                ext = int(row_hit(ground[axis],foot,lo,hi))
                mark_start = foot if ext else start
                if not any(.25*pitch<sign*(u-mark_start)<3.6*pitch and lo<=v<=hi
                           for u,v in (uv(axis,m) for m in up)):
                    continue
                if sum(row_hit(ground[axis],start+sign*i*pitch,lo,hi) for i in range(min(5,n)))<4:
                    continue
                for axis2,second in enumerate(upper_banks):
                    for aa,bb,cc,dd,m in second:
                        need = treads - (n-1) - 1 - (m-1)
                        if not 0 <= need <= ext + int(axis==axis2):
                            continue
                        k = m-1
                        for s,join,exit in ((1,aa,bb),(-1,bb,aa)):
                            split_landing = None
                            extra = min(need,ext)
                            at = foot if extra else start
                            levels = n + extra
                            if not any(-.25*pitch<s*(exit-u)<3.2*pitch and cc<=v<=dd
                                       for u,v in (uv(axis2,p) for p in down)):
                                continue
                            if axis!=axis2:
                                inside,outside=(hi,lo) if s>0 else (lo,hi)
                                near,far=(cc,dd) if sign>0 else (dd,cc)
                                if abs(join-inside)>1.6 or abs(near-end)>2.6:
                                    continue
                                if not .88*(hi-lo)<=abs(far-end)<=1.14*(hi-lo):
                                    continue
                                # The exit bank may be set in by a face of trim.
                                # This edge spans the landing + treads as drawn.
                                if not covered(upper[axis],far,min(outside,exit),max(outside,exit)):
                                    continue
                                if not covered(upper[axis2],outside,start,end+sign*pitch):
                                    continue
                                if not covered(upper[axis],near,join,exit):
                                    continue
                                # Snap the narrow jamb setback to the continuous corner.
                                land=rect(axis,end,far,outside,join)
                                flight1=rect(axis,at,end,outside,join)
                                flight2=rect(axis2,join,exit,end,far)
                                kind='quarter'; far_axis=axis
                            else:
                                if s==sign or not -.2<=max(lo,cc)-min(hi,dd)<=.7*pitch:
                                    continue
                                # Adjacent flights can terminate on offset finish
                                # faces across the open well; allow only <2 in.
                                if abs(join-end)>2.4:
                                    continue
                                cross0,cross1=min(lo,cc),max(hi,dd)
                                far_edges=[q for q,x,y,w in upper[axis] if w>=.2
                                           and min(hi-lo,dd-cc)-sides_eps<=sign*(q-end)<=max(hi-lo,dd-cc)+.5*pitch
                                           and x<=cross0+sides_eps and y>=cross1-sides_eps]
                                if not far_edges:
                                    # A return wall often ends at its two corners
                                    # as multiple native strokes rather than one.
                                    far_edges=[q for q,_,_,w in upper[axis] if w>=.2
                                               and min(hi-lo,dd-cc)-sides_eps<=sign*(q-end)<=max(hi-lo,dd-cc)+.5*pitch
                                               and covered(upper[axis],q,cross0,cross1)]
                                far_edges=[q for q in far_edges if all(covered(upper[axis2^1],edge,end,q)
                                                                         for edge in (cross0,cross1))]
                                if not far_edges or max(far_edges)-min(far_edges)>1.5:
                                    continue
                                far=min(far_edges,key=lambda q:abs(q-end))
                                if sign*(far-join)<dd-cc-1.2:
                                    continue
                                middle=(min(hi,dd)+max(lo,cc))/2
                                if need>extra:
                                    splits=[q for q,_,_,w in upper[axis^1] if w>=.2
                                            and abs(q-middle)<=.55
                                            and covered(upper[axis^1],q,far,join,tol=.22)]
                                    if not splits:
                                        continue
                                    split=median(splits)
                                    edges1=(cross0,split) if lo<cc else (split,cross1)
                                    edges2=(split,cross1) if lo<cc else (cross0,split)
                                    land=rect(axis,end,far,*edges1)
                                    split_landing=rect(axis,join,far,*edges2)
                                else:
                                    land=rect(axis,end,far,cross0,cross1)
                                    # An unsplit platform must touch both terminal risers.
                                    if abs(join-end)>1.5:
                                        continue
                                    join=end
                                flight1=rect(axis,at,end,lo,hi)
                                flight2=rect(axis,join,exit,cc,dd)
                                kind='return'; far_axis=axis
                            platforms=[(land,levels)]
                            if split_landing:
                                platforms.append((split_landing,levels+1))
                            shape=unary_union([box(*r) for r in (flight1,flight2,*[p for p,_ in platforms])])
                            if shape.geom_type!='Polygon' or shape.interiors:
                                continue
                            plan=dict(kind=kind, flights=[(flight1,vec(axis,sign),levels-1),(flight2,vec(axis2,s),k)],
                                      landings=platforms, far_edge=(far_axis,far), opening=shape)
                            key=tuple(round(v/.4) for r in (flight1,flight2,*[p for p,_ in platforms]) for v in r)
                            matches[key]=plan
    return next(iter(matches.values())) if len(matches)==1 else None


def reaches_datum(flights, landings, risers, riser_inches, rise_inches):
    """The last rise belongs to the upper floor, not an extra tread box."""
    if not flights or any(f['steps'] < 2 for f in flights):
        return False
    levels = [step for f in flights for step in range(f['base_step'] + 1, f['base_step'] + f['steps'])]
    levels.extend(p['step'] for p in landings)
    terminal = flights[-1]['base_step'] + flights[-1]['steps']
    return (terminal == risers and sorted(levels) == list(range(1, risers))
            and abs(terminal * riser_inches - rise_inches) <= .5)


def interior_ink_pairs(walls, flights, protected, backing, markers, landings=(), shell=None):
    """Reject stair strokes paired as walls without independent wall backing."""
    from shapely.geometry import LineString, Point, Polygon
    result=set()
    solids=unary_union(backing)
    platforms=[Polygon(poly) for poly,_ in landings]
    clear=unary_union([*platforms, *(Polygon(f['poly']) for f in flights)])
    divider=platforms[0].intersection(platforms[1]) if len(platforms)==2 else LineString()
    for w in walls:
        if w['id'] in protected or not w['src'].endswith(':pairs'):
            continue
        line=LineString([w['a'],w['b']]); band=line.buffer(w['t']/2,cap_style='flat')
        if not band.area or solids.intersection(band).area > .15*band.area:
            continue
        if w.get('exterior'):
            # An inferred exterior tag is not proof of enclosure. Only
            # reconsider a band wholly inside the independently recovered shell.
            if shell is None or not shell.buffer(-.02).covers(line) or not shell.buffer(.015).covers(band):
                continue
        else:
            # At a switchback the arrow can straddle the approach to the
            # landing. Require it to run through the platform core, not along
            # the perimeter or entirely within a bank away from a marker.
            if (len(flights)==2 and sum(a*b for a,b in zip(*(f['run_dir'] for f in flights))) < -.9
                    and clear.buffer(.06).covers(line)
                    and any(p.buffer(-.12).intersection(line).length >= .45*line.length for p in platforms)
                    and min(line.distance(p.boundary) for p in platforms)<.06):
                result.add(w['id']); continue
        if (divider.length and divider.intersection(band.buffer(.08)).length >= .85*line.length
                and divider.buffer(w['t']/2+.08).covers(line)):
            result.add(w['id']); continue
        # A pair inside the platform can be made by the two sides of the
        # curved direction line. Do not classify the landing enclosure.
        if any(p.buffer(-.12).intersection(line).length >= .9*line.length for p in platforms):
            result.add(w['id']); continue
        for f in flights:
            p=Polygon(f['poly']); u,v=f['run_dir']
            stations=[u*x+v*y for x,y in f['poly']]; start,end=min(stations),max(stations)
            pitch=(end-start)/(f['steps']-1)
            a,b=(u*x+v*y for x,y in line.coords)
            pos=(a+b)/2
            across=(abs(a-b)<.025 and abs(w['t']-pitch)<.065
                    and start<pos<end and abs((pos-start)/pitch%1-.5)<.15
                    and line.length>=1.5 and p.buffer(.4).covers(line)
                    and p.intersection(line).length>=.84*line.length)
            along=(abs(abs(a-b)-line.length)<.025 and w['t']>.35
                   and clear.buffer(.06).covers(line)
                   and p.buffer(-.12).intersection(line).length >= .45*line.length
                   and any(line.distance(Point(m))<1.35 for m in markers))
            if across or along:
                result.add(w['id'])
    return result
