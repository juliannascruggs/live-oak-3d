"""A garage bay can be drawn in plan even without a schedule mark."""
import re


CALLOUT_LEGEND = re.compile(r'CALLOUTS\s+ARE\s+IN\s+FEET\s*/\s*INCHES', re.I)
GARAGE_LABEL = re.compile(r'(?:(?:[1-4][ -]CAR|ATTACHED)\s+)?GARAGE(?:\s+[A-Z])?', re.I)


def panel_ink(faces, a, b, s, t, ink, ppf):
    """Merge collinear light panel strokes separated by small mullion gaps."""
    for f in {f for f,_,_,pen in faces if 0<pen<ink and s-.15*ppf<=f<=t+.15*ppf}:
        edge = a
        for lo,hi in sorted((lo,hi) for c,lo,hi,pen in faces if c==f and 0<pen<ink
                            and a-.2*ppf<=lo<hi<=b+.2*ppf):
            if lo > edge+.28*ppf:
                break
            edge = max(edge,hi)
        if edge >= b-.12*ppf:
            return True
    return False


def plan_garage_bays(page, horizontal, vertical, ppf, labels):
    """Yield measured jambs backed by returns, panel ink and a garage label.

    A note supplies the head only when it belongs to this aperture. Narrow
    unmarked spans are not distinguishable from other openings reliably.
    """
    garages = [(x, y) for text, x, y in labels if GARAGE_LABEL.fullmatch(text)]
    if not garages:
        return
    callouts = []
    if CALLOUT_LEGEND.search(page.get_text()):
        for block in page.get_text('dict', flags=0)['blocks']:
            for line in block.get('lines', []):
                text = ''.join(s['text'] for s in line['spans'])
                # Never concatenate arbitrary adjacent words or separate lines.
                # A CAD export may insert spaces inside a single size label.
                match = re.fullmatch(r'(\d\s*\d)\s*(\d)\s*(\d)\s*(\d)', text.strip())
                if not match:
                    continue
                w, wi, h, hi = (int(re.sub(r'\s+', '', s)) for s in match.groups())
                if not (10 <= w <= 20 and 7 <= h <= 9):
                    continue
                x0,y0,x1,y1 = line['bbox']
                callouts.append(((x0+x1)/2, (y0+y1)/2, line['dir'], w+wi/12, h+hi/12, re.sub(r'\s+', '', text)))

    eps = .04*ppf
    candidates = []
    for axis, (faces, ends) in enumerate(((horizontal, vertical), (vertical, horizontal))):
        jambs = sorted(set((u,s,t,ink) for u,s,t,ink in ends if ink>0 and .25*ppf <= t-s <= .95*ppf))
        for i,(a,s,t,ink) in enumerate(jambs):
            for b,v,w,pen in jambs[i+1:]:
                if b-a > 20.25*ppf:
                    break
                if b-a < 10*ppf or pen!=ink or max(abs(s-v),abs(t-w))>eps:
                    continue
                c = (s+t)/2
                nearby = [j for j,xy in enumerate(garages) if a<xy[axis]<b and 2*ppf<abs(xy[1-axis]-c)<22*ppf]
                if len(nearby)!=1:
                    continue
                def returns(edge, end, side):
                    return any(pen==ink and abs(f-edge)<=eps and abs((hi if side<0 else lo)-end)<=eps
                               and hi-lo>=ppf for f,lo,hi,pen in faces)
                if not all(returns(edge,end,side) for edge in (s,t) for end,side in ((a,-1),(b,1))):
                    continue
                # A lintel projection can bridge one face exactly jamb to
                # jamb; don't allow structural ink through the wall band.
                if any(pen>=ink and s-eps<=f<=t+eps and min(hi,b)-max(lo,a)>eps
                       and not (abs(f-s)<=eps and abs(lo-a)<=eps and abs(hi-b)<=eps)
                       for f,lo,hi,pen in faces):
                    continue
                if not panel_ink(faces, a, b, s, t, ink, ppf):
                    continue
                sizes = {(head, mark) for x,y,d,width,head,mark in callouts
                         if abs(d[axis])>.99 and abs((x,y)[axis]-(a+b)/2)<.8*ppf
                         and abs((x,y)[1-axis]-c)<2.1*ppf and abs((b-a)/ppf-width)<=.25}
                if len(sizes)>1 or (not sizes and b-a<12*ppf):
                    continue
                head, mark = next(iter(sizes), (None, None))
                src = f'garage-callout-{mark}+jambs' if mark else 'garage-panel+jambs:head-unverified'
                candidates.append((nearby[0], ('h' if axis==0 else 'v', c, a, b, t-s, src, head)))
    for j in range(len(garages)):
        bays = {bay for label,bay in candidates if label==j}
        if len(bays)==1:
            yield bays.pop()
