"""Compile an independently witnessed sliding portal for a walk preview."""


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
