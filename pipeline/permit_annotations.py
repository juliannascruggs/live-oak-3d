"""Recognize slash-terminated vector dimensions before structural pairing."""
import re
from bisect import bisect_left


DIMENSION = re.compile(r"(\d+)\s*['′’]\s*[-–]?\s*(?:(\d+)\s*)?(?:(\d+)\s*/\s*(\d+)\s*)?[\"″”]?", re.ASCII)


def dimension_masks(page):
    """White PDF text knockouts containing only a complete dimension string."""
    text = []
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            if DIMENSION.fullmatch(''.join(s['text'] for s in line['spans']).strip()):
                x0,y0,x1,y1 = line['bbox']
                text.append(((x0+x1)/2,(y0+y1)/2))
    return [r for d in page.get_drawings()
            if d.get('fill') == (1,1,1) and len(d['items']) == 1 and d['items'][0][0] == 're'
            for r in [d['rect']] if any(r.x0<=x<=r.x1 and r.y0<=y<=r.y1 for x,y in text)]


def dimension_spans(page, drawings, ppf):
    """Return the coordinates of measured baselines with two witnessed ticks.

    Match individual strokes, not whole PDF paths (CAD exports mix roles in
    one path). Witnesses corroborate the classification but are deliberately
    retained: a witness and a structural return can use the same stroke.
    """
    lines = [(a, b, d.get('width') or 0) for d in drawings
             if not d.get('fill') and (d.get('dashes') or '').strip() in ('', '[] 0')
             for kind, *pts in d['items'] if kind == 'l' for a, b in [pts]]
    out = set()
    for axis in (0, 1):
        text = []
        for block in page.get_text('dict')['blocks']:
            for row in block.get('lines', []):
                if abs(row['dir'][axis]) < .95:
                    continue
                for span in [*row['spans'], {'text': ''.join(s['text'] for s in row['spans']), 'bbox': row['bbox']}]:
                    match = DIMENSION.fullmatch(span['text'].strip())
                    if not match:
                        continue
                    ft, inch, num, den = (int(v or 0) for v in match.groups())
                    length = (ft + (inch + (num / den if den else 0)) / 12) * ppf
                    x0,y0,x1,y1 = span['bbox']
                    text.append(((x0+x1)/2, (y0+y1)/2, length))
        if not text:
            continue
        # Index by the coordinate parallel to each prospective baseline.
        ticks, witnesses, runs = [], [], []
        for a,b,w in lines:
            u,v = a[axis],a[1-axis]
            x,y = b[axis],b[1-axis]
            du,dv = abs(u-x),abs(v-y)
            if dv < .6 and du >= .9*ppf:
                runs.append((v,min(u,x),max(u,x),w))
            elif du < .6 and dv >= .18*ppf:
                witnesses.append((u,min(v,y),max(v,y),w))
            elif .08*ppf <= du <= .50*ppf and .08*ppf <= dv <= .50*ppf and .6 <= du/dv <= 1.65:
                ticks.append(((u+x)/2,(v+y)/2,w))
                # Some exporters split a single slash at the baseline.
                if max(du,dv) <= .14*ppf:
                    ticks.extend(((u,v,w),(x,y,w)))
        ticks.sort(); witnesses.sort()
        tol = max(.6,.035*ppf)

        def near(rows, endpoint):
            i = bisect_left(rows, (endpoint-tol,))
            while i < len(rows) and rows[i][0] <= endpoint+tol:
                yield rows[i]
                i += 1

        def terminal(at, c, width):
            # Slash ticks often use a heavier pen than the dimension span.
            return (any(abs(y-c) <= tol for _,y,_ in near(ticks,at))
                    and any(a-tol <= c <= b+tol and abs(w-width) < .06
                            for _,a,b,w in near(witnesses,at)))

        for c, lo, hi, w in runs:
            if not (terminal(lo,c,w) and terminal(hi,c,w)):
                continue
            if any(lo < (x,y)[axis] < hi and abs((x,y)[1-axis]-c) < .65*ppf
                   and abs(length-(hi-lo)) <= max(.12*ppf,.012*length) for x,y,length in text):
                out.add(('hv'[axis], c, lo, hi, w))
    return out


def annotation_pairs(horizontal, vertical, dimensions, ppf, pair_walls):
    """Find wall-sized overlaps explained by two annotation chains only."""
    pairs = []
    for axis, lines in (('h', horizontal), ('v', vertical)):
        ink = [row for row in lines if (axis,*row) in dimensions]
        structural = [row for row in lines if (axis,*row) not in dimensions]
        clean = pair_walls(structural, ppf, axis)
        for c,a,b,t in pair_walls(ink, ppf, axis):
            if any(abs(c-q)<.10*ppf and abs(s-t)<.10*ppf and min(b,y)-max(a,x)>.15*ppf
                   for q,x,y,s in clean):
                continue
            pairs.append((axis,c,a,b,t))
    return pairs
