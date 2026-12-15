"""Native PDF wall faces and dimension stations for outlined CAD lettering.

All coordinates use PyMuPDF's displayed page frame (including page rotation).
OCR identifies text only; neither wall geometry nor endpoints come from pixels.
"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from statistics import median
import re

from raster_plan import dimension_tokens


class VectorInk:
    def __init__(self, page):
        axes = [set(), set()]
        diagonal = set()
        self.boxes = []
        drawings = page.get_drawings()
        glyphs = []
        for d in drawings:
            r = d['rect']*page.rotation_matrix
            if (d.get('fill') == (0,0,0) or (d['type'] == 's' and
                0 < (d.get('width') or 0) <= .4 and len(d['items']) >= 3)) and (
                1 <= min(r.width,r.height) <= max(r.width,r.height) <= 8):
                glyphs.append(r)
        words = [type(page.rect)(w[:4])*page.rotation_matrix for w in page.get_text('words')
                 if re.fullmatch(r"[0-9'\"./ –-]+", w[4])]
        for path in drawings:
            if path['type'] != 's' or (path.get('dashes') or '[] 0').strip() != '[] 0':
                continue
            width = round(path.get('width') or 0, 3)
            rect = path['rect']*page.rotation_matrix
            if (width >= .55 and len(path['items']) == 1 and
                path['items'][0][0] in ('re', 'qu') and
                4 <= min(rect.width, rect.height) <= max(rect.width, rect.height) <= 20):
                self.boxes.append((rect, width, any(rect.contains(q) for q in (*words, *glyphs)
                                                    if not q.is_empty)))
            for item in path['items']:
                if item[0] == 'l':
                    edges = [item[1:]]
                elif item[0] in ('re', 'qu'):
                    q = item[1]
                    corners = (q.tl, q.tr, q.br, q.bl) if item[0] == 're' else (q.ul, q.ur, q.lr, q.ll)
                    edges = zip(corners, corners[1:]+corners[:1])
                else:
                    continue
                for a,b in edges:
                    a,b = a*page.rotation_matrix, b*page.rotation_matrix
                    dx,dy = abs(b.x-a.x),abs(b.y-a.y)
                    for axis,along,across in ((0,dx,dy),(1,dy,dx)):
                        if across <= .035 and along >= 1.0:
                            axes[axis].add((round((a[1-axis]+b[1-axis])/2,3),
                                            *sorted((round(a[axis],3),round(b[axis],3))),width))
                    if .25 <= min(dx,dy) <= max(dx,dy) <= 5 and .65 <= dx/dy <= 1.55:
                        diagonal.add((round((a.x+b.x)/2,3),round((a.y+b.y)/2,3),width))
        self.axes = [sorted(rows) for rows in axes]
        self.diagonal = sorted(diagonal)

    def wall_bands(self, ppf, *, include_callouts=False):
        # The heavier architectural pen anchors this route. Outline letters
        # and dimension chains typically use the thinner annotation pens.
        bands=[]
        excluded = [set(), set()]
        for rect, width, has_glyph in self.boxes:
            if include_callouts or not (has_glyph and max(rect.width, rect.height)<=1.65*ppf):
                continue
            for axis in (0, 1):
                a,b = rect[axis], rect[axis+2]
                for c in (rect[1-axis], rect[3-axis]):
                    excluded[axis].add((round(c,3),round(a,3),round(b,3),width))
        for axis, lines in enumerate(self.axes):
            stations=defaultdict(list)
            for c,a,b,w in lines:
                if w>=.55 and (c,a,b,w) not in excluded[axis]:
                    stations[c,w].append((a,b))
            eligible=[]
            for (c,w),spans in stations.items():
                a,b=sorted(spans)[0]
                for d,e in sorted(spans)[1:]:
                    if d<=b+.08:
                        b=max(b,e)
                    else:
                        if b-a>=.8*ppf:
                            eligible.append((c,a,b,w))
                        a,b=d,e
                if b-a>=.8*ppf:
                    eligible.append((c,a,b,w))
            eligible.sort()
            for i,(c,a,b,w) in enumerate(eligible):
                for n,d,e,s in eligible[i+1:]:
                    if n-c>.95*ppf:
                        break
                    lo,hi=max(a,d),min(b,e)
                    if abs(s-w)<=.05 and n-c>=.25*ppf and hi-lo>=.8*ppf:
                        bands.append((axis,lo,hi,round((c+n)/2,3),round(n-c,3)))
        # Merge only same measured faces, without bridging a physical gap.
        grouped=defaultdict(list)
        for axis,a,b,m,t in set(bands):
            grouped[axis,m,t].append((a,b))
        merged=[]
        for (axis,m,t), spans in sorted(grouped.items()):
            lo,hi=sorted(spans)[0]
            for a,b in sorted(spans)[1:]:
                if a<=hi+.035:
                    hi=max(hi,b)
                else:
                    merged.append((axis,lo,hi,m,t)); lo,hi=a,b
            merged.append((axis,lo,hi,m,t))
        return merged


def marked_dimensions(ink, readings):
    """Pair a read with adjacent witnessed stations on a thin vector baseline."""
    results=[]
    ticks=[sorted((p[axis],p[1-axis]) for p in ink.diagonal) for axis in (0,1)]
    for text,(x,y,X,Y),axis in readings:
        token=re.sub(r"(?<=\d)[°']\.?$", '"', text.strip().replace("''",'"'))
        # 02/52 are commonly 0½/5½ OCR runs. A suspect number is not
        # an independent length control until the fraction has been read.
        if re.search(r"['′’]\s*-?\s*0\d",token):
            continue
        token=re.sub(r'(?<=[\d-])[Il|](?=[\d\'\"])', '1',token)
        match=dimension_tokens(token)
        if not match:
            continue
        ft,inch,num,den=(int((v or '0').replace('O','0')) for v in match.groups())
        if inch>=12 or (num and not 0<num<den):
            continue
        feet=ft+(inch+(num/den if den else 0))/12
        if feet<5:
            continue
        left,bottom,right,top=(x,y,X,Y) if not axis else (y,x,Y,X)
        center=(left+right)/2
        perpendicular=ink.axes[1-axis]
        options=[]
        dimension_width=.33
        axis_lines=ink.axes[axis]
        lo=bisect_left(axis_lines,(bottom-11,)); hi=bisect_right(axis_lines,(top+11,))
        for c,a,b,w in axis_lines[lo:hi]:
            gap=max(bottom-c,c-top)
            if w>dimension_width or not a < center < b or not -3.5<=gap<=8 or b-a < 6*feet:
                continue
            first=bisect_left(perpendicular,(a-1.2,)); last=bisect_right(perpendicular,(b+1.2,))
            stations=set()
            for u,v,z,s in perpendicular[first:last]:
                if s>dimension_width or not v+.6<=c<=z-.6:
                    continue
                if abs(u-a)<=.23 or abs(u-b)<=.23:
                    stations.add(u)
            marks=ticks[axis]
            for u,v in marks[bisect_left(marks,(a-.4,)):bisect_right(marks,(b+.4,))]:
                if abs(v-c)<=.22:
                    stations.add(u)
            ordered=[]
            for u in sorted(stations):
                if not ordered or u-ordered[-1]>.23:
                    ordered.append(u)
            for l,r in zip(ordered,ordered[1:]):
                if not l<center<r or abs(center-(l+r)/2)>.08*(r-l):
                    continue
                ppf=(r-l)/feet
                options.append((max(0,gap),ppf,c,l,r))
        if not options:
            continue
        gap,ppf,c,a,b=min(options)
        if any(g<=gap+.6 and abs(p/ppf-1)>.01 for g,p,*_ in options):
            continue
        ends=[[c,a],[c,b]] if axis else [[a,c],[b,c]]
        row=dict(text=text,axis='xy'[axis], endpoints_pt=ends,length_ft=feet,pt_per_ft=ppf)
        if not any(q['axis']==row['axis'] and all(abs(s-t)<=.22 for u,v in zip(ends,q['endpoints_pt']) for s,t in zip(u,v))
                   and q['length_ft']==feet for q in results):
            results.append(row)
    return results


def scale_from_controls(controls, nominal):
    """Both axes and the applicable paper legend must agree within 1%."""
    out=dict(status='UNKNOWN',controls=controls,nominal_candidates_pt_per_ft=nominal)
    values=[c['pt_per_ft'] for c in controls]
    if {c['axis'] for c in controls}!={'x','y'}:
        return out | dict(reason='Need marked vector dimensions in both axes')
    accepted=[n for n in nominal if max(n,*values)/min(n,*values)<=1.01]
    if len(accepted)!=1:
        return out | dict(reason='Vector dimensions and legend disagree or are ambiguous')
    return out | dict(status='PASS',pt_per_ft=median(values),nominal_pt_per_ft=accepted[0],reason=None)
