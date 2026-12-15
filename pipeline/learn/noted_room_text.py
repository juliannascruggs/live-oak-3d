"""Recognize compact architectural room titles without admitting prose."""
import re

TITLES = {
    'living':r'(?:family|dining|living|game)(?: rm\.?)?',
    'bedroom':r'(?:bed(?:room)?\s+\d+|(?:primary )?suite|primary bed(?:room)?)',
    'bath':r'(?:(?:pr\. |primary )?bath(?: \d+)?|ba \d+)',
    'powder':r'pdr\.?', 'laundry':r'laun(?:dry)?\.?',
    'carport':r'(?:\d[ -]car )?garage', 'kitchen':r'kitchen',
    'hall':r'foyer|hall|entry',
    'closet':r'(?:w\.?i\.?c\.?|closet)(?:\s+#?\d+)?|cl\.?|coat|linen',
    'other':r'study|pantry',
}

ALTERNATE = re.compile(r'\b(?:opt(?:ional)?|alt(?:ernate)?)\b|\bif\s+selected\b', re.I)
SHEET_REFERENCE = re.compile(r'\b(?:see|at|on)\s+(?:the\s+)?sheet\b', re.I)


def room_lines(page):
    """Yield horizontal base-plan lines, excluding alternate cross-reference blocks."""
    for block in page.get_text('dict')['blocks']:
        lines = [(' '.join(s['text'].strip() for s in l['spans']).strip(), l['bbox'])
                 for l in block.get('lines', ()) if l['dir'][0] >= .99]
        optional_note = any(ALTERNATE.search(t) for t,_ in lines)
        # An isolated OPT. next to a fixture is not evidence that its entire
        # room is optional. A stacked reference, however, names no base room.
        if optional_note and any(SHEET_REFERENCE.search(t) or
                                 re.match(r'^see\s+opt',t,re.I) for t,_ in lines):
            continue
        yield from ((t,b) for t,b in lines if not ALTERNATE.search(t))


def room_name(text):
    return next((kind for kind, pattern in TITLES.items() if re.fullmatch(pattern,text.strip(),re.I)),None)


def native_room_labels(page, origin, ppf):
    x,y=origin
    for text, (a,b,c,d) in room_lines(page):
        if not (name:=room_name(text)): continue
        yield dict(text=text,name=name,at=[x+(a+c)/(2*ppf),y-(b+d)/(2*ppf)],src=f'pdf:p{page.number+1}:exact-room-title')


def base_room_labels(page, labels, origin, ppf, outline):
    from shapely.geometry import Point

    x,y = origin
    from parse_plan_pdf import CEILING_SUFFIX, plan_room_lines

    base = [(title, Point(x+(a+(c-a)*len(title)/(2*len(t)))/ppf, y-(b+d)/(2*ppf)))
            for t,(a,b,c,d) in room_lines(page) if t and (title:=CEILING_SUFFIX.sub('', t))]
    # Stacked titles have a synthetic anchor between lines; preserve only
    # actual joins whose constituent lines survived the option filter.
    from parse_plan_pdf import STACKED_ROOM
    joined_components = set()
    for title, u, v in plan_room_lines(page):
        a, _, b = title.partition(' ')
        if b.upper() not in STACKED_ROOM.get(a.upper(), ()):
            continue
        at = Point(x+u/ppf, y-v/ppf)
        members = [[(t,p) for t,p in base if t.casefold() == part.casefold() and p.distance(at) < 1]
                   for part in (a,b)]
        if all(len(member) == 1 for member in members):
            base.append((title, at))
            joined_components.update((t.casefold(),p.x,p.y) for [(t,p)] in members)
    # Match the anchor as well as the text: the same title can occur in an
    # option callout and a genuine room elsewhere on the sheet.
    kept = [l for l in labels if any(t.casefold().startswith(l['text'].casefold()) and
            p.distance(Point(l['at'])) < .12 for t,p in base)]
    for label in native_room_labels(page,origin,ppf):
        point = Point(label['at'])
        if (label['text'].casefold(), point.x, point.y) in joined_components:
            continue
        if outline.distance(point) <= 3 and not any(l['text'].casefold()==label['text'].casefold() and
                point.distance(Point(l['at'])) < .12 for l in kept):
            kept.append(label)
    return kept


def annotate_option_references(page, floor, origin, ppf):
    """A referenced optional patio is not a base-plan room or a failed walk target."""
    x,y=origin
    blocks = page.get_text('blocks')
    captions = [(b[:4], b[4]) for b in blocks if len(b)>4 and isinstance(b[4], str)]
    options = [b for b,t in captions if re.fullmatch(r"OPT\.\s+COV'D PATIO", t.strip(), re.I)]
    removed=[]
    for b,t in captions:
        if not re.fullmatch(r"COV'D PATIO\s+AT SHEET A1\.2",t.strip(),re.I): continue
        if not any(0<b[1]-o[1]<70 and abs((o[0]+o[2]-b[0]-b[2])/2)<110 for o in options): continue
        a,c,u,_ = b
        for label in floor['labels']:
            if label['text'] == "COV'D PATIO" and abs(label['at'][0]-x-(a+u)/2/ppf)<.18 and abs(label['at'][1]-y+c/ppf)<.45:
                removed.append(label)
    floor['labels']=[l for l in floor['labels'] if l not in removed]
    if removed:
        floor['nonbase_room_callouts']=[l | {'reason':'Optional patio referenced on A1.2; no selected option'} for l in removed]
