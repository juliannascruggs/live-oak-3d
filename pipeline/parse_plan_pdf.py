#!/usr/bin/env python3
"""parse_plan_pdf.py <pdf> <outdir> -- City of Austin vector permit 'Record Set' -> house.json (SCHEMA.md).
Run: uv run -q --with pymupdf --with shapely python pipeline/parse_plan_pdf.py <pdf> <outdir>
Method: classify floor-plan sheets from title-block/viewport text; scale from text (fallback 1/4"); walls =
axis-aligned parallel line pairs 3-11in apart (+ thin filled rects); openings = door-swing arcs + wall gaps +
mid-wall glass lines; rooms = faces of gap-closed wall union, named from label text; floors aligned by bbox center.
Limits: only axis-aligned walls; rooms bounded by gap closing (open plans merge)."""
import sys, os, re, json, time, math, collections, statistics
import pymupdf
from shapely.geometry import Polygon, box, LineString, Point, MultiPolygon
from shapely.ops import unary_union, polygonize

EXCL = re.compile(r'ELECTRIC|FRAMING|ROOF|REFLECT|SLAB|FOUNDATION|DEMO|SITE|LIGHTING|HVAC|PLUMB|POWER|LEGEND|NOTES|SCHEDULE|VISITAB|BRAC|SHEAR|DIAGRAM', re.I)
FLOORT = re.compile(r'(FLOOR|LEVEL|ENTRY|LOWER|UPPER|MAIN|FIRST|SECOND|1ST|2ND)[^\n]{0,14}PLAN|PLAN[^\n]{0,6}LEVEL', re.I)
SCALE_RE = re.compile(r'(\d+(?:-\d+/\d+|/\d+)?)"\s*=\s*1\'\s*-?\s*0"')
DIM_RE = re.compile(r"(\d+)'\s*-?\s*(\d+)?(?:\s*(\d+)/(\d+))?\"?\s*[xX]\s*(\d+)'\s*-?\s*(\d+)?(?:\s*(\d+)/(\d+))?\"?")
ROOMS = [  # (regex, schema name)
 (r'POWDER|^P\.?R\.?$|1/2\s*BATH|HALF\s*BATH', 'powder'),
 (r'W\.?I\.?C|CLOS|^CL\.?$|LINEN|WARDROBE', 'closet'),
 (r'BATH|BTH|\bWC\b|TOILET|SHOWER', 'bath'),
 (r'BED|BDRM|\bBR\b|MASTER|SUITE|GUEST', 'bedroom'),
 (r'KITCHEN|KIT\b', 'kitchen'),
 (r'LIVING|FAMILY|GREAT|DINING|NOOK|\bDEN\b|MEDIA|GAME|LOUNGE|BREAKFAST', 'living'),
 (r'LAUNDRY|UTILITY|^LDY|MUD', 'laundry'),
 (r'GARAGE|CARPORT', 'carport'),
 (r'HALL|FOYER|ENTRY(?! PORCH)|VESTIBULE', 'hall'),
 (r'STAIR', 'stair'),
 (r'OFFICE|STUDY|PANTRY|PORCH|PATIO|DECK|BALCONY|TERRACE|MECH|STORAGE|FLEX|LIBRARY|GYM|BONUS|LOFT', 'other'),
]
ROOMS = [(re.compile(a, re.I), b) for a, b in ROOMS]
NOTE_BAD = re.compile(r'\bTO\b|\bALL\b|\bAT\b|PROVIDE|SEE |VERIFY|NOTE|DIMENSION|PLAN|ELEV|DETAIL|CLG|HT\b|\bTYP|SQ|ABOVE|BELOW|\bOF\b|\bAND\b|EQUIP|SLOPE', re.I)

def classify_room(t):
    t = t.strip()
    if len(t) > 24 or len(t) < 2 or NOTE_BAD.search(t) or re.search(r'[a-z]{4}', t) and not t.isupper(): return None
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

def segments(page, ppf):
    """axis-aligned segments (pt) as ('h'|'v', coord, lo, hi, width) + thin/solid filled rect walls + arcs"""
    H, V, FILLW, ARCS = [], [], [], []
    tol = 0.6
    def add(p, q, w):
        if abs(p.y - q.y) < tol and abs(p.x - q.x) > 4: H.append((p.y, min(p.x, q.x), max(p.x, q.x), w))
        elif abs(p.x - q.x) < tol and abs(p.y - q.y) > 4: V.append((p.x, min(p.y, q.y), max(p.y, q.y), w))
    for d in page.get_drawings():
        w = d.get('width') or 0
        r0 = d['rect']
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
            if 1 <= n <= 4 and 1.5 * ppf <= max(r0.width, r0.height) <= 4.2 * ppf and min(r0.width, r0.height) > 0.8 * ppf:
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
    """stair treads: >=6 parallel equal lines 2.5-5 ft long, aligned ends, spaced 9-12.5 in apart -> [(orient, [(c,lo,hi)..])]"""
    runs = []
    for o, L in (('h', H), ('v', V)):
        g = collections.defaultdict(list)
        for c, lo, hi, w in L:
            if 2.5 * ppf <= hi - lo <= 5 * ppf: g[(round(lo / (0.3 * ppf)), round((hi - lo) / (0.3 * ppf)))].append((c, lo, hi))
        for k, ls in g.items():
            ls = sorted(set(ls)); ded = []
            for l in ls:
                if not ded or l[0] - ded[-1][0] > 0.3 * ppf: ded.append(l)
            run = [ded[0]] if ded else []
            for l in ded[1:] + [None]:
                if l is not None and 0.75 * ppf <= l[0] - run[-1][0] <= 1.05 * ppf: run.append(l); continue
                if len(run) >= 6: runs.append((o, run))
                run = [l] if l is not None else []
    return runs

def tread_lines(H, V, ppf):
    runs = tread_runs(H, V, ppf); S = {}
    for o, run in runs:
        for l in run: S[(o,) + l] = run
    S['_runs'] = runs
    return S

def find_stairs(TREAD, ppf, P, pno, level, outline):
    out = []; seen = []
    for o, run in TREAD.get('_runs', []):
        c0, c1 = run[0][0], run[-1][0]; lo = min(x[1] for x in run); hi = max(x[2] for x in run)
        pts = [P(lo, c0), P(hi, c0), P(hi, c1), P(lo, c1)] if o == 'h' else [P(c0, lo), P(c0, hi), P(c1, hi), P(c1, lo)]
        g = Polygon(pts)
        if not g.centroid.within(outline) or any(g.intersection(x).area > 0.5 * g.area for x in seen): continue
        seen.append(g)
        out.append(dict(id=f"s{level}_{len(out)}", poly=[[round(x, 3), round(y, 3)] for x, y in pts],
                        run_dir=[0, 1] if o == 'h' else [1, 0], treads=len(run), up_to=level + 1, src=f"pdf:p{pno + 1}:treads"))
    return out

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

def parse_sheet(page, pno, ppf, level, fx):
    t0 = time.time()
    H, V, FILLW, ARCS = segments(page, ppf)
    TREAD = tread_lines(H, V, ppf)  # stair treads are spaced like wall faces; keep them out of wall pairing
    H = [l for l in H if ('h',) + l[:3] not in TREAD]; V = [l for l in V if ('v',) + l[:3] not in TREAD]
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
    # keep largest connected cluster (the main plan; drops details/elevations/legends)
    polys = [wall_rect_poly(w[1:5], ppf, w[0]).buffer(1.2 * ppf) for w in walls]
    comp = []
    for i, p in enumerate(polys):
        merged = [c for c in comp if c[0].intersects(p)]
        u = unary_union([p] + [c[0] for c in merged]); idx = {i}
        for c in merged: idx |= c[1]; comp.remove(c)
        comp.append((u, idx))
    best = max(comp, key=lambda c: sum(walls[i][3] - walls[i][2] for i in c[1]))
    walls = [walls[i] for i in sorted(best[1])]
    # coordinates -> feet (y flipped). origin applied later
    def P(x, y): return (x / ppf, -y / ppf)
    W = []
    for i, w in enumerate(walls):
        o, c, lo, hi, t, k = w
        a, b = (P(lo, c), P(hi, c)) if o == 'h' else (P(c, lo), P(c, hi))
        W.append(dict(id=f"w{level}_{i}", a=list(a), b=list(b), t=round(t / ppf, 3), exterior=False, src=f"pdf:p{pno + 1}:{k}"))
    # door leaf: a short wall-like pair lying wholly inside a door swing's box is the door panel, not a wall
    leafbox = []
    for r in ARCS:
        R_ = max(r.width, r.height) / ppf
        a0, b0 = P(r.x0, r.y0); a1, b1 = P(r.x1, r.y1)
        leafbox.append((box(min(a0, a1), min(b0, b1), max(a0, a1), max(b0, b1)).buffer(0.2), R_))
    def is_leaf(w):
        L_ = math.dist(w['a'], w['b'])
        # leaf is hinged at a corner of the swing box and about one radius long
        return any(bx.contains(Point(w['a'])) and bx.contains(Point(w['b'])) and 0.85 * R_ <= L_ <= 1.1 * R_ and w['t'] <= 0.4
                   and min(Point(q).distance(Point(c)) for q in (w['a'], w['b']) for c in bx.envelope.exterior.coords) < 0.45 for bx, R_ in leafbox)
    W = [w for w in W if not is_leaf(w)] or W
    shp = [LineString([w['a'], w['b']]).buffer(w['t'] / 2, cap_style=2) for w in W]
    # extend ends by t/2 for corners
    shp = [LineString([w['a'], w['b']]).buffer(w['t'] / 2, cap_style=3) for w in W]
    U = unary_union(shp)
    closed = U.buffer(1.7).buffer(-1.7)
    # outline = outer boundary of closed union (largest piece)
    cg = list(closed.geoms) if isinstance(closed, MultiPolygon) else [closed]
    main = max(cg, key=lambda g: g.area)
    outline = Polygon(main.exterior).simplify(0.05)
    ring = outline.exterior
    for w, s in zip(W, shp):
        w['exterior'] = bool(LineString([w['a'], w['b']]).centroid.distance(ring) < w['t'] + 0.3)
    # rooms: faces inside outline not covered by closed walls
    faces = Polygon(main.exterior).difference(closed)
    fl_ = list(faces.geoms) if hasattr(faces, 'geoms') else [faces]
    # text
    words = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            txt = ' '.join(s['text'] for s in l['spans']).strip()
            if txt: words.append((txt, (l['bbox'][0] + l['bbox'][2]) / 2, (l['bbox'][1] + l['bbox'][3]) / 2))
    lab = []
    dims = []
    for txt, x, y in words:
        fx_, fy_ = P(x, y)
        if not Point(fx_, fy_).buffer(3).intersects(outline): continue
        n = classify_room(txt)
        if n: lab.append(dict(text=txt, name=n, at=[round(fx_, 2), round(fy_, 2)], src=f"pdf:p{pno + 1}:text"))
        m = DIM_RE.search(txt)
        if m:
            g = m.groups(); f1 = int(g[0]) + int(g[1] or 0) / 12 + (int(g[2]) / int(g[3]) / 12 if g[2] else 0)
            f2 = int(g[4]) + int(g[5] or 0) / 12 + (int(g[6]) / int(g[7]) / 12 if g[6] else 0)
            dims.append(dict(text=txt, w=round(f1, 2), d=round(f2, 2), area=round(f1 * f2, 1), at=[round(fx_, 2), round(fy_, 2)], src=f"pdf:p{pno + 1}:text"))
    seen = set(); l2 = []
    for l in lab:
        k = (l['text'], round(l['at'][0]), round(l['at'][1]))
        if k not in seen: seen.add(k); l2.append(l)
    lab = l2
    # openings
    ops = []
    def locate(px, py):
        best = None
        for w in W:
            ls = LineString([w['a'], w['b']]); d = ls.distance(Point(px, py))
            if d < 2.5 and (best is None or d < best[0]): best = (d, w, ls.project(Point(px, py)))
        return best
    for r in ARCS:
        cx, cy = P((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
        # The arc's projection must span the jambs, not start at its center.
        # A split wall gets a short portal carrier, leaving its real wall runs intact.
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
        if not candidates or (len(candidates)>1 and candidates[1][0]-candidates[0][0]<.05): continue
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
    # gaps between collinear walls = cased openings
    for o in 'hv':
        ws = sorted([w for w in walls if w[0] == o], key=lambda w: (round(w[1] / (0.2 * ppf)), w[2]))
        for a, b in zip(ws, ws[1:]):
            if abs(a[1] - b[1]) < 0.2 * ppf and 2.0 * ppf <= b[2] - a[3] <= 10 * ppf:
                mid = (a[3] + b[2]) / 2
                cx, cy = P(mid, a[1]) if o == 'h' else P(a[1], mid)
                bw = locate(cx, cy)
                if bw and not any(abs(x['at'] - bw[2]) < 1.5 and x['wall'] == bw[1]['id'] for x in ops):
                    ops.append(dict(wall=bw[1]['id'], kind='opening', at=round(bw[2], 2), width=round((b[2] - a[3]) / ppf, 2), hinge=None, swing=None, sill=None, head=None,
                                    src=f"pdf:p{pno + 1}:gap"))
    for i, o in enumerate(ops): o['id'] = f"o{level}_{i}"
    # (d) rooms: polygonize wall faces; barriers = wall rects (ends squared) + door/opening spans; no blob closing
    bars = []
    wid = {w['id']: w for w in W}
    for o in ops:
        if o['kind'] == 'window': continue
        w = wid[o['wall']]; ax, ay = w['a']; bx, by = w['b']; L = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / L, (by - ay) / L
        c0 = o['at'] if o['kind'] == 'opening' else o['at']
        half = o['width'] / 2
        for cc in ([c0] if o['kind'] == 'opening' else [c0, c0 - half, c0 + half]):
            bars.append(LineString([(ax + ux * (cc - half), ay + uy * (cc - half)), (ax + ux * (cc + half), ay + uy * (cc + half))]).buffer(w['t'] / 2, cap_style=2))
    barrier = unary_union(shp + bars).buffer(0.12)
    faces = Polygon(main.exterior).difference(barrier)
    fl_ = list(faces.geoms) if hasattr(faces, 'geoms') else [faces]
    # (e) split polygons holding 2+ labels by Voronoi of label points, clipped to the polygon
    from shapely.ops import voronoi_diagram
    from shapely.geometry import MultiPoint
    split, voro = [], set()
    for f in fl_:
        pts = {}
        for l in lab:
            if f.contains(Point(l['at'])): pts[tuple(l['at'])] = l
        if len(pts) >= 2 and f.area > 12:
            try:
                vd = voronoi_diagram(MultiPoint(list(pts)), envelope=f.buffer(5))
                for cell in vd.geoms:
                    part = cell.intersection(f)
                    for g in (part.geoms if hasattr(part, 'geoms') else [part]):
                        if g.geom_type == 'Polygon' and g.area > 4: split.append(g); voro.add(id(g))
                continue
            except Exception: pass
        split.append(f)
    fl_ = split
    rooms = []
    for f in sorted(fl_, key=lambda g: -g.area):
        if f.area < 12 and id(f) not in voro: continue
        f0 = f; f = f.simplify(0.05)
        ls = [l for l in lab if f.contains(Point(l['at']))]
        ds = [d for d in dims if f.contains(Point(d['at']))]
        pri = ['kitchen', 'bedroom', 'bath', 'powder', 'closet', 'laundry', 'living', 'hall', 'stair', 'carport', 'other']
        nm = sorted((l['name'] for l in ls), key=pri.index)[0] if ls else 'other'
        rooms.append(dict(name=nm, labels=[l['text'] for l in ls], dims=[d['text'] for d in ds], area_sf=round(f.area, 1),
                          key_area_sf=ds[0]['area'] if ds else None, poly=[[round(x, 3), round(y, 3)] for x, y in f.exterior.coords[:-1]],
                          src=("inferred:voronoi" if id(f0) in voro else f"pdf:p{pno + 1}:face") + (":label" if ls else "")))
    for i, r in enumerate(rooms): r['id'] = f"r{level}_{i}"
    stairs = find_stairs(TREAD, ppf, P, pno, level, outline)
    return dict(level=level, z=0.0, ceiling=9.0, outline=[[round(x, 3), round(y, 3)] for x, y in outline.exterior.coords[:-1]], walls=W, openings=ops,
                stairs=stairs, fixtures=[], rooms=rooms, labels=lab, dims_key=dims, _page=pno, _ppf=ppf, _secs=round(time.time() - t0, 1))

def shift_floor(fl, dx, dy):
    def S(p): return [round(p[0] + dx, 3), round(p[1] + dy, 3)]
    fl['outline'] = [S(p) for p in fl['outline']]
    for w in fl['walls']: w['a'] = S(w['a']); w['b'] = S(w['b'])
    for r in fl['rooms']: r['poly'] = [S(p) for p in r['poly']]
    for l in fl['labels']: l['at'] = S(l['at'])
    for d in fl['dims_key']: d['at'] = S(d['at'])
    for st in fl['stairs']: st['poly'] = [S(p) for p in st['poly']]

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
        c = {'door': (0, 0, 1), 'window': (0, .8, 0), 'opening': (1, 0, 1)}[o['kind']]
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
    for number in sorted(set(pages)):
        p = doc[number-1]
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


def main(pdf, outdir, pages=None, datum_pages=()):
    t0 = time.time(); os.makedirs(outdir, exist_ok=True)
    doc = pymupdf.open(pdf)
    sheets = []
    for i, p in enumerate(doc):
        inf = sheet_info(p)
        if (inf['plan'] if pages is None else i + 1 in pages): sheets.append((i, inf))
    floors, log = [], []
    for order, (i, inf) in enumerate(sheets):
        ppf = inf['scale'] or 18.0
        if ppf < 5 or ppf > 80: ppf = 18.0
        lvl = level_of(inf, order)
        fl = parse_sheet(doc[i], i, ppf, lvl, None)
        log.append(dict(page=i + 1, title=inf['title'], vp=inf['vp'], scale_ppf=ppf, scale_src=inf['scale_src'] or 'ASSUMED 1/4"=1\'', level=lvl, ok=fl is not None))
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
    for f in floors:
        b = bb(f); c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        sx, sy = (-org0[0], -org0[1]) if f is floors[0] else (c0[0] - c[0] - org0[0], c0[1] - c[1] - org0[1])
        f['z'] = round(9.5 * f['level'], 2)
        shift_floor(f, sx, sy)
        f['_org'] = (-sx + 0, -sy + 0)
    apply_story_datums(doc, floors, datum_pages)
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
    for f in floors:
        for r in f['rooms']: pass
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
        sh.draw_circle(Q(p1), 3 + o['width'] * 1.5, color={'door': (0, 0, 1), 'window': (0, .8, 0), 'opening': (1, 0, 1)}[o['kind']], width=1.5)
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
    args = cli.parse_args()
    main(args.pdf, args.outdir, {int(n) for n in args.pages.split(',')} if args.pages else None,
         [int(n) for n in args.datums.split(',') if n])
