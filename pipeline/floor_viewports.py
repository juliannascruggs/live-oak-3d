"""Split side-by-side architectural plans with independent level captions."""
import re

import pymupdf

from auto_permit_roof import printed_scales
from design_frontage import text_lines


class Viewport:
    def __init__(self, page, bounds):
        self.page, self.rect = page, pymupdf.Rect(bounds)

    def __getattr__(self, name):
        return getattr(self.page, name)

    def get_text(self, *args, **kwargs):
        return self.page.get_text(*args, clip=self.rect, **kwargs)

    def get_drawings(self, *args, **kwargs):
        return [d for d in self.page.get_drawings(*args, **kwargs) if self.rect.contains(d['rect'])]


def split_viewports(page):
    """Read two level captions and independently associate each scale line.

    Partition at a whitespace strip between clusters of long structural ink;
    title centroids are not viewport centers. Reject unsupported layouts.
    """
    rows=list(text_lines(page))
    builder = any(re.fullmatch(r'FLOOR PLANS\s*-\s*(?:[A-Z0-9 -]+)?',t)
                  and x>.88*page.rect.width for t,(x,_) in rows)
    caption = (r'(1ST|FIRST|LOWER|2ND|SECOND|UPPER) (?:LEVEL )?FLOOR\s*-\s*([A-Z0-9]+)'
               if builder else r'(1ST|FIRST|LOWER|2ND|SECOND|UPPER) (?:LEVEL )?FLOOR PLAN')
    hits=[(m,x,y) for t,(x,y) in rows if (m:=re.fullmatch(caption,t))
          and (.52 if builder else .70)*page.rect.height<y<page.rect.height]
    if builder and len({m[2] for m,_,_ in hits}) != 1:
        return ()
    titles=[(0 if m[1] in ('1ST','FIRST','LOWER') else 1,x,y) for m,x,y in hits]
    if len(titles)!=2 or len({r[0] for r in titles})!=2:
        return ()
    titles.sort(key=lambda r:r[1]); (_,x,y),(_,u,v)=titles
    spacing=u-x
    if spacing<page.rect.width*.22 or abs(y-v)>page.rect.height*.05:
        return ()
    bottom=min(y,v)-page.rect.height*.012
    # Builder captions are aligned near each plan's right edge, not centered.
    target=x+(.19 if builder else .69)*spacing
    start=x+(.04 if builder else .54)*spacing
    end=x+(.52 if builder else .86)*spacing
    paths=[d['rect'] for d in page.get_drawings() if (d.get('width') or 0)>=.5
           and d['rect'].y1<bottom and max(d['rect'].width,d['rect'].height)>30]
    def cost(c):
        return sum(r.x0-2<c<r.x1+2 for r in paths),abs(c-target)
    cut=min(range(round(start),round(end)),key=cost)
    if cost(cut)[0]>2:
        return ()
    limit=min(page.rect.width,u+.66*spacing)
    views=[]
    for level,a,b in titles:
        scales={s for t,(xx,yy) in rows if abs(xx-a)<.17*spacing and 0<yy-b<page.rect.height*.025 and 'ON 11 X 17' not in t
                for s in printed_scales([(t,())])}
        if len(scales)!=1:
            return ()
        bounds=(0,0,cut,bottom) if a==x else (cut,0,limit,bottom)
        views.append((level,scales.pop(),Viewport(page,bounds)))
    return sorted(views,key=lambda v:v[0])


def plate_stack(doc, pages):
    """Read a repeated written lower plate / floor band / upper plate chain."""
    values={}
    pattern=re.compile(r'''(\d+)'\s*-\s*(\d+)"\s*TOP OF PLATE\s+(\d+)'\s*-\s*(\d+)"\s+(\d+)'\s*-\s*(\d+)"\s*TOP OF PLATE''',re.I)
    for n in pages:
        for row in doc[n-1].get_text('blocks'):
            match=pattern.fullmatch(' '.join(row[4].split()))
            if not match:
                continue
            a,b,c,d,e,f=map(int,match.groups())
            if all(i<12 for i in (b,d,f)) and 7<=a<=13 and c<=2 and 7<=e<=13:
                values.setdefault((a+b/12,c+d/12,e+f/12),set()).add(n)
    if len(values)==1:
        stack,pages=next(iter(values.items()))
        if len(pages)>=2:
            # PDF extraction orders an elevation's columns by drawing order,
            # not by elevation. Check that the written lower value is lower.
            return (*stack, 'pdf:'+','.join(f'p{n}' for n in sorted(pages))+':written plate and floor assembly chain')
    return None
