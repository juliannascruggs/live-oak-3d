#!/usr/bin/env python3
"""validate.py <dir> [--acceptance path]  -- rule checks R1-R8 + acceptance tests.
Run: uv run -q --with shapely python pipeline/validate.py pipeline/out/liveoak
Loads house.json / facades.json / site.json (whichever exist). Exit 1 on any FAIL.

Acceptance check types (tests/liveoak_acceptance.json, field "check"):
  room_exists        {room, floor}
  room_has_door      {room, floor}             every room of that name on floor has a door opening
  fixture_in_room    {kind, room, floor, min?} fixtures of kind whose centroid is inside a room of that name
  fixture_on_floor   {kind, floor, min?}
  stairs_not_in      {rooms:[names]}           no stair polygon overlaps those rooms (any floor)
  stairs_exist       {floor}
  no_wall_in_room    {room, floor}             no interior wall segment crosses the room interior
  opening_min        {kind, floor, min}        count of openings (house.json)
  material_only      {side:'*'|n/s/e/w|list, floor, materials}  facade zones restricted to the list
  material_absent    {materials}               listed materials/colors nowhere in facades/site
  material_present   {side, floor, material}
  facade_openings_min{side, floor, min}        openings_seen in facades.json
  sconces_min        {side, floor, min}
  ledges_min         {side, min}               count of horizontal ledges
  projection         {kind, material?, min?}   facades projections, any side
  upper_overhangs    {}                        upper outline sticks past lower, lower not recessed
  carport_side_open  {side}                    no carport wall / panel on that side
  carport_post       {corner:'NW'|..}          carport post near that corner
  no_fence_in_carport{}                        no fence line inside carport polygon
  walk_exists        {from:'carport', to:'door'}  a walk polygon exists
  object_absent      {kind}                    no site/house object with that kind (e.g. 'post_on_walk')
  count_min          {path, min}               generic: len of a json list e.g. 'site.walks'
"""
import json, sys, os, math
from collections import deque
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union

PALETTE = {"stucco_white", "cmu_gray", "wood_black", "wood_light", "glass", "metal_black"}
# colors forbidden regardless of palette
FORBIDDEN_SUBSTR = ("blue",)
SIDEV = {"n": "north", "s": "south", "e": "east", "w": "west"}
ROOMS_NEED_DOOR = {"bedroom", "bath", "powder", "closet", "laundry"}

RESULTS = []  # (num, name, status, detail)


def rec(name, status, detail=""):
    RESULTS.append((len(RESULTS) + 1, name, status, detail))


def load(d, n):
    p = os.path.join(d, n)
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return None


def poly(pts):
    try:
        p = Polygon(pts)
        return p if p.is_valid else p.buffer(0)
    except Exception:
        return Polygon()


def sides(v):
    if v in (None, "*"):
        return list(SIDEV.values())
    if isinstance(v, str):
        v = [v]
    return [SIDEV.get(x, x) for x in v]


def walk_objs(o, path=""):
    """yield (path, dict) for every dict that looks like an object (has id/kind/poly/at/line/material)."""
    if isinstance(o, dict):
        if any(k in o for k in ("id", "poly", "line", "material", "at", "a")) and not any(
                k in o for k in ("floors", "sides", "lot_only")):
            yield path, o
        for k, v in o.items():
            yield from walk_objs(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk_objs(v, f"{path}[{i}]")


def floors_of(house):
    return {f["level"]: f for f in (house or {}).get("floors", [])}


def wall_line(w):
    return LineString([w["a"], w["b"]])


def wall_poly(w):
    return wall_line(w).buffer(max(w.get("t", 0.4), 0.05) / 2, cap_style=2)


def room_door_info(fl):
    """returns {room_id: [opening ids]} where opening's wall borders room."""
    walls = {w["id"]: w for w in fl.get("walls", [])}
    out = {r["id"]: [] for r in fl.get("rooms", [])}
    for o in fl.get("openings", []):
        if o.get("kind") not in ("door", "opening", "slider"):
            continue
        w = walls.get(o["wall"])
        if not w:
            continue
        wp = wall_line(w).buffer(max(w.get("t", 0.4), 0.05) / 2 + 0.3)
        for r in fl.get("rooms", []):
            if poly(r["poly"]).intersects(wp) and poly(r["poly"]).intersection(wp).area > 0.01:
                out[r["id"]].append(o["id"])
    return out


def door_rooms(fl):
    """for each door opening, which rooms it touches (as the wall's two sides)."""
    walls = {w["id"]: w for w in fl.get("walls", [])}
    res = {}
    for o in fl.get("openings", []):
        if o.get("kind") not in ("door", "opening", "slider"):
            continue
        w = walls.get(o["wall"])
        if not w:
            continue
        wp = wall_line(w).buffer(max(w.get("t", 0.4), 0.05) / 2 + 0.3)
        res[o["id"]] = (o, w, [r["id"] for r in fl.get("rooms", [])
                               if poly(r["poly"]).intersection(wp).area > 0.01])
    return res


# ---------------------------------------------------------------- R checks
def chk_r1(house, fac, site):
    miss = []
    for name, data in (("house", house), ("facades", fac), ("site", site)):
        if data is None:
            continue
        for p, o in walk_objs(data):
            if "src" not in o or not o["src"]:
                # only count objects with real geometry/material payload
                if any(k in o for k in ("poly", "line", "a", "at", "material", "wall")):
                    miss.append(f"{name}{p}")
    # site lists of bare polygons (lot/driveway) are allowed to cite src at top level
    if not any(d is not None for d in (house, fac, site)):
        return rec("R1 every object has src", "SKIP", "no data")
    rec("R1 every object has src", "FAIL" if miss else "PASS",
        f"{len(miss)} unsourced: {miss[:6]}" if miss else "all sourced")


def chk_walls(house):
    if not house:
        return rec("R2 walls no overlap/duplicate", "SKIP", "no house.json")
    bad = []
    for fl in house["floors"]:
        ws = fl.get("walls", [])
        for i in range(len(ws)):
            for j in range(i + 1, len(ws)):
                a, b = ws[i], ws[j]
                la, lb = wall_line(a), wall_line(b)
                if la.length < 1e-6 or lb.length < 1e-6:
                    continue
                # duplicate / collinear overlap
                inter = wall_poly(a).intersection(wall_poly(b)).area
                small = min(wall_poly(a).area, wall_poly(b).area)
                if inter > 0.5 * small:
                    bad.append(f"L{fl['level']}:{a['id']}~{b['id']}")
    rec("R2 walls no overlap/duplicate", "FAIL" if bad else "PASS",
        f"{len(bad)} overlapping: {bad[:6]}" if bad else "none")


def chk_reach(house):
    if not house:
        return rec("R2 all rooms reachable from exterior door", "SKIP", "no house.json")
    bad = []
    for fl in house["floors"]:
        rooms = fl.get("rooms", [])
        if not rooms:
            continue
        dr = door_rooms(fl)
        adj = {r["id"]: set() for r in rooms}
        ext = set()
        for oid, (o, w, rs) in dr.items():
            if w.get("exterior") and o.get("kind") in ("door", "slider"):
                ext.update(rs)
            for a in rs:
                for b in rs:
                    if a != b:
                        adj[a].add(b)
        start = set(ext)
        if fl["level"] > 0:  # upper floors: entered via stair room / any stairs
            start |= {r["id"] for r in rooms if r["name"] in ("stair", "hall")
                      and any(poly(s["poly"]).intersects(poly(r["poly"])) for s in fl.get("stairs", []))}
            if not start and fl.get("stairs"):
                start = {r["id"] for r in rooms if any(
                    poly(s["poly"]).intersects(poly(r["poly"])) for s in fl["stairs"])}
        seen, q = set(start), deque(start)
        while q:
            x = q.popleft()
            for y in adj[x]:
                if y not in seen:
                    seen.add(y); q.append(y)
        un = [f"L{fl['level']}:{r['id']}({r['name']})" for r in rooms
              if r["id"] not in seen and r["name"] not in ("carport",)]
        bad += un
    rec("R2 all rooms reachable from exterior door", "FAIL" if bad else "PASS",
        f"unreachable: {bad}" if bad else "all reachable")


def chk_doors(house):
    if not house:
        return rec("R2 bedroom/bath/powder/closet/laundry have door", "SKIP", "no house.json")
    bad = []
    for fl in house["floors"]:
        info = room_door_info(fl)
        for r in fl.get("rooms", []):
            if r["name"] in ROOMS_NEED_DOOR and not [o for o in info[r["id"]]
                                                     if _is_door(fl, o)]:
                bad.append(f"L{fl['level']}:{r['id']}({r['name']})")
    rec("R2 bedroom/bath/powder/closet/laundry have door", "FAIL" if bad else "PASS",
        f"no door: {bad}" if bad else "all have door")


def _is_door(fl, oid):
    for o in fl.get("openings", []):
        if o["id"] == oid:
            return o.get("kind") in ("door", "opening")
    return False


def chk_stairs(house):
    if not house:
        return rec("R2 stairs not inside bedroom/bath", "SKIP", "no house.json")
    bad = []
    for fl in house["floors"]:
        for s in fl.get("stairs", []):
            sp = poly(s["poly"])
            for r in fl.get("rooms", []):
                if r["name"] in ("bedroom", "bath", "powder") and sp.area > 0 and \
                        sp.intersection(poly(r["poly"])).area > 0.25 * sp.area:
                    bad.append(f"L{fl['level']}:{s['id']} in {r['id']}({r['name']})")
    rec("R2 stairs not inside bedroom/bath", "FAIL" if bad else "PASS", "; ".join(bad) or "ok")


def chk_toilet(house):
    if not house:
        return rec("R3 bath/powder have toilet", "SKIP", "no house.json")
    if not any(fl.get("fixtures") for fl in house["floors"]):
        return rec("R3 bath/powder have toilet", "SKIP", "no fixtures in model")
    bad = []
    for fl in house["floors"]:
        for r in fl.get("rooms", []):
            if r["name"] in ("bath", "powder"):
                rp = poly(r["poly"])
                if not any(f["kind"] == "toilet" and rp.buffer(0.3).contains(poly(f["poly"]).centroid)
                           for f in fl.get("fixtures", [])):
                    bad.append(f"L{fl['level']}:{r['id']}")
    rec("R3 bath/powder have toilet", "FAIL" if bad else "PASS", f"no toilet: {bad}" if bad else "ok")


def all_materials(fac, site):
    mats = set()
    for p, o in walk_objs(fac or {}):
        if "material" in o and isinstance(o["material"], str):
            mats.add(o["material"])
    for p, o in walk_objs(site or {}):
        for k in ("material", "kind"):
            if isinstance(o.get(k), str):
                pass
        if isinstance(o.get("material"), str):
            mats.add(o["material"])
    return mats


def chk_palette(house, fac, site):
    if fac is None and site is None and house is None:
        return rec("R4 materials in fixed palette, no blue", "SKIP", "no data")
    mats = all_materials(fac, site)
    if house:
        for p, o in walk_objs(house):
            if isinstance(o.get("material"), str):
                mats.add(o["material"])
    bad = sorted(m for m in mats if m not in PALETTE or any(s in m.lower() for s in FORBIDDEN_SUBSTR))
    rec("R4 materials in fixed palette, no blue", "FAIL" if bad else "PASS",
        f"bad: {bad}" if bad else f"used {sorted(mats)}")


def chk_cantilever(house):
    if not house or len(house["floors"]) < 2:
        return rec("R5 upper overhang is cantilever not recess", "SKIP", "need 2 floors")
    fl = sorted(house["floors"], key=lambda f: f["level"])
    lo, up = poly(fl[0]["outline"]), poly(fl[1]["outline"])
    over = up.difference(lo).area
    # recess = lower area not under upper, where the plan has lower walls that are set back is allowed;
    # flag when the lower outline has a notch (concavity) fully covered by the upper outline.
    notch = lo.convex_hull.difference(lo).intersection(up)
    bad = notch.area > 1.0
    rec("R5 upper overhang is cantilever not recess", "FAIL" if bad else "PASS",
        f"overhang {over:.0f} sf; ground-floor notch under upper {notch.area:.0f} sf" if bad
        else f"overhang {over:.0f} sf, no punched-in notch")


def chk_roof(house):
    if not house:
        return rec("R5 roof coverage has no holes", "SKIP", "no house.json")
    outs = [poly(f["outline"]) for f in house["floors"]]
    if house.get("carport"):
        outs.append(poly(house["carport"]["poly"]))
    u = unary_union(outs)
    holes = []
    for g in (u.geoms if hasattr(u, "geoms") else [u]):
        holes += [Polygon(i).area for i in g.interiors]
    rec("R5 roof coverage has no holes", "FAIL" if holes else "PASS",
        f"holes {holes}" if holes else "union solid")


def chk_site_src(site):
    if not site:
        return rec("R6 site objects sourced (trees/fences/neighbors)", "SKIP", "no site.json")
    bad = []
    for k in ("neighbors", "trees", "fences"):
        for i, o in enumerate(site.get(k, [])):
            if not o.get("src"):
                bad.append(f"{k}[{i}]")
    rec("R6 site objects sourced (trees/fences/neighbors)", "FAIL" if bad else "PASS",
        f"unsourced {bad}" if bad else "ok")


# ---------------------------------------------------------------- acceptance
class Ctx:
    def __init__(s, house, fac, site):
        s.house, s.fac, s.site = house, fac, site
        s.floors = floors_of(house)


def need(ctx, which):
    return getattr(ctx, which) is not None


def zones(ctx, side, floor):
    fl = ((ctx.fac or {}).get("sides", {}).get(side, {}).get("floors", {}).get(str(floor)))
    return (fl or {}).get("zones", []), fl


def rooms_named(fl, name):
    return [r for r in fl.get("rooms", []) if r["name"] == name]


def run_check(c, ctx):
    if isinstance(c, list):  # conjunction
        rs = [run_check(x, ctx) for x in c]
        st = "FAIL" if any(r[0] == "FAIL" for r in rs) else ("SKIP" if any(r[0] == "SKIP" for r in rs) else "PASS")
        return st, " | ".join(f"{r[0]}:{r[1]}" for r in rs)
    c = dict(c)
    if c.get("side") == "street_front":
        c["side"] = ((ctx.fac or {}).get("orientation") or {}).get("street_front", "north")
    t = c["type"]
    if t == "manual":
        return "SKIP", c.get("note", "needs render-vs-photo comparison")
    if t == "carport_wall_axis":
        cp = (ctx.house or {}).get("carport") or (ctx.site or {}).get("carport")
        if not cp or not cp.get("walls"):
            return "SKIP", "no carport walls"
        ws = [w for w in cp["walls"] if "a" in w]
        bad = [w.get("id", "?") for w in ws if abs(w["b"][1]-w["a"][1]) <= abs(w["b"][0]-w["a"][0])]
        return ("FAIL" if bad else "PASS"), f"east-west walls {bad}" if bad else "all run N-S"
    # returns (status, detail)
    h = ctx.house
    if t in ("room_exists", "room_has_door", "fixture_in_room", "fixture_on_floor", "stairs_not_in",
             "stairs_exist", "no_wall_in_room", "opening_min", "upper_overhangs"):
        if not h:
            return "SKIP", "no house.json"
    if t in ("material_only", "material_present", "facade_openings_min", "sconces_min",
             "ledges_min", "projection"):
        if not ctx.fac:
            return "SKIP", "no facades.json"
    if t in ("carport_side_open", "carport_post", "no_fence_in_carport", "walk_exists"):
        if not (ctx.site or (h and h.get("carport"))):
            return "SKIP", "no site/carport data"

    if t == "room_exists":
        fl = ctx.floors.get(c["floor"])
        ok = fl and rooms_named(fl, c["room"])
        return ("PASS" if ok else "FAIL"), f"{c['room']} on floor {c['floor']}"
    if t == "room_has_door":
        fl = ctx.floors.get(c["floor"])
        rs = rooms_named(fl, c["room"]) if fl else []
        if not rs:
            return "FAIL", f"no {c['room']} on floor {c['floor']}"
        info = room_door_info(fl)
        bad = [r["id"] for r in rs if not [o for o in info[r["id"]] if _is_door(fl, o)]]
        return ("FAIL" if bad else "PASS"), f"doorless: {bad}" if bad else f"{len(rs)} room(s) have doors"
    if t == "fixture_in_room":
        fl = ctx.floors.get(c["floor"], {})
        n = 0
        for r in rooms_named(fl, c["room"]):
            rp = poly(r["poly"]).buffer(0.3)
            n += sum(1 for f in fl.get("fixtures", []) if f["kind"] == c["kind"]
                     and rp.contains(poly(f["poly"]).centroid))
        return ("PASS" if n >= c.get("min", 1) else "FAIL"), f"{n} {c['kind']} in {c['room']}"
    if t == "fixture_on_floor":
        fl = ctx.floors.get(c["floor"], {})
        n = sum(1 for f in fl.get("fixtures", []) if f["kind"] == c["kind"])
        return ("PASS" if n >= c.get("min", 1) else "FAIL"), f"{n} {c['kind']}"
    if t == "stairs_not_in":
        bad = []
        for fl in h["floors"]:
            for s in fl.get("stairs", []):
                sp = poly(s["poly"])
                for r in fl.get("rooms", []):
                    if r["name"] in c["rooms"] and sp.intersection(poly(r["poly"])).area > 0.25 * max(sp.area, 1e-9):
                        bad.append(f"{s['id']} in {r['id']}")
        return ("FAIL" if bad else "PASS"), "; ".join(bad) or "ok"
    if t == "stairs_exist":
        fl = ctx.floors.get(c["floor"], {})
        return ("PASS" if fl.get("stairs") else "FAIL"), f"{len(fl.get('stairs', []))} stair(s)"
    if t == "no_wall_in_room":
        fl = ctx.floors.get(c["floor"], {})
        bad = []
        for r in rooms_named(fl, c["room"]):
            core = poly(r["poly"]).buffer(-0.6)
            for w in fl.get("walls", []):
                if not w.get("exterior") and core.intersects(wall_line(w)) and \
                        core.intersection(wall_line(w)).length > 1.0:
                    bad.append(w["id"])
        return ("FAIL" if bad else "PASS"), f"walls inside: {bad}" if bad else "none"
    if t == "opening_min":
        fl = ctx.floors.get(c["floor"], {})
        n = sum(1 for o in fl.get("openings", []) if o["kind"] == c["kind"])
        return ("PASS" if n >= c["min"] else "FAIL"), f"{n} {c['kind']}"
    if t == "upper_overhangs":
        if len(h["floors"]) < 2:
            return "SKIP", "one floor"
        fl = sorted(h["floors"], key=lambda f: f["level"])
        lo, up = poly(fl[0]["outline"]), poly(fl[1]["outline"])
        over = up.difference(lo).area
        notch = lo.convex_hull.difference(lo).intersection(up).area
        ok = over > 1 and notch <= 1
        return ("PASS" if ok else "FAIL"), f"overhang {over:.0f}sf notch {notch:.0f}sf"
    if t == "material_only":
        bad = []
        n = 0
        for sd in sides(c.get("side")):
            zs, fl = zones(ctx, sd, c["floor"])
            n += len(zs)
            bad += [f"{sd}:{z['material']}" for z in zs if z["material"] not in c["materials"]]
        if n == 0:
            return "FAIL", "no zones recorded"
        return ("FAIL" if bad else "PASS"), f"disallowed {sorted(set(bad))}" if bad else f"{n} zones ok"
    if t == "material_absent":
        used = all_materials(ctx.fac, ctx.site)
        bad = [m for m in used if any(a in m.lower() for a in c["materials"])]
        return ("FAIL" if bad else "PASS"), f"present: {bad}" if bad else "absent"
    if t == "material_present":
        zs, _ = zones(ctx, SIDEV.get(c["side"], c["side"]), c["floor"])
        ok = any(z["material"] == c["material"] for z in zs)
        return ("PASS" if ok else "FAIL"), f"{c['material']} on {c['side']} floor {c['floor']}"
    if t in ("facade_openings_min", "sconces_min"):
        key = "openings_seen" if t == "facade_openings_min" else "sconces"
        zs, fl = zones(ctx, SIDEV.get(c["side"], c["side"]), c["floor"])
        n = (fl or {}).get(key, 0) or 0
        return ("PASS" if n >= c["min"] else "FAIL"), f"{key}={n}"
    if t == "ledges_min":
        sd = ctx.fac["sides"].get(SIDEV.get(c["side"], c["side"]), {})
        n = len(sd.get("ledges", []))
        return ("PASS" if n >= c["min"] else "FAIL"), f"{n} ledges"
    if t == "projection":
        n = 0
        for sd in ctx.fac["sides"].values():
            for p in sd.get("projections", []):
                if p.get("kind") == c["kind"] and (not c.get("material") or p.get("material") == c["material"]):
                    n += 1
        return ("PASS" if n >= c.get("min", 1) else "FAIL"), f"{n} {c['kind']} projection(s)"
    if t == "carport_side_open":
        cp = (h or {}).get("carport") or (ctx.site or {}).get("carport")
        if not cp:
            return "SKIP", "no carport data"
        pp = poly(cp["poly"])
        minx, miny, maxx, maxy = pp.bounds
        edge = {"north": box(minx - 1, maxy - 0.8, maxx + 1, maxy + 0.8),
                "south": box(minx - 1, miny - 0.8, maxx + 1, miny + 0.8),
                "east": box(maxx - 0.8, miny - 1, maxx + 0.8, maxy + 1),
                "west": box(minx - 0.8, miny - 1, minx + 0.8, maxy + 1)}[c["side"]]
        bad = [w.get("id", "?") for w in cp.get("walls", []) if
               wall_line(w).intersection(edge).length > 0.5 * max(wall_line(w).length, 1e-9)
               and w.get("kind", "") != "gray_wall_inside"]
        return ("FAIL" if bad else "PASS"), f"enclosing walls {bad}" if bad else "open"
    if t == "carport_post":
        cp = (h or {}).get("carport") or (ctx.site or {}).get("carport")
        if not cp or not cp.get("posts"):
            return "FAIL" if cp else "SKIP", "no posts"
        minx, miny, maxx, maxy = poly(cp["poly"]).bounds
        cx = {"NW": (minx, maxy), "NE": (maxx, maxy), "SW": (minx, miny), "SE": (maxx, miny)}[c["corner"]]
        d = min(math.dist(p, cx) for p in cp["posts"])
        return ("PASS" if d < 2.0 else "FAIL"), f"nearest post {d:.1f}ft from {c['corner']}"
    if t == "no_fence_in_carport":
        cp = (h or {}).get("carport") or (ctx.site or {}).get("carport")
        if not cp or not ctx.site:
            return "SKIP", "no carport/site"
        pp = poly(cp["poly"])
        bad = [i for i, f in enumerate(ctx.site.get("fences", [])) if
               LineString(f["line"]).intersection(pp).length > 1.0]
        return ("FAIL" if bad else "PASS"), f"fences in carport {bad}" if bad else "none"
    if t == "walk_exists":
        n = len((ctx.site or {}).get("walks", []))
        return ("PASS" if n else "FAIL"), f"{n} walk(s)"
    if t == "object_absent":
        hits = []
        for src in (ctx.site, h):
            for p, o in walk_objs(src or {}):
                if o.get("kind") == c["kind"]:
                    hits.append(p)
        return ("FAIL" if hits else "PASS"), f"{hits}" if hits else "absent"
    if t == "count_min":
        top, *rest = c["path"].split(".")
        o = {"site": ctx.site, "house": ctx.house, "facades": ctx.fac}.get(top)
        if o is None:
            return "SKIP", f"no {top}.json"
        for k in rest:
            o = o.get(k) if isinstance(o, dict) else None
        n = len(o or [])
        return ("PASS" if n >= c["min"] else "FAIL"), f"{n}"
    return "FAIL", f"unknown check type {t}"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__); sys.exit(2)
    d = args[0]
    here = os.path.dirname(os.path.abspath(__file__))
    acc = os.path.join(here, "..", "tests", "liveoak_acceptance.json")
    if "--acceptance" in sys.argv:
        acc = sys.argv[sys.argv.index("--acceptance") + 1]
    house, fac, site = load(d, "house.json"), load(d, "facades.json"), load(d, "site.json")
    print(f"validate {d}: house={'Y' if house else 'n'} facades={'Y' if fac else 'n'} site={'Y' if site else 'n'}")
    chk_r1(house, fac, site)
    chk_walls(house); chk_reach(house); chk_doors(house); chk_stairs(house); chk_toilet(house)
    chk_palette(house, fac, site); chk_cantilever(house); chk_roof(house); chk_site_src(site)
    rec("R7 build time <= 20 min", "SKIP", "timing measured by run script, not this file")
    # acceptance
    if os.path.exists(acc) and "--no-acceptance" not in sys.argv:
        ctx = Ctx(house, fac, site)
        for e in json.load(open(acc)):
            try:
                st, det = run_check(e["check"], ctx)
            except Exception as ex:
                st, det = "FAIL", f"error {type(ex).__name__}: {ex}"
            rec(f"ACC#{e['id']:>2} [{e['stage']}] {e['text'][:60]}", st, det)
    else:
        rec("acceptance tests", "SKIP", "none found")
    print(f"{'#':>3} {'STATUS':<5} CHECK -- detail")
    for n, name, st, det in RESULTS:
        print(f"{n:>3} {st:<5} {name} -- {det}")
    c = {s: sum(1 for r in RESULTS if r[2] == s) for s in ("PASS", "FAIL", "SKIP")}
    print(f"TOTAL PASS={c['PASS']} FAIL={c['FAIL']} SKIP={c['SKIP']}")
    sys.exit(1 if c["FAIL"] else 0)


if __name__ == "__main__":
    main()
