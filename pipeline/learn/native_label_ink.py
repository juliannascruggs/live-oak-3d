"""Keep native text underlines out of reviewed walk collision walls."""
from shapely.geometry import box


def false_label_pairs(page, walls, ppf, origin, protected):
    # Underlines are black filled slivers beneath a matching line of glyphs;
    # require a coincident bounding span, not merely text near the wall.
    labels = [line['bbox'] for block in page.get_text('dict')['blocks']
              for line in block.get('lines', ()) if line['dir'][0] > .99
              and any(c.isalpha() for s in line['spans'] for c in s['text'])]
    underlines, structural = [], []
    for path in page.get_drawings():
        r = path['rect']
        if (path.get('fill') == (0,0,0) and r.width > ppf and 0 < r.height < .09*ppf
                and any(abs(r.x0-x)<.13*ppf and abs(r.x1-u)<.13*ppf
                        and abs(r.y1-v)<.25*ppf for x,y,u,v in labels)):
            underlines.append(r)
        elif path.get('fill') and .1 < path['fill'][0] < .9 and r.width and r.height:
            for kind, *points in path['items']:
                if kind=='re':
                    q=points[0]; structural.append((q.y0,q.x0,q.x1)); structural.append((q.y1,q.x0,q.x1))
        elif path.get('width'):
            for kind,*points in path['items']:
                if kind=='l':
                    a,b=points
                    if abs(a.y-b.y)<.015*ppf:
                        structural.append((a.y,min(a.x,b.x),max(a.x,b.x)))
    ox,oy=origin
    reject=set()
    for w in walls:
        (a,y),(b,z)=w['a'],w['b']
        if w['id'] in protected or not w['src'].endswith(':pairs') or abs(y-z)>.001:
            continue
        lo,hi=sorted(((a-ox)*ppf,(b-ox)*ppf)); center=(oy-y)*ppf
        faces=(center-w['t']*ppf/2,center+w['t']*ppf/2)
        for c in faces:
            if (any(r.y0-.04*ppf<=c<=r.y1+.04*ppf and min(hi,r.x1)-max(lo,r.x0)>=.92*(hi-lo)
                    for r in underlines) and not any(abs(j-c)<.05*ppf and min(hi,q)-max(lo,p)>.5*(hi-lo)
                    for j,p,q in structural)):
                reject.add(w['id']); break
    return reject
