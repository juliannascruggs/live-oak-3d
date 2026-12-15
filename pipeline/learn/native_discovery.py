"""Recover native floor sheets overlooked by the collector's title matcher."""
from collections import defaultdict
import re

TITLE = re.compile(r'(?:(?:\d+) )?(FIRST|SECOND|THIRD|FOURTH|1ST|2ND|3RD|4TH|GROUND|UPPER|MAIN|LOWER)(?: LEVEL)? FLOOR PLAN(?P<tail>(?: FOR PERMIT| @ E-?[A-Z0-9]+){0,2})')
LEVELS = {'FIRST':1,'1ST':1,'GROUND':1,'MAIN':1,'LOWER':1,'SECOND':2,'2ND':2,'UPPER':2,'THIRD':3,'3RD':3,'FOURTH':4,'4TH':4}


def discover_dimensioned_pair(doc, indexed):
    """Replace mislabeled electrical overlays only with a verified dedicated pair."""
    from native_scale import check
    from parse_plan_pdf import scale_ppf
    from collections import defaultdict
    pair = defaultdict(list)
    if not indexed or not any(s.get('method') == 'ocr' for s in indexed):
        return []
    for page in doc:
        images = page.get_image_info()
        if any((page.rect & type(page.rect)(im['bbox'])).get_area() > .9*page.rect.get_area()
               for im in images):
            continue
        lines = [line.strip() for line in page.get_text().splitlines()]
        titles = [m for line in lines if (m:=re.fullmatch(r'([12])(?:st|nd) Floor Pla(?:n)?',line,re.I))]
        legends = {scale_ppf(line) for line in lines if line.upper().startswith('SCALE:')}
        if len(titles)!=1 or len(legends)!=1 or None in legends or sum('OVERALL DIMENSION' in s for s in lines)<3:
            continue
        evidence = check(page, next(iter(legends)), True)
        if evidence['status']=='PASS':
            pair[int(titles[0][1])].append(page.number+1)
    return [pair[1][0],pair[2][0]] if len(pair[1])==len(pair[2])==1 else []


def architectural_pages(doc, indexed):
    """Drop a named overlay only when its story has a dedicated architectural peer."""
    by_level = defaultdict(list)
    overlays = set()
    for sheet in indexed:
        number, level = sheet['page'], sheet.get('level')
        if level is None:
            continue
        lines = {' '.join(t.upper().split()) for t in doc[number-1].get_text().splitlines()}
        if any(re.fullmatch(r'(?:VISITABILITY|ELECTRICAL|REFLECTED CEILING)(?: PLAN| PLANS| ROUTE DIAGRAM)?', t)
               or t == 'VISITABLE ROUTE DIAGRAM' for t in lines):
            overlays.add(number)
        else:
            by_level[level].append(number)
    return [s['page'] for s in indexed if s['page'] not in overlays or len(by_level[s.get('level')])!=1]


def discover_native(doc):
    from city_plans import classify
    from parse_plan_pdf import classify_room, sheet_info
    from floor_viewports import split_viewports

    combined = []
    by_level = defaultdict(list)
    for page in doc:
        text = page.get_text()
        lines = {' '.join(s.upper().split()) for s in text.splitlines() if s.strip()}
        if classify(text, True)['kind'] == 'cover':
            continue
        if any(s.startswith(('FLOOR PLANS', 'FIRST FLOOR PLAN', '1ST FLOOR PLAN', 'SECOND FLOOR PLAN', '2ND FLOOR PLAN')) for s in lines):
            views = split_viewports(page)
            if views and all(sum(bool(classify_room(s.strip())) for s in view.get_text().splitlines()) >= 2
                             for _, _, view in views):
                combined.append(dict(page=page.number+1, levels=[level+1 for level,_,_ in views],
                                     kind='floor_plan', method='pdf_text', vector=True))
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
    if not by_level and len(combined)==1:
        return combined, [{'candidates':combined, 'reason':None}]
    if combined:
        audit.append(dict(candidates=combined, reason='Competing combined or dedicated floor sheets'))
    return selected, audit
