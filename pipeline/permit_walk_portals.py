"""Compile an independently witnessed sliding portal for a walk preview."""


def cut_measured_jamb(floor, drawings, *, caps, span, faces, leaf, target):
    """Cut only a fully witnessed wall-depth aperture; preserve room faces."""
    ppf = floor['_ppf']
    lo,hi = span
    a,b = faces
    for ids,x in zip(caps,span):
        if not all(i in drawings for i in ids):
            return False
        spans = [(min(p.y,q.y),max(p.y,q.y)) for i in ids for k,*pts in drawings[i]['items']
                 if k=='l' for p,q in [pts] if max(abs(p.x-x),abs(q.x-x))<.05]
        if not spans or min(s for s,t in spans)>a+.05 or max(t for s,t in spans)<b-.05:
            return False
    if leaf not in drawings:
        return False
    rect = drawings[leaf]['rect']
    # A pocket leaf may be drawn retracted into the wall, so its tip
    # can be just inside the aperture rather than spanning its middle.
    if not (a<rect.y0<=rect.y1<b and .5*(hi-lo)<rect.width<1.1*(hi-lo) and
            (lo<rect.x0<rect.x1<hi or rect.x0<lo<rect.x1<lo+.25*(hi-lo))):
        return False
    x0,x1 = (lo/ppf-floor['_org'][0], hi/ppf-floor['_org'][0])
    y = -(a+b)/2/ppf-floor['_org'][1]
    protected = {o['wall'] for o in floor['openings']}
    hosts = [w for w in floor['walls'] if w['id'] not in protected and w['src'].endswith(':pairs') and
             abs(w['a'][1]-w['b'][1])<.002 and abs(w['a'][1]-y)<.18 and
             w['a'][0] < x0 < x1 < w['b'][0]]
    if len(hosts)!=1:
        return False
    w, = hosts
    center = w['a'][1]
    wid = w['id']+'.measured'
    src=f"pdf:p{floor['_page']+1}:two-full-depth-jambs+leaf"
    floor['walls'].remove(w)
    floor['walls'].extend([dict(w,id=wid+'.a',b=[x0,center]),dict(w,id=wid+'.b',a=[x1,center]),
                           dict(w,id=wid,a=[x0,y],b=[x1,y],t=(b-a)/ppf,src=src)])
    floor['openings'].append(dict(id=wid,wall=wid,kind='opening',at=0,width=(hi-lo)/ppf,sill=0,head=6.67,
                                  open_to=target,src=src,
                                  threshold_extension_ft=.85))
    return True


def trim_portal_edge_pair(floor, host, door, *, pair_faces):
    """Trim a reviewed parallel edge pair only over an independent vertical door cut."""
    from math import isclose
    ppf = floor['_ppf']
    faces = [x/ppf-floor['_org'][0] for x in pair_faces]
    x,y = host['a']
    u,v = host['b']
    if abs(x-u)>.002 or y<=v:
        return
    hi, lo = y-door['at'], y-door['at']-door['width']
    protected = {o['wall'] for o in floor['openings']}
    for w in list(floor['walls']):
        a,b = w['a'],w['b']
        if (w['id'] in protected or not w['src'].endswith(':pairs') or
                abs(a[0]-b[0])>.002 or not all(isclose(a[0]+s*w['t']/2,f,abs_tol=.012)
                for s,f in zip((-1,1),faces))):
            continue
        bottom,top = sorted((a[1],b[1]))
        if bottom>=hi or top<=lo:
            continue
        floor['walls'].remove(w)
        for i,(start,end) in enumerate(((bottom,min(top,lo)),(max(bottom,hi),top))):
            if end-start>.01:
                floor['walls'].append(dict(w,id=f"{w['id']}.edge{i}", a=[a[0],end],b=[a[0],start]))


def measured_slider(floor, drawings, panels, jambs, arrow, *, x_faces, stations, size_word, target, head):
    ppf = floor['_ppf']
    xl,xr = x_faces
    first,last = stations[0],stations[-1]
    if not size_word or not all(i in drawings for i in (*panels,*jambs,arrow)):
        return False
    if len(panels)+1 != len(stations):
        return False
    for i,a,b in zip(panels,stations,stations[1:]):
        d = drawings[i]
        r = d['rect']
        if not (xl < r.x0 < r.x1 < xr and r.width < .25*ppf and
                abs(r.y0-a)<.15 and abs(r.y1-b)<.15 and any(k=='qu' for k,*_ in d['items'])):
            return False
    for i,s in zip(jambs,(first,last)):
        if not any(k=='l' and abs(a.y-s)<.15 and abs(b.y-s)<.15 and
                   abs(min(a.x,b.x)-xl)<.15 and abs(max(a.x,b.x)-xr)<.15
                   for k,*pts in drawings[i]['items'] for a,b in [pts] if k=='l'):
            return False
    a = drawings[arrow]['rect']
    if not (xr < a.x0 < xr+ppf and first<a.y0<a.y1<last):
        return False
    x = (xl+xr)/2/ppf
    lo,hi = -last/ppf,-first/ppf
    endpoints = set()
    retained = []
    protected = {o['wall'] for o in floor['openings']}
    for w in floor['walls']:
        (u,s),(v,t)=w['a'],w['b']
        l,h=sorted((s,t))
        if not (max(abs(u-x),abs(v-x)) < .16 and abs(u-v)<.002 and l<hi and h>lo):
            retained.append(w)
            continue
        if w['id'] in protected or not w['src'].endswith(':pairs'):
            return False
        for suffix,start,end in [('a',l,min(h,lo)),('b',max(l,hi),h)]:
            if end-start>.03:
                endpoints.add(suffix)
                retained.append(dict(w,id=w['id']+'.slider.'+suffix,a=[u,start],b=[u,end]))
    if endpoints != {'a','b'}:
        return False
    src=f"pdf:p{floor['_page']+1}:slider-panels+track+two-jambs+size"
    wid=f"measured_slider_{floor['level']}"
    floor['walls'] = retained+[dict(id=wid,a=[x,hi],b=[x,lo],t=(xr-xl)/ppf,exterior=True,src=src)]
    # For preview place the demonstrated sliding leaf in its open position.
    # Keep the other two panels glazed, including the panel it slides behind.
    floor['openings'].extend(dict(id=f'{wid}_{i}',wall=wid,kind='opening' if i==0 else 'window',
                                 at=(s-first)/ppf,width=(t-s)/ppf,head=head,sill=0,src=src,
                                 **(dict(open_to=target,threshold_extension_ft=.85,door_style='slider-open') if i==0 else {}))
                             for i,(s,t) in enumerate(zip(stations,stations[1:])))
    return True
