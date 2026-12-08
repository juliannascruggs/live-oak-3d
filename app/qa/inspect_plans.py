from PIL import Image,ImageOps
from pathlib import Path
import sys
for n in sys.argv[1:]:
 p=Path(n)
 im=Image.open(p).convert('L')
 if im.height>im.width: im=im.rotate(90,expand=True)
 im.thumbnail((1300,880))
 print(p, im.size)
 w,h=im.size
 for j in range(38):
  line=''
  for i in range(114):
   v=im.crop((i*w//114,j*h//38,(i+1)*w//114,(j+1)*h//38)).histogram()
   d=sum(v[:170])/sum(v)
   line+=' ' if d<.018 else '.' if d<.075 else ':' if d<.16 else '#' if d<.32 else '█'
  print(line)
