"""Native door schedules with feet/inches in dedicated slash-size columns."""
from collections import defaultdict
import re


def slash_rows(page, words):
    lines = defaultdict(list)
    for x0, y0, x1, y1, text, *_ in words:
        lines[round((y0+y1)/2, 1)].append((x0,x1,text.upper()))
    for y, line in sorted(lines.items()):
        line.sort()
        names = [t for _,_,t in line]
        phrase = 'DR NO. WIDTH HEIGHT SWING ROOM DESCRIPTION'
        if phrase not in ' '.join(names):
            continue
        idx = names.index('WIDTH')
        starts = [line[idx-2][0],line[idx][0],line[idx+1][0],line[idx+2][0],line[idx+3][0]]
        if min(b-a for a,b in zip(starts,starts[1:])) < 12:
            continue
        edges = [(a+b)/2 for a,b in zip(starts,starts[1:])]
        lo = 2*starts[0]-edges[0]
        end = max(x1 for _,x1,_ in line[idx+3:])+220
        last = y
        for at, row in sorted(lines.items()):
            if at <= y:
                continue
            if at-last > 42:
                break
            cells = [[] for _ in starts]
            nearby = sorted(item for station, words_at in lines.items()
                            if abs(station-at)<=1.25 for item in words_at)
            for x0,x1,text in nearby:
                x = (x0+x1)/2
                if lo <= x < end:
                    cells[sum(x >= e for e in edges)].append(text)
            # Evaluate once per row, at the width cell's baseline.
            if not any(edges[0]<=(a+b)/2<edges[1] and re.fullmatch(r'\d+/\d+',t)
                       for a,b,t in row):
                continue
            tag, width, head, swing, desc = (' '.join(c) for c in cells)
            if not re.fullmatch(r'\d{1,4}[A-Z]?',tag) or swing not in ('RH','LH','DBL','PKT','SLD','GR') or not desc:
                continue
            matches = [re.fullmatch(r'(\d{1,2})/(\d{1,2})',v) for v in (width,head)]
            if not all(matches):
                continue
            last = at
            (w,wi),(h,hi) = [tuple(map(int,m.groups())) for m in matches]
            if not (wi<12 and hi<12 and 2<=w+wi/12<=18 and 6<=h+hi/12<=12):
                continue
            style = {'PKT':'pocket','SLD':'slider','RH':'partial-swing','LH':'partial-swing','DBL':'double-swing'}.get(swing)
            result = dict(tag=tag,width=w+wi/12,head=h+hi/12,kind='garage' if swing=='GR' else 'door',
                          schedule_layout='slash-columns',src=f'pdf:p{page.number+1}:door-schedule')
            if style:
                result['style'] = style
            yield result
