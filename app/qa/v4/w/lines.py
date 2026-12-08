import ezdxf,glob,json,sys
from PIL import Image,ImageDraw
m=ezdxf.readfile(glob.glob('source/*.dxf')[0]).modelspace()
y0=m.doc.entitydb['2'].dxf.start.y
def pt(x,y,f): 
    if f: x,y=x-779,y-176.62265935644336
    return ((x-113)/12,(y0-y)/12)
L=[(e.dxf.start,e.dxf.end,e.dxf.handle) for e in m if e.dxftype()=='LINE']
out={}
for f in (0,1):
    out[f]=[]
    for a,b,h in L:
        p,q=pt(a.x,a.y,f),pt(b.x,b.y,f)
        out[f].append([round(p[0],2),round(p[1],2),round(q[0],2),round(q[1],2),h])
json.dump(out,open('app/qa/v4/w/lines.json','w'))
def render(f,x0,x1,z0,z1,S,name):
    # z0<z1 : z in feet (negative=back). draw with front(z=0) at bottom
    im=Image.new('RGB',(int((x1-x0)*S),int((z1-z0)*S)),'white');d=ImageDraw.Draw(im)
    X=lambda x:(x-x0)*S; Y=lambda z:(z-z0)*S  # more negative z (back) at top
    for g in range(int(x0),int(x1)+1):
        d.line([X(g),0,X(g),im.size[1]],fill=(255,200,200) if g%5 else (255,120,120));
        if g%5==0:d.text((X(g)+2,2),str(g),fill='red')
    for g in range(int(z0),int(z1)+1):
        d.line([0,Y(g),im.size[0],Y(g)],fill=(200,200,255) if g%5 else (120,120,255));
        if g%5==0:d.text((2,Y(g)+2),str(g),fill='blue')
    for a in out[f]:
        if max(a[0],a[2])<x0 or min(a[0],a[2])>x1 or max(a[1],a[3])<z0 or min(a[1],a[3])>z1:continue
        d.line([X(a[0]),Y(a[1]),X(a[2]),Y(a[3])],fill='black',width=1)
    im.save(name)
if __name__=='__main__':
    f=int(sys.argv[1]);x0,x1,z0,z1=map(float,sys.argv[2:6]);S=float(sys.argv[6]);render(f,x0,x1,z0,z1,S,sys.argv[7])
