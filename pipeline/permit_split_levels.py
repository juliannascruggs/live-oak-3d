"""Small stairs from same-sheet treads and elevation datums, not story rises."""
import re
from shapely.geometry import LineString, Point, Polygon

DATUM = r"(\d+)['′]\s*-?\s*(\d+)[\"″]"


def bedroom_datums(doc):
    rows = []
    for p in doc:
        bed = [(b, int(m[1])*12+int(m[2])) for b in p.get_text('blocks')
               if (m := re.search(r'BEDROOM LEVEL\s+'+DATUM, b[4], re.I))]
        base = [(b, int(m[1])*12+int(m[2])) for b in p.get_text('blocks')
                if (m := re.search(r'LEVEL 1\s+'+DATUM, b[4], re.I))]
        for b, top in bed:
            near = [low for q, low in base if abs(b[0]-q[0])<1 and 10<q[1]-b[1]<60]
            if len(near)==1 and 10<=top-near[0]<=32:
                rows.append((top,top-near[0],p.number+1))
    if len({(t,r) for t,r,p in rows}) == 1 and len({p for t,r,p in rows}) >= 2:
        return (*rows[0][:2], sorted({p for t,r,p in rows}))


def compile_local_steps(doc, floor):
    datum = bedroom_datums(doc)
    if not datum:
        return
    top, rise, pages = datum
    page = doc[floor['_page']]
    ppf = floor['_ppf']
    draws = page.get_drawings()
    # The two shaded, full-width tread panels are independently bounded by
    # dark nosings. Neither nominal tread spacing nor DN alone sets a count.
    panels = [d['rect'] for d in draws if d.get('fill') and not d.get('color')
              and all(.85 < c < 1 for c in d['fill'])
              and 2.5*ppf < d['rect'].width < 5*ppf and .65*ppf < d['rect'].height < 1.35*ppf]
    nosings = [(min(a.x,b.x),max(a.x,b.x),a.y) for d in draws
               if d.get('color') == (0,0,0) and (d.get('width') or 0)>=.3
               for k,*pts in d['items'] if k=='l' for a,b in [pts] if abs(a.y-b.y)<.1]
    words = page.get_text('words')
    elevations = [(x0,y0) for b in page.get_text('dict')['blocks'] for l in b.get('lines',[])
                  if (m:=re.fullmatch(DATUM,''.join(s['text'] for s in l['spans']).strip()))
                  and int(m[1])*12+int(m[2])==top for x0,y0,*_ in [l['bbox']]]
    hosts = {w['id']: w for w in floor['walls']}
    matches = []
    def poly(x0,y0,x1,y1):
        return [[x/ppf,-y/ppf] for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
    for o in floor['openings']:
        w = hosts[o['wall']]
        if o['kind']!='door' or not o['src'].endswith(':swing+jambs') or w['a'][1]!=w['b'][1]:
            continue
        x0,x1 = sorted((w['a'][0]*ppf,w['b'][0]*ppf))
        y = -w['a'][1]*ppf
        edge = y+w['t']*ppf/2
        for a in panels:
            if abs(a.y0-edge)>1 or not (a.x0<=x0<x1<=a.x1):
                continue
            for b in panels:
                if max(abs(a.x0-b.x0),abs(a.x1-b.x1),abs(a.y1-b.y0))>.7:
                    continue
                if not all(any(max(abs(c-b.x0),abs(d-b.x1),abs(v-t))<.75 for c,d,v in nosings) for t in (b.y0,b.y1)):
                    continue
                if not any(t in ('DN','DOWN') and a.x0<(l+r)/2<a.x1 and a.y0<(u+v)/2<b.y1
                           for l,u,r,v,t,*_ in words):
                    continue
                q = Point((x0+x1)/(2*ppf), -(y-w['t']*ppf/2-.30*ppf)/ppf)
                targets = [r for r in floor['rooms'] if r['name']=='bedroom' and Polygon(r['poly'],r.get('holes')).covers(q)]
                if len(targets)!=1 or not any(Polygon(targets[0]['poly']).covers(Point(x/ppf,-v/ppf)) for x,v in elevations):
                    continue
                # Two intermediate treads + the higher threshold = three rises.
                if not 5 <= rise/3 <= 7.75:
                    continue
                src = f"pdf:p{page.number+1}:two-dn-treads+"+','.join(f'p{p}' for p in pages)+':bedroom-datum'
                def tread(bounds, height):
                    row = dict(poly=poly(*bounds),rise=height,src=src)
                    if w.get('exterior') and not Polygon(floor['outline']).covers(Polygon(row['poly']).centroid):
                        row['exterior_support'] = dict(kind='exterior-step', poly=poly(*bounds),
                            src=f"pdf:p{page.number+1}:shaded tread panels, black nosings, DN mark and exterior door jambs")
                    return row
                matches.append((targets[0],o,[tread((b.x0,b.y0,b.x1,b.y1),rise/36),
                    tread((a.x0,edge,a.x1,a.y1),rise/18),
                    dict(poly=poly(x0,y-w['t']*ppf/2-.24*ppf,x1,edge),rise=rise/12,threshold=True,src=src)]))
    if len(matches)==1:
        room, door, steps = matches[0]
        room.update(floor_offset=rise/12,floor_offset_src=steps[0]['src'])
        door['floor_offset'] = rise/12
        floor['local_steps'] = steps
