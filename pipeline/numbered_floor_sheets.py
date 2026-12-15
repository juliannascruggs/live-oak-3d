"""Resolve an index's numbered building rows against actual sheet title blocks."""
import re
from collections import defaultdict
from auto_permit_roof import text_rows, center

TITLE = re.compile(r'(DIMENSIONED FLOOR PLANS?|BUILDING ELEVATIONS?|ROOF PLAN) \((HOUSE-\d+)\)')
CODE = re.compile(r'[A-Z]-\d+(?:\.\d+)?')


def indexed_buildings(doc, names):
    names=set(names)
    inventory=defaultdict(set)
    targets=defaultdict(lambda: defaultdict(list))
    for page in doc:
        rows=[(t,*center(b)) for t,b in text_rows(page)]
        codes=[(t,x,y) for t,x,y in rows if CODE.fullmatch(t)]
        for code,x,y in codes:
            if x>.88*page.rect.width and y>.83*page.rect.height:
                inventory[code].add(page.number+1)
        for title,x,y in rows:
            inline=re.fullmatch(r'([A-Z]-\d+(?:\.\d+)?)\s+(.+)',title)
            if inline and (m:=TITLE.fullmatch(inline[2])) and m[2] in names:
                kind={'D':'floor','B':'elevations','R':'roof'}[m[1][0]]
                targets[m[2]][kind].append(inline[1])
                continue
            m=TITLE.fullmatch(title)
            if not m or m[2] not in names:
                continue
            options=sorted((x-u,code) for code,u,v in codes if abs(y-v)<3 and 0<x-u<.35*page.rect.width)
            if not options:
                raise ValueError(f'No index sheet number beside {title}')
            kind={'D':'floor','B':'elevations','R':'roof'}[m[1][0]]
            targets[m[2]][kind].append(options[0][1])
    result={}
    for n in sorted(names):
        rows={}
        for kind,min_count in [('floor',1),('elevations',2),('roof',1)]:
            codes=set(targets[n][kind]); pages=[]
            if len(codes)<min_count:
                raise ValueError(f'{n}: no complete {kind} index')
            for code in sorted(codes):
                if len(inventory[code])!=1:
                    raise ValueError(f'{n}: missing or duplicated {kind} sheet {code}')
                pages.extend(inventory[code])
            rows[kind]=sorted(pages)
        result[n]=rows
    if len({p for r in result.values() for ps in r.values() for p in ps}) != sum(len(ps) for r in result.values() for ps in r.values()):
        raise ValueError('Numbered sheets have competing building assignments')
    return result
