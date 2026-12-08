import ezdxf,glob,sys,math
m=ezdxf.readfile(glob.glob('source/*.dxf')[0]).modelspace()
x0,x1,ya,yb,c=map(float,sys.argv[1:6])
cols=int((x1-x0)/c);rows=int((yb-ya)/c)
g=[[' ']*cols for _ in range(rows)]
def put(x,y,ch):
    i=int((x-x0)/c);j=int((yb-y)/c)
    if 0<=i<cols and 0<=j<rows:
        o=g[j][i]
        g[j][i]=ch if o in ' .' or ch not in '.' else o
for e in m:
    if e.dxftype()!='LINE':continue
    a,b=e.dxf.start,e.dxf.end
    L=math.hypot(a.x-b.x,a.y-b.y)
    n=max(1,int(L/(c/3)))
    ch='-' if abs(a.y-b.y)<.05 else '|' if abs(a.x-b.x)<.05 else '.'
    if L<4 and ch=='.':continue
    for k in range(n+1):
        t=k/n;put(a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t,ch)
for e in m:
    if e.dxftype()=='TEXT':
        p=e.dxf.insert;t=e.dxf.text
        for k,chh in enumerate(t):
            i=int((p.x-x0)/c)+k;j=int((yb-p.y)/c)
            if 0<=i<cols and 0<=j<rows:g[j][i]=chh
# ruler
print('     '+''.join(str(int((x0+i*c)//100%10)) if (x0+i*c)%100<c else ' ' for i in range(cols)))
for j,r in enumerate(g):
    y=yb-j*c
    print(f'{int(y):5d} '+''.join(r) if j%4==0 else '      '+''.join(r))
