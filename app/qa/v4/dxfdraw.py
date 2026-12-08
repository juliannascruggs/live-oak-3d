import ezdxf,glob,sys
from PIL import Image,ImageDraw,ImageFont
m=ezdxf.readfile(glob.glob('source/*.dxf')[0]).modelspace()
L=[(e.dxf.start,e.dxf.end) for e in m if e.dxftype()=='LINE']
T=[(e.dxf.insert,e.dxf.text) for e in m if e.dxftype()=='TEXT']
def draw(name,x0,x1,ya,yb,S=8):
    W=int((x1-x0)*S);H=int((yb-ya)*S)
    im=Image.new('RGB',(W,H),'white');d=ImageDraw.Draw(im);f=ImageFont.load_default(size=22)
    for a,b in L:
        if max(a.x,b.x)<x0 or min(a.x,b.x)>x1 or max(a.y,b.y)<ya or min(a.y,b.y)>yb: continue
        d.line([((a.x-x0)*S,(yb-a.y)*S),((b.x-x0)*S,(yb-b.y)*S)],fill='black',width=1)
    for p,t in T:
        if x0<=p.x<=x1 and ya<=p.y<=yb: d.text(((p.x-x0)*S,(yb-p.y)*S-22),t,fill='red',font=f)
    for gx in range(int(x0//50+1)*50,int(x1),50):
        d.text(((gx-x0)*S,5),str(gx),fill='blue',font=f); d.line([((gx-x0)*S,0),((gx-x0)*S,30)],fill='blue')
    for gy in range(int(ya//50+1)*50,int(yb),50):
        d.text((5,(yb-gy)*S),str(gy),fill='blue',font=f); d.line([(0,(yb-gy)*S),(30,(yb-gy)*S)],fill='blue')
    im.save(name)
if __name__=='__main__':
    a=list(map(float,sys.argv[2:6]));draw(sys.argv[1],*a,S=float(sys.argv[6]))
