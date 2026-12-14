"""Deterministic DXF -> house.json. No AI. Units: DXF 12/ft -> feet."""
import ezdxf, glob, json, math, time, collections
from pathlib import Path
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import polygonize, unary_union
from fixture_clearance import fit_in_room
T0 = time.time()
import os; DEBUG = bool(os.environ.get('PLAN_DEBUG'))
root = Path(__file__).resolve().parent.parent
src = glob.glob(str(root / 'source/*.dxf'))[0]
m = ezdxf.readfile(src).modelspace()
OFF = (-779.0, -176.62265935644336)
X0, Y0 = 113.0, None
SPLIT_X = 880.0
DOOR_C, WIN_C = 4, 13   # colour -> kind (verified visually in overlay); 255 = slider/glazing symbol
COL_KIND = {4: 'door', 13: 'window', 255: 'window'}

def P(e): return (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
lines = []
for e in m:
    if e.dxftype() == 'LINE':
        a, b = P(e)
        if math.dist(a, b) > 0.01: lines.append(dict(h=e.dxf.handle, a=a, b=b, c=e.dxf.color))
texts = [(e.dxf.text.strip(), e.dxf.insert.x, e.dxf.insert.y) for e in m if e.dxftype() == 'TEXT']
floor_of = lambda x: 1 if x >= SPLIT_X else 0
Y0 = min(min(l['a'][1], l['b'][1]) for l in lines if floor_of(l['a'][0]) == 0)
def tf(p, f):  # dxf -> feet, upper aligned
    x, y = p
    if f: x, y = x + OFF[0], y + OFF[1]
    return [round((x - X0) / 12, 4), round((y - Y0) / 12, 4)]
def un(p, f): return (p[0] * 12 + X0 - (OFF[0] if f else 0), p[1] * 12 + Y0 - (OFF[1] if f else 0))

def frame(l):
    dx, dy = l['b'][0] - l['a'][0], l['b'][1] - l['a'][1]
    n = math.hypot(dx, dy); ux, uy = dx / n, dy / n
    if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0): ux, uy = -ux, -uy
    return ux, uy, n

def walls_for(ls, maxd=9.01):
    black = [l for l in ls if l['c'] == 0]
    for l in black:
        l['u'] = frame(l)
    segs = []  # (cx0,cy0,cx1,cy1,t,handles)
    by_ang = collections.defaultdict(list)
    for l in black:
        by_ang[round(math.atan2(l['u'][1], l['u'][0]), 2)].append(l)
    for ang, grp in by_ang.items():
        ux, uy = math.cos(ang), math.sin(ang); nx, ny = -uy, ux
        info = [(l, (l['a'][0]*ux + l['a'][1]*uy, l['b'][0]*ux + l['b'][1]*uy), l['a'][0]*nx + l['a'][1]*ny) for l in grp]
        info = [(l, tuple(sorted(s)), o) for l, s, o in info]
        info.sort(key=lambda r: r[2])
        for i, (l1, s1, o1) in enumerate(info):
            for l2, s2, o2 in info[i+1:]:
                d = o2 - o1
                if d > maxd: break
                if d < 2.99: continue
                lo, hi = max(s1[0], s2[0]), min(s1[1], s2[1])
                if hi - lo < 4: continue
                oc = (o1 + o2) / 2
                segs.append(dict(ang=ang, o=oc, t=d, lo=lo, hi=hi, h=[l1['h'], l2['h']], u=(ux, uy), n=(nx, ny)))
    # dedupe: longest first; subtract spans already covered by accepted walls of same angle/centreline
    segs.sort(key=lambda s: -(s['hi'] - s['lo']))
    runs = []
    for s in segs:
        pieces = [(s['lo'], s['hi'])]
        for r in runs:
            if abs(r['ang'] - s['ang']) > 1e-6 or abs(r['o'] - s['o']) > (r['t'] + s['t']) / 2 - 0.5 and abs(r['o'] - s['o']) > 1.0: continue
            nxt = []
            for lo, hi in pieces:
                if hi <= r['lo'] + 0.2 or lo >= r['hi'] - 0.2: nxt.append((lo, hi)); continue
                if lo < r['lo']: nxt.append((lo, r['lo']))
                if hi > r['hi']: nxt.append((r['hi'], hi))
            pieces = nxt
        for lo, hi in pieces:
            if hi - lo >= 12: runs.append(dict(s, lo=lo, hi=hi))
    # merge collinear touching runs with same centreline/thickness
    runs.sort(key=lambda s: (s['ang'], round(s['o']), round(s['t']), s['lo']))
    merged = []
    for s in runs:
        for r in merged:
            if r['ang'] == s['ang'] and abs(r['o'] - s['o']) < 1.0 and abs(r['t'] - s['t']) < 1.0 and abs(s['lo'] - r['hi']) <= 0.5:
                r['hi'] = max(r['hi'], s['hi']); r['h'] = r['h'] + s['h']; break
        else:
            merged.append(dict(s))
    runs = merged
    return runs

def to_xy(r, s):
    return (r['u'][0]*s + r['n'][0]*r['o'], r['u'][1]*s + r['n'][1]*r['o'])

def drop_markers(ls, tick=9, tol=1.0):
    """Overhead beam/marker symbols: a long line whose BOTH ends sit at the midpoint of a short perpendicular
    tick (wall end caps meet face lines at the cap's END, not its middle), plus its collinear inset twin.
    They are not wall faces; drop them before pairing."""
    blk = [l for l in ls if l['c'] == 0]
    shorts = [l for l in blk if math.dist(l['a'], l['b']) <= tick]
    def ticked(l, p):
        ux, uy, _ = frame(l)
        for t in shorts:
            if t is l: continue
            tx, ty, _ = frame(t)
            if abs(ux * tx + uy * ty) > 0.05: continue
            mid = ((t['a'][0] + t['b'][0]) / 2, (t['a'][1] + t['b'][1]) / 2)
            if math.dist(mid, p) <= tol and min(math.dist(t['a'], p), math.dist(t['b'], p)) > 1.5: return t
        return None
    drop = set()
    for l in blk:
        L = math.dist(l['a'], l['b'])
        if L < 24: continue
        ta, tb = ticked(l, l['a']), ticked(l, l['b'])
        if not (ta and tb): continue
        drop |= {l['h'], ta['h'], tb['h']}
        ux, uy, _ = frame(l); nx, ny = -uy, ux
        s0, s1 = sorted((l['a'][0]*ux + l['a'][1]*uy, l['b'][0]*ux + l['b'][1]*uy)); o = l['a'][0]*nx + l['a'][1]*ny
        for m in blk:
            if m is l: continue
            mx, my, Lm = frame(m)
            if abs(mx * ux + my * uy) < 0.999 or abs(m['a'][0]*nx + m['a'][1]*ny - o) > 0.5: continue
            q0, q1 = sorted((m['a'][0]*ux + m['a'][1]*uy, m['b'][0]*ux + m['b'][1]*uy))
            if q0 >= s0 - 0.5 and q1 <= s1 + 0.5 and Lm >= 0.8 * L: drop.add(m['h'])
    return [l for l in ls if l['h'] not in drop]

def build_floor(f):
    ls = drop_markers([l for l in lines if floor_of(l['a'][0]) == f])
    nonstructural = {h for row in fixture_evidence if row['floor'] == f for h in row.get('nonstructuralMarks', [])}
    ls = [l for l in ls if l['h'] not in nonstructural]
    runs = walls_for(ls)
    # bridge gaps between collinear runs (<=72in) as openings -> single wall runs w/ gaps
    wide = [dict(r, _f=f) for r in walls_for(ls, 14.6) if r['t'] > 9.01 and r['hi'] - r['lo'] >= 36]
    # stairs: >=6 parallel equal short lines, spacing 10-12in
    stairs = []
    short = collections.defaultdict(list)
    for l in ls:
        if l['c'] == 0:
            ux, uy, n = frame(l)
            if 20 <= n <= 160: short[(round(math.atan2(uy, ux), 2), round(n / 3))].append(l)
    sid = 0
    for (ang, n), g in short.items():
        ux, uy = math.cos(ang), math.sin(ang); nx, ny = -uy, ux
        g = sorted(g, key=lambda l: l['a'][0]*nx + l['a'][1]*ny)
        dd = []
        for l in g:
            if dd and abs((l['a'][0]*nx + l['a'][1]*ny) - (dd[-1]['a'][0]*nx + dd[-1]['a'][1]*ny)) < 1.5 and abs(frame(l)[2]-frame(dd[-1])[2])<1.5: continue
            dd.append(l)
        g = dd
        cur = [g[0]]
        def flush(cur):
            nonlocal sid
            ss = [round(min(l['a'][0]*ux + l['a'][1]*uy, l['b'][0]*ux + l['b'][1]*uy)) for l in cur]
            mode = collections.Counter(ss).most_common(1)[0][0]
            cur = [l for l, v in zip(cur, ss) if abs(v - mode) <= 2]
            if len(cur) < 6: return
            ds = sorted((b2['a'][0]-a2['a'][0])*nx+(b2['a'][1]-a2['a'][1])*ny for a2, b2 in zip(cur, cur[1:]))
            if not 9.0 <= abs(ds[len(ds)//2]) <= 12.5: return
            pts = [p for l in cur for p in (l['a'], l['b'])]
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            poly = [tf((min(xs), min(ys)), f), tf((max(xs), min(ys)), f), tf((max(xs), max(ys)), f), tf((min(xs), max(ys)), f)]
            sid += 1
            stairs.append(dict(id=f's{f}_{sid}', poly=poly, run_dir=[round(nx, 3), round(ny, 3)], treads=len(cur),
                               up_to=1 if f == 0 else 0, src='dxf:' + ','.join(l['h'] for l in cur)))
        for l in g[1:]:
            d = (l['a'][0]*nx + l['a'][1]*ny) - (cur[-1]['a'][0]*nx + cur[-1]['a'][1]*ny)
            if d < 9.0 and len(cur) >= 2: continue  # stray break/centre line
            if 9.0 <= d <= 24 and abs(frame(l)[2]-frame(cur[0])[2]) < 3: cur.append(l)
            else: flush(cur); cur = [l]
        flush(cur)
    # thick (masonry/block) walls 9-14.6in on the ground floor: add as walls unless duplicating a wall or inside a stair box
    sboxes = []
    for st in stairs:
        hs = set(st['src'][4:].split(','))
        pts = [p for l in ls if l['h'] in hs for p in (l['a'], l['b'])]
        if pts: sboxes.append((min(p[0] for p in pts) - 6, min(p[1] for p in pts) - 6, max(p[0] for p in pts) + 6, max(p[1] for p in pts) + 6))
    for r in (wide if f == 0 else []):
        a_, b_ = to_xy(r, r['lo']), to_xy(r, r['hi'])
        if any(bx[0] <= (a_[0]+b_[0])/2 <= bx[2] and bx[1] <= (a_[1]+b_[1])/2 <= bx[3] for bx in sboxes): continue
        pieces = [(r['lo'], r['hi'])]
        for q in runs:  # trim spans already drawn by a wall lying inside this band
            if abs(q['ang'] - r['ang']) > 1e-6 or abs(q['o'] - r['o']) > (q['t'] + r['t']) / 2: continue
            pieces = [pc for lo, hi in pieces for pc in ((lo, min(hi, q['lo'])), (max(lo, q['hi']), hi)) if pc[1] - pc[0] > 0]
        for lo, hi in pieces:
            if hi - lo >= 12: runs.append(dict({k: v for k, v in r.items() if k != '_f'}, lo=lo, hi=hi))
    walls, openings = [], []
    runs.sort(key=lambda r: (r['ang'], round(r['o']), r['lo']))
    colored = [l for l in ls if l['c'] != 0]
    wid = 0
    for r in runs:
        wid += 1
        a, b = to_xy(r, r['lo']), to_xy(r, r['hi'])
        r['id'] = f'w{f}_{wid}'
        walls.append(dict(id=r['id'], a=tf(a, f), b=tf(b, f), t=round(r['t'] / 12, 4), exterior=False,
                          src='dxf:' + ','.join(sorted(set(r['h'])))))
    # openings: colour-line clusters lying on wall bands (windows/doors drawn in colour); plus true gaps
    oid = 0
    used = set()
    for r in sorted(runs, key=lambda r: r['id']):
        items = []
        for l in colored:
            if l['h'] in used: continue
            ends = [(q[0]*r['u'][0] + q[1]*r['u'][1], q[0]*r['n'][0] + q[1]*r['n'][1]) for q in (l['a'], l['b'])]
            if all(abs(o - r['o']) <= r['t'] / 2 + 2.5 for _, o in ends) and all(r['lo'] - 1 <= s_ <= r['hi'] + 1 for s_, _ in ends):
                items.append((min(e[0] for e in ends), max(e[0] for e in ends), l))
        items.sort(key=lambda i: i[0]); cl = []
        for it in items:
            if cl and it[0] <= cl[-1]['hi'] + 4: cl[-1]['hi'] = max(cl[-1]['hi'], it[1]); cl[-1]['it'].append(it)
            else: cl.append(dict(lo=it[0], hi=it[1], it=[it]))
        for c in cl:
            w_ = c['hi'] - c['lo']
            if w_ < 14: continue
            cols = collections.Counter(i[2]['c'] for i in c['it'])
            kind = COL_KIND.get(cols.most_common(1)[0][0], 'opening')
            if 4 in cols and 13 not in cols: kind = 'door'
            hs = sorted({i[2]['h'] for i in c['it']}); used.update(hs)
            oid += 1
            openings.append(dict(id=f'o{f}_{oid}', wall=r['id'], kind=kind, at=round((c['lo'] - r['lo']) / 12, 4), width=round(w_ / 12, 4),
                                 hinge=None, swing=None, sill=None, head=None, src='dxf:' + ','.join(hs + r['h'][:1]), _gap=(r, c['lo'], c['hi'])))
    used = {h for r in runs for h in r['h']} | {h for o in openings for h in o['src'][4:].split(',')}
    fixtures = detect_fixtures(f, ls, used, stairs)
    return walls, openings, stairs, runs, fixtures, wide


from shapely.strtree import STRtree
def cluster_lines(cands, tol):
    G = [LineString([l['a'], l['b']]) for l in cands]
    if not G: return []
    tree = STRtree(G); par = list(range(len(G)))
    def fd(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i, g in enumerate(G):
        for j in tree.query(g.buffer(tol)):
            if j != i and g.distance(G[j]) < tol: par[fd(i)] = fd(j)
    comp = collections.defaultdict(list)
    for i in range(len(G)): comp[fd(i)].append(i)
    return [[cands[i] for i in v] for v in comp.values()]

def classify_fixture(w, h, n, ncirc):
    """Classify a symbol by bbox (inches, w<=h), line count and #small circles. Generic plan-symbol sizes."""
    a, b = sorted((w, h))
    if b < 6: return None
    if n >= 40:                                   # curved (many short segments) symbols
        if a <= 32 and 58 <= b <= 80: return 'tub'
        if 16 <= a <= 24 and 18 <= b <= 30: return 'toilet'
        if a >= 34 and b <= 72 and n >= 100: return 'shower'   # 60x36 and larger curved shower pans
        if a <= 30 and 30 < b <= 45: return 'sink'
        if a <= 32 and 45 < b < 58: return 'vanity'      # counter with curved basin
        if a <= 32 and 80 <= b <= 110: return 'counter'
    if n >= 8 and 30 <= a <= 48 and 30 <= b <= 48: return 'shower'
    if 8 <= n < 30 and 24 <= a <= 40 and 52 <= b <= 76: return 'builtin'
    if 8 <= n < 30 and 20 <= a <= 40 and 52 <= b <= 76: return 'builtin'
    if 8 <= n < 30 and 22 <= a <= 40 and 20 <= b <= 40: return 'vanity'
    if 8 <= n < 30 and 10 <= a <= 16 and 36 <= b <= 50: return 'vanity'
    return None

def detect_fixtures(f, ls, used, stairs):
    cands = [l for l in ls if l['c'] == 0 and l['h'] not in used and math.dist(l['a'], l['b']) <= 60]
    sh = [Polygon([un(q, f) for q in s['poly']]) for s in stairs]
    cands = [l for l in cands if not any(p.buffer(6).contains(Point(l['a'])) for p in sh)]
    parts = cluster_lines(cands, 1.0)
    shapes = []
    for c in parts:
        u = unary_union([LineString([l['a'], l['b']]) for l in c]); shapes.append([c, u])
    merged = True                                   # glue sub-symbols (circles + outline) lying within 3in
    while merged:
        merged = False
        for i in range(len(shapes)):
            for j in range(i + 1, len(shapes)):
                if shapes[i][1].distance(shapes[j][1]) < 3.0 and shapes[i][1].union(shapes[j][1]).envelope.area < 6000:
                    shapes[i] = [shapes[i][0] + shapes[j][0], unary_union([shapes[i][1], shapes[j][1]])]; shapes.pop(j); merged = True; break
            if merged: break
    fx = []
    for c, u in shapes:
        x0, y0, x1, y1 = u.bounds; w, h = x1 - x0, y1 - y0
        ncirc = sum(1 for l in c if False)
        circ = [q for q in cluster_lines(c, 0.6) if 5 <= (lambda b: max(b[2]-b[0], b[3]-b[1]))(unary_union([LineString([l['a'], l['b']]) for l in q]).bounds) <= 11
                and abs((lambda b: (b[2]-b[0]) - (b[3]-b[1]))(unary_union([LineString([l['a'], l['b']]) for l in q]).bounds)) < 1.5 and len(q) >= 8]
        kind = classify_fixture(w, h, len(c), len(circ))
        if DEBUG and len(c) >= 4: print('   cand', f, tf((x0, y0), f), '%.0fx%.0f' % (w, h), len(c), 'avglen %.1f' % (sum(math.dist(l['a'], l['b']) for l in c) / len(c)), kind)
        if not kind: continue
        poly = [tf((x0, y0), f), tf((x1, y0), f), tf((x1, y1), f), tf((x0, y1), f)]
        fx.append(dict(id=f'f{f}_{len(fx)+1}', kind=kind, poly=poly, rot=0,  # poly already encodes the measured orientation
                       src='dxf:' + ','.join(sorted(l['h'] for l in c)[:6]) + f' ({len(c)} lines {w:.0f}x{h:.0f}in)'))
    return fx

def mark_exterior(walls, outline):
    if not outline: return
    poly = Polygon(outline); ring = poly.exterior
    for w in walls:
        mid = Point((w['a'][0]+w['b'][0])/2, (w['a'][1]+w['b'][1])/2)
        # Thick exterior bands have centrelines more than 0.6 ft from
        # the perimeter. Match the wall face rather than the centreline.
        w['exterior'] = ring.distance(mid) <= w['t'] / 2 + 0.12

def snap_extend(walls, reach=10 / 12):
    """Extend dangling wall ends (<= reach ft) to the nearest other wall so faces close. Returns LineStrings."""
    ls = [LineString([w['a'], w['b']]) for w in walls]
    out = []
    for i, w in enumerate(walls):
        a, b = list(w['a']), list(w['b']); L = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for end, sgn in (('a', -1), ('b', 1)):
            p = a if end == 'a' else b
            pt = Point(p)
            tol = max(walls[j]['t'] for j in range(len(walls)) if j == i or True) / 2
            if any(j != i and ls[j].distance(pt) < 0.12 + walls[j]['t'] / 2 for j in range(len(walls))): continue
            ray = LineString([p, (p[0] + sgn * ux * reach, p[1] + sgn * uy * reach)])
            best = None
            for j, o in enumerate(ls):
                if j == i: continue
                x = ray.intersection(o.buffer(walls[j]['t'] / 2, cap_style=2))
                if not x.is_empty:
                    d = pt.distance(x)
                    if best is None or d < best: best = d
            if best is not None:
                q = (p[0] + sgn * ux * (best + 0.05), p[1] + sgn * uy * (best + 0.05))
                if end == 'a': a = list(q)
                else: b = list(q)
        out.append(LineString([a, b]))
    return out

GAP_FT = 5
def close_gaps(walls, geoms, maxgap):
    """Close doorway-sized gaps: a dangling wall end looks along its own axis for another wall within maxgap."""
    out = []
    bands = [g.buffer(w['t'] / 2, cap_style=2) for g, w in zip(geoms, walls)]
    for i, g in enumerate(geoms):
        (ax, ay), (bx, by) = g.coords[0], g.coords[-1]; L = math.dist((ax, ay), (bx, by))
        if L < 1e-6: continue
        ux, uy = (bx - ax) / L, (by - ay) / L
        for p, sgn in (((ax, ay), -1), ((bx, by), 1)):
            pt = Point(p)
            if any(j != i and bands[j].distance(pt) < 0.1 for j in range(len(geoms))): continue
            ray = LineString([p, (p[0] + sgn * ux * maxgap, p[1] + sgn * uy * maxgap)])
            best = None
            for j, bd in enumerate(bands):
                if j == i: continue
                x = ray.intersection(bd)
                if not x.is_empty:
                    d = pt.distance(x)
                    if d > 0.05 and (best is None or d < best[0]): best = (d, j)
            if best:
                out.append(LineString([p, (p[0] + sgn * ux * (best[0] + 0.05), p[1] + sgn * uy * (best[0] + 0.05))]))
    return out

def gap_doors(f, walls, openings, lo=1.8, hi=4.6):
    """Doorway = true gap between two collinear wall runs: bridge them into one wall and cut a door opening."""
    def ax(w):
        dx, dy = w['b'][0]-w['a'][0], w['b'][1]-w['a'][1]; L = math.hypot(dx, dy); return dx/L, dy/L, L
    n = 0
    changed = True
    while changed:
        changed = False
        for A in walls:
            ux, uy, LA = ax(A)
            for B in walls:
                if A is B: continue
                vx, vy, LB = ax(B)
                if abs(ux*vy - uy*vx) > 0.02: continue
                if abs((B['a'][0]-A['a'][0])*(-uy) + (B['a'][1]-A['a'][1])*ux) > 0.35: continue
                if abs(A['t'] - B['t']) > 0.35: continue
                if ux*vx + uy*vy < 0: B['a'], B['b'] = B['b'], B['a']
                sB = (B['a'][0]-A['a'][0])*ux + (B['a'][1]-A['a'][1])*uy
                gap = sB - LA
                if not lo <= gap <= hi: continue
                span = LineString([(A['a'][0]+ux*LA, A['a'][1]+uy*LA), (A['a'][0]+ux*sB, A['a'][1]+uy*sB)])
                if any(C is not A and C is not B and span.distance(LineString([C['a'], C['b']])) < 0.3 + C['t']/2 and abs(ax(C)[0]*ux + ax(C)[1]*uy) > 0.98 for C in walls): continue
                if any(o for o in openings if o['wall'] == A['id'] and o['at'] + o['width'] > LA - 0.1): continue
                if any(o for o in openings if o['wall'] == B['id'] and o['at'] < 0.1): continue
                n += 1
                for o in openings:
                    if o['wall'] == B['id']: o['wall'] = A['id']; o['at'] = round(o['at'] + sB, 4)
                openings.append(dict(id=f'o{f}_g{n}', wall=A['id'], kind='door', at=round(LA, 4), width=round(gap, 4), hinge=None, swing=None, sill=None, head=None,
                                     src='gap:' + A['id'] + '+' + B['id'], _gap=('ft', A['b'], B['a'])))
                A['b'] = B['b']; A['src'] += ',' + B['src']
                walls.remove(B); changed = True; break
            if changed: break
    return n

def stub_doors(f, walls, openings, lo=1.8, hi=4.6):
    """Doorway = interior wall that stops lo..hi ft short of another wall along its own axis:
    extend the wall across the gap and cut a door opening there (the gap is the door)."""
    n = 0
    for A in list(walls):
        if A.get('exterior'): continue
        for end in ('a', 'b'):
            ln = [LineString([w['a'], w['b']]) for w in walls]
            bands = [g.buffer(w['t'] / 2, cap_style=2) for g, w in zip(ln, walls)]
            i = walls.index(A)
            a, b = A['a'], A['b']; L = math.dist(a, b)
            if L < 1e-6: break
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            p, sgn = (a, -1) if end == 'a' else (b, 1)
            pt = Point(p)
            if any(j != i and bands[j].distance(pt) < 0.1 for j in range(len(walls))): continue
            ray = LineString([p, (p[0] + sgn * ux * hi, p[1] + sgn * uy * hi)])
            best = None
            for j, bd in enumerate(bands):
                if j == i: continue
                x = ray.intersection(bd)
                if not x.is_empty:
                    d = pt.distance(x)
                    if d > 0.05 and (best is None or d < best[0]): best = (d, j)
            if not best or not lo <= best[0] <= hi: continue
            d = best[0]
            q = [round(p[0] + sgn * ux * d, 4), round(p[1] + sgn * uy * d, 4)]
            n += 1
            if end == 'b':
                at = L; A['b'] = q; g = ('ft', list(p), q)
            else:
                for o in openings:
                    if o['wall'] == A['id']: o['at'] = round(o['at'] + d, 4)
                at = 0.0; A['a'] = q; g = ('ft', q, list(p))
            openings.append(dict(id=f'o{f}_s{n}', wall=A['id'], kind='door', at=round(at, 4), width=round(d, 4), hinge=None, swing=None,
                                 sill=None, head=None, src='gap:' + A['id'] + '>' + walls[best[1]]['id'], _gap=g))
    return n

def rooms_for(f, walls, openings, runs, outline):
    geoms = snap_extend(walls)
    geoms += close_gaps(walls, geoms[:len(walls)], GAP_FT)
    # close doorway/window gaps with spans
    for o in openings:
        r1, lo, hi = o['_gap']
        geoms.append(LineString([lo, hi]) if r1 == 'ft' else LineString([tf(to_xy(r1, lo), f), tf(to_xy(r1, hi), f)]))
    th = [w['t'] for w in walls] + [0.4] * (len(geoms) - len(walls))
    bands = [g.buffer(max(t, 0.25) / 2, cap_style=2) for g, t in zip(geoms, th)]
    net = unary_union(bands).buffer(0.12)          # weld corners / tiny gaps
    holes = [Polygon(i) for pg in (net.geoms if hasattr(net, 'geoms') else [net]) for i in pg.interiors]
    polys = [h.buffer(0.12) for h in holes if h.area > 8]   # undo weld; rooms touch wall faces
    out = []
    tx = [(t, tf((x, y), f)) for t, x, y in texts if floor_of(x) == f]
    for i, p in enumerate(polys):
        labels = [t for t, q in tx if p.contains(Point(q)) and not any(ch.isdigit() for ch in t)]
        name = 'other'
        out.append(dict(id=f'r{f}_{i+1}', name=name, label=labels or None, poly=[[round(x, 3), round(y, 3)] for x, y in p.exterior.coords],
                        src='dxf:' + ','.join(sorted({h for w in walls if p.buffer(0.3).intersects(LineString([w['a'], w['b']])) for h in w['src'][4:].split(',')}))[:200]))
    return out

def name_rooms(fl, outline):
    """Generic naming from detected fixtures, stair polygon, shape/area."""
    rooms = fl['rooms']; fx = fl['fixtures']
    for r in rooms:
        P_ = Polygon(r['poly']); r['_area'] = P_.area
        inside = [x['kind'] for x in fx if P_.buffer(0.3).contains(Polygon(x['poly']).centroid)]
        r['fixtures'] = inside
        dims = P_.minimum_rotated_rectangle.exterior.coords
        e = sorted(math.dist(dims[i], dims[i+1]) for i in range(2)); r['_short'], r['_long'] = e
    for r in rooms:
        k = collections.Counter(r['fixtures']); P_ = Polygon(r['poly']); n = r['name']
        if any(P_.intersection(Polygon(s['poly'])).area > 0.5 * Polygon(s['poly']).area and r['_area'] < 3 * Polygon(s['poly']).area for s in fl['stairs']): r['name'] = 'stair'; continue
        if r['_area'] < 12 and not k: r['name'] = 'closet' if r['_short'] < 4.5 else 'other'; continue
        if k['toilet'] or k['tub'] or k['shower']:
            r['name'] = 'powder' if (k['toilet'] and not (k['tub'] or k['shower'])) else 'bath'
        elif k['range'] or k['counter']: r['name'] = 'kitchen'
        elif k['washer'] or k['dryer']: r['name'] = 'laundry'
        elif k['vanity'] or k['sink']: r['name'] = 'bath'
    named = [r for r in rooms if r['name'] != 'other']
    rest = [r for r in rooms if r['name'] == 'other']
    # an open-plan kitchen region (>=300 sf) already is the living space; then the next big room is a bedroom
    openplan = any(r['name'] == 'kitchen' and r['_area'] >= 300 for r in rooms)
    if rest and not openplan:
        big = max(rest, key=lambda r: r['_area'])
        if big['_area'] > 120: big['name'] = 'living'
    for r in rest:
        if r['name'] != 'other': continue
        if r['_short'] < 4.0 and r['_long'] > 6: r['name'] = 'hall'
        elif r['_area'] < 20: r['name'] = 'closet'
        elif r['_area'] >= 70: r['name'] = 'bedroom'
    for r in rooms:
        for k_ in ('_area', '_short', '_long'): r.pop(k_, None)

def derive_outline(walls, wide=(), close=0.5):
    """True exterior footprint: union of wall bands, morphologically closed, holes filled, rectilinear-simplified."""
    bands = [LineString([w['a'], w['b']]).buffer(w['t'] / 2 + 0.02, cap_style=2) for w in walls]
    for r in wide:
        a, b = to_xy(r, r['lo']), to_xy(r, r['hi'])
        bands.append(LineString([tf(a, 0 if r['_f'] == 0 else 1), tf(b, 0 if r['_f'] == 0 else 1)]).buffer(r['t'] / 24 + 0.02, cap_style=2))
    g = unary_union(bands)
    g = g.buffer(close, join_style=2).buffer(-close, join_style=2)
    big = max(g.geoms, key=lambda p: p.area) if hasattr(g, 'geoms') else g
    poly = Polygon(big.exterior).simplify(0.15)
    return [[round(x, 3), round(y, 3)] for x, y in poly.exterior.coords][:-1]

def apply_room_evidence(fl, evidence):
    """Transfer reviewed room use onto an existing as-built polygon, never create a cell."""
    for row in evidence:
        if row['floor'] != fl['level']:
            continue
        anchor = Point(tf(row['anchorDxf'], fl['level']))
        matches = [r for r in fl['rooms'] if Polygon(r['poly']).contains(anchor)]
        if len(matches) != 1 or matches[0].get('nameSource') or matches[0].get('label'):
            raise ValueError(f'Room evidence is ambiguous or conflicts with measured labels: {row}')
        matches[0].update(name=row['kind'], nameSource=row['source'])


def apply_fixture_evidence(fl, evidence):
    """Install reviewed plan symbols and photo features in the common plan frame."""
    shell = Polygon(fl['outline']).buffer(1 / 12)
    ids = {f['id'] for f in fl['fixtures']}
    for row in evidence:
        if row['floor'] != fl['level'] or row.get('omit'):
            continue
        marks = row.get('marks', [])
        if marks:
            entities = [m.doc.entitydb[h] for h in marks]
            if any(e.dxftype() != 'LINE' or any(floor_of(p[0]) != fl['level'] for p in P(e)) for e in entities):
                raise ValueError(f"Fixture marks don't belong to floor: {row['id']}")
            xs, ys = zip(*(pt for e in entities for pt in P(e)))
            x, y, X, Y = min(xs), min(ys), max(xs), max(ys)
        else:
            x, y, X, Y = row['boundsDxf']
        corners = [tf(pt, fl['level']) for pt in ((x, y), (X, y), (X, Y), (x, Y))]
        footprint = Polygon(corners)
        props = {k: row[k] for k in ('mount', 'height', 'base') if k in row}
        # Photo-only/inferred rows with a measured room anchor may be nudged;
        # plan marks are never moved. Unanchored legacy rows stay subject to the gate.
        inferred = not marks and ('inferred' in row.get('source', '').lower() or 'fpg' not in row.get('source', '').lower())
        if inferred and 'roomAnchorDxf' in row:
            anchor = Point(tf(row['roomAnchorDxf'], fl['level']))
            room, = [r for r in fl['rooms'] if Polygon(r['poly']).contains(anchor)]
            fitted = fit_in_room(footprint, Polygon(room['poly']))
            corners = list(fitted.exterior.coords)[:-1]
            footprint = fitted
            props['roomId'] = room['id']
        if (x >= X or y >= Y or not shell.covers(footprint) or row['id'] in ids
                or not row.get('source') or ('height' in row and row['height'] <= 0)):
            raise ValueError(f"Invalid or conflicting fixture evidence: {row['id']}")
        src = ('dxf:' + ','.join(marks) + ' (' + row['source'] + ')') if marks else row['source']
        fl['fixtures'].append(dict(id=row['id'], kind=row['kind'], poly=corners, rot=0, src=src, **props))
        ids.add(row['id'])


room_evidence = json.loads(Path(__file__).with_name('room_evidence.json').read_text())
fixture_path = Path(os.environ.get('PLAN_FIXTURE_EVIDENCE', Path(__file__).with_name('fixture_evidence.json')))
fixture_evidence = json.loads(fixture_path.read_text()) if fixture_path.exists() else []
floors = []
for f in (0, 1):
    walls, openings, stairs, runs, fixtures, wide = build_floor(f)
    floors.append(dict(level=f, z=0 if f == 0 else 10.0, ceiling=10.0, walls=walls, openings=openings, stairs=stairs, fixtures=fixtures, _runs=runs, _wide=wide))
# outline: convex-ish union of exterior-ish wall geometry (concave hull via buffer)
for fl in floors:
    f = fl['level']
    fl['outline'] = derive_outline(fl['walls'], fl.pop('_wide'))
    mark_exterior(fl['walls'], fl['outline'])
    # a glazing/jamb symbol on an interior wall is a sliding/bifold door (closets), never a window: windows need outside air
    extw = {w['id'] for w in fl['walls'] if w.get('exterior')}
    for o in fl['openings']:
        if o['kind'] == 'window' and o['wall'] not in extw: o['kind'] = 'door'
    print('gap doors', gap_doors(f, fl['walls'], fl['openings']))
    print('stub doors', stub_doors(f, fl['walls'], fl['openings']))
    fl['rooms'] = rooms_for(f, fl['walls'], fl['openings'], fl['_runs'], fl['outline'])
    apply_fixture_evidence(fl, fixture_evidence)
    name_rooms(fl, fl['outline'])
    apply_room_evidence(fl, room_evidence)
    for o in fl['openings']: o.pop('_gap')
    fl.pop('_runs')
house = dict(orientation={"xBearingDeg": 30}, source=Path(src).name, units_per_ft=12, floors=floors, carport=None)
out = Path(os.environ.get('PLAN_OUTPUT', root / 'pipeline/out/liveoak')); out.mkdir(parents=True, exist_ok=True)
(out / 'house.json').write_text(json.dumps(house, indent=1))

# overlay
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, axs = plt.subplots(1, 2, figsize=(26, 12))
for fl, ax in zip(floors, axs):
    f = fl['level']
    for l in lines:
        if floor_of(l['a'][0]) == f:
            (x0, y0), (x1, y1) = tf(l['a'], f), tf(l['b'], f); ax.plot([x0, x1], [y0, y1], color='#bbb', lw=.4)
    for r in fl['rooms']:
        xs, ys = zip(*r['poly']); ax.fill(xs, ys, alpha=.12)
        c = Polygon(r['poly']).representative_point(); ax.text(c.x, c.y, r['name'], ha='center', fontsize=7)
    for w in fl['walls']: ax.plot([w['a'][0], w['b'][0]], [w['a'][1], w['b'][1]], 'k', lw=max(1, w['t'] * 6))
    wm = {w['id']: w for w in fl['walls']}
    for o in fl['openings']:
        w = wm[o['wall']]; L = math.dist(w['a'], w['b']); ux, uy = (w['b'][0]-w['a'][0])/L, (w['b'][1]-w['a'][1])/L
        p0 = (w['a'][0]+ux*o['at'], w['a'][1]+uy*o['at']); p1 = (p0[0]+ux*o['width'], p0[1]+uy*o['width'])
        ax.plot([p0[0], p1[0]], [p0[1], p1[1]], color={'door': 'red', 'window': 'blue'}.get(o['kind'], 'orange'), lw=4)
    for x in fl['fixtures']:
        xs, ys = zip(*(x['poly'] + [x['poly'][0]])); ax.plot(xs, ys, 'm', lw=1.5); ax.text(xs[0], ys[0], x['kind'], color='m', fontsize=6)
    for s in fl['stairs']:
        xs, ys = zip(*(s['poly'] + [s['poly'][0]])); ax.plot(xs, ys, 'g', lw=2)
    ax.set_aspect('equal'); ax.set_title(f"floor {f}")
fig.savefig(out / 'parse_overlay.png', dpi=80, bbox_inches='tight')
for fl in floors:
    k = collections.Counter(o['kind'] for o in fl['openings'])
    print('  fixtures', dict(collections.Counter(x['kind'] for x in fl['fixtures'])))
    print(f"floor {fl['level']}: walls={len(fl['walls'])} doors={k['door']} windows={k['window']} other_open={k['opening']} stairs={len(fl['stairs'])} rooms={len(fl['rooms'])} named={sum(r['name']!='other' for r in fl['rooms'])}")
print('runtime %.2fs' % (time.time() - T0))
