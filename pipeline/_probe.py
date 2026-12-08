import sys; sys.path.insert(0,'pipeline')
from _lib_probe import *
from shapely.strtree import STRtree
used=set()
for f in (0,1):
    ls=[l for l in lines if floor_of(l['a'][0])==f]
    for r in walls_for(ls): used|=set(r['h'])
rest=[l for l in lines if l['h'] not in used and l['c']==0]
print(len(lines),len(rest))
G=[LineString([l['a'],l['b']]) for l in rest]
tree=STRtree(G); par=list(range(len(G)))
def fd(i):
    while par[i]!=i: par[i]=par[par[i]]; i=par[i]
    return i
for i,g in enumerate(G):
    for j in tree.query(g.buffer(1.0)):
        if j!=i and g.distance(G[j])<1.0: par[fd(i)]=fd(j)
comp=collections.defaultdict(list)
for i in range(len(G)): comp[fd(i)].append(i)
print(len(comp))
rows=[]
for k,v in comp.items():
    u=unary_union([G[i] for i in v]); x0,y0,x1,y1=u.bounds
    rows.append((len(v),round(x1-x0),round(y1-y0),round(x0),round(y0)))
rows.sort(key=lambda r:-r[0])
for r in rows[:100]:print(r)
print('----')
small=[]
for k,v in comp.items():
    u=unary_union([G[i] for i in v]); x0,y0,x1,y1=u.bounds
    w,h=x1-x0,y1-y0
    if max(w,h)<=140 and max(w,h)>=3 and len(v)>=1:
        small.append((u,len(v)))
# merge touching within 4in
changed=True
items=[(u,n) for u,n in small]
while changed:
    changed=False
    for i in range(len(items)):
        for j in range(i+1,len(items)):
            if items[i][0].distance(items[j][0])<4 or items[i][0].envelope.intersects(items[j][0].envelope) and (items[i][0].envelope.contains(items[j][0].envelope) or items[j][0].envelope.contains(items[i][0].envelope)):
                items[i]=(unary_union([items[i][0],items[j][0]]),items[i][1]+items[j][1]); items.pop(j); changed=True;break
        if changed:break
for u,n in sorted(items,key=lambda t:t[0].bounds[0]):
    x0,y0,x1,y1=u.bounds
    if n>=3 and max(x1-x0,y1-y0)>=8: print(floor_of(x0),n,'%.0fx%.0f'%(x1-x0,y1-y0),'at',tf((x0,y0),floor_of(x0)))
