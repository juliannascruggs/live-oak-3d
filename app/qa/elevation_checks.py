"""2013 permit elevation cross-check. Picks use native pixels after CCW rotation.

The drawn 142-inch FFL-to-FFL dimension calibrates each view (isotropic
raster). Edge picks are preliminary where receding planes overlap. Do not
pass an unresolved outline correspondence or an unmatched opening schedule.
"""
from pathlib import Path
from PIL import Image

# floor datum pixel rows, ground then upper outline x pixels, projection axis
# FPG world coordinates in the direction of increasing sheet x.
VIEWS = {
    'east': (12, (1763,1555), (762,1901), (1158,1901), 0, 1, 'overlapping roof/wall outline at upper left'),
    'south': (12, (760,545), (1615,1967), (1613,1970), 2, 1, 'left masonry pier correspondence unresolved'),
    'west': (13, (1767,1555), (1410,2501), (1373,2548), 0, -1, 'ground left wall vs. carport return unresolved'),
    'north': (13, (761,545), (1687,2010), (1682,2009), 2, -1, 'visible frame vs. receding wall unresolved'),
}

# Individual identified permit apertures, not a substitute for the complete
# four-facade schedule. The FPG plan remains authority for horizontal placement.
# Check GLASS against the drawn glass bounds and never use a trim/roof datum.
OPENINGS = [('south',1,'Live Oak end', (545,483)),
            ('north',1,'Carport end', (492,403))]


def check(rows):
    root=Path(__file__).resolve().parents[2]
    slabs=[next(r for r in floor if r['kind']=='slab') for floor in rows]
    ffl=[max(p[1] for p in slab['pts']) for slab in slabs]
    edges={}
    for side,(page,(g,u),lower,upper,axis,sign,uncertain) in VIEWS.items():
        with Image.open(root/'source'/'pages'/f'plan_p{page}.png') as sheet:
            height,width=sheet.size
            assert 0<u<g<height and max(*lower,*upper)<width
        scale=142/(g-u)
        projected=[sorted(sign*p[axis]*12 for p in s['pts']) for s in slabs]
        actual=[projected[1][j]-projected[0][j] for j in (0,-1)]
        expected=[(b-a)*scale for a,b in zip(lower,upper)]
        delta=[round(b-a,2) for a,b in zip(expected,actual)]
        edges[side]={'preliminaryPermitOffsetIn':[round(v,2) for v in expected],
                     'modelOffsetIn':[round(v,2) for v in actual], 'diagnosticDeltaIn':delta,
                     'within3In':None if uncertain else max(map(abs,delta))<=3,
                     'unresolved':uncertain}
    windows=[]
    for side,f,facade,(s,h) in OPENINGS:
        _,(g,u),*_=VIEWS[side]
        datum=(g,u)[f]
        expected=[(datum-y)*142/(g-u) for y in (s,h)]
        candidates=[r for r in rows[f] if r['kind']=='glazing' and r.get('facade')==facade]
        actual=None if len(candidates)!=1 else [(fn(p[1] for p in candidates[0]['pts'])-ffl[f])*12 for fn in (min,max)]
        windows.append({'facade':side,'expectedIn':[round(p,2) for p in expected],
                        'modelIn':[round(p,2) for p in actual] if actual else None,
                        'within3In':actual is not None and max(abs(a-b) for a,b in zip(expected,actual))<=3})
    floor_delta=round((ffl[1]-ffl[0])*12,2)
    glazing_count=sum(r['kind']=='glazing' for floor in rows for r in floor)
    complete=glazing_count>0 and len(windows)==glazing_count and all(w['modelIn'] is not None for w in windows)
    return {'permitStoryHeight':{'pass':abs(floor_delta-142)<=3,'actualIn':floor_delta,'permitIn':142},
            'permitFacadeOffsets':{'pass':all(e['within3In'] is True for e in edges.values()),'facades':edges},
            'permitOpenings':{'pass':complete and all(w['within3In'] for w in windows),
                              'verifiedScheduleComplete':complete,'modelOpeningCount':glazing_count,'sampled':windows}}
