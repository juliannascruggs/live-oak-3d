"""Recover native floor sheets overlooked by the collector's title matcher."""
from collections import defaultdict
import re

TITLE = re.compile(r'(?:(?:\d+) )?(FIRST|SECOND|THIRD|FOURTH|1ST|2ND|3RD|4TH|GROUND|UPPER|MAIN|LOWER)(?: LEVEL)? FLOOR PLAN(?P<tail>(?: FOR PERMIT| @ E-?[A-Z0-9]+){0,2})')
LEVELS = {'FIRST':1,'1ST':1,'GROUND':1,'MAIN':1,'LOWER':1,'SECOND':2,'2ND':2,'UPPER':2,'THIRD':3,'3RD':3,'FOURTH':4,'4TH':4}


def discover_native(doc):
    from city_plans import classify
    from parse_plan_pdf import classify_room, sheet_info

    by_level = defaultdict(list)
    for page in doc:
        text = page.get_text()
        lines = {' '.join(s.upper().split()) for s in text.splitlines() if s.strip()}
        if classify(text, True)['kind'] == 'cover':
            continue
        titles = [(s,m) for s in lines if (m:=TITLE.fullmatch(s))]
        if len(titles) != 1 or sum(bool(classify_room(s)) for s in lines) < 2:
            continue
        title, match = titles[0]
        # Require a dedicated viewport, not the same line in a drawing index.
        if not sheet_info(page)['plan'] or len(page.get_cdrawings()) < 30:
            continue
        tail = match['tail']
        variant = re.search(r' @ (E-?[A-Z0-9]+)',tail)
        level = LEVELS[match[1]]
        by_level[level].append(dict(page=page.number+1, title=title, level=level,
            kind='floor_plan', method='pdf_text', vector=True, permit_title=' FOR PERMIT' in tail,
            variant=variant[1].replace('-','') if variant else None))
    selected, audit = [], []
    for level, group in sorted(by_level.items()):
        best = [s for s in group if s['permit_title']] or group
        audit.append(dict(level=level, candidates=group,
                          reason='Competing floor titles' if len(best)!=1 else None))
        if len(best)==1:
            selected.extend(best)
    if len({s['variant'] for s in selected if s['variant']}) > 1:
        audit.append(dict(reason='Competing elevation variants across stories'))
        return [], audit
    return selected, audit
