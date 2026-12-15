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
    from parse_plan_pdf import CEILING_SUFFIX

    base = [(title, Point(x+(a+(c-a)*len(title)/(2*len(t)))/ppf, y-(b+d)/(2*ppf)))
            for t,(a,b,c,d) in room_lines(page) if t and (title:=CEILING_SUFFIX.sub('', t))]
    # Match the anchor as well as the text: the same title can occur in an
    # option callout and a genuine room elsewhere on the sheet.
    kept = [l for l in labels if any(t.casefold().startswith(l['text'].casefold()) and
            p.distance(Point(l['at'])) < .12 for t,p in base)]
    for label in native_room_labels(page,origin,ppf):
        point = Point(label['at'])
        if outline.distance(point) <= 3 and not any(l['text'].casefold()==label['text'].casefold() and
                point.distance(Point(l['at'])) < .12 for l in kept):
            kept.append(label)
    return kept
