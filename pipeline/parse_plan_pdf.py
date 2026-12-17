#!/usr/bin/env python3
"""parse_plan_pdf.py <pdf> <outdir> -- City of Austin vector permit 'Record Set' -> house.json (SCHEMA.md).
Run: uv run -q --with pymupdf --with shapely python pipeline/parse_plan_pdf.py <pdf> <outdir>
Method: classify floor-plan sheets from title-block/viewport text; scale from text (fallback 1/4"); walls =
axis-aligned parallel line pairs 3-11in apart (+ thin filled rects); openings = door-swing arcs + wall gaps +
mid-wall glass lines; rooms = faces of gap-closed wall union, named from label text; floors aligned by bbox center.
Limits: only axis-aligned walls; rooms bounded by gap closing (open plans merge)."""
import sys, os, re, json, time, math, collections, statistics, hashlib
from pathlib import Path
import pymupdf
from shapely.geometry import Polygon, box, LineString, Point
from shapely.ops import unary_union

EXCL = re.compile(r'ELECTRIC|FRAMING|ROOF|REFLECT|SLAB|FOUNDATION|DEMO|SITE|LIGHTING|HVAC|PLUMB|POWER|LEGEND|NOTES|SCHEDULE|VISITAB|BRAC|SHEAR|DIAGRAM', re.I)
FLOORT = re.compile(r'(FLOOR|LEVEL|ENTRY|LOWER|UPPER|MAIN|FIRST|SECOND|1ST|2ND)[^\n]{0,14}PLAN|PLAN[^\n]{0,6}LEVEL', re.I)
SCALE_RE = re.compile(r'(\d+(?:-\d+/\d+|/\d+)?)["”″]\s*=\s*1[\'’′]\s*-?\s*0["”″]')
DIM_RE = re.compile(r"(\d+)'\s*-?\s*(\d+)?(?:\s*(\d+)/(\d+))?\"?\s*[xX]\s*(\d+)'\s*-?\s*(\d+)?(?:\s*(\d+)/(\d+))?\"?")
ROOMS = [  # (regex, schema name)
 (r'POWDER|^P\.?R\.?$|1/2\s*BATH|HALF\s*BATH', 'powder'),
 (r'W\.?I\.?C|CLOS|^CL\.?$|LINEN|WARDROBE', 'closet'),
 (r'BATH|BTH|\bWC\b|TOILET|SHOWER', 'bath'),
 (r'BED|BDRM|\bBR\b|MASTER|SUITE|GUEST', 'bedroom'),
 (r'KITCHEN|KIT\b', 'kitchen'),
 (r'LIVING|FAMILY|GREAT|DINING|NOOK|\bDEN\b|MEDIA|GAME|LOUNGE|BREAKFAST', 'living'),
 (r'LAUNDRY|UTILITY|^L(?:D|DR)Y\b|MUD', 'laundry'),
 (r'GARAGE|CARPORT', 'carport'),
 (r'HALL|FOYER|ENTRY(?! PORCH)|VESTIBULE', 'hall'),
 (r'STAIR', 'stair'),
 (r'OFFICE|STUDY|PANTRY|PORCH|PATIO|DECK|BALCONY|TERRACE|MECH|STORAGE|^STG\.?$|FLEX|LIBRARY|GYM|BONUS|LOFT', 'other'),
]
ROOMS = [(re.compile(a, re.I), b) for a, b in ROOMS]
NOTE_BAD = re.compile(r'\bTO\b|\bALL\b|\bAT\b|PROVIDE|SEE |VERIFY|NOTE|DIMENSION|PLAN|ELEV|DETAIL|CLG|HT\b|\bTYP|SQ|ABOVE|BELOW|\bOF\b|\bAND\b|EQUIP|SLOPE', re.I)

CEILING_SUFFIX = re.compile(r"\s+\d+['′]\s*-?\s*(?:\d+[\"″])?\s+CLG\.?$", re.I)
COMPACT_ROOM = {'MSTR':'bedroom', 'PWDR':'powder', 'LNDRY':'laundry', 'MECH':'other',
                'PANT':'other', 'CLO':'closet', 'CLST':'closet', 'TLT':'bath', 'RR':'bath'}
STACKED_ROOM = {'FRONT': {'PORCH'}, 'REAR': {'PORCH'}, 'POOL': {'BATH', 'RR'},
                'PRIMARY': {'CLST', 'RR', 'BATH', 'BEDROOM'}}


def plan_room_lines(page):
    """Join only uniquely aligned two-line architectural room titles."""
    words = []
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            txt = ' '.join(s['text'] for s in line['spans']).strip()
            if txt:
                label = CEILING_SUFFIX.sub('', txt)
                x0, y0, x1, y1 = line['bbox']
                words.append((label, x0+(x1-x0)*len(label)/(2*len(txt)), (y0+y1)/2,
                              line.get('dir'), y1-y0))
    joined, taken = {}, set()
    for i,(t,x,y,d,h) in enumerate(words):
        suffixes = STACKED_ROOM.get(t.upper())
        if not suffixes or d != (1., 0.):
            continue
        matches = [j for j,(s,u,v,e,k) in enumerate(words) if s.upper() in suffixes
                   and d == e and abs(h-k) <= .12*h and abs(x-u) <= .4*h
                   and .7*h <= v-y <= 1.45*h]
        if len(matches) == 1:
            joined[i] = matches[0]
    counts = collections.Counter(joined.values())
    taken.update(j for j in joined.values() if counts[j] == 1)
    for i,(t,x,y,_,_) in enumerate(words):
        if i in taken:
            continue
        if (j := joined.get(i)) in taken:
            s,u,v,_,_ = words[j]
            yield f'{t} {s}', (x+u)/2, (y+v)/2
        else:
            yield t,x,y


def classify_room(t):
    t = CEILING_SUFFIX.sub('', t.strip())
    if re.search(r'\b(?:ENTRY|GARAGE)\s+DOOR\b', t, re.I): return None
    if len(t) > 24 or len(t) < 2 or NOTE_BAD.search(t) or re.search(r'[a-z]{4}', t) and not t.isupper(): return None
    compact = re.fullmatch(r'(?:(?:PRIMARY|MSTR\.?|MASTER)\s+)?([A-Z]+)\.?', t)
    if compact and compact[1] in COMPACT_ROOM:
        return COMPACT_ROOM[compact[1]]
    if re.match(r'^MECH\b', t, re.I):
        return None
    for rx, n in ROOMS:
        if rx.search(t): return n
    return None

def scale_ppf(txt):
    """points per foot from '1/4" = 1'-0"' style text"""
    m = SCALE_RE.search(txt)
    if not m: return None
    s = m.group(1)
    if '-' in s: a, b = s.split('-'); v = int(a) + eval(b)
    else: v = eval(s)
    return v * 72.0

def measured_plan_scale(page, nominal):
    """Only override the title when marked dimensions agree in both axes."""
    from permit_annotations import dimension_spans
    drawings = page.get_drawings()
    for candidate in (nominal, nominal / 2, nominal * 2):
        marks = dimension_spans(page, drawings, candidate)
        axes = {axis: sorted({(round(a, 1), round(b, 1)) for ax, _, a, b, _ in marks
                              if ax == axis and b-a >= 5*candidate}) for axis in 'hv'}
        if all(len(rows) >= 2 for rows in axes.values()):
            return candidate, axes
    return nominal, {}


def sheet_info(page):
    W, H = page.rect.width, page.rect.height
    words = page.get_text('words')
    tb = collections.defaultdict(list)  # title-block strip: right 12% of page
    for w in words:
        if w[0] > W * 0.88 or w[1] > H * 0.9: tb[round(w[1] / 8)].append(w)
    tbtxt = ' '.join(' '.join(x[4] for x in sorted(v)) for k, v in sorted(tb.items()))
    full = page.get_text()
    blocks = [b for b in page.get_text('blocks')]
    vp = [b[4].replace('\n', ' ') for b in blocks if FLOORT.search(b[4]) and len(b[4]) < 70 and not EXCL.search(b[4])]
    tbb = [b[4].replace('\n', ' ').strip() for b in blocks if (b[0] > W * 0.88 or b[1] > H * 0.9) and FLOORT.search(b[4].replace('\n', ' ')) and len(b[4]) < 60]
    # title blocks often split 'LOWER FLOOR' / 'PLAN' into two blocks: join right-strip blocks pairwise
    strip = sorted([b for b in blocks if (b[0] > W * 0.88 or b[1] > H * 0.9) and b[4].strip()], key=lambda b: (b[1], b[0]))
    for a, b2 in zip(strip, strip[1:]):
        t = (a[4] + ' ' + b2[4]).replace('\n', ' ').strip()
        if abs(b2[1] - a[3]) < 14 and FLOORT.search(t) and len(t) < 40: tbb.append(t)
    tbb = [t for t in tbb if not EXCL.search(t)]
    # viewport titles count only when the sheet has exactly one (a sheet index lists many titles)
    if not tbb and len(set(vp)) != 1: vp = []
    is_plan = bool(tbb) or bool(vp)
    title = (tbb[0] if tbb else (vp[0] if vp else ''))[:80]
    # scale: prefer block that also contains a FLOOR PLAN title; else any scale text; else None
    sc, ssrc = None, None
    for b in blocks:
        t = b[4].replace('\n', ' ')
        if FLOORT.search(t) and scale_ppf(t): sc, ssrc = scale_ppf(t), 'viewport:' + t.strip()[:40]; break
    if not sc:
        c = collections.Counter(m.group(0) for m in SCALE_RE.finditer(full.replace('\n', ' ')))
        c = [(k, v) for k, v in c.items() if scale_ppf(k) == 18.0] or list(c.items())
        if c: sc, ssrc = scale_ppf(c[0][0]), 'page:' + c[0][0]
    return dict(plan=is_plan, title=title, vp=vp, scale=sc, scale_src=ssrc, text=tbtxt)

def level_of(info, order):
    t = (info['title'] or ' '.join(info['vp'])).upper()
    if re.search(r'UPPER|2ND|SECOND|LEVEL\s*2|LEVEL\s*TWO', t): return 1
    if re.search(r'3RD|THIRD|LEVEL\s*3', t): return 2
    if re.search(r'LOWER|1ST|FIRST|LEVEL\s*1|ENTRY|MAIN|GROUND', t): return 0
    return order

SWING_LEGACY_MAX_FT = 4.2
SWING_MEASURED_MAX_FT = 5.0


def segments(page, ppf, *, keep_annotations=False, exclude_masks=()):
    """axis-aligned segments (pt) as ('h'|'v', coord, lo, hi, width) + thin/solid filled rect walls + arcs"""
    H, V, FILLW, ARCS = [], [], [], []
    from permit_annotations import dimension_spans
    drawings = page.get_drawings()
    annotations = set() if keep_annotations else dimension_spans(page, drawings, ppf)
    # PDF points per foot differs across sheets. Retain strokes as short as
    # the thinnest supported cross-wall jamb (3 in), not a fixed 4 pt.
    tol = ppf / 30
    min_stroke = .24 * ppf
    def add(p, q, w):
        if abs(p.y - q.y) < tol and abs(p.x - q.x) >= min_stroke:
            row = (p.y, min(p.x, q.x), max(p.x, q.x), w)
            if ('h', *row) not in annotations: H.append(row)
        elif abs(p.x - q.x) < tol and abs(p.y - q.y) >= min_stroke:
            row = (p.x, min(p.y, q.y), max(p.y, q.y), w)
            if ('v', *row) not in annotations: V.append(row)
    for d in drawings:
        w = d.get('width') or 0
        r0 = d['rect']
        if exclude_masks and d.get('fill') == (1,1,1) and len(d['items']) == 1 and d['items'][0][0] == 're' and r0 in exclude_masks:
            continue
        if d.get('dashes') and d['dashes'].strip() not in ('[] 0', ''): continue  # (a) dashed stroke
        if r0.width > 1500 or r0.height > 1100: continue
        hascurve = False
        for it in d['items']:
            k = it[0]
            if k == 'l': add(it[1], it[2], w)
            elif k == 're' or k == 'qu':
                r = it[1].rect if k == 'qu' else it[1]
                if d.get('fill') and not d.get('color') or d.get('fill'):
                    sh, lo = sorted([r.width, r.height]);
                    if 0.25 * ppf <= sh <= 0.95 * ppf and lo >= 1.5 * ppf and d['fill'] != (1.0, 1.0, 1.0):
                        FILLW.append(r); continue
                for a, b in ((r.tl, r.tr), (r.bl, r.br), (r.tl, r.bl), (r.tr, r.br)): add(a, b, w)
            elif k == 'c': hascurve = True
        if not hascurve and is_poly_arc(d, ppf): ARCS.append(r0); continue  # door swing drawn as short-line chain
        if hascurve:
            n = sum(1 for it in d['items'] if it[0] == 'c')
            size = max(r0.width, r0.height) / ppf
            if (1 <= n <= 4 and 1.5 <= size <= SWING_MEASURED_MAX_FT
                    and min(r0.width, r0.height) > 0.8 * ppf
                    and (size <= SWING_LEGACY_MAX_FT or abs(r0.width-r0.height) <= .1*ppf)):
                ARCS.append(r0)
    H, V = drop_hatch(H, ppf), drop_hatch(V, ppf)
    return H, V, FILLW, ARCS

def is_poly_arc(d, ppf):
    """door swing flattened to >=6 short lines: square bbox 1.5-4.2 ft, all points on a quarter circle about a bbox corner"""
    its = d['items']; r = d['rect']
    if len(its) < 6 or any(it[0] != 'l' for it in its): return False
    if not (1.5 * ppf <= max(r.width, r.height) <= 4.2 * ppf) or min(r.width, r.height) < 0.8 * ppf: return False
    if abs(r.width - r.height) > 0.15 * max(r.width, r.height): return False
    if any(math.dist(it[1], it[2]) > 0.6 * ppf for it in its): return False
    pts = [its[0][1]] + [it[2] for it in its]; R = (r.width + r.height) / 2
    return any(all(abs(math.dist(p, c) - R) < 0.06 * R for p in pts) for c in ((r.x0, r.y0), (r.x1, r.y0), (r.x0, r.y1), (r.x1, r.y1)))

def tread_runs(H, V, ppf):
    from permit_stairs import detect_tread_banks
    return detect_tread_banks(H, V, ppf)


def legacy_wall_treads(H, V, ppf):
    """Existing wall exclusion; candidate detection cannot silently change the shell."""
    out = set()
    for axis, lines in (('h', H), ('v', V)):
        groups = collections.defaultdict(set)
        for c,a,b,_ in lines:
            if 2.5*ppf <= b-a <= 5*ppf:
                groups[round(a/(.3*ppf)), round((b-a)/(.3*ppf))].add((c,a,b))
        for rows in groups.values():
            run = []
            for row in sorted(rows):
                if run and row[0]-run[-1][0] <= .3*ppf:
                    continue
                if run and not .75*ppf <= row[0]-run[-1][0] <= 1.05*ppf:
                    if len(run)>=6:
                        out.update((axis,*r) for r in run)
                    run = []
                run.append(row)
            if len(run)>=6:
                out.update((axis,*r) for r in run)
    return out

def tread_lines(H, V, ppf):
    runs = tread_runs(H, V, ppf); S = {}
    for o, run in runs:
        for l in run: S[(o,) + l] = run
    S['_runs'] = runs
    return S

def find_stairs(TREAD, ppf, P, pno, level, outline, up_markers=()):
    out = []; seen = []
    for o, run in TREAD.get('_runs', []):
        c0, c1 = run[0][0], run[-1][0]; lo = min(x[1] for x in run); hi = max(x[2] for x in run)
        pts = [P(lo, c0), P(hi, c0), P(hi, c1), P(lo, c1)] if o == 'h' else [P(c0, lo), P(c0, hi), P(c1, hi), P(c1, lo)]
        g = Polygon(pts)
        if not g.centroid.within(outline) or any(g.intersection(x).area > 0.5 * g.area for x in seen): continue
        seen.append(g)
        # An UP annotation at a tread-bank end marks the lower approach.
        # Do not infer direction from a note at mid-run or on another bank.
        axis = 1 if o == 'h' else 0
        ends = set()
        for x, y in up_markers:
            along, across = (y,x) if axis else (x,y)
            if lo <= across <= hi:
                ends.update(i for i, end in enumerate((c0,c1)) if abs(along-end) <= .85*ppf)
        src = f"pdf:p{pno + 1}:treads"
        direction = None
        if len(ends) == 1:
            sign = 1 if ends == {0} else -1
            direction = [0,-sign] if axis else [sign,0]
            src += '+UP'
        out.append(dict(id=f"s{level}_{len(out)}", poly=[[round(x, 3), round(y, 3)] for x, y in pts],
                        run_dir=direction, treads=len(run), up_to=level + 1, src=src))
    return out

def reject_incomplete_stairs(floors):
    """Keep partial tread evidence separate from traversable stair geometry."""
    datums = {f['level']: f['z'] for f in floors}
    for fl in floors:
        accepted, unresolved = [], []
        for stair in fl['stairs']:
            target = datums.get(stair['up_to'])
            rise = None if target is None else target-fl['z']
            reason = ('destination level missing' if rise is None else
                      'partial or misread flight: riser outside 6–8 in' if not 6 <= 12*rise/stair['treads'] <= 8 else
                      'stair direction unverified' if not stair.get('run_dir') else None)
            if reason:
                unresolved.append(dict(stair, reason=reason))
            else:
                accepted.append(stair)
        fl['stairs'] = accepted
        if unresolved:
            fl['stair_unresolved'] = unresolved


def drop_hatch(L, ppf):
    """(a) hatch: >=5 short parallel strokes of near-equal length, tight spacing, aligned starts"""
    bylen = collections.defaultdict(list)
    for l in L:
        if l[2] - l[1] < 2.5 * ppf: bylen[round((l[2] - l[1]) / (0.1 * ppf))].append(l)
    drop = set()
    for g in bylen.values():
        g = sorted(g)
        for i in range(len(g)):
            run = [g[i]]
            for j in range(i + 1, len(g)):
                if g[j][0] - run[-1][0] > 0.2 * ppf: break
                if g[j][0] > run[-1][0] and abs(g[j][1] - g[i][1]) < 0.15 * ppf: run.append(g[j])
            if len(run) >= 5: drop |= set(map(id, run))
    return [l for l in L if id(l) not in drop]

def pair_walls(lines, ppf, orient):
    """lines (c, lo, hi, w); return merged wall rects [(c, lo, hi, t)] (c is centerline)"""
    lines = [l for l in lines if l[2] - l[1] >= 0.9 * ppf]
    lines.sort()
    tmin, tmax = 0.25 * ppf, 0.95 * ppf
    out = []
    n = len(lines)
    for i in range(n):
        c1, a1, b1, w1 = lines[i]
        j = i + 1
        while j < n and lines[j][0] - c1 <= tmax:
            c2, a2, b2, w2 = lines[j]
            if c2 - c1 >= tmin:
                lo, hi = max(a1, a2), min(b1, b2)
                if hi - lo >= 1.2 * ppf: out.append(((c1 + c2) / 2, lo, hi, c2 - c1))
            j += 1
    return merge_rects(out, ppf)

def merge_rects(rs, ppf):
    rs.sort(key=lambda r: (round(r[0] / (0.12 * ppf)), r[1]))
    res = []
    for r in rs:
        for m in res:
            if abs(m[0] - r[0]) < 0.17 * ppf and abs(m[3] - r[3]) < 0.3 * ppf and r[1] <= m[2] + 0.35 * ppf and r[2] >= m[1] - 0.35 * ppf:
                m[1] = min(m[1], r[1]); m[2] = max(m[2], r[2]); break
        else: res.append(list(r))
    return [tuple(m) for m in res if m[2] - m[1] >= 1.4 * ppf]

def wall_rect_poly(w, ppf, orient):
    c, lo, hi, t = w; h = t / 2
    return box(lo - h * .0, c - h, hi, c + h) if orient == 'h' else box(c - h, lo, c + h, hi)

def garage_portals(page, H, V, ppf, schedule):
    for bay in schedule:
        candidates = set()
        for x0,y0,x1,y1,tag,*_ in page.get_text('words'):
            if tag!=bay['tag']: continue
            cx,cy=(x0+x1)/2,(y0+y1)/2
            for axis, jamb_lines in ((0,V),(1,H)):
                u,v=(cx,cy) if axis==0 else (cy,cx)
                jambs={(round(c,2),round(lo,2),round(hi,2)) for c,lo,hi,ink in jamb_lines
                       if ink>0 and .25*ppf<=hi-lo<=.95*ppf and abs((lo+hi)/2-v)<2.1*ppf
                       and abs(c-u)<(bay['width']+1)*ppf}
                for a,lo,hi in jambs:
                    for b,l,h in jambs:
                        if a<u<b and abs(b-a-bay['width']*ppf)<.08*ppf and abs(lo-l)<.08*ppf and abs(hi-h)<.08*ppf:
                            candidates.add((axis,a,b,lo,hi))
        if len(candidates)!=1: continue
        axis,a,b,lo,hi=candidates.pop()
        yield ('h' if axis==0 else 'v', (lo+hi)/2, a, b, hi-lo,
               f"tag-{bay['tag']}+jambs;{bay['src']}", bay['head'])


def swing_jambs(rect, H, V, ppf, *, finish_offset=False):
    """Find wall-thickness jambs on one side of a drawn swing.

    A valid pair bounds the same cross-wall interval and has a parallel
    wall return continuing outward at each end. Short returns can disappear
    during wall pairing, so look at the original vector strokes here.
    """
    matches = []
    eps = .045 * ppf
    leaf_eps = .15 * ppf if finish_offset else eps
    for axis, jambs, faces in ((0, V, H), (1, H, V)):
        lo, hi, near, far = ((rect.x0, rect.x1, rect.y0, rect.y1) if axis == 0 else
                             (rect.y0, rect.y1, rect.x0, rect.x1))
        if not 1.5 * ppf <= hi - lo <= SWING_MEASURED_MAX_FT * ppf:
            continue
        for u in (near, far):
            def candidates(at):
                return {(c, a, b) for c, a, b, ink in jambs if ink > 0 and
                        abs(c-at) <= leaf_eps and .25*ppf <= b-a <= .95*ppf and
                        min(abs(a-u), abs(b-u)) <= (leaf_eps if finish_offset else eps)}
            for l, a, b in candidates(lo):
                for r, c, d in candidates(hi):
                    if max(abs(a-c), abs(b-d)) > eps:
                        continue
                    def outward(at, sign):
                        return any(min(abs(n-a), abs(n-b)) <= eps and
                                   x-eps <= at <= y+eps and
                                   (at-x if sign < 0 else y-at) >= .20*ppf
                                   for n, x, y, ink in faces if ink > 0)
                    if outward(l, -1) and outward(r, 1):
                        err = abs(l-lo)+abs(r-hi)+abs(a-c)+abs(b-d)+min(abs(a-u),abs(b-u))
                        matches.append((err, axis, l, r, (a+c)/2, (b+d)/2))
    if not matches:
        return None
    best = min(matches)
    if any(m[0] <= best[0]+eps and (m[1]!=best[1] or max(abs(x-y) for x,y in zip(m[2:],best[2:])) > eps)
           for m in matches):
        return None
    return best[1:]


def swing_returns(lo, hi, side1, side2, faces, ppf):
    """Retain the common drawn extent of both faces of short jamb returns."""
    eps = .045 * ppf
    for jamb, direction in ((lo, -1), (hi, 1)):
        ends = []
        for side in (side1, side2):
            lengths = [direction * ((a if direction < 0 else b) - jamb)
                       for c, a, b, ink in faces if ink > 0 and abs(c-side) <= eps
                       and a-eps <= jamb <= b+eps]
            ends.append(max(lengths, default=0))
        length = min(ends)
        if .20 * ppf <= length < 1.4 * ppf:
            yield jamb, jamb + direction * length


def structural_gaps(lines, jambs, ppf):
    """Two squared jambs with both outward wall faces and no ink across the band."""
    eps = .035 * ppf
    # Use the structural pen only: dimension witnesses and finish edges can
    # form apparent jamb pairs. Require all four matching face returns.
    strong = max((w for _, a, b, w in lines if b-a >= 5*ppf), default=0)
    if not strong:
        return
    faces = [(c,a,b) for c,a,b,w in lines if abs(w-strong)<.01]
    ends = sorted({(c,a,b) for c,a,b,w in jambs if abs(w-strong)<.01
                   and .25*ppf-eps <= b-a <= .95*ppf+eps})
    def returns(n, c, sign):
        return any(abs(v-n)<=eps and (abs((b if sign<0 else a)-c)<=eps)
                   and b-a >= .5*ppf for v,a,b in faces)
    for i,(lo,s,t) in enumerate(ends):
        for hi,u,v in ends[i+1:]:
            if hi-lo > 4.5*ppf:
                break
            if hi-lo < 2*ppf or max(abs(s-u),abs(t-v))>eps:
                continue
            if not all(returns(n,c,sign) for n in (s,t) for c,sign in ((lo,-1),(hi,1))):
                continue
            if any(s-eps <= c <= t+eps and min(hi,b)-max(lo,a)>.3*ppf for c,a,b in faces):
                continue
            yield lo,hi,s,t


def callout_doors(page):
    """Door callouts like 2680 when the sheet says callouts are feet/inches (W ft,W in,H ft,H in)."""
    if not re.search(r'CALLOUTS\s+ARE\s+IN\s+FEET\s*/\s*INCHES', page.get_text(), re.I):
        return []
    rows = {}
    for *_, text, _, _, _ in page.get_text('words'):
        m = re.fullmatch(r'(\d)(\d)(\d)(\d)', text)
        if not m or int(m[2]) > 11 or int(m[4]) > 11: continue
        width, head = int(m[1])+int(m[2])/12, int(m[3])+int(m[4])/12
        if 2 <= width <= 9 and head >= 6.5:
            rows[text] = dict(tag=text, width=width, head=head, kind='door', src=f'pdf:p{page.number+1}:door-callout')
    # Bind modifiers on their own text line, including rotated callouts.
    # Nominal sizes describe leaves, not measured rough openings.
    marked = []
    for b in page.get_text('dict')['blocks']:
        for line in b.get('lines', []):
            text = ' '.join(s['text'] for s in line['spans']).strip()
            m = re.fullmatch(r'(\d{4})\s+(B[IY]PASS|SL\s+GL\s+DR|FRSC)', text, re.I)
            if not m or m[1] not in rows:
                continue
            x0,y0,x1,y1 = line['bbox']
            modifier = m[2].upper()
            marked.append(dict(rows[m[1]], anchor=((x0+x1)/2,(y0+y1)/2),
                               style='frsc' if modifier=='FRSC' else 'slider' if modifier.startswith('SL') else 'bypass'))
    return list(rows.values()) + marked


def pocket_portals(page, ppf, schedule):
    """Recognize painted pocket and bypass openings between gray wall caps."""
    gray, white, leaves = [], [], []
    for d in page.get_drawings():
        r, fill = d['rect'], d.get('fill')
        if (fill and len(d['items'])==1 and d['items'][0][0]=='re'
                and max(fill)-min(fill)<.01):
            if .05<fill[0]<.85:
                gray.append(r)
            elif fill[0]>.99:
                white.append(r)
        if not fill and len(d['items']) in (3,4) and all(i[0]=='l' for i in d['items']):
            leaves.append(r)
    if not gray or not white:
        return
    eps=.025*ppf
    words=page.get_text('words')
    for r in white:
        axis=0 if r.width>r.height else 1
        lo,hi,a,b=(r.x0,r.x1,r.y0,r.y1) if axis==0 else (r.y0,r.y1,r.x0,r.x1)
        if not (2*ppf<=hi-lo<=7*ppf and .045*ppf<=b-a<=.38*ppf):
            continue
        def coords(rect):
            return (rect.x0,rect.x1,rect.y0,rect.y1) if axis==0 else (rect.y0,rect.y1,rect.x0,rect.x1)
        near=[coords(z) for z in gray]
        near_white=[coords(z) for z in white]
        slender = b-a<=.105*ppf
        caps=[(s,t) for x,y,s,t in near if abs(y-lo)<eps and .25*ppf<=t-s<=.95*ppf
              and (s-eps<=a<b<=t+eps if slender else s-eps<=a<t and t-eps<=b<=t+.05*ppf)
              and any(abs(x1-hi)<eps and abs(s-s1)<eps and abs(t-t1)<eps for x1,y1,s1,t1 in near)]
        # Some exports draw the far jamb as two cheeks around the pocket.
        if not caps:
            caps=[(s,t) for x,y,s,t in near if abs(y-lo)<eps and .25*ppf<=t-s<=.95*ppf
                  and s-eps<=a<b<=t+eps and
                  all(any(abs(x1-hi)<eps and min(abs(edge-s1),abs(edge-t1))<eps
                          for x1,y1,s1,t1 in near) for edge in (s,t))]
        if len(set(caps))!=1:
            continue
        s,t=caps[0]
        def slide_leaf(x, y, u, v):
            return .07*ppf<=v-u<=.19*ppf and s-eps<=u<v<=t+.06*ppf
        pocket = slender and any(.07*ppf<=v-u<=.19*ppf and s+eps<u<v<t-eps
                                 and .78*(hi-lo)<=y-x<=hi-lo+eps
                                 and (abs(y-lo)<eps or abs(x-hi)<eps) for x,y,u,v in map(coords,leaves))
        panels = [(x,y,u,v) for x,y,u,v in near_white if slide_leaf(x,y,u,v)
                  and lo<x<y<hi and .42*(hi-lo)<=y-x<=.58*(hi-lo)]
        bypass = any(x<q<y<r and abs(v-j)<eps and x-lo<.23*(hi-lo) and hi-r<.23*(hi-lo)
                     for x,y,u,v in panels for q,r,j,k in panels)
        entries=[]
        for entry in schedule:
            style = entry.get('style')
            if not -.03 <= (hi-lo)/ppf-entry['width'] <= .20:
                continue
            if style == 'bypass':
                anchor = entry.get('anchor')
                if anchor and bypass and lo<=anchor[axis]<=hi and abs(anchor[1-axis]-(s+t)/2)<1.4*ppf:
                    entries.append(entry)
                continue
            if 'anchor' in entry or not pocket or hi-lo>4*ppf:
                continue
            for x0,y0,x1,y1,tag,*_ in words:
                u,v=((x0+x1)/2,(y0+y1)/2) if axis==0 else ((y0+y1)/2,(x0+x1)/2)
                if tag==entry['tag'] and lo<=u<=hi and abs(v-(s+t)/2)<.95*ppf:
                    entries.append(entry)
        if len(entries)==1:
            style = 'bypass' if entries[0].get('style') == 'bypass' else 'pocket'
            yield (axis,lo,hi,s,t),dict(entries[0],style=style,src=f"{entries[0]['src']};{style}-knockout")


def split_pocket_portals(page, ppf, schedule):
    """A split pocket can close against a perpendicular structural wall face."""
    pockets = {e['tag']: e for e in schedule if e.get('style') == 'pocket' and 'anchor' not in e}
    if not pockets:
        return
    tags = [(x0/2+x1/2, y0/2+y1/2, pockets[tag]) for x0,y0,x1,y1,tag,*_ in page.get_text('words') if tag in pockets]
    if not tags:
        return
    draws = page.get_drawings()
    for axis in (0, 1):
        eps = .025*ppf
        rails, crosses, fills = [], [], []
        for d in draws:
            if d.get('fill') and .15 < d['fill'][0] < .85 and max(d['fill'])-min(d['fill']) < .01:
                fills.extend((r[axis],r[axis+2],r[1-axis],r[3-axis]) for k,r,*_ in d['items'] if k=='re')
            if d.get('color') != (0,0,0):
                continue
            for k,*pts in d['items']:
                if k!='l': continue
                a,b = pts
                u,v = sorted((a[axis],b[axis])); s,t = sorted((a[1-axis],b[1-axis]))
                if t-s < eps and v-u > .5*ppf:
                    rails.append(((s+t)/2,u,v,d['width']))
                if v-u < eps and t-s > .045*ppf:
                    crosses.append(((u+v)/2,s,t,d['width']))
        for x,y,entry in tags:
            a,b = (x,y) if axis==0 else (y,x)
            width = entry['width']*ppf
            nearby = [(u,s,t,pen) for u,s,t,pen in crosses if abs(u-a)<width and s-ppf<b<t+ppf]
            matches = set()
            for mouth,s,m,pen in nearby:
                if not .09*ppf < m-s < .23*ppf:
                    continue
                for u,n,t,qpen in nearby:
                    if abs(u-mouth)>eps or abs(qpen-pen)>eps or not .09*ppf < t-n < .23*ppf or not .17*ppf < n-m < .36*ppf:
                        continue
                    for direction in (-1,1):
                        def extends(edge):
                            return any(abs(c-edge)<eps and abs((hi if direction==1 else lo)-mouth)<eps
                                       for c,lo,hi,_ in rails)
                        if not all(extends(edge) for edge in (s,m,n,t)):
                            continue
                        if not any(s-eps<=l< m and n<h<=t+eps and abs((v if direction==1 else u)-mouth)<eps for u,v,l,h in fills):
                            continue
                        if not any(.025*ppf < direction*(tip-mouth) < .75*ppf and m+eps<l<h<n-eps
                                   and .07*ppf < h-l < .19*ppf
                                   and all(any(abs(c-edge)<eps and abs((v if direction==1 else u)-tip)<eps
                                               and abs((v-u)-width)<.15*ppf for c,u,v,_ in rails) for edge in (l,h))
                                   for tip,l,h,_ in nearby):
                            continue
                        for stop,l,h,stop_pen in nearby:
                            if not -.03*ppf <= direction*(stop-mouth)-width <= .20*ppf or not min(stop,mouth)<=a<=max(stop,mouth):
                                continue
                            if l>s+eps or h<t-eps or stop_pen+eps<pen:
                                continue
                            # Painted perpendicular wall behind the stop, not a dimension-rule crossing.
                            if any(-eps<=direction*((u if direction==1 else v)-stop)<=.09*ppf and
                                   .25*ppf<=v-u<=.95*ppf and l1<=s+.065*ppf and h1>=t-.065*ppf for u,v,l1,h1 in fills):
                                matches.add((axis,min(stop,mouth),max(stop,mouth),s,t))
            if len(matches)==1:
                yield matches.pop(), dict(entry, src=entry['src']+';split-pocket-t-stop')


def painted_swing_portals(page, ppf, schedule):
    """Bind a nominal leaf and swing to the two caps of a painted rough gap."""
    nominal = {e['tag']: e for e in schedule if e['src'].endswith(':door-callout') and not e.get('style')}
    if not nominal:
        return
    caps, knocks, arcs = [], [], []
    for d in page.get_drawings():
        fill = d.get('fill')
        if fill and len(d['items']) == 1 and d['items'][0][0] == 're' and max(fill)-min(fill)<.01:
            if .15 < fill[0] < .8:
                caps.append(d['rect'])
            if fill[0] > .99:
                knocks.append(d['rect'])
        arcs.extend((i[1],i[-1]) for i in d['items'] if i[0]=='c' and not fill)
    eps = .055*ppf
    for x0,y0,x1,y1,tag,*_ in page.get_text('words'):
        e = nominal.get(tag)
        if not e:
            continue
        hits = set()
        for axis in (0,1):
            def edges(r):
                return (r.x0,r.x1,r.y0,r.y1) if axis==0 else (r.y0,r.y1,r.x0,r.x1)
            u,v = ((x0+x1)/2,(y0+y1)/2) if axis==0 else ((y0+y1)/2,(x0+x1)/2)
            near = [(x,y,s,t) for x,y,s,t in map(edges,caps) if .25*ppf<=t-s<=.95*ppf
                    and abs(v-(s+t)/2)<ppf and x<u+5*ppf and y>u-5*ppf]
            for lo,hi,s,t in map(edges,knocks):
                if not lo<u<hi or not -.03 <= (hi-lo)/ppf-e['width'] <= .25 or abs(v-(s+t)/2)>ppf:
                    continue
                for _,end,c,d in near:
                    if abs(end-lo)>eps or abs(c-s)>eps or abs(d-t)>eps:
                        continue
                    if not any(abs(start-hi)<eps and abs(k-c)<eps and abs(l-d)<eps for start,_,k,l in near):
                        continue
                    if not any(min(abs(p[axis]-lo),abs(p[axis]-hi))<.13*ppf
                               and min(abs(p[1-axis]-c),abs(p[1-axis]-d))<.10*ppf
                               and .85*e['width']*ppf<abs(q[1-axis]-p[1-axis])<1.10*e['width']*ppf
                               and min(abs(q[axis]-lo),abs(q[axis]-hi))<.22*ppf
                               and abs(q[axis]-p[axis])>.8*(hi-lo)
                               for a,b in arcs for p,q in ((a,b),(b,a))):
                        continue
                    hits.add((axis,*(round(x,3) for x in (lo,hi,c,d))))
        if len(hits)==1:
            yield hits.pop(),dict(e,style='swing',src=e['src']+';painted-swing')


def tagged_portals(page, H, V, ppf, schedule):
    """A numbered schedule row must match both structural jambs and returns."""
    eps = .035 * ppf
    words = page.get_text('words')
    curves = [it[1:] for d in page.get_drawings() for it in d['items'] if it[0]=='c'] if any(e.get('style') in ('partial-swing','frsc','double-swing') for e in schedule) else []

    def double_swing(axis, lo, hi, a, b):
        radius = (hi-lo)/2
        middle = (hi+lo)/2
        tol = .07*ppf
        for edge in (a,b):
            for side in (-1,1):
                def has_leaf(jamb):
                    return any(abs(start[axis]-jamb) <= tol and abs(start[1-axis]-edge-side*radius) <= tol
                               and abs(end[axis]-middle) <= tol
                               and abs(end[1-axis]-edge) <= tol
                               for first,_,__,last in curves for start,end in ((first,last),(last,first)))
                if has_leaf(lo) and has_leaf(hi):
                    return True
        return False
    # Sub-threshold face returns are only evidence at a scheduled jamb
    # when they actually terminate on a perpendicular structural stroke.
    short = {'h': [], 'v': []}
    paint = []
    if any(e.get('schedule_layout') == 'height-width' for e in schedule):
        for path in page.get_drawings():
            fill = path.get('fill')
            if fill and .1 < fill[0] < .85 and max(fill)-min(fill)<.01:
                paint.extend(item[1] for item in path['items'] if item[0]=='re')
            ink = path.get('width') or 0
            if ink < .7 or path.get('dashes') not in (None, '', '[] 0'):
                continue
            for kind, *pts in path['items']:
                if kind != 'l':
                    continue
                for orientation, axis in (('h', 0), ('v', 1)):
                    p, q = pts
                    lo, hi = sorted((p[axis], q[axis]))
                    if abs(p[1-axis]-q[1-axis]) < eps and .12*ppf <= hi-lo < .24*ppf:
                        short[orientation].append((p[1-axis],lo,hi))
    for entry in schedule:
        style = entry.get('style')
        column_swing = entry.get('schedule_layout') == 'height-width' and style in (None, 'glass-swing')
        max_jamb = 1.25 if style == 'glass-swing' else .95
        if style == 'pocket' or style == 'bypass' and 'anchor' not in entry:
            continue  # sliding leaf evidence belongs to the pocket/bypass detector
        anchors = [entry['anchor']] if 'anchor' in entry else [((x0+x1)/2,(y0+y1)/2)
                        for x0,y0,x1,y1,tag,*_ in words if tag==entry['tag']]
        for x,y in anchors:
            matches = set()
            for axis,jambs,faces in ((0,V,H),(1,H,V)):
                u,v = (x,y) if axis==0 else (y,x)
                pairs = {(round(c,3),round(a,3),round(b,3)) for c,a,b,ink in jambs
                         if (ink>=.7 or style in ('bypass','slider')) and .25*ppf <= b-a <= max_jamb*ppf
                         and abs((a+b)/2-v)<(2 if column_swing or style=='double-swing' else 1.75 if style=='frsc' else .8)*ppf
                         and abs(c-u)<(entry['width']+.3)*ppf}
                for l,a,b in pairs:
                    for r,c,d in pairs:
                        width_delta = (r-l)/ppf-entry['width']
                        low, high = {'partial-swing': (-.23,.08), 'frsc': (0,.20),
                                     'bypass': (-.08,.24), 'slider': (-.08,.24)}.get(style, (-.08,.08))
                        if not l-eps <= u <= r+eps or not low <= width_delta <= high or max(abs(a-c),abs(b-d))>eps:
                            continue
                        if style in ('partial-swing','frsc') and not any(
                                abs(pt[axis]-j)<(.10 if style=='frsc' else .04)*ppf
                                and min(abs(pt[1-axis]-side) for side in (a,b))<(.09 if style=='frsc' else .05)*ppf
                                and .15*ppf < abs(other[1-axis]-pt[1-axis]) < (.8 if style=='frsc' else .65)*(r-l)
                                and l-eps<=other[axis]<=r+eps
                                for first,_,__,last in curves for pt,other in ((first,last),(last,first)) for j in (l,r)):
                            continue
                        if style=='double-swing' and not double_swing(axis,l,r,(a+c)/2,(b+d)/2):
                            continue
                        points = ((l,(a+b)/2),(r,(a+b)/2))
                        painted = column_swing and any(
                            all((pt if axis == 0 else pt[::-1]) in rect for pt in points)
                            and (rect.height if axis == 0 else rect.width) >= .65*(b-a)
                            for rect in paint)
                        def continues(at, sign):
                            returns = [any(ink>=.7 and abs(n-side)<eps and lo-eps<=at<=hi+eps
                                           and (at-lo if sign<0 else hi-at)>=.20*ppf
                                           and (hi if sign<0 else lo) * sign >= at * sign - eps
                                           for n,lo,hi,ink in faces) for side in (a,b)]
                            if entry.get('schedule_layout') == 'height-width':
                                for i, side in enumerate((a,b)):
                                    returns[i] |= any(
                                        abs(n-side)<eps and abs(start-at)<eps
                                        and any(ink>=.7 and abs(k-end)<eps and
                                                (abs(m-side)<eps or abs(z-side)<eps)
                                                and z-m>=.5*ppf for k,m,z,ink in jambs)
                                        for n,lo,hi in short['h' if axis==0 else 'v']
                                        for start,end in [(hi,lo) if sign<0 else (lo,hi)])
                            if painted and not all(returns):
                                # A paint-backed stub can end at a corner rather than a T.
                                # Require both drawn faces, even if one is below intake.
                                returns = [have or any(abs(n-side)<eps and abs(start-at)<eps
                                                        for n,lo,hi in short['h' if axis==0 else 'v']
                                                        for start in [hi if sign<0 else lo])
                                           for have,side in zip(returns,(a,b))]
                            # At a T junction the inner face can turn into the
                            # perpendicular partition rather than continue.
                            return any(returns) if style in ('partial-swing', 'glass-swing') else all(returns)
                        if continues(l,-1) and continues(r,1):
                            # A text mark farther from the wall is only a lead.
                            # For an offset mark require matching painted wall ink
                            # behind BOTH independently measured structural jambs.
                            if not column_swing or abs((a+b)/2-v) < .8*ppf or painted:
                                matches.add((axis,l,r,a,b))
            # Coincident finish and frame variants must not choose a different gap.
            if len(matches)==1:
                yield next(iter(matches)), entry


def audit_door_marks(page, ppf, schedule, walls, openings):
    """One row per printed mark; report no cut where attribution is ambiguous."""
    rows = {d['tag']: d for d in schedule}
    if not rows:
        return []
    hosts = {w['id']: w for w in walls}
    # Distinguish numeric door bubbles from bare keynote / drawing numbers.
    bubbles = [p['rect'] for p in page.get_drawings()
               if .45*ppf <= p['rect'].width <= 1.25*ppf
               and .45*ppf <= p['rect'].height <= 1.25*ppf
               and (p.get('closePath') or len(p['items']) >= 4)
               and all(i[0] in ('l','c','re','qu') for i in p['items'])] if any(
                   tag[0].isdigit() for tag in rows) else []
    audit = []
    for x0,y0,x1,y1,text,*_ in page.get_text('words'):
        row = rows.get(text.upper())
        center = ((x0+x1)/2, (y0+y1)/2)
        if not row or (text[0].isdigit() and not any(center in b for b in bubbles)):
            continue
        x,y = center[0]/ppf, -center[1]/ppf
        matches = []
        # A recognized tag is not a cut. Require the cited row and a unique
        # retained aperture whose measured span projects under the tag.
        for op in openings:
            if f"tag-{row['tag']}+jambs;{row['src']}" not in op['src']:
                continue
            w = hosts[op['wall']]
            line = LineString([w['a'],w['b']])
            pt = Point(x,y)
            ax = 0 if abs(w['a'][0]-w['b'][0]) > abs(w['a'][1]-w['b'][1]) else 1
            direction = 1 if w['b'][ax] > w['a'][ax] else -1
            station = ((x,y)[ax]-w['a'][ax])*direction
            if (op['at']-.08 <= station <= op['at']+op['width']+.08
                    and line.distance(pt) <= 3 and abs(op['width']-row['width']) <= .25):
                matches.append(op['id'])
        audit.append(dict(tag=row['tag'], anchor_pt=[round(x*ppf,3),round(-y*ppf,3)],
                          schedule=row['src'], width_ft=row['width'], head_ft=row['head'],
                          style=row.get('style', row.get('kind', 'door')),
                          opening=matches[0] if len(matches)==1 else None,
                          status='modeled' if len(matches)==1 else 'ambiguous' if matches else 'unresolved'))
    return audit


def parse_sheet(page, pno, ppf, level, garage_bays, *, unit=None):
    t0 = time.time()
    # Keep the legacy shell/portal evidence independent of annotation removal.
    # A dimension chain can artificially close an otherwise incomplete shell;
    # removing it upstream can cause extraction to discard an entire wing.
    H, V, FILLW, ARCS = segments(page, ppf, keep_annotations=True)
    from permit_stairs import dashed_nosings, diagonal_strokes, stair_breaks, terminal_markers
    TREAD = tread_lines(H, V, ppf)  # candidate evidence, independent of the wall pass
    stair_ink = dict(runs=TREAD['_runs'], axes={'v': (V,H), 'h': (H,V)},
                     dashed=dashed_nosings(page,ppf) if TREAD['_runs'] else {},
                     breaks=stair_breaks(page,TREAD['_runs'],ppf) if TREAD['_runs'] else [],
                     diagonals=diagonal_strokes(page,ppf),
                     up=terminal_markers(page, 'UP'), down=terminal_markers(page, 'DN|DOWN'),
                     riser_notes=[''.join(pair) for pair in
                                  re.findall(r'\b(\d)\s*(\d)\s+eq\s+r\b', page.get_text(), re.I)])
    wall_treads = legacy_wall_treads(H,V,ppf)
    H = [l for l in H if ('h',) + l[:3] not in wall_treads]
    V = [l for l in V if ('v',) + l[:3] not in wall_treads]
    walls = []  # (orient, c, lo, hi, t, src)
    for o, L in (('h', H), ('v', V)):
        for c, lo, hi, t in pair_walls(L, ppf, o): walls.append([o, c, lo, hi, t, 'pairs'])
    fl = []
    for r in FILLW:
        if r.width >= r.height: fl.append(('h', (r.y0 + r.y1) / 2, r.x0, r.x1, r.height))
        else: fl.append(('v', (r.x0 + r.x1) / 2, r.y0, r.y1, r.width))
    for o in 'hv':
        for m in merge_rects([f[1:] for f in fl if f[0] == o], ppf): walls.append([o, m[0], m[1], m[2], m[3], 'fill'])
    # merge pair+fill duplicates
    for o in 'hv':
        ws = [w for w in walls if w[0] == o]; keep = []
        for w in sorted(ws, key=lambda w: -(w[3] - w[2])):
            for k in keep:
                if abs(k[1] - w[1]) < 0.3 * ppf and w[2] >= k[2] - 0.3 * ppf and w[3] <= k[3] + 0.3 * ppf: break
            else: keep.append(w)
        walls = [w for w in walls if w[0] != o] + keep
    if not walls: return None
    garage_heads = {}
    for o,c,a,b,t,src,head in garage_portals(page,H,V,ppf,[d for d in garage_bays or () if d.get('kind','garage')=='garage']):
        # A scheduled garage bay joins its wall cluster, but cannot cut a
        # continuous wall inferred from unrelated parallel strokes.
        if any(w[0]==o and abs(w[1]-c)<(w[4]+t)/2 and min(w[3],b)-max(w[2],a)>.15*ppf for w in walls):
            continue
        walls.append([o,c,a,b,t,src]); garage_heads[src]=head
    # coordinates -> feet (y flipped). origin applied later
    def P(x, y): return (x / ppf, -y / ppf)
    W = []
    for i, w in enumerate(walls):
        o, c, lo, hi, t, k = w
        a, b = (P(lo, c), P(hi, c)) if o == 'h' else (P(c, lo), P(c, hi))
        W.append(dict(id=f"w{level}_{i}", a=list(a), b=list(b), t=round(t / ppf, 3), exterior=False, src=f"pdf:p{pno + 1}:{k}"))
    # door leaf: a short wall-like pair lying wholly inside a door swing's box is the door panel, not a wall
    leafbox = []
    measured_swings = [(r, swing_jambs(r, H, V, ppf) or
                        (swing_jambs(r, H, V, ppf, finish_offset=True) if unit is not None else None))
                       for r in ARCS]
    measured_swings = [(r, match) for r, match in measured_swings
                       if match is not None or max(r.width, r.height) <= SWING_LEGACY_MAX_FT * ppf]
    for r, _ in measured_swings:
        R_ = max(r.width, r.height) / ppf
        a0, b0 = P(r.x0, r.y0); a1, b1 = P(r.x1, r.y1)
        leafbox.append((box(min(a0, a1), min(b0, b1), max(a0, a1), max(b0, b1)).buffer(0.2), R_))
    def is_leaf(w):
        L_ = math.dist(w['a'], w['b'])
        # leaf is hinged at a corner of the swing box and about one radius long
        return any(bx.contains(Point(w['a'])) and bx.contains(Point(w['b'])) and 0.85 * R_ <= L_ <= 1.1 * R_ and w['t'] <= 0.4
                   and min(Point(q).distance(Point(c)) for q in (w['a'], w['b']) for c in bx.envelope.exterior.coords) < 0.45 for bx, R_ in leafbox)
    W = [w for w in W if not is_leaf(w)] or W
    # openings
    ops = []
    def locate(px, py):
        best = None
        for w in W:
            ls = LineString([w['a'], w['b']]); d = ls.distance(Point(px, py))
            if d < 2.5 and (best is None or d < best[0]): best = (d, w, ls.project(Point(px, py)))
        return best
    for r, measured in measured_swings:
        cx, cy = P((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
        # The arc's projection must span the jambs, not start at its center.
        # A split wall gets a short portal carrier, leaving its real wall runs intact.
        if measured is not None:
            axis, lo, hi, side1, side2 = measured
            c = (side1 + side2) / 2
            a, b = (P(lo,c), P(hi,c)) if axis == 0 else (P(c,lo), P(c,hi))
            src = f'pdf:p{pno+1}:swing+jambs'
            if any(w['src'] == src and math.dist(w['a'],a) < .08 and math.dist(w['b'],b) < .08 for w in W):
                continue
            # Keep the drawn wall returns, but do not leave a competing wall
            # pair through the same evidenced aperture.
            station = a[1-axis]
            low, high = sorted((a[axis],b[axis]))
            clipped = []
            for w in W:
                if (abs(w['a'][1-axis]-w['b'][1-axis])>.001 or
                        # Preserve face contact through the .001-ft thickness quantization.
                        abs(w['a'][1-axis]-station) > (w['t']+(side2-side1)/ppf)/2 + .0005 or
                        any(o['wall']==w['id'] for o in ops)):
                    clipped.append(w)
                    continue
                first,last=sorted((w['a'][axis],w['b'][axis]))
                if min(high,last)-max(low,first)<.025:
                    clipped.append(w)
                    continue
                for j,(start,end) in enumerate(((first,min(low,last)),(max(high,first),last))):
                    if end-start<.025: continue
                    u,v=w['a'].copy(),w['b'].copy()
                    u[axis],v[axis]=(start,end) if w['a'][axis]<w['b'][axis] else (end,start)
                    clipped.append(dict(w,id=f"{w['id']}.j{len(ops)}.{j}",a=u,b=v))
            W = clipped
            w = dict(id=f'portal{level}_{len(ops)}',a=list(a),b=list(b),t=(side2-side1)/ppf,exterior=False,src=src)
            W.append(w)
            for j, (start, end) in enumerate(swing_returns(lo, hi, side1, side2, H if axis == 0 else V, ppf)):
                u, v = (P(start,c), P(end,c)) if axis == 0 else (P(c,start), P(c,end))
                segment = LineString([u, v])
                if any(segment.difference(LineString([q['a'], q['b']]).buffer(.09)).length < .025 for q in clipped if q is not w):
                    continue
                W.append(dict(w, id=f"{w['id']}.return{j}", a=list(u), b=list(v),
                              src=f'pdf:p{pno+1}:swing-return'))
            side = (b[0]-a[0])*(cy-a[1])-(b[1]-a[1])*(cx-a[0])
            ops.append(dict(wall=w['id'],kind='door',at=0,width=round(math.dist(a,b),4),hinge=None,
                            swing='left' if side>0 else 'right',sill=0,head=6.67,src=src))
            continue
        candidates = []
        for axis in (0, 1):
            low, high = sorted((P(r.x0, r.y0)[axis], P(r.x1, r.y1)[axis]))
            normal = 1 - axis
            edges = (P(r.x0, r.y0)[normal], P(r.x1, r.y1)[normal])
            aligned = [w for w in W if abs(w['a'][normal]-w['b'][normal]) < .001]
            for w in aligned:
                station = w['a'][normal]
                err = min(abs(station-e) for e in edges)
                if err > w['t']/2 + .15: continue
                a, b = sorted((w['a'][axis], w['b'][axis]))
                if abs(b-low) <= .18:
                    for right in aligned:
                        if abs(station-right['a'][normal]) > .15 or abs(w['t']-right['t']) > .15: continue
                        if abs(min(right['a'][axis], right['b'][axis])-high) <= .18:
                            candidates.append((err, axis, b, min(right['a'][axis], right['b'][axis]), w, right))
                if a <= low + .03 and b >= high - .03:
                    candidates.append((err+.3, axis, max(low,a), min(high,b), w, None))
        candidates.sort(key=lambda row: row[0])
        if not candidates: continue
        # PDFs often draw finish and framing edges over the same jamb. Treat
        # duplicate fits as one aperture, but do not resolve competing axes.
        best = candidates[0]
        def same_aperture(row):
            _, axis, low, high, w, _ = row
            return (axis == best[1] and abs(low-best[2])<.15 and abs(high-best[3])<.15 and
                    abs(w['a'][1-axis]-best[4]['a'][1-axis])<.15)
        if any(row[0]-best[0]<.05 and not same_aperture(row) for row in candidates[1:]): continue
        _, axis, low, high, w, right = candidates[0]
        if high-low < 1.5: continue
        if right is not None:
            def jamb(u):
                q = w['a'].copy(); q[axis] = u; return q
            w = dict(w, id=f"portal{level}_{len(ops)}", a=jamb(low), b=jamb(high),
                     src=f"pdf:p{pno + 1}:arc+jambs")
            W.append(w)
        # Vertical PDF vectors run toward negative plan y.
        at = low-w['a'][axis] if w['b'][axis]>w['a'][axis] else w['a'][axis]-high
        side = (w['b'][0]-w['a'][0])*(cy-w['a'][1])-(w['b'][1]-w['a'][1])*(cx-w['a'][0])
        if any(x['wall']==w['id'] and abs(x['at']-at)<.1 for x in ops): continue
        ops.append(dict(wall=w['id'], kind='door', at=round(at, 4), width=round(high-low, 4), hinge=None,
                        swing='left' if side>0 else 'right', sill=None, head=6.67, src=f"pdf:p{pno + 1}:arc"))
    schedule = [d for d in (garage_bays or ()) if d.get('kind')=='door']+callout_doors(page)
    tagged = list(tagged_portals(page, H, V, ppf, schedule))
    tagged.extend((gap, dict(tag='double-swing', head=None,
                             src=f'pdf:p{pno+1}:opposed-faceted-swings'))
                  for gap in getattr(page, 'measured_double_swings', ()))
    if getattr(page, 'slash_door_legend', False):
        from witnessed_stack import recessed_pocket_portals, slash_plan_portals
        tagged.extend(slash_plan_portals(page, H, V, ppf))
        tagged.extend(recessed_pocket_portals(page, ppf))
    if schedule:
        tagged.extend(pocket_portals(page, ppf, schedule))
        tagged.extend(split_pocket_portals(page, ppf, schedule))
        if level == 0:
            tagged.extend(painted_swing_portals(page, ppf, schedule))
    if not ops and (not tagged or all(entry.get('schedule_layout') == 'height-width' for _, entry in tagged)) and re.search(r'\bDIMENSIONS? PLAN\b', page.get_text(), re.I):
        # Dimension-only plans sometimes omit swing symbols. Use actual
        # breaks in the structural pen, never a nearest-wall inference.
        known = [gap for gap, _ in tagged]
        tagged.extend(((axis, *gap), dict(tag='structural-gap', head=None, src=f'pdf:p{pno+1}:wall-returns'))
                      for axis,faces,jambs in ((0,H,V),(1,V,H)) for gap in structural_gaps(faces,jambs,ppf)
                      if not any(axis == other and max(abs(a-b) for a,b in zip(gap, old)) < .002*ppf
                                 for other, *old in known))
    bypass_room_barriers = {}
    for (axis, lo, hi, side1, side2), entry in tagged:
        painted_bypass = 'bypass-knockout' in entry['src']
        c = (side1+side2)/2
        a,b = (P(lo,c), P(hi,c)) if axis==0 else (P(c,lo),P(c,hi))
        low,high = sorted((a[axis],b[axis]))
        station = a[1-axis]
        thickness = (side2-side1)/ppf
        if 'painted-swing' in entry['src'] and any(
                o['wall']==w['id'] and o['kind'] in ('door','opening')
                and abs(w['a'][1-axis]-w['b'][1-axis])<.001
                and abs(w['a'][1-axis]-station)<.16
                and min(high, span[1])-max(low, span[0]) > .75*(high-low)
                for w in W for o in ops
                for start in [w['a'][axis] + math.copysign(o['at'], w['b'][axis]-w['a'][axis])]
                for span in [sorted((start, start + math.copysign(o['width'], w['b'][axis]-w['a'][axis])))]):
            continue  # a finish-band variant must not split an already open route
        if any(o['wall']==w['id'] and o['kind']=='door'
               and abs(w['a'][1-axis]-w['b'][1-axis])<.001
               and abs(w['a'][1-axis]-station)<.16
               and abs(min(w['a'][axis],w['b'][axis])+o['at']-low)<.18
               and abs(o['width']-(high-low))<.18 for w in W for o in ops):
            continue
        updated = []
        superseded = []
        for w in W:
            first,last = sorted((w['a'][axis],w['b'][axis]))
            if (abs(w['a'][1-axis]-w['b'][1-axis])>.001 or
                    abs(w['a'][1-axis]-station)>(w['t']+thickness)/2 or
                    min(last,high)-max(first,low)<.025 or any(o['wall']==w['id'] for o in ops)):
                updated.append(w)
                continue
            superseded.append(w)
            for j,(start,end) in enumerate(((first,min(low,last)),(max(high,first),last))):
                if end-start>=.025:
                    u,v=w['a'].copy(),w['b'].copy()
                    u[axis],v[axis]=(start,end) if w['a'][axis]<w['b'][axis] else (end,start)
                    updated.append(dict(w,id=f"{w['id']}.tag{len(ops)}.{j}",a=u,b=v))
        # A painted knockout changes the rendered aperture, not the measured
        # partition used to delineate rooms. Keep that separator out of the
        # render/collision wall list. Do not move the bedroom edge to the
        # shorter, offset caps drawn around the sliding leaves.
        if painted_bypass and superseded:
            bypass_room_barriers[f'tag{level}_{len(ops)}'] = superseded
        W = updated
        style = entry.get('style')
        src = f"pdf:p{pno+1}:tag-{entry['tag']}+jambs;{entry['src']}" + (f';{style}' if style else '')
        w = dict(id=f'tag{level}_{len(ops)}',a=list(a),b=list(b),t=thickness,exterior=False,src=src)
        W.append(w)
        for j,(start,end) in enumerate(swing_returns(lo,hi,side1,side2,H if axis==0 else V,ppf)):
            u,v = (P(start,c), P(end,c)) if axis==0 else (P(c,start), P(c,end))
            line = LineString([u,v])
            if not any(line.difference(LineString([z['a'],z['b']]).buffer(.09)).length<.025 for z in updated if z is not w):
                W.append(dict(w,id=f"{w['id']}.return{j}",a=list(u),b=list(v)))
        ops.append(dict(wall=w['id'],kind='opening',at=0,width=round(high-low,4),sill=0,head=entry['head'],src=src,
                        **({'door_style': style} if style else {})))
    # A dimensioned arch note identifies an opening only when two cross-wall
    # jamb strokes of the same span and orientation agree with the note.
    for b in page.get_text('blocks'):
        note = re.search(r'\b([2-9])([0-9])([6-9])([0-9])\s+ARCH\s+SRO\b', ' '.join(b[4].split()), re.I)
        if not note or int(note[2]) > 11 or int(note[4]) > 11:
            continue
        width, head = int(note[1])+int(note[2])/12, int(note[3])+int(note[4])/12
        cx,cy = (b[0]+b[2])/2,(b[1]+b[3])/2
        matches = []
        for axis, jlines in ((0,V),(1,H)):
            u,v = (cx,cy) if axis==0 else (cy,cx)
            jambs = {(round(c,2),round(lo,2),round(hi,2)) for c,lo,hi,ink in jlines
                     if ink>0 and .25*ppf <= hi-lo <= .95*ppf and abs(c-u)<= (width/2+1)*ppf
                     and abs((lo+hi)/2-v)<=2*ppf}
            for a,lo,hi in jambs:
                for z,l,h in jambs:
                    if abs(z-a-width*ppf)<.08*ppf and abs(l-lo)<.08*ppf and abs(h-hi)<.08*ppf and a<=u<=z:
                        matches.append((abs((lo+hi)/2-v),axis,a,z,lo,hi))
        matches.sort()
        if not matches or (len(matches)>1 and matches[1][0]-matches[0][0] < .08*ppf):
            continue
        _,axis,a,z,lo,hi = matches[0]
        station = (lo+hi)/2
        pa,pb = (P(a,station),P(z,station)) if axis==0 else (P(station,a),P(station,z))
        src=f'pdf:p{pno+1}:arch-note+jambs'
        w=dict(id=f'arch{level}_{len(ops)}',a=list(pa),b=list(pb),t=(hi-lo)/ppf,exterior=False,src=src)
        # Do not add an arch over a continuous parsed wall: that case needs
        # reconciliation, not an additional overlay or a second wall cut.
        opening_line=LineString([pa,pb])
        if any(abs(q['a'][1-axis]-q['b'][1-axis])<.001 and
               opening_line.buffer(.10,cap_style=2).intersection(LineString([q['a'],q['b']])).length>.15 for q in W):
            continue
        W.append(w)
        ops.append(dict(wall=w['id'],kind='opening',at=0,width=round(math.dist(pa,pb),4),sill=0,head=head,
                        head_shape='arch',profile_status='unmeasured',src=src))
    for i, w in enumerate(walls):
        if w[5] not in garage_heads:
            continue
        carrier = next((q for q in W if q['id']==f'w{level}_{i}'), None)
        if carrier is None:
            continue
        carrier['exterior'] = True
        ops.append(dict(wall=carrier['id'],kind='garage',at=0,width=round(math.dist(carrier['a'],carrier['b']),4),
                        sill=0,head=garage_heads[w[5]],src=carrier['src']))
    # Join recognized openings before selecting the floor shell. Otherwise
    # the doorway that closes an exterior loop may never participate in it.
    polys = [LineString([w['a'], w['b']]).buffer(w['t']/2, cap_style='square') for w in W]
    clusters = unary_union([p.buffer(1.2) for p in polys])
    label_points = [Point(P((b[0]+b[2])/2,(b[1]+b[3])/2))
                    for b in page.get_text('blocks') if unit is not None
                    and any(classify_room(s.strip()) for s in b[4].splitlines())]
    def cluster_score(component):
        perimeter = Polygon(component.exterior)
        support = sum(perimeter.covers(p) for p in label_points)
        length = sum(math.dist(w['a'], w['b']) for w, p in zip(W, polys) if component.covers(p.centroid))
        return (support if support >= 2 else 0, length)
    best = max(getattr(clusters, 'geoms', [clusters]), key=cluster_score)
    all_walls, all_ops = W, ops
    members = [(w, p) for w, p in zip(W, polys) if best.covers(p.centroid)]
    W = [w for w, _ in members]
    kept = {w['id'] for w in W}
    ops = [o for o in ops if o['wall'] in kept]
    solids = unary_union([p for _, p in members])
    def shell(radius):
        closed = solids.buffer(radius).buffer(-radius)
        return Polygon(max(getattr(closed, 'geoms', [closed]), key=lambda g: g.area).exterior)
    outline = shell(1.7)
    # A recognized bay on the dominant component is strong evidence that the
    # shell has leaked if the inside at the bay is missing. Retry only the
    # envelope mask (not wall solids or door cuts), with a bounded tolerance.
    garage_walls = [w for w in W if w['exterior']]
    shell_provisional = False
    if garage_walls:
        garage_points = [Point(P((x0+x1)/2, (y0+y1)/2)) for x0,y0,x1,y1,text,*_ in page.get_text('words')
                         if text.upper() == 'GARAGE']
        if len(garage_points) == 1 and not outline.covers(garage_points[0]):
            candidate = shell(2.4)
            if (candidate.covers(garage_points[0]) and candidate.intersection(outline).area >= .95*outline.area
                    and any(candidate.exterior.distance(LineString([w['a'], w['b']]).centroid) < w['t']+.3
                            for w in garage_walls)):
                outline = candidate
                shell_provisional = True
    if unit is not None:
        # A dedicated unit viewport can have fragmented exterior wall runs.
        # Recover a mask only (never a wall or doorway) if it encloses more
        # actual room labels and preserves the supported part of the old mask.
        def support(poly):
            return {i for i,p in enumerate(label_points) if poly.covers(p)}
        original = support(outline)
        if len(original) < 5:
            best_retry = None
            for radius in (2.4, 3.5, 4.5, 5.5):
                groups = unary_union([p.buffer(radius) for p in polys])
                for group in getattr(groups,'geoms',[groups]):
                    subset = [(w,p) for w,p in zip(all_walls,polys) if group.covers(p.centroid)]
                    closed = unary_union([p for _,p in subset]).buffer(radius).buffer(-radius)
                    if closed.is_empty:
                        continue
                    candidate = Polygon(max(getattr(closed,'geoms',[closed]),key=lambda g:g.area).exterior)
                    labels = support(candidate)
                    if len(labels) < max(4,len(original)+2) or not original <= labels:
                        continue
                    key = (len(labels),-radius)
                    if best_retry is None or key > best_retry[0]:
                        best_retry = (key,candidate,subset)
            if best_retry:
                _,outline,members = best_retry
                W = [w for w,_ in members]
                kept = {w['id'] for w in W}
                ops = [o for o in all_ops if o['wall'] in kept]
                shell_provisional = True
    outline = outline.simplify(0.05)
    for w in W:
        line = LineString([w['a'], w['b']])
        w['exterior'] |= line.centroid.distance(outline.exterior) < w['t']+.3
    # text
    words = list(plan_room_lines(page))
    room_names = {t.casefold() for t, _, _ in words if classify_room(t)}
    lab = []
    dims = []
    for txt, x, y in words:
        fx_, fy_ = P(x, y)
        # Explicit outdoor room labels may sit outside the conditioned shell.
        # Keep them as unmatched source evidence, never extend the floor to fit.
        reach = 12 if re.fullmatch(r'OUTDOOR LIVING|SCREENED PORCH|COVERED (?:PATIO|PORCH)', txt, re.I) else 3
        if Point(fx_, fy_).distance(outline) > reach: continue
        m = DIM_RE.search(txt)
        n = classify_room(txt) if not m else None
        if n: lab.append(dict(text=txt, name=n, at=[round(fx_, 2), round(fy_, 2)], src=f"pdf:p{pno + 1}:text"))
        # A bare WxH anywhere in a room polygon is not a room dimension:
        # opening sizes are printed on either side of their wall and can be
        # very large (e.g. a 12' x 8' glazed slider). Require a room claim.
        room_name = txt[:m.start()].strip(' :-\t') if m else ''
        if m and room_name.casefold() in room_names and not txt[m.end():].strip():
            g = m.groups()
            if any(g[i] and not int(g[i+1]) for i in (2,6)):
                continue
            f1 = int(g[0]) + int(g[1] or 0) / 12 + (int(g[2]) / int(g[3]) / 12 if g[2] else 0)
            f2 = int(g[4]) + int(g[5] or 0) / 12 + (int(g[6]) / int(g[7]) / 12 if g[6] else 0)
            dims.append(dict(text=txt, w=round(f1, 2), d=round(f2, 2), area=round(f1 * f2, 1), room_label=room_name, at=[round(fx_, 2), round(fy_, 2)], src=f"pdf:p{pno + 1}:text"))
    seen = set(); l2 = []
    for l in lab:
        k = (l['text'], round(l['at'][0]), round(l['at'][1]))
        if k not in seen: seen.add(k); l2.append(l)
    lab = l2
    arcs_at = [(o['wall'], o['at']) for o in ops]
    # window-ish: a 3rd centerline segment inside a wall; gaps between collinear walls
    for o, L in (('h', H), ('v', V)):
        for c, lo, hi, w_ in L:
            if not (1.8 * ppf <= hi - lo <= 8 * ppf): continue
            for wl in W:
                if wl['exterior'] is False and False: pass
            mid = (lo + hi) / 2
            cx, cy = P(mid, c) if o == 'h' else P(c, mid)
            bw = locate(cx, cy)
            if not bw: continue
            d, w, at = bw
            ax, ay = w['a']; bx, by = w['b']
            horiz = abs(ay - by) < 1e-6
            if horiz != (o == 'h'): continue
            if d < w['t'] * 0.2 and w['exterior'] and not any(a == w['id'] and abs(at - b) < 1.5 for a, b in arcs_at):
                if not any(x['wall'] == w['id'] and abs(x['at'] - at) < 1.0 for x in ops):
                    ops.append(dict(wall=w['id'], kind='window', at=round(at, 2), width=round((hi - lo) / ppf, 2), hinge=None, swing=None, sill=3.0, head=6.67,
                                    src=f"pdf:p{pno + 1}:glassline"))
    # Bind a gap to both ends of the actual interior wall, never to the
    # nearest segment (which can be perpendicular or end at the jamb).
    # Require a drawn crossing jamb at each end: not every gap is a portal.
    for axis, jambs in ((0,V),(1,H)):
        normal = 1-axis
        aligned = sorted((w for w in W if not w['exterior']
                          and abs(w['a'][normal]-w['b'][normal])<.001),
                         key=lambda w: min(w['a'][axis],w['b'][axis]))
        for left in aligned:
            n = left['a'][normal]
            low = max(left['a'][axis],left['b'][axis])
            t = left['t']
            for right in aligned:
                high = min(right['a'][axis],right['b'][axis])
                width = high-low
                if width>6: break
                if width<2 or abs(right['a'][normal]-n)>.10 or abs(right['t']-t)>.12: continue
                pts = [P(c,(lo+hi)/2) if axis==0 else P((lo+hi)/2,c)
                       for c,lo,hi,ink in jambs if ink>0 and abs((hi-lo)/ppf-t)<.15]
                if not all(any(abs(p[axis]-u)<.12 and abs(p[normal]-n)<.12 for p in pts)
                           for u in (low,high)): continue
                a, b = left['a'].copy(), left['a'].copy()
                a[axis], b[axis] = low, high
                span = LineString([a,b])
                if not outline.contains(span): continue
                inset = LineString([span.interpolate(.20),span.interpolate(width-.20)])
                if any(inset.distance(LineString([w['a'],w['b']])) < w['t']/2+.03
                       for w in W if w is not left and w is not right): continue
                src=f'pdf:p{pno + 1}:gap+jambs'
                carrier = dict(id=f'gap{level}_{len(ops)}',a=a,b=b,t=t,exterior=False,src=src)
                W.append(carrier)
                ops.append(dict(wall=carrier['id'],kind='opening',at=0,width=round(width,4),sill=0,head=None,src=src))
    for i, o in enumerate(ops): o['id'] = f"o{level}_{i}"
    bypass_room_barriers = {host: rows for host, rows in bypass_room_barriers.items() if host in kept}
    from permit_annotations import dimension_spans, annotation_pairs
    dimensions = dimension_spans(page, page.get_drawings(), ppf)
    annotations = annotation_pairs(H,V,dimensions,ppf,pair_walls)
    # Dedicated unit sheets can put a witnessed dimension parallel to a
    # light projection or casework edge. Keep the provisional envelope but
    # do not turn that mixed pair into a physical wall or floor separator.
    mixed = []
    if unit is not None:
        for axis, lines in (('h', H), ('v', V)):
            weak = [r for r in lines if 0 < r[3] <= .55]
            dim = [r for r in weak if (axis, *r) in dimensions]
            clean = pair_walls([r for r in lines if (axis, *r) not in dimensions], ppf, axis)
            for c,a,b,t in pair_walls(weak,ppf,axis):
                if not any(min(b,r[2])-max(a,r[1])>.9*ppf and
                           abs(abs(r[0]-c)-t/2)<.03*ppf for r in dim):
                    continue
                if not any(abs(z-c)<.08*ppf and abs(th-t)<.1*ppf and
                           min(b,y)-max(a,x)>.15*ppf for z,x,y,th in clean):
                    mixed.append((axis,c,a,b,t))
    hosts = {o['wall'] for o in ops}
    # Classify every dimension knockout, not just those near one kind of door.
    # Only discard a matching pair if independent ink does not reproduce it.
    from permit_annotations import dimension_masks
    rectangles = dimension_masks(page)
    masks = [(P(r.x0,r.y0),P(r.x1,r.y1)) for r in rectangles]
    clean_h,clean_v,_,_ = segments(page, ppf, keep_annotations=True, exclude_masks=rectangles) if masks else ([],[],[],[])
    clean_pairs = {axis: pair_walls(lines, ppf, axis) for axis,lines in (('h',clean_h),('v',clean_v))}
    rejected = []
    for w in W:
        if w['id'] in hosts or not w['src'].endswith(':pairs'):
            continue
        (x,y),(u,v) = w['a'],w['b']
        spec = ('h',-y*ppf,x*ppf,u*ppf) if y==v else ('v',x*ppf,-y*ppf,-v*ppf)
        o,c,a,b = spec
        if (any(abs(x-lo[0])<.02 and abs(u-hi[0])<.02 and abs(y-(lo[1]+hi[1])/2)<.02
                and y==v and abs(w['t']-abs(lo[1]-hi[1]))<.02 or
                abs(y-lo[1])<.02 and abs(v-hi[1])<.02 and abs(x-(lo[0]+hi[0])/2)<.02
                and x==u and abs(w['t']-abs(lo[0]-hi[0]))<.02 for lo,hi in masks)
                and not any(abs(c-z)<.1 and abs(w['t']*ppf-t)<.02*ppf and lo-.1<=a and b<=hi+.1
                            for z,lo,hi,t in clean_pairs[o])):
            rejected.append(w['id'])
            continue
        candidates = (annotations if not w['exterior'] else []) + mixed
        if any(o==axis and abs(c-center)<.1 and abs(w['t']*ppf-t)<.02*ppf
               and lo-.1<=a and b<=hi+.1 for axis,center,lo,hi,t in candidates):
            rejected.append(w['id'])
    W = [w for w in W if w['id'] not in rejected]
    if level == 0:
        from permit_garage_bays import plan_garage_bays
        for orient,c,a,b,t,src,head in plan_garage_bays(page,H,V,ppf,words):
            # The wall pass may have merged light panel/dimension ink into a
            # continuous carrier. Cut that carrier rather than overlaying it.
            ax = 0 if orient=='h' else 1
            pa,pb = (P(a,c),P(b,c)) if ax==0 else (P(c,a),P(c,b))
            hosts = [w for w in W if w['exterior'] and
                     max(abs(w[k][1-ax]-pa[1-ax]) for k in ('a','b')) < .04 and
                     min(w['a'][ax], w['b'][ax]) <= min(pa[ax],pb[ax])+.001 and
                     max(w['a'][ax], w['b'][ax]) >= max(pa[ax],pb[ax])-.001 and
                     abs(w['t']-t/ppf)<.04]
            if len(hosts)!=1:
                continue
            w, = hosts
            # Offset along the carrier, excluding small normal registration error.
            at = min(abs(w['a'][ax]-p[ax]) for p in (pa,pb))
            width = (b-a)/ppf
            if any(o['wall']==w['id'] and min(at+width,o['at']+o['width']) > max(at,o['at'])+.001 for o in ops):
                continue
            ops.append(dict(wall=w['id'],kind='garage',at=round(at,4),width=round(width,4),
                            sill=0,head=head,src=f'pdf:p{pno+1}:{src}'))
    rooms = rooms_with_bypass(outline, W, bypass_room_barriers, lab, dims, pno, level)
    up_markers = [(x,y) for txt,x,y in words if txt.upper() == 'UP']
    stairs = find_stairs(TREAD, ppf, P, pno, level, outline, up_markers)
    return dict(level=level, z=0.0, ceiling=9.0, outline=[[round(x, 3), round(y, 3)] for x, y in outline.exterior.coords[:-1]], walls=W, openings=ops,
                stair_candidates=[dict(axis=axis, stations_pt=run, src=f'pdf:p{pno+1}:tread-candidate')
                                  for axis, run in TREAD['_runs']],
                dimension_walls_rejected=rejected,
                door_mark_audit=audit_door_marks(page, ppf, garage_bays or (), W, ops),
                stairs=stairs, fixtures=[], rooms=rooms, labels=lab, dims_key=dims,
                outline_src=f"pdf:p{pno+1}:wall-envelope" + (":provisional-gap-closure" if shell_provisional else ""),
                _page=pno, _ppf=ppf, _stair_ink=stair_ink, _bypass_room_barriers=bypass_room_barriers,
                _secs=round(time.time() - t0, 1))


def open_porch_swings(floor):
    """Open a measured swing serving a labeled porch across a floor seam."""
    hosts = {w['id']: w for w in floor['walls']}
    rooms = [(r, Polygon(r['poly'],r.get('holes'))) for r in floor['rooms']]
    for o in floor['openings']:
        if (o['kind']!='door' or not o['src'].endswith(':swing+jambs') or
                o.get('floor_offset') or o.get('open_to')):
            continue
        w = hosts[o['wall']]
        n = math.dist(w['a'],w['b'])
        if not n:
            continue
        ux,uy = [(b-a)/n for a,b in zip(w['a'],w['b'])]
        at = o['at']+o['width']/2
        x,y = w['a'][0]+at*ux,w['a'][1]+at*uy
        sides = []
        for sign in (-1,1):
            q = Point(x-sign*uy*.85,y+sign*ux*.85)
            sides.append([r for r,p in rooms if p.covers(q)])
        is_porch = lambda r: any(re.search(r'\bPORCH\b',label,re.I) for label in r['labels'])
        if all(len(side)==1 for side in sides) and sides[0][0] is not sides[1][0] and sum(is_porch(s[0]) for s in sides)==1:
            # Keep the side the plan's arc occupies. Arc classification uses
            # plan-space cross products; the renderer's legacy signs invert it.
            o.update(open_to='PORCH', open_angle_deg=90,
                     swing='left' if o['swing']=='right' else 'right',
                     threshold_extension_ft=round(1.72-w['t'],4))


def rooms_with_bypass(outline, walls, bypass_barriers, labels, dims, page, level):
    if not bypass_barriers:
        return room_faces(outline, walls, labels, dims, page, level)
    active = {w['id'] for w in walls} & bypass_barriers.keys()
    original = [w for w in walls if w['id'].split('.return')[0] not in active] + [
        w for host in sorted(active) for w in bypass_barriers[host]]
    rooms = room_faces(outline, original, labels, dims, page, level)
    occupied = unary_union([Polygon(r['poly']) for r in rooms])
    hosts = [LineString([w['a'], w['b']]).buffer(w['t']/2+.2) for w in walls if w['id'] in active]
    for room in room_faces(outline, walls, labels, dims, page, level):
        face = Polygon(room['poly'])
        if room['labels'] or face.intersection(occupied).area > .01 or not any(face.intersects(h) for h in hosts):
            continue
        rooms.append(dict(room, id=f'r{level}_{len(rooms)}', boundary_status='painted bypass enclosure'))
        occupied = occupied.union(face)
    return rooms


def room_faces(outline,W,lab,dims,pno,level):
    # (d) rooms: polygonize wall faces; barriers = wall rects (ends squared) + door/opening spans; no blob closing
    # Portal carriers span exactly from jamb to jamb. For room inference the
    # entire carrier is a separator; for rendering the opening is cut out.
    # Do not extend inferred barriers into rooms to either side of an opening.
    barriers = [LineString([w['a'], w['b']]).buffer(w['t'] / 2, cap_style='square') for w in W]
    solids = unary_union(barriers)
    faces = outline.difference(solids.buffer(.12))
    fl_ = list(faces.geoms) if hasattr(faces, 'geoms') else [faces]
    private = {'bedroom','bath','powder','closet','laundry'}
    def labels_at(face):
        return [l for l in lab if face.covers(Point(l['at']))]
    def conflicts(labels):
        count = sum(l['name'] in private for l in labels)
        return count * (count - 1) // 2
    # Only repair leaks on a conflicted face. Closing joins nearby drawn
    # boundaries; it never draws a bisector or declares an unobserved door.
    # Keep each label and prefer the smallest repair that separates it.
    provisional = set()
    for face in list(fl_):
        if not isinstance(face, Polygon): continue
        before = labels_at(face)
        if not conflicts(before): continue
        best_score, best_pieces = conflicts(before), None
        for radius in (.30,.50,.75,1.0,1.25,1.50):
            repair = face.difference(solids.buffer(radius).buffer(.12-radius))
            pieces = [p for p in getattr(repair,'geoms',[repair]) if isinstance(p,Polygon) and p.area>=12]
            after = [labels_at(p) for p in pieces]
            score = sum(conflicts(ls) for ls in after)
            if sum(map(len,after))!=len(before) or score>=best_score: continue
            best_score, best_pieces = score, pieces
            if not score: break
        if best_pieces:
            fl_.remove(face)
            fl_.extend(best_pieces)
            provisional.update(p.wkb for p in best_pieces)
    rooms = []
    for f in sorted((g for g in fl_ if isinstance(g, Polygon)), key=lambda g: -g.area):
        ls = labels_at(f)
        repaired = f.wkb in provisional
        if f.area < 12 and not ls: continue
        simplified = f.simplify(0.05)
        if isinstance(simplified, Polygon) and all(simplified.covers(Point(l['at'])) for l in ls):
            f = simplified
        ds = [d for d in dims if f.contains(Point(d['at'])) and
              sum(l['text'].casefold() == d['room_label'].casefold() for l in ls) == 1]
        pri = ['kitchen', 'bedroom', 'bath', 'powder', 'closet', 'laundry', 'living', 'hall', 'stair', 'carport', 'other']
        nm = sorted((l['name'] for l in ls), key=pri.index)[0] if ls else 'other'
        rooms.append(dict(name=nm, labels=[l['text'] for l in ls], dims=[d['text'] for d in ds], area_sf=round(f.area, 1),
                          key_area_sf=ds[0]['area'] if len(ds)==1 and len(ls)==1 else None, poly=[[round(x, 3), round(y, 3)] for x, y in f.exterior.coords[:-1]],
                          src=f"pdf:p{pno + 1}:face" + (":label" if ls else "")))
        if repaired:
            rooms[-1]['boundary_status'] = 'provisional: discontinuous wall ink; verify access against jambs'
    for i, r in enumerate(rooms): r['id'] = f"r{level}_{i}"
    return rooms

def shift_floor(fl, dx, dy):
    def S(p): return [round(p[0] + dx, 3), round(p[1] + dy, 3)]
    fl['outline'] = [S(p) for p in fl['outline']]
    for w in fl['walls'] + [w for rows in fl.get('_bypass_room_barriers', {}).values() for w in rows]:
        w['a'] = S(w['a']); w['b'] = S(w['b'])
    for r in fl['rooms']:
        r['poly'] = [S(p) for p in r['poly']]
        if r.get('holes'):
            r['holes'] = [[S(p) for p in ring] for ring in r['holes']]
    for l in fl['labels']: l['at'] = S(l['at'])
    for d in fl['dims_key']: d['at'] = S(d['at'])
    for st in [*fl['stairs'], *fl.get('local_steps', [])]:
        st['poly'] = [S(p) for p in st['poly']]
        if support := st.get('exterior_support'):
            support['poly'] = [S(p) for p in support['poly']]

def overlay(doc, fl, path, ppf, org):
    page = doc[fl['_page']]
    sh = doc.new_page(width=page.rect.width, height=page.rect.height)
    sh.show_pdf_page(sh.rect, doc, fl['_page'])
    def Q(p): return pymupdf.Point((p[0] - org[0]) * ppf, -(p[1] - org[1]) * ppf)
    cols = {'bedroom': (.2, .4, 1), 'bath': (0, .7, .7), 'kitchen': (1, .6, 0), 'living': (0, .7, 0), 'closet': (.6, .3, .8), 'carport': (.5, .5, .5), 'hall': (.8, .8, 0), 'laundry': (.9, .3, .6), 'powder': (0, .5, 1)}
    for r in fl['rooms']:
        pts = [Q(p) for p in r['poly']]
        sh.draw_polyline(pts + [pts[0]], color=cols.get(r['name'], (.8, .2, .2)), fill=cols.get(r['name'], (.8, .2, .2)), fill_opacity=.25, width=.8)
    for w in fl['walls']:
        sh.draw_line(Q(w['a']), Q(w['b']), color=(1, 0, 0), width=max(1, w['t'] * ppf * .4))
    for o in fl['openings']:
        w = next(x for x in fl['walls'] if x['id'] == o['wall'])
        ax, ay = w['a']; bx, by = w['b']; L = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / L, (by - ay) / L
        c = {'door': (0, 0, 1), 'window': (0, .8, 0), 'opening': (1, 0, 1), 'garage': (0, .5, .8)}[o['kind']]
        p1 = [ax + ux * o['at'], ay + uy * o['at']]
        sh.draw_circle(Q(p1), 3 + o['width'] * 1.5, color=c, width=1.5)
    for l in fl['labels']:
        sh.draw_circle(Q(l['at']), 3, color=(0, 0, 0), fill=(1, 1, 0))
    xs = [Q(p)[0] for p in fl['outline']]; ys = [Q(p)[1] for p in fl['outline']]
    clip = pymupdf.Rect(min(xs) - 40, min(ys) - 40, max(xs) + 40, max(ys) + 40) & sh.rect
    sh.get_pixmap(dpi=110, clip=clip).save(path)
    doc.delete_page(-1)

def apply_story_datums(doc, floors, pages):
    """Compile agreed vertical datums from the selected elevations/sections.

    Written dimensions outrank scaled rows. An unverified row never changes
    the model; unlabeled/variable upper plates retain the provisional ceiling.
    """
    if len(floors) != 2:
        return
    explicit = collections.defaultdict(list)
    scaled = collections.defaultdict(list)
    pattern = re.compile(r'''(2ND\s+FL\s+F\.F\.E\.|TOP PLATE)\s*=\s*\d+(?:\.\d+)?'\s*\(\s*(\d+)'\s*-\s*(\d+)"\s*\)''', re.I)
    # LEVEL rows are grouped by elevation viewport using their drawing/text
    # anchors. Absolute survey elevations and relative level heights both occur.
    level_row = re.compile(r'''LEVEL\s*([12])\s+(\d+)['′]\s*-?\s*(\d+)["″]''', re.I)
    for number in (sorted(set(pages)) if pages else range(1,len(doc)+1)):
        p = doc[number-1]
        rows = []
        for block in p.get_text('blocks'):
            for match in level_row.finditer(' '.join(block[4].split())):
                level, ft, inches = map(int, match.groups())
                if inches < 12:
                    rows.append((level, ft+inches/12, block[0], block[1]))
        for _, height, x, y in (r for r in rows if r[0]==2):
            below = [(a,b) for level,a,u,b in rows if level==1 and abs(x-u)<1 and 20<b-y<400]
            if below:
                base,_ = min(below,key=lambda q:q[1])
                rise = height if base>=50 and height<15 else height-base
                if 8<=rise<=15:
                    explicit['upper'].append((rise,number))
        # A dimension visibly spanning two FFE rows is also a written rise.
        words = p.get_text('words')
        ffe = [(x0,y1,int(tag[0])) for x0,y0,x1,y1,tag,*_ in words
               if tag in ('1ST','2ND') and any(t=='FFE' and 0<q-x0<65 and abs(y0-v)<2
                                               for q,v,_,_,t,*_ in words)]
        if ffe and (scale := scale_ppf(p.get_text())):
            from permit_annotations import DIMENSION
            draws = p.get_drawings()
            for x, high, _ in (r for r in ffe if r[2]==2):
                for u, low, _ in (r for r in ffe if r[2]==1 and abs(r[0]-x)<2 and high<r[1]):
                    for block in p.get_text('dict')['blocks']:
                        for line in block.get('lines', []):
                            x0,y0,x1,y1 = line['bbox']
                            if abs(line['dir'][1])<.95 or not x<x0<x+10*scale or not high<y0<y1<low:
                                continue
                            m = DIMENSION.fullmatch(''.join(s['text'] for s in line['spans']).strip())
                            if not m:
                                continue
                            ft,inches,num,den = (int(v or 0) for v in m.groups())
                            rise = ft+(inches+(num/den if den else 0))/12
                            if not 8<=rise<=15:
                                continue
                            if any(abs(a.x-b.x)<.2 and 0<a.x-x1<scale and
                                   abs(min(a.y,b.y)-high)<scale and abs(max(a.y,b.y)-low)<1.5*scale and
                                   abs(abs(a.y-b.y)/scale-rise)<.06
                                   for d in draws if d.get('width') for k,*pts in d['items'] if k=='l' for a,b in [pts]):
                                explicit['upper'].append((rise,number))
        if not pages:
            continue
        # Existing datum formats are evaluated only on selected section sheets.

        txt = p.get_text()
        values = [(tag.upper(), int(ft)+int(inches)/12) for tag, ft, inches in pattern.findall(txt)]
        for tag, height in values:
            explicit['upper' if tag.startswith('2ND') else 'plate'].append((height, number))
        ppf = scale_ppf(txt)
        if not ppf:
            continue
        rows = [(x0, y1, text.lower().strip()) for x0, _, _, y1, text, *_ in p.get_text('blocks')]
        for x, ground, tag in rows:
            if not re.fullmatch(r'ffe\s+\d+\.\d+', tag):
                continue
            upper = [y for a,y,t in rows if t in ('2nd fin. flr.', 'fin. flr.') and abs(x-a)<1.0*ppf and 8*ppf<ground-y<15*ppf]
            if len(upper) != 1:
                continue
            scaled['upper'].append(((ground-upper[0])/ppf, number))
            plate = [y for a,y,t in rows if t=='plate ht' and abs(x-a)<1.0*ppf and .5*ppf<y-upper[0]<2.5*ppf]
            if len(plate)==1:
                scaled['ground_plate'].append(((ground-plate[0])/ppf, number))

    def agreed(rows, tolerance, min_pages):
        if len({p for _, p in rows}) < min_pages:
            return None
        heights, nums = zip(*rows)
        if max(heights)-min(heights)>tolerance:
            return None
        return round(statistics.median(heights), 4), 'pdf:'+','.join(f'p{p}' for p in sorted(set(nums)))+':vertical-datum'

    # Separate written precision from printed label alignment: a datum text
    # baseline can differ by a point or two between views at quarter scale.
    upper = agreed(explicit['upper'], .01, 1) if explicit['upper'] else agreed(scaled['upper'], .125, 2)
    if not upper or not 8 <= upper[0] <= 15:
        return
    floors[1]['z'], floors[1]['datum_src'] = upper
    for level, name, rows in [(0, 'ground_plate', [r for r in explicit['plate'] if r[0]<upper[0]]),
                               (1, 'upper_plate', [r for r in explicit['plate'] if r[0]>upper[0]])]:
        result = agreed(rows, .01, 1) if rows else agreed(scaled[name], .04, 2)
        if result and 6.5 <= result[0]-floors[level]['z'] < 15:
            floors[level]['ceiling'] = round(result[0]-floors[level]['z'], 4)
            floors[level]['ceiling_src'] = result[1]


def garage_schedule(doc):
    """Read explicit garage bays and numbered non-swing/interior door rows."""
    result = {}
    size = re.compile(r'''(\d+)'(\d{0,2})"?X(\d+)'(\d{0,2})"?''',re.I)
    feet_inches = r'''(\d+)['′]\s*-\s*(\d+)["″]'''
    descriptions = {'BYPASS CLOSET': 'bypass', 'POCKET DOOR': 'pocket',
                    'OVERHEAD GARAGE': 'garage', 'GLASS SWING': 'glass-swing'}
    door_row = re.compile(rf'\b([A-Z]{{1,3}}\.?\d+)\s+((?:DOUBLE |GLASS )?SWING|'
                          rf'BYPASS CLOSET|POCKET DOOR|OVERHEAD GARAGE|\d+ PANEL SLIDER)'
                          rf'\s+\d+\s+{feet_inches}\s+{feet_inches}', re.I)
    for page in doc:
        if 'DOOR SCHEDULE' not in page.get_text().upper(): continue
        # Some schedules print separate height and width cells (in that
        # order) instead of the numeric mark followed by WIDTH X HEIGHT.
        for block in page.get_text('blocks'):
            for tag, desc, ft, inches, wf, wi in door_row.findall(' '.join(block[4].split())):
                ft, inches, wf, wi = map(int, (ft, inches, wf, wi))
                style = descriptions.get(desc.upper(), 'slider' if 'SLIDER' in desc.upper() else None)
                width = wf + wi/12
                if inches>=12 or wi>=12 or not (6<=ft<=12 and 2<=width<=(18 if style else 5.99)):
                    continue
                row = dict(tag=tag.upper(), width=width, head=ft+inches/12,
                           kind='garage' if style=='garage' else 'door', schedule_layout='height-width',
                           src=f'pdf:p{page.number+1}:door-schedule')
                if style not in (None, 'garage'):
                    row['style'] = style
                result.setdefault(tag.upper(), []).append(row)
        words = page.get_text('words')
        # A slash-size schedule may sit beside the plan viewports. Read the
        # native table before cropping, and scope rows to its own columns.
        from permit_door_table import slash_rows
        for row in slash_rows(page, words):
            result.setdefault(row['tag'], []).append(row)
        for x0,y0,_,y1,code,*_ in words:
            code = code.upper()
            if code not in ('INT','EX'): continue
            y=(y0+y1)/2
            nearby = sorted((x,t) for x,a,_,b,t,*_ in words if abs((a+b)/2-y)<2.5)
            cells = [t for x,t in nearby if x<x0]
            comments = ' '.join(t for x,t in nearby if x0<x<x0+240).upper()
            if len(cells)<2: continue
            tag, dim = cells[-2],size.fullmatch(cells[-1])
            if not dim or not re.fullmatch(r'\d+[A-Z]?',tag): continue
            if code=='EX' and comments.startswith('GARAGE'):
                kind='garage'
            elif code=='INT' and re.match(r'BARN DOOR|POCKET DOOR', comments):
                kind='door'
            elif code=='INT':
                kind='door'
            else:
                continue
            w,wi,h,hi=dim.groups()
            width,head=int(w)+int(wi or 0)/12,int(h)+int(hi or 0)/12
            if not 2<=width<=18 or not 6<=head<=12: continue
            row=dict(tag=tag,width=width,head=head,kind=kind,src=f'pdf:p{page.number+1}:{kind}-schedule')
            if code=='INT' and not re.match(r'BARN DOOR|POCKET DOOR', comments):
                row['style'] = 'partial-swing'
            result.setdefault(tag,[]).append(row)
    return [rows[0] for rows in result.values() if len(rows)==1]


def apply_room_controls(floor, controls):
    """Check model faces against a separately traced, revision-pinned PDF outline."""
    sx, sy = (-v for v in floor['_org'])
    ppf = floor['_ppf']
    for c in controls:
        if c['page'] != floor['_page'] + 1 or not math.isclose(c['ppf'], ppf):
            continue
        x, y = c['anchor_pt']
        at = [x/ppf+sx, -y/ppf+sy]
        trace = unary_union([box(*rect) for rect in c['face_rects_pt']])
        area = trace.area / ppf**2
        rooms = [r for r in floor['rooms'] if Polygon(r['poly'], r.get('holes', [])).covers(Point(at))]
        room = rooms[0] if len(rooms)==1 and rooms[0]['labels']==[c['label']] else None
        # w/d are PDF envelope spans, not the sides of an equivalent-area rectangle.
        x0,y0,x1,y1 = trace.bounds
        ref = dict(text=c['label']+' (traced interior faces)', room_label=c['label'],
                   w=round((x1-x0)/ppf,3), d=round((y1-y0)/ppf,3), area=round(area,2), at=at,
                   src=f"pdf:p{c['page']}:independent-face-trace")
        if room:
            room['key_area_sf'] = ref['area']
        floor.setdefault('room_size_checks', []).append(dict(ref, **c, room_id=room['id'] if room else None,
                    model_area_sf=room['area_sf'] if room else None,
                    area_error=round(abs(room['area_sf']-area)/area,4) if room else None))
        if room:
            floor['dims_key'].append(ref)


def classify_floor_inventory(floor):
    """A floor mesh is not evidence of a room; partition inventory after stair cuts."""
    hosts = {w['id']: w for w in floor['walls']}
    approaches = []
    for opening in floor['openings']:
        w = hosts.get(opening['wall'])
        if not w or opening['kind'] not in ('door', 'opening', 'garage') or (opening.get('sill') or 0) > .1:
            continue
        length = math.dist(w['a'], w['b'])
        if length <= 0 or opening['at'] < -.001 or opening['at']+opening['width'] > length+.001:
            continue
        u,v = [(b-a)/length for a,b in zip(w['a'],w['b'])]
        d = opening['at']+opening['width']/2
        x,y = [a+d*k for a,k in zip(w['a'],(u,v))]
        approaches.append([(x-v*s,y+u*s) for s in (w['t']/2+.14,-w['t']/2-.14)])
    traced = {c['room_id'] for c in floor.get('room_size_checks', []) if c.get('room_id')}
    rooms, uncounted = [], []
    for face in floor['rooms']:
        poly = Polygon(face['poly'], face.get('holes', []))
        if face['labels'] or face['id'] in traced:
            rooms.append(face)
        elif poly.buffer(-.65).is_empty:
            uncounted.append(dict(face, inventory_reason='no walk-width interior or room evidence'))
        elif any(poly.covers(Point(p)) for pair in approaches for p in pair):
            rooms.append(face)
        else:
            uncounted.append(dict(face, inventory_reason='no room label, independent trace or verified doorway approach'))
    floor['rooms'] = rooms
    floor['uncounted_floor_faces'] = uncounted
    # Count source label occurrences independently of geometry. Unmatched
    # and shared faces remain visible; neither proves a distinct room.
    shapes = [(r, Polygon(r['poly'],r.get('holes'))) for r in rooms]
    ledger = []
    for label in floor.get('labels', []):
        candidates = [r for r,p in shapes if label['text'] in r['labels'] and p.covers(Point(label['at']))]
        ledger.append(dict(label, room_id=candidates[0]['id'] if len(candidates)==1 else None))
    counts = collections.Counter(s['room_id'] for s in ledger if s['room_id'])
    for row in ledger:
        row['status'] = ('unassigned' if row['room_id'] is None else
                         'shared face' if counts[row['room_id']]>1 else 'assigned')
    floor['labeled_spaces'] = ledger
    floor['labeled_space_count'] = len(ledger)
    floor['unassigned_label_count'] = sum(s['room_id'] is None for s in ledger)


UNIT_TITLE = re.compile(r'UNIT\s+([A-Z0-9]+)\s*[-–—]\s*LEVEL\s+([1-9]\d*)', re.I)


def unit_title(page):
    titles = {(m[1].upper(), int(m[2])) for b in page.get_text('blocks')
              if (m := UNIT_TITLE.fullmatch(' '.join(b[4].split())))}
    if len(titles) != 1:
        return None
    # A dedicated unit viewport may coexist with a repeated identifier in the
    # title block, but not with a composite or discipline-specific sheet.
    if any(re.search(r'COMPOSITE|ELECTRIC|FRAMING|ROOF|FOUNDATION|REFLECTED', b[4], re.I)
           for b in page.get_text('blocks') if b[0] > page.rect.width * .88):
        return None
    return next(iter(titles))


def main(pdf, outdir, pages=None, datum_pages=(), unit=None, *, story_stack=None):
    pdf = os.fspath(pdf)
    outdir = Path(outdir)
    with pymupdf.open(pdf) as doc:
        sheets, units = [], collections.defaultdict(list)
        has_unit_sheets = False
        for i, page in enumerate(doc):
            if info := unit_title(page):
                has_unit_sheets = True
                if pages is None or i + 1 in pages:
                    u, level = info
                    inf = sheet_info(page)
                    units[u].append((i, dict(inf, title=f'UNIT {u} - LEVEL {level}')))
            elif pages is None or i + 1 in pages:
                inf = sheet_info(page)
                if pages is not None or inf['plan']:
                    sheets.append((i, inf))
        if unit is not None:
            unit = unit.upper()
            if unit not in units:
                raise ValueError(f'No selected plan sheets for unit {unit}')
            return build_house(pdf, doc, outdir, units[unit], datum_pages, unit)
        if has_unit_sheets:
            if pages is not None and (len(units) != 1 or sheets):
                raise ValueError('Explicit pages must belong to one unit or use --unit')
            if pages is not None:
                u, entries = next(iter(units.items()))
                return build_house(pdf, doc, outdir, entries, datum_pages, u)
            paths = {}
            for u, entries in sorted(units.items()):
                path = f'unit-{u.lower()}'
                build_house(pdf, doc, outdir/path, entries, (), u)
                paths[u] = f'{path}/house.json'
            (outdir/'duplex.json').write_text(json.dumps(dict(source=Path(pdf).name, units=paths), indent=2))
            return
        return build_house(pdf, doc, outdir, sheets, datum_pages, story_stack=story_stack)


def build_house(pdf, doc, outdir, sheets, datum_pages, unit=None, *, story_stack=None):
    t0 = time.time(); os.makedirs(outdir, exist_ok=True)
    floors, log = [], []
    garage_bays = garage_schedule(doc) if sheets else []
    from floor_viewports import split_viewports, plate_stack
    split = False
    for order, (i, inf) in enumerate(sheets):
        if unit is None and (views := split_viewports(doc[i])):
            split = True
            for lvl, nominal, view in views:
                ppf, controls = measured_plan_scale(view, nominal)
                fl = parse_sheet(view, i, ppf, lvl, [d for d in garage_bays if lvl==0 or d.get('kind')=='door'], unit='VIEWPORT')
                log.append(dict(page=i+1,title=inf['title'],vp=inf['vp'],scale_ppf=ppf,
                                scale_src='paired marked dimensions on both axes' if ppf!=nominal else 'printed viewport scale',
                                scale_controls_pt=controls, viewport_pt=list(view.rect), level=lvl, ok=fl is not None))
                if fl:
                    floors.append(fl)
            continue
        ppf = inf['scale'] or 18.0
        if ppf < 5 or ppf > 80: ppf = 18.0
        lvl = level_of(inf, order)
        nominal = ppf
        ppf, controls = measured_plan_scale(doc[i], nominal) if inf['scale_src'] else (nominal, {})
        scale_source = inf['scale_src'] or 'ASSUMED 1/4"=1\''
        if not inf['scale_src']:
            from learn.native_scale import check
            measured = check(doc[i], nominal, False)
            if measured['status'] == 'PASS':
                ppf = measured['pt_per_ft']
                scale_source = 'witnessed native dimensions on both axes'
                controls = {axis: [r for r in measured['controls'] if r['axis']==axis] for axis in 'xy'}
        fl = parse_sheet(doc[i], i, ppf, lvl, [d for d in garage_bays if lvl == 0 or d.get('kind')=='door'], unit=unit)
        log.append(dict(page=i + 1, title=inf['title'], vp=inf['vp'], scale_ppf=ppf,
                        scale_src=('paired marked dimensions on both axes' if ppf != nominal else
                                   scale_source),
                        scale_controls_pt=controls, level=lvl, ok=fl is not None))
        if fl: floors.append(fl)
    # dedupe levels (keep sheet with most wall length), sort
    byl = {}
    for f in floors:
        if f['level'] not in byl or len(f['walls']) > len(byl[f['level']]['walls']): byl[f['level']] = f
    floors = [byl[k] for k in sorted(byl)]
    for k, f in enumerate(floors): f['level'] = k
    # origin/alignment: floor0 bbox min-corner -> (0,0); upper floors aligned by bbox center to floor0
    def bb(f): return Polygon(f['outline']).bounds
    b0 = bb(floors[0]) if floors else (0, 0, 0, 0)
    org0 = (b0[0], b0[1]); c0 = ((b0[0] + b0[2]) / 2, (b0[1] + b0[3]) / 2)
    from permit_stairs import (upper_return, straight_stair, quarter_turn, cut_room_void,
                               reconcile_stair_ink, preview_cap_faces)
    for f in floors:
        f['z'] = round(9.5 * f['level'], 2)
    apply_story_datums(doc, floors, datum_pages)
    if len(floors)==2 and (stack := story_stack or (plate_stack(doc, datum_pages)
            if split and not floors[1].get('datum_src') else None)):
        lower, band, upper, src = stack
        if story_stack and floors[1].get('datum_src') and abs(floors[1]['z']-lower-band) > 1/12:
            raise ValueError('Elevation story height conflicts with dimension chain')
        floors[0].update(ceiling=lower, ceiling_src=src)
        floors[1].update(z=lower+band,ceiling=upper,datum_src=src,ceiling_src=src)
    if floors:
        with open(pdf, 'rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        from permit_floor_recovery import (correct_paired_ink, recover_named_floors, recover_traced_floors,
                                           compile_herndon_interior, compile_banister_balcony)
        for f in floors:
            if correct_paired_ink(f, digest) or compile_banister_balcony(f, doc[f['_page']], digest):
                f['rooms'] = rooms_with_bypass(Polygon(f['outline']), f['walls'], f['_bypass_room_barriers'],
                                               f['labels'], f['dims_key'], f['_page'], f['level'])
            if not f['level']:
                recover_named_floors(f, digest, garage_bays)
        from permit_split_levels import compile_local_steps
        compile_local_steps(doc, floors[0])
        compile_herndon_interior(floors[0], doc[floors[0]['_page']], digest)
    from permit_split_stairs import raleigh_split, add_stair_foot_support
    assemblies = {i: candidate for i in range(1,len(floors))
                  if (candidate := (upper_return(floors[i-1], floors[i]) or
                                    straight_stair(floors[i-1], floors[i]) or
                                    quarter_turn(floors[i-1], floors[i]) or
                                    (raleigh_split(floors[i-1], floors[i]) if digest ==
                                     '18f8db56d148d15932573b6b3b5a44a3537393ffcf3807406372ec6b1bd995ec' else None))) is not None}
    reject_incomplete_stairs(floors)
    for i, f in enumerate(floors):
        b = bb(f); c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        sx, sy = (-org0[0], -org0[1]) if not i else (c0[0] - c[0] - org0[0], c0[1] - c[1] - org0[1])
        if i in assemblies:
            stair, (dx,dy) = assemblies[i]
            px,py = floors[i-1]['_org']
            sx,sy = dx-px,dy-py
            def shift(poly): return [[round(x+sx,4),round(y+sy,4)] for x,y in poly]
            f['stair_openings'] = [dict(poly=shift(stair['poly']),src=stair['src'])]
            f['registration_src'] = stair['src']
            for part in [stair,*stair['flights'],*stair['landings']]:
                part['poly'] = shift(part['poly'])
            floors[i-1]['stairs'].append(stair)
            floors[i-1].pop('stair_unresolved',None)
            f.pop('stair_unresolved',None)
        shift_floor(f, sx, sy)
        f['_org'] = (-sx, -sy)
        if i in assemblies:
            assembly = floors[i-1]['stairs'][-1]
            for side, upper in ((floors[i-1], False), (f, True)):
                removed = reconcile_stair_ink(side, assembly, upper)
                if removed:
                    side['stair_ink_rejected'] = sorted(removed)
                if removed and (upper or not (assembly.get('base_offset') or assembly.get('foot_support'))):
                    side['rooms'] = rooms_with_bypass(Polygon(side['outline']),
                                               side['walls'], side['_bypass_room_barriers'],
                                               side['labels'], side['dims_key'], side['_page'], side['level'])
            if foot := assembly.pop('foot_support', None):
                add_stair_foot_support(floors[i-1], shift(foot), assembly['src']+';p8:UP-floor-seam')
            cut_room_void(f,Polygon(assembly['poly']))
            lower = floors[i-1]
            lower['preview_cap_faces'] = preview_cap_faces(lower['outline'], f['stair_openings'])
            if digest == '18f8db56d148d15932573b6b3b5a44a3537393ffcf3807406372ec6b1bd995ec' and 'count_by_sheet' in assembly:
                from permit_under_stairs import apply_reviewed_under_stair
                apply_reviewed_under_stair(lower, f, assembly)
    # Reconcile both sides of every stair before adding reviewed floor traces:
    # the stair pass can rebuild the room faces of the preceding story.
    if floors:
        from permit_floor_recovery import compile_herndon_bath, compile_herndon_decks, open_herndon_south_deck
        from reviewed_walk_portals import apply_reviewed_walk_portals
        for f in floors:
            compile_herndon_bath(f, doc[f['_page']], digest)
            compile_herndon_decks(f, doc[f['_page']], digest)
            open_herndon_south_deck(f, digest)
            recover_traced_floors(f, digest, origin=f['_org'])
            apply_reviewed_walk_portals(f, doc[f['_page']], digest, garage_bays)
    for f in floors:
        for lst in (f['walls'], f['openings'], f['rooms']):
            for o in lst:
                if 'wall' in o: o['wall'] = o['wall']
        ppf = f['_ppf']
        ovp = os.path.join(outdir, f"overlay_L{f['level']}.png")
        f['overlay'] = ovp
        # overlay draws in plan feet -> page pts: pt = (ft + org) * ppf  => pass org so that Q(p)=(p-org)*ppf with org=-shift
        overlay(doc, f, ovp, ppf, (-(-f['_org'][0]), f['_org'][1] * 0 + 0)) if False else None
    out = dict(source=os.path.basename(pdf), units_per_ft=12, scale_log=log, floors=[], carport=None, answer_key=[])
    if unit is not None:
        out['unit'] = unit
    if floors:
        controls = json.loads(Path(__file__).with_name('permit_room_controls.json').read_text())
        for f in floors:
            apply_room_controls(f, controls.get(digest, {}).get('rooms', []))
    for f in floors:
        open_porch_swings(f)
        classify_floor_inventory(f)
        out['answer_key'] += [dict(level=f['level'], **d) for d in f['dims_key']]
        out['floors'].append({k: v for k, v in f.items() if not k.startswith('_') and k not in ('dims_key', 'overlay')})
        out['floors'][-1]['label_count'] = len(f['labels'])
    out['runtime_s'] = round(time.time() - t0, 1)
    json.dump(out, open(os.path.join(outdir, 'house.json'), 'w'), indent=1)
    # overlays: need page-pt mapping = reverse of P and shift. pt_x = (ft - shift_x)*ppf ; pt_y = -(ft_y - shift_y)*ppf
    for f in floors:
        sx, sy = -f['_org'][0], -f['_org'][1]
        ovp = os.path.join(outdir, f"overlay_L{f['level']}.png")
        overlay2(doc, f, ovp, f['_ppf'], sx, sy)
    print(json.dumps(dict(pdf=pdf, floors=len(floors), scale=log, walls=[len(f['walls']) for f in floors],
                          openings=[len(f['openings']) for f in floors],
                          rooms=[[(r['name'], r['labels']) for r in f['rooms'] if r['labels']] for f in floors],
                          labeled=[len(f['labels']) for f in floors], parsed_rooms=[len(f['rooms']) for f in floors],
                          named_rooms=[sum(1 for r in f['rooms'] if r['labels']) for f in floors], runtime_s=round(time.time() - t0, 1))))

def overlay2(doc0, fl, path, ppf, sx, sy):
    page = doc0[fl['_page']]
    doc = pymupdf.open()
    sh = doc.new_page(width=page.rect.width, height=page.rect.height)
    sh.show_pdf_page(sh.rect, doc0, fl['_page'])
    def Q(p): return pymupdf.Point((p[0] - sx) * ppf, -(p[1] - sy) * ppf)
    cols = {'bedroom': (.2, .4, 1), 'bath': (0, .7, .7), 'kitchen': (1, .6, 0), 'living': (0, .7, 0), 'closet': (.6, .3, .8), 'carport': (.5, .5, .5), 'hall': (.8, .8, 0), 'laundry': (.9, .3, .6), 'powder': (0, .5, 1)}
    for r in fl['rooms']:
        pts = [Q(p) for p in r['poly']]; c = cols.get(r['name'], (.8, .2, .2))
        sh.draw_polyline(pts + [pts[0]], color=c, fill=c, fill_opacity=.25, width=.8)
    for w in fl['walls']: sh.draw_line(Q(w['a']), Q(w['b']), color=(1, 0, 0), width=max(1, w['t'] * ppf * .4))
    for o in fl['openings']:
        w = next(x for x in fl['walls'] if x['id'] == o['wall'])
        ax, ay = w['a']; bx, by = w['b']; L = math.hypot(bx - ax, by - ay) or 1
        p1 = [ax + (bx - ax) / L * o['at'], ay + (by - ay) / L * o['at']]
        sh.draw_circle(Q(p1), 3 + o['width'] * 1.5, color={'door': (0, 0, 1), 'window': (0, .8, 0), 'opening': (1, 0, 1), 'garage': (0, .5, .8)}[o['kind']], width=1.5)
    for l in fl['labels']: sh.draw_circle(Q(l['at']), 3, color=(0, 0, 0), fill=(1, 1, 0))
    xs = [Q(p).x for p in fl['outline']]; ys = [Q(p).y for p in fl['outline']]
    clip = pymupdf.Rect(min(xs) - 40, min(ys) - 40, max(xs) + 40, max(ys) + 40) & sh.rect
    sh.get_pixmap(dpi=110, clip=clip).save(path)

if __name__ == '__main__':
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('pdf')
    cli.add_argument('outdir')
    cli.add_argument('--pages', help='Comma-separated one-based floor sheet pages')
    cli.add_argument('--datums', default='', help='Comma-separated one-based elevation and section pages')
    cli.add_argument('--unit', help='Build only this unit into the output directory')
    args = cli.parse_args()
    main(args.pdf, args.outdir, {int(n) for n in args.pages.split(',')} if args.pages else None,
         [int(n) for n in args.datums.split(',') if n], args.unit)
