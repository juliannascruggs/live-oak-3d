import json
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
h=json.load(open('pipeline/out/liveoak/house.json'))
for f in h['floors']:
    g=unary_union([LineString([w['a'],w['b']]).buffer(w['t']/2,cap_style=2) for w in f['walls']]+[Polygon(r['poly']) for r in f['rooms']])
    for c in (0.5,2,4,6):
        o=g.buffer(c,join_style=2).buffer(-c,join_style=2)
        from shapely.geometry import MultiPolygon
        ps=list(o.geoms) if hasattr(o,'geoms') else [o]
        big=max(ps,key=lambda p:p.area); fl=Polygon(big.exterior)
        print(f['level'],c,round(fl.area),len(fl.simplify(.2).exterior.coords),[tuple(map(round,fl.bounds))])
    print(g.bounds)
    for r in f['rooms']: print('  ',r['id'],r['name'],round(Polygon(r['poly']).area),r.get('fixtures'))
