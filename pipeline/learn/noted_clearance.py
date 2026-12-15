"""Permit clearance audit; traversability does not prove vertical clearance."""
from shapely.geometry import LineString, box


def face_station(rows, at, lo, hi, ppf):
    """Corroborate a station with architectural strokes across the clear span."""
    hits=[]
    for c,a,b,w in rows:
        if w>=.3 and abs(c-at)<.04*ppf and min(b,hi)>max(a,lo):
            hits.append((max(a,lo),min(b,hi)))
    cursor=lo
    for a,b in sorted(hits):
        if a>cursor+.04*ppf:
            break
        cursor=max(cursor,b)
    return cursor>=hi-.04*ppf


def landing_check(turn, axes, pages, ppf):
    landings=turn['landings']
    results=[]
    for i,(flight,d,count) in enumerate(turn['flights']):
        run=0 if d[0] else 1
        cross=1-run
        platform=landings[0 if len(landings)==1 else i][0]
        n0,n1=flight[run],flight[run+2]
        c0,c1=flight[cross],flight[cross+2]
        lip=n1 if (i==0)==(d[run]>0) else n0
        far=max((platform[run],platform[run+2]),key=lambda v:abs(v-lip))
        # H/V arrays are keyed by the coordinate normal to the stroke.
        # Distinguish observed architectural ink from a confirmed wall face:
        # tread trim, guard edges, and dashed walls can share these stations.
        width_strokes=all(face_station(axes[cross^1],s,n0,n1,ppf) for s in (c0,c1))
        depth_stroke=face_station(axes[run^1],far,platform[cross],platform[cross+2],ppf)
        width=(c1-c0)*12/ppf; depth=abs(far-lip)*12/ppf
        results.append(dict(flight=i+1, depth_in=round(depth,2), flight_span_in=round(width,2),
                            landing_page=pages[1], bounding_strokes=dict(far=depth_stroke,sides=width_strokes),
                            depth_screen='SHORT' if depth<max(36,width)-.05 else 'NO_SHORTFALL',
                            wall_face_status='UNVERIFIED'))
    return results


def stair_headroom(stair, opening, upper_outline, soffit_in=None):
    """Test every tread/landing footprint below a sourced interstory soffit.

    Open-to-above portions still require a registered upper ceiling/roof section;
    this function deliberately cannot award a complete headroom pass.
    """
    covered=upper_outline.difference(opening)
    checks=[]
    for f in stair['flights']:
        ring=f['poly']; d=f['run_dir']; axis=0 if d[0] else 1; cross=1-axis
        start,end=sorted([min(p[axis] for p in ring),max(p[axis] for p in ring)])[::1 if d[axis]>0 else -1]
        a,b=min(p[cross] for p in ring),max(p[cross] for p in ring)
        for i in range(f['steps']-1):
            length=(end-start)/(f['steps']-1)
            lo,hi=sorted((start+i*length,start+(i+1)*length))
            poly=box(lo,a,hi,b) if axis==0 else box(a,lo,b,hi)
            checks.append((f['base_step']+i+1,poly))
    from shapely.geometry import Polygon
    checks.extend((p['step'], Polygon(p['poly'])) for p in stair['landings'])
    under=[step for step,p in checks if covered.intersection(p).area>.002]
    values=[soffit_in-step*stair['riser_inches'] for step in under] if soffit_in is not None else []
    return dict(status='FAIL' if values and min(values)<80 else 'UNVERIFIED',
                minimum_required_in=80, under_interstory_slab=sorted(under),
                interstory_minimum_in=round(min(values),2) if values else None,
                reason='Opening from plan only; overhead section surfaces and finished underside must be registered independently.')
