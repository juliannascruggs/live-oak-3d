"""Deterministic DXF -> house.json. No AI. Units: DXF 12/ft -> feet."""
import ezdxf, glob, json, math, time, collections
from pathlib import Path
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import polygonize, unary_union
T0 = time.time()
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

def walls_for(ls):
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
                if d > 9.01: break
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

def build_floor(f):
    ls = [l for l in lines if floor_of(l['a'][0]) == f]
    runs = walls_for(ls)
    # bridge gaps between collinear runs (<=72in) as openings -> single wall runs w/ gaps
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
    return walls, openings, stairs, runs

def mark_exterior(walls, outline):
    if not outline: return
    poly = Polygon(outline); ring = poly.exterior
    for w in walls:
        mid = Point((w['a'][0]+w['b'][0])/2, (w['a'][1]+w['b'][1])/2)
        w['exterior'] = ring.distance(mid) < 0.6

def snap_extend(walls, reach=8 / 12):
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

def rooms_for(f, walls, openings, runs, outline):
    geoms = snap_extend(walls)
    # close doorway/window gaps with spans
    for o in openings:
        r1, lo, hi = o['_gap']
        geoms.append(LineString([tf(to_xy(r1, lo), f), tf(to_xy(r1, hi), f)]))
    th = [w['t'] for w in walls] + [0.4] * len(geoms)
    bands = [g.buffer(max(t, 0.25) / 2, cap_style=2) for g, t in zip(geoms, th)]
    net = unary_union(bands).buffer(0.12)          # weld corners / tiny gaps
    holes = [Polygon(i) for pg in (net.geoms if hasattr(net, 'geoms') else [net]) for i in pg.interiors]
    polys = [h.buffer(0.12) for h in holes if h.area > 8]   # undo weld; rooms touch wall faces
    out = []
    tx = [(t, tf((x, y), f)) for t, x, y in texts if floor_of(x) == f]
    for i, p in enumerate(polys):
        labels = [t for t, q in tx if p.contains(Point(q)) and not any(ch.isdigit() for ch in t)]
        name = 'stair' if any(t.lower() in ('up', 'dn') for t in labels) else 'other'
        out.append(dict(id=f'r{f}_{i+1}', name=name, label=labels or None, poly=[[round(x, 3), round(y, 3)] for x, y in p.exterior.coords],
                        src='dxf:' + ','.join(sorted({h for w in walls if p.buffer(0.3).intersects(LineString([w['a'], w['b']])) for h in w['src'][4:].split(',')}))[:200]))
    return out

def derive_outline(walls, close=1.2):
    """True exterior footprint: union of wall bands, morphologically closed, holes filled, rectilinear-simplified."""
    g = unary_union([LineString([w['a'], w['b']]).buffer(w['t'] / 2 + 0.02, cap_style=2) for w in walls])
    g = g.buffer(close, join_style=2).buffer(-close, join_style=2)
    big = max(g.geoms, key=lambda p: p.area) if hasattr(g, 'geoms') else g
    poly = Polygon(big.exterior).simplify(0.15)
    return [[round(x, 3), round(y, 3)] for x, y in poly.exterior.coords][:-1]

