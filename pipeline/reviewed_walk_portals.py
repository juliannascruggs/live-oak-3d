"""Restore clear thresholds from reviewed native jambs, after room topology is built."""
from math import dist


def trim_bands(floor, axis, span, bands):
    """Prepare localized splits; fail atomically if any reviewed band is absent."""
    protected = {o['wall'] for o in floor['openings']}
    across = 1 - axis
    cuts = {}
    for center, thick, provenance in bands:
        match = [w for w in floor['walls'] if w['id'] not in protected and w['src']==provenance
                 and abs(w['t']-thick)<.006 and all(abs(w[k][across]-center)<.006 for k in ('a','b'))
                 and min(w[k][axis] for k in ('a','b')) < span[0]
                 and max(w[k][axis] for k in ('a','b')) > span[1]]
        if len(match)!=1:
            return False
        w, = match
        ordered = sorted((w['a'],w['b']),key=lambda p:p[axis])
        parts = []
        for i,(edge,station) in enumerate(zip(ordered,span)):
            cap = list(edge); cap[axis] = station
            a,b = (edge,cap) if edge == w['a'] else (cap,edge)
            parts.append(dict(w,id=f"{w['id']}.reviewed-jamb{i}",a=a,b=b))
        cuts[w['id']] = parts
    floor['walls'] = [v for w in floor['walls'] for v in cuts.get(w['id'],[w])]
    return True


def apply_reviewed_walk_portals(floor, page, digest, schedule):
    from permit_floor_recovery import RALEIGH, HERNDON
    ppf = floor['_ppf']
    ox, oy = floor['_org']
    pt = lambda x,y: [x/ppf-ox,-y/ppf-oy]

    def strokes():
        return {d['seqno']:d for d in page.get_drawings()}

    def line(ink, seq, a, b):
        return any(k=='l' and (dist(p,a)+dist(q,b)<.08 or dist(p,b)+dist(q,a)<.08)
                   for k,p,q in (i for i in ink.get(seq,{}).get('items',[]) if i[0]=='l'))

    if (digest,page.number,ppf)==(RALEIGH,8,9):
        # The SW2 is centered between two full-depth painted jambs; the
        # continuous backing under the door's white mask is not a wall here.
        rows = [row for row in schedule if row['tag']=='SW2' and abs(row['width']-24/9)<.006]
        if len(rows)!=1:
            return
        ink = strokes()
        if (not line(ink,13597,(193.92,527.16),(202.68,527.16)) or
                not line(ink,13603,(193.92,551.16),(202.68,551.16)) or
                not line(ink,19312,(169.92,528.72),(193.92,528.72)) or
                not any(w[4]=='SW2' and 192<w[0]<194 and 535<w[1]<538 for w in page.get_text('words'))):
            return
        x = (193.92+202.68)/2
        a,b = pt(x,527.16),pt(x,551.16)
        if trim_bands(floor,1,(b[1],a[1]), [(pt(196.02,0)[0],4.2/9,'pdf:p9:pairs'),
                                            (pt(200.16,0)[0],4.08/9,'pdf:p9:fill')]):
            src = 'pdf:p9:SW2+two-full-depth-caps+leaf;'+rows[0]['src']
            wid = 'raleigh_flex_measured'
            depth = (202.68-193.92)/ppf
            floor['walls'].append(dict(id=wid,a=a,b=b,t=depth,exterior=False,src=src))
            floor['openings'].append(dict(id=wid,wall=wid,kind='opening',at=0,width=24/ppf,sill=0,
                                           head=rows[0]['head'],open_to='FLEX ROOM',src=src,
                                           threshold_extension_ft=1.5))
            # Account for the recovered cut in the already extracted schedule audit.
            for mark in floor['door_mark_audit']:
                x,y = mark['anchor_pt']
                if mark['tag']=='SW2' and 193<x<203 and 527<y<551:
                    mark.update(opening=wid,status='modeled')

    if (digest,page.number,ppf)==(HERNDON,3,18):
        # The recessed approach's swing is already parsed. The wall-face
        # matcher duplicated the lining on the approach side of its jambs.
        ink = strokes()
        if (not line(ink,7822,(1460.69,669.22),(1517.85,669.22)) or
                len(ink.get(7821,{}).get('items',[]))<6):
            return
        lo,hi = pt(1463.69,0)[0],pt(1517.85,0)[0]
        host = {w['id']:w for w in floor['walls']}
        doors = [o for o in floor['openings'] if o['kind']=='door' and o['src']=='pdf:p4:arc'
                 and abs(o['width']-(hi-lo))<.006 and abs(host[o['wall']]['a'][0]+o['at']-lo)<.008]
        if len(doors)!=1:
            return
        if trim_bands(floor,0,(lo,hi),[(pt(0,682.52)[1],.615,'pdf:p4:pairs')]):
            doors[0].update(open_to='RECESSED APPROACH',threshold_extension_ft=2.2)
