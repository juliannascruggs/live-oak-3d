import sys; sys.path.insert(0,'pipeline')
from _lib_probe import *
for f in (0,1):
    ls=[l for l in lines if floor_of(l['a'][0])==f and l['c']==0 and math.dist(l['a'],l['b'])>=24]
    g=unary_union([LineString([tf(l['a'],f),tf(l['b'],f)]) for l in ls])
    for c in (0.5,1,1.5,2.5):
        o=g.buffer(c,join_style=2).buffer(-c+0.1,join_style=2)
        ps=list(o.geoms) if hasattr(o,'geoms') else [o]
        ps.sort(key=lambda p:-p.area)
        print(f,c,[ (round(Polygon(p.exterior).area),tuple(round(v) for v in p.bounds)) for p in ps[:3]])
