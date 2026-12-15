"""Conservative, local raster measurements for the Austin shadow evaluator.

Coordinates are pixels in the archived raster, then feet in a page-local frame.
No story alignment, openings, or heights are inferred from closed ink.
"""
import csv
from collections import defaultdict
from io import StringIO
import re
import statistics
import subprocess
import os
from fractions import Fraction

import cv2
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union


DIM = re.compile(r'''(\d{1,3})['’′]\s*[-–]?\s*([0-9O]{1,2})(?:\s+(\d+)/(\d+))?["”″]\Z''')
RATIO = re.compile(r'''(?<![\w/])([1|Il]/\s*[248]|3/\s*(?:8|16))\s*["”″]\s*=\s*[1|Il]\s*['’′]\s*[-–]?\s*[0Oo]\s*(?:["”″]|'')''')
PAPER_RATIO = re.compile(r'''([1|Il]/\s*[248])\s*["”″]\s*=\s*[1|Il]\s*['’′]?\s*[-–]?\s*[0Oo]\s*(?:["”″]|'')?\s*\(\s*([12I|l][127I|l])\s*"?\s*[Xx×]\s*([13I|l][47TI|l])\s*"?\s*\)''')


def printed_scales(lines, paper_inches):
    """Use the ratio printed for this paper size, not the full-size equivalent."""
    from parse_plan_pdf import SCALE_RE
    exact, sized = set(), set()
    for text, _ in lines:
        for m in SCALE_RE.finditer(text):
            try:
                value = 72 * sum(Fraction(p) for p in m[1].split('-'))
            except (ValueError, ZeroDivisionError):
                continue
            if 1 <= value <= 144:
                exact.add(float(value))
        if re.search(r'\bSCALE\b', text, re.I):
            exact.update(float(72 * Fraction(re.sub(r'^[|Il]', '1', m[1]).replace(' ', '')))
                         for m in RATIO.finditer(text))
        for m in PAPER_RATIO.finditer(text):
            size = tuple(int(s.translate(str.maketrans('I|lT', '1117'))) for s in m.groups()[1:])
            if all(abs(a-b)<.06 for a,b in zip(sorted(size),sorted(paper_inches))):
                sized.add(float(72 * Fraction(re.sub(r'^[|Il]', '1', m[1]).replace(' ', ''))))
        # A labeled full-size/half-size pair sometimes loses its second
        # paper-size token in OCR. Both explicit ratios are still required.
        full = list(PAPER_RATIO.finditer(text))
        if len(full)==1 and re.search(r'\bSCALE\b', text, re.I):
            m=full[0]
            size=sorted(int(s.translate(str.maketrans('I|lT','1117'))) for s in m.groups()[1:])
            second=RATIO.search(text,m.end())
            if second and all(abs(a/2-b)<.06 for a,b in zip(size,sorted(paper_inches))):
                first=Fraction(re.sub(r'^[|Il]','1',m[1]).replace(' ',''))
                other=Fraction(re.sub(r'^[|Il]','1',second[1]).replace(' ',''))
                if first==2*other:
                    sized.add(float(72*other))
    return sorted(sized or exact)


def dimension_tokens(text):
    # Tesseract commonly merges a narrow O with zero and double-primes with
    # two apostrophes. Do not infer a missing foot mark from a bare hyphen.
    return DIM.fullmatch(text.strip().replace("''", '"'))


def ocr(gray, executable, psm=11, min_conf=45, whitelist=None):
    _, png = cv2.imencode('.png', gray)
    command = [executable, 'stdin', 'stdout', '--psm', str(psm)]
    if whitelist:
        command += ['-c', f'tessedit_char_whitelist={whitelist}']
    text = subprocess.run(command+['tsv'], input=png.tobytes(), capture_output=True,
                          env=os.environ | {'OMP_THREAD_LIMIT':'1'}, timeout=25,
                          check=True).stdout.decode('utf8','replace')
    lines = defaultdict(list)
    for w in csv.DictReader(StringIO(text), delimiter='\t', quoting=csv.QUOTE_NONE):
        if w.get('text','').strip() and float(w.get('conf','-1'))>=min_conf:
            lines[tuple(w[k] for k in ('block_num','par_num','line_num'))].append(w)
    for words in lines.values():
        boxes = [tuple(int(w[k]) for k in ('left','top','width','height')) for w in words]
        yield (' '.join(w['text'] for w in words), [min(b[0] for b in boxes),min(b[1] for b in boxes),
               max(b[0]+b[2] for b in boxes),max(b[1]+b[3] for b in boxes)])


def bars(ink, n):
    mask = cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,n),np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
    return [tuple(map(int,r[:4])) for r in stats[1:]]


def endpoint(ink, x, y, h, r):
    cy = y+h//2
    if x-r<0 or x+r>=ink.shape[1] or cy-r<0 or cy+r>=ink.shape[0]:
        return None
    ay, ax = np.nonzero(ink[cy-r:y, x-r:x+r+1])
    by, bx = np.nonzero(ink[y+h:cy+r+1, x-r:x+r+1])
    if len(ax)<2 or len(bx)<2:
        return None
    # Prefer a witness line through the stroke. Without one, the symmetric
    # sides of a diagonal tick locate its intersection with the baseline.
    upper, lower = np.bincount(ax,minlength=2*r+1), np.bincount(bx,minlength=2*r+1)
    paired = np.minimum(upper,lower)
    if paired.max() >= max(2,round(.4*r)):
        peaks = np.flatnonzero(paired==paired.max())
        if peaks[-1]-peaks[0] > 2:
            return None
        return float(x-r+peaks.mean())
    if np.ptp(np.r_[ay, by+h+r-(cy-y)]) < r:
        return None
    return float(x-r + (np.median(ax)+np.median(bx))/2)


def dimension_hits(ink, lines, ppf, *, scanned=False):
    # Heal only hairline rendering gaps, not missing dimension spans.
    linked = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 3), np.uint8))
    runs = bars(linked, max(5,round(6*ppf)))
    hits = []
    for string, bounds in lines:
        token = string.strip()
        if scanned:
            # Scan OCR confuses the final inch glyph with a degree/prime.
            token = re.sub(r"(?<=\d)[°']\.?$", '"', token)
        match = dimension_tokens(token)
        if not match:
            continue
        feet, inches, num, den = (int((v or '0').replace('O', '0')) for v in match.groups())
        if inches >= 12 or (num and not den) or (den and num >= den):
            continue
        ft = feet + (inches + (num/den if den else 0))/12
        if ft < 8:
            continue
        a,b,c,d = bounds
        options = []
        for x,y,w,h in runs:
            gap = max(y-d, b-(y+h))
            center = (a+c)/2
            if (h > (.32 if scanned else .13)*ppf or
                    not (-.30*ppf if scanned else 0) <= gap < max(ppf,.85*(d-b)) or
                    not x<a<c<x+w):
                continue
            # A continuous chain can have witness marks inside the run.
            # Locate stations from ink only, before comparing any lengths.
            r = max(3,round((.35 if scanned else .18)*ppf))
            cy = y+h//2
            if cy-r<0 or cy+r>=ink.shape[0]:
                continue
            above = np.count_nonzero(ink[cy-r:y,x:x+w],axis=0)
            below = np.count_nonzero(ink[y+h:cy+r+1,x:x+w],axis=0)
            strength = np.minimum(above,below)
            stations = np.flatnonzero(strength>=max(2,round((.25 if scanned else .55)*r)))
            groups = np.split(stations,np.flatnonzero(np.diff(stations)>2)+1)
            max_width = max(5,round(.55*r)) if scanned else max(3,r//2)
            raw = [x+int(round(g.mean())) for g in groups if 0<len(g)<=max_width]
            if scanned:
                # A scanned baseline can have endpoint overhang. Keep the ink
                # witness stations, not the bounding box of the printed line.
                marked = [float(e) for e in raw]
            else:
                raw.extend(e for e in (x,x+w-1) if not any(abs(e-s)<=r for s in raw))
                marked = sorted(set(p for e in raw if (p:=endpoint(ink,e,y,h,r)) is not None))
            bounding = [(u,v) for u,v in zip(marked,marked[1:]) if u<a<c<v and
                        v-u>=6*ppf and abs((u+v)/2-center)<.09*(v-u)]
            if len(bounding)!=1:
                continue
            ends = bounding[0]
            options.append((gap, dict(text=string,bbox_px=bounds,endpoints_px=[[e,cy] for e in ends],
                                      length_ft=ft,px_per_ft=(ends[1]-ends[0])/ft)))
        options.sort(key=lambda item:item[0])
        if options and (len(options)==1 or options[1][0]-options[0][0] > .22*ppf):
            hits.append(options[0][1])
    return hits


def metric_scale(gray, ink, lines, stated, zoom, executable, *, vertical_readings=None, scanned=False):
    if len(stated)!=1:
        return dict(status='UNKNOWN',reason='No unique printed scale')
    nominal = stated[0]*zoom
    controls = dimension_hits(ink,lines,nominal,scanned=scanned)
    for c in controls:
        c['axis']='x'
    for i,rotation in enumerate((cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE)):
        vertical = (list(ocr(cv2.rotate(gray,rotation),executable,min_conf=25))
                    if vertical_readings is None else vertical_readings[i])
        for c in dimension_hits(cv2.rotate(ink,rotation),vertical,nominal,scanned=scanned):
            c['axis']='y'
            a,b,d,e=c['bbox_px']
            if rotation == cv2.ROTATE_90_CLOCKWISE:
                c['endpoints_px']=[[y,gray.shape[0]-1-x] for x,y in c['endpoints_px']]
                c['bbox_px']=[b,gray.shape[0]-d,e,gray.shape[0]-a]
            else:
                c['endpoints_px']=[[gray.shape[1]-1-y,x] for x,y in c['endpoints_px']]
                c['bbox_px']=[gray.shape[1]-e,a,gray.shape[1]-b,d]
            if not any(q['axis']=='y' and q['bbox_px']==c['bbox_px'] for q in controls):
                controls.append(c)
    if scanned:
        unique = []
        for c in controls:
            a,b = sorted(c['endpoints_px'])
            if not any(q['axis']==c['axis'] and q['length_ft']==c['length_ft'] and
                       np.max(np.abs(np.subtract(sorted(q['endpoints_px']),[a,b])))<=2 for q in unique):
                unique.append(c)
        controls = unique
    ratios = [nominal]+[c['px_per_ft'] for c in controls]
    both = {c['axis'] for c in controls} == {'x','y'}
    ok = both and max(ratios)/min(ratios) <= 1.01
    reason = (None if ok else 'Need marked dimensions in both axes' if not both else
              'Measured dimensions or printed scale disagree by more than 1%')
    return dict(status='PASS' if ok else 'UNKNOWN',reason=reason,
                render_dpi=72*zoom, nominal_px_per_ft=nominal, controls=controls,
                agreement_spread_pct=100*(max(ratios)/min(ratios)-1),
                axis_median_px_per_ft={axis:statistics.median(values) for axis in ('x','y')
                                      if (values:=[c['px_per_ft'] for c in controls if c['axis']==axis])},
                px_per_ft=statistics.median(ratios[1:]) if ok else None)


def confirm_scan_resize(scales):
    """Override a stale legend only on a corroborated, slightly resized scan set."""
    if len(scales) < 2 or any(s['status'] != 'UNKNOWN' for s in scales):
        return scales
    normalized, derived = [], []
    for scale in scales:
        nominal = scale.get('nominal_px_per_ft', 0)
        if not np.isfinite(nominal) or nominal <= 0:
            return scales
        unique = []
        # The scan reader requires witnessed stations. The legacy reader's
        # inferred line-end fallback is diagnostic, not another marked span.
        for control in scale.get('controls', []):
            ends = sorted(control['endpoints_px'])
            duplicates = [p for p in unique if p['axis']==control['axis'] and
                          np.max(np.abs(np.subtract(sorted(p['endpoints_px']), ends))) <= .12*nominal]
            if duplicates:
                if any(p['length_ft'] != control['length_ft'] for p in duplicates):
                    return scales
            else:
                unique.append(control)
        ratios = [c['px_per_ft'] for c in unique]
        if (any(sum(c['axis']==axis for c in unique) < 3 for axis in 'xy') or
                not all(np.isfinite(r) and r > 0 for r in ratios) or max(ratios)/min(ratios)>1.01):
            return scales
        actual = statistics.median(ratios)
        if not .90 <= actual/nominal <= 1.02 or max([nominal,*ratios])/min([nominal,*ratios]) <= 1.01:
            return scales
        normalized.extend(r/nominal for r in ratios)
        derived.append((actual, nominal, ratios, unique))
    if max(normalized)/min(normalized)>1.01:
        return scales
    return [s | dict(status='PASS', reason=None, px_per_ft=p, resize_ratio=p/n,
                     measured_spread_pct=100*(max(r)/min(r)-1), resize_controls=u,
                     scale_source=f'dimensions (sheet resized, printed scale off by {100*(n/p-1):+.2f}%)')
            for s,(p,n,r,u) in zip(scales,derived)]


def _stripes(ink, ppf):
    """Find straight ink spans row-wise, so a T does not join two faces."""
    gap = 2 * round(.022 * ppf) + 1
    if gap > 1:
        ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, gap), np.uint8))
    y, x = np.where(np.diff(ink != 0, axis=1, prepend=False, append=False))
    rows = defaultdict(list)
    for row, a, b in zip(y[::2].tolist(), x[::2].tolist(), x[1::2].tolist()):
        if b-a >= .8*ppf:
            rows[row].append((a,b))

    def intersects(row, a, b):
        return any(min(b,d)-max(a,c) >= .85*(b-a) for c,d in rows.get(row, ()))

    for y, intervals in rows.items():
        for a,b in intervals:
            if intersects(y-1,a,b):
                continue
            end = y+1
            while intersects(end,a,b):
                end += 1
            yield (y+end)/2, a,b,end-y


def wall_runs(ink, ppf, paired=True):
    """Return orthogonal wall-band candidates, independent of room topology.

    The result is (axis, start, end, center, thickness) in pixel coordinates.
    Equal endpoint spans are not required: both faces must support the actual
    overlap. Only fill or opposing ink faces supply measured geometry.
    """
    runs = []
    for axis,im in enumerate((ink,ink.T.copy())):
        stripes = sorted(_stripes(im,ppf))
        solid = [(a,b,c,t) for c,a,b,t in stripes if .22*ppf <= t <= .96*ppf and b-a >= 1.25*ppf]
        thin = [(c,a,b,t) for c,a,b,t in stripes if t < .18*ppf]
        pairs = []
        if paired:
            for i,(c,a,b,_) in enumerate(thin):
                for j in range(i+1,len(thin)):
                    d,e,f,_ = thin[j]
                    if d-c > .96*ppf:
                        break
                    lo,hi = max(a,e),min(b,f)
                    if d-c < .23*ppf or hi-lo < 1.25*ppf:
                        continue
                    # A continuous third stripe makes this pair ambiguous
                    # (e.g. stair treads or glazing). Don't infer a wall.
                    if any(c+.07*ppf < q < d-.07*ppf and min(hi,h)-max(lo,l) > .9*(hi-lo)
                           for q,l,h,_ in thin[i+1:j]):
                        continue
                    m,t = (c+d)/2,d-c
                    if any(abs(m-q) < .13*ppf and min(hi,h)-max(lo,l) > .8*(hi-lo)
                           for l,h,q,_ in solid):
                        continue
                    pairs.append((lo,hi,m,t))
        # Avoid nested candidates for the same station, retaining evidence from
        # the longest span, not the midpoint of unrelated crossing strokes.
        records = []
        for r in sorted(solid+pairs,key=lambda q:q[0]-q[1]):
            a,b,c,t = r
            if not any(a>=l-1 and b<=h+1 and abs(c-m)<=.055*ppf and abs(t-v)<=.12*ppf
                       for l,h,m,v in records):
                records.append(r)
        runs.extend((axis,*r) for r in records)
    return runs


def wall_ink(gray):
    """Keep light linework that Otsu drops on mixed line-weight drawings."""
    threshold, _ = cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    return cv2.threshold(gray, (threshold + 255)/2, 255, cv2.THRESH_BINARY_INV)[1]


def _tread_bands(runs, ppf):
    """Mark banks, not individual parallel pairs: a single pair may be a wall."""
    for axis in (0, 1):
        parallel = sorted((r for r in runs if r[0] == axis), key=lambda r: r[3])
        for r in parallel:
            _, a, b, mid, thick = r
            peers = [q for q in parallel if abs(q[3]-mid) < 5*ppf and
                     max(abs(q[1]-a), abs(q[2]-b)) < .22*ppf and abs(q[4]-thick) < .12*ppf]
            for p, q, s, t in zip(peers, peers[1:], peers[2:], peers[3:]):
                x, y, z, w = (row[3] for row in (p,q,s,t))
                if x <= mid <= w and .55*ppf <= y-x <= 1.1*ppf and max(abs(z+x-2*y),abs(w+y-2*z)) < .09*ppf:
                    yield r
                    break


def _plan_regions(runs, ppf):
    """Find plan-sized two-axis networks; links never become wall geometry."""
    remaining = set(range(len(runs)))
    groups = []
    reach = 3*ppf  # a typical doorway can separate structural runs in the drawing
    while remaining:
        group = [min(remaining)]
        remaining.remove(group[0])
        for i in group:
            axis,a,b,m,_ = runs[i]
            nearby = []
            for j in remaining:
                other,c,d,n,_ = runs[j]
                if axis == other:
                    linked = abs(m-n) <= .14*ppf and max(c-b,a-d) <= reach
                else:
                    linked = a-reach <= n <= b+reach and c-reach <= m <= d+reach
                if linked:
                    nearby.append(j)
            remaining.difference_update(nearby)
            group.extend(nearby)
        members = [runs[i] for i in group]
        if {r[0] for r in members} != {0,1}:
            continue
        x = [v for ax,a,b,m,_ in members for v in ((m,) if ax else (a,b))]
        y = [v for ax,a,b,m,_ in members for v in ((a,b) if ax else (m,))]
        if min(max(x)-min(x),max(y)-min(y)) >= 6*ppf:
            groups.append((sum(r[2]-r[1] for r in members), (min(x),min(y),max(x),max(y))))
    if groups:
        largest = max(weight for weight,_ in groups)
        return [bounds for weight,bounds in groups if weight >= max(20*ppf,.12*largest)]
    return []


def _filled_edges(gray, ppf):
    """Recover a continuous gray core whose faces bleed into lighter linework."""
    from bisect import bisect_left, bisect_right
    for axis, im in enumerate((gray, gray.T.copy())):
        gradient = np.diff(im.astype(np.int16), axis=0)
        rising = sorted(_stripes((gradient > 20).astype(np.uint8), ppf))
        centers = [r[0] for r in rising]
        for c, a, b, _ in _stripes((gradient < -20).astype(np.uint8), ppf):
            start = bisect_left(centers, c + .23*ppf)
            end = bisect_right(centers, c + .96*ppf)
            for d, e, f, _ in rising[start:end]:
                lo, hi = max(a,e), min(b,f)
                if hi-lo < 1.25*ppf:
                    continue
                core = im[round(c)+2:round(d)-1, lo:hi]
                if core.size and np.mean(core < 170) >= .72:
                    yield (axis,lo,hi,(c+d)/2+.5,d-c)


def dominant_plan_runs(runs, ppf):
    """Shadow-only single drawing proposal; retain ambiguous competing regions."""
    def short_side(r):
        return min(r[2]-r[0], r[3]-r[1])
    regions = sorted(_plan_regions(runs, ppf), key=short_side, reverse=True)
    if len(regions)<2:
        return runs
    a,b,c,d = regions[0]
    if short_side(regions[1]) > .75*short_side(regions[0]):
        return runs
    pad=2*ppf
    return [r for r in runs if (a-pad <= (r[3] if r[0] else (r[1]+r[2])/2) <= c+pad and
                               b-pad <= ((r[1]+r[2])/2 if r[0] else r[3]) <= d+pad)]


def read_wall_runs(gray, ppf, label_anchors=()):
    """Retain bands in plan-sized ink networks, rejecting detached drafting marks."""
    runs = wall_runs(wall_ink(gray),ppf)
    treads = set(_tread_bands(runs,ppf))
    candidates = [r for r in runs if r not in treads]
    regions = _plan_regions(candidates,ppf)
    # A detached schedule can itself be a sizeable rectangular network.
    # If room anchors corroborate a drawing region, prefer that region.
    anchored = [r for r in regions if any(r[0] <= x <= r[2] and r[1] <= y <= r[3]
                                          for x,y in label_anchors)]
    regions = anchored or regions
    pad = 2*ppf

    def in_plan(r):
        axis,a,b,m,_ = r
        x,y = (m,(a+b)/2) if axis else ((a+b)/2,m)
        return any(l-pad <= x <= h+pad and t-pad <= y <= d+pad for l,t,h,d in regions)

    retained = [r for r in candidates if in_plan(r)]
    if regions:
        for r in sorted(_filled_edges(gray, ppf), key=lambda q:q[1]-q[2]):
            axis,a,b,m,_ = r
            if not in_plan(r) or any(o == axis and abs(m-n) <= .11*ppf and
                                     min(b,d)-max(a,c) >= .6*(b-a)
                                     for o,c,d,n,_ in retained):
                continue
            retained.append(r)
    return retained


def measure_floor(gray, lines, stated, zoom, executable, page, level, paired=True,
                  wall_evidence=None, partial_floor=None):
    from parse_plan_pdf import classify_room
    from learn.room_audit import OUTDOOR

    _, ink = cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    scale = metric_scale(gray,ink,lines,stated,zoom,executable)
    if scale['status']!='PASS':
        return scale, None
    ppf=scale['px_per_ft']
    src=f'raster:p{page}'
    walls = []
    rects = []
    if paired:
        # OCR boxes can overlap actual wall faces. Read the source ink;
        # short text does not have enough horizontal or vertical support.
        anchors = [((a+c)/2, (b+d)/2) for text,(a,b,c,d) in lines
                   if classify_room(text.upper()) and not OUTDOOR.search(text) and
                   not re.search(r'\b(?:DATA|AREA|HOLDER|NICHE|OPTION)\b', text, re.I)]
        runs = read_wall_runs(gray, ppf, anchors)
    else:
        # Keep the established solid-only path until the candidate passes
        # the control benchmark. This is also the preflight comparison arm.
        for text,(a,b,c,d) in lines:
            if any(k.isalnum() for k in text):
                ink[b:d,a:c]=0
        runs = [(axis,x,x+w,y+h/2,h)
                for axis,im in enumerate((ink,ink.T.copy()))
                for x,y,w,h in bars(im,max(8,round(2*ppf)))
                if .22*ppf <= h <= .95*ppf]
    for axis,lo,hi,m,t in runs:
        x0,y0,x1,y1 = (lo,m-t/2,hi,m+t/2) if axis==0 else (m-t/2,lo,m+t/2,hi)
        rects.append(box(x0/ppf,-y1/ppf,x1/ppf,-y0/ppf))
        a,b = ([lo/ppf,-m/ppf],[hi/ppf,-m/ppf]) if axis==0 else ([m/ppf,-lo/ppf],[m/ppf,-hi/ppf])
        walls.append(dict(id=f'rw{page}_{len(walls)}',a=a,b=b,t=t/ppf,exterior=False,src=src+':wall-band',
                          band_px=[x0,y0,x1,y1]))
    if wall_evidence is not None:
        wall_evidence.extend(walls)
    if partial_floor is not None and walls:
        partial_floor.update(level=level, z=None, ceiling=None, outline=[], walls=walls,
                             rooms=[], openings=[], stairs=[], fixtures=[], labels=[], raster_page=page,
                             registration_src='unregistered raster page',
                             boundary_status='provisional: wall bands do not establish a closed floor')
        if paired:
            partial_floor['labels'] = [dict(text=text.upper(), name=classify_room(text.upper()),
                                            at=[(a+c)/2/ppf,-(b+d)/2/ppf])
                                       for text,(a,b,c,d) in lines if ((a+c)/2,(b+d)/2) in anchors]
    solids=unary_union(rects)
    components=list(getattr(solids,'geoms',[solids]))
    shells=[s for s in components if isinstance(s,Polygon) and not s.is_empty and s.interiors]
    if len(shells)!=1:
        return scale,None
    shell=shells[0]
    outline=Polygon(shell.exterior)
    rings=[Polygon(r).difference(solids) for r in shell.interiors]
    polys=[p for g in rings for p in getattr(g,'geoms',[g]) if isinstance(p,Polygon) and p.is_valid and p.area>=12]
    labels=[]
    from shapely.geometry import Point
    for text,(a,b,c,d) in lines:
        text=text.upper()
        name=classify_room(text)
        if name and not OUTDOOR.search(text):
            labels.append(dict(text=text,name=name,at=[(a+c)/2/ppf,-(b+d)/2/ppf]))
    def coords(ring):
        return [[round(x,5),round(y,5)] for x,y in list(ring.coords)[:-1]]
    for w,r in zip(walls,rects):
        w['exterior']=r.intersection(shell.exterior).length > .5*r.length/2
    walls=[w for w,r in zip(walls,rects) if outline.covers(r)]
    rooms=[]
    for p in polys:
        ls=[l for l in labels if p.covers(Point(l['at']))]
        rooms.append(dict(id=f'rr{page}_{len(rooms)}',name=ls[0]['name'] if len(ls)==1 else 'other',
                          poly=coords(p.exterior),holes=[coords(h) for h in p.interiors],
                          area_sf=round(p.area,2),labels=[l['text'] for l in ls],src=src+':enclosed-wall-band'))
    if not rooms or not walls or not any(r['labels'] for r in rooms):
        return scale,None
    return scale, dict(level=level,z=None,ceiling=None,outline=coords(shell.exterior),walls=walls,rooms=rooms,
                       openings=[],stairs=[],fixtures=[],labels=labels,raster_page=page,
                       registration_src='unregistered raster page',outline_src=src+':connected-wall-band')
