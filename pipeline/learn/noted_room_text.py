"""Recognize compact architectural room titles without admitting prose."""
import re

TITLES = {
    'living':r'(?:family|dining|living|game)(?: rm\.?)?',
    'bedroom':r'(?:bed(?:room)?\s+\d+|(?:primary )?suite)',
    'bath':r'(?:(?:pr\. |primary )?bath(?: \d+)?|ba \d+)',
    'powder':r'pdr\.?', 'laundry':r'laun(?:dry)?\.?',
    'carport':r'(?:\d[ -]car )?garage', 'kitchen':r'kitchen',
    'hall':r'foyer|hall', 'closet':r'w\.?i\.?c\.?|coat|linen',
    'other':r'study|pantry',
}


def room_name(text):
    return next((kind for kind, pattern in TITLES.items() if re.fullmatch(pattern,text.strip(),re.I)),None)


def native_room_labels(page, origin, ppf):
    x,y=origin
    for b in page.get_text('dict')['blocks']:
        for line in b.get('lines',()):
            if line['dir'][0]<.99: continue
            text=' '.join(s['text'].strip() for s in line['spans']).strip()
            if not (name:=room_name(text)): continue
            a,b,c,d=line['bbox']
            yield dict(text=text,name=name,at=[x+(a+c)/(2*ppf),y-(b+d)/(2*ppf)],src=f'pdf:p{page.number+1}:exact-room-title')
