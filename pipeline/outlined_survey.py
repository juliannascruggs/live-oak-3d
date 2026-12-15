"""Register outlined four-course site plans without reading garbled bearings."""
import collections
import itertools
import math
import re
import shutil
import subprocess

import pymupdf
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from filled_survey import band_runs, course_polygon
from scene_registration import LOT_LIMIT_FT, register_parcel


def ocr_rows(page, angle, factor=4, clip=None, mode=11):
    from PIL import Image
    import io
    matrix = pymupdf.Matrix(factor, factor).prerotate(angle)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(factor,factor), clip=clip, alpha=False)
    bounds = (pymupdf.Rect(clip) & page.rect if clip else page.rect)*matrix
    image=Image.open(io.BytesIO(pix.tobytes('png'))).rotate(-angle,expand=True)
    payload=io.BytesIO(); image.save(payload,format='PNG')
    data = subprocess.run(['tesseract','stdin','stdout','--psm',str(mode),'tsv'],
                          input=payload.getvalue(), capture_output=True, timeout=40, check=True)
    rows = collections.defaultdict(list)
    inverse = ~matrix
    for line in data.stdout.decode().splitlines()[1:]:
        cols = line.split('\t',11)
        if len(cols) != 12 or cols[0] != '5' or not cols[-1].strip():
            continue
        x,y,w,h = map(int, cols[6:10])
        center = pymupdf.Point(x+w/2+bounds.x0,y+h/2+bounds.y0)*inverse
        rows[tuple(cols[2:5])].append((cols[-1],tuple(center)))
    return list(rows.values())


def standalone_street_labels(rows, street):
    from city_plans import normalize
    return [tuple(sum(q[k] for _,q in row)/len(row) for k in (0,1))
            for row in rows if row and normalize(' '.join(t for t,_ in row)) == street]


def register_outlined_lot(page, lot, frontage, address):
    from city_plans import normalize, split_address
    _,_,street = split_address(address)[0].partition(' ')
    parcel = Polygon(lot)
    # Collapse only redundant GIS stations; still judge against the full ring.
    lot = list(parcel.simplify(.05, preserve_topology=True).exterior.coords)[:-1]
    if (len(lot)!=4 or not frontage or normalize(frontage['name'])!=street
            or not shutil.which('tesseract')):
        raise ValueError('Outlined survey needs four GIS corners, OCR and mapped street')
    runs=list(band_runs(page))
    if len(runs)<4:
        raise ValueError('No filled survey course bands')
    texts=[]
    for angle in (0,90,-90):
        try:
            texts.extend(ocr_rows(page,angle))
        except (subprocess.SubprocessError,OSError) as exc:
            raise ValueError('Outlined survey OCR failed') from exc
    from city_plans import classify, SITE_TITLE
    captions = [' '.join(t for t,_ in row) for row in texts]
    if not any(SITE_TITLE.fullmatch(s) for s in captions) and classify('\n'.join(captions),False)['kind'] != 'site_plan':
        raise ValueError('Outlined sheet has no OCR site-plan title')
    # Title-block addresses are not independent labels in the drawing.
    labels=standalone_street_labels(texts,street)
    if not labels:
        # Some drawings plot the civic address along the street itself. Keep
        # the legacy single-candidate fallback; the mapped-road gate still applies.
        width=len(street.split())
        for row in texts:
            for i in range(len(row)-width+1):
                tokens=row[i:i+width]
                if normalize(' '.join(t for t,_ in tokens))==street:
                    labels.append(tuple(sum(q[k] for _,q in tokens)/width for k in (0,1)))
    labels=[q for i,q in enumerate(labels) if all(math.dist(q,r)>10 for r in labels[:i])]
    if len(labels)!=1:
        raise ValueError('Outlined survey needs one exact street label')
    hints=[]
    for row in texts:
        for token,station in row:
            clean=token.upper().replace('|','1').replace('I','1').replace('L','1').replace('O','0')
            match=re.fullmatch(r"(\d{2,3}\.\d\d)['’\\.]*",clean)
            if not match and any('°' in t for t,_ in row):
                # OCR can drop the decimal in a bearing-associated length.
                compact=re.fullmatch(r"(\d{2,3})(\d{2})['’!]",clean)
                if compact:
                    clean=f'{compact[1]}.{compact[2]}'
                    match=re.fullmatch(r'(\d{2,3}\.\d\d)',clean)
            if not match:
                continue
            feet=float(match[1]); point=Point(station)
            # A bearing and its length form one caption; use its station,
            # not the length token that may be near the end of the course.
            if any('°' in t for t,_ in row) and len(row)>1:
                station=tuple(sum(q[k] for _,q in row)/len(row) for k in (0,1))
                point=Point(station)
            if not 15<=feet<=500 or not any(l.length>=12 and l.distance(point)<=28 for l in runs):
                continue
            if not any(math.dist(station,q)<8 and abs(feet-f)<.02 for q,f in hints):
                hints.append((station,feet))
    if not 4<=len(hints)<=16:
        raise ValueError(f'Expected four nearby length captions, found {len(hints)} candidates')
    road=unary_union([LineString(p) for p in frontage['paths'] if len(p)>=2])
    found=[]
    for group in itertools.combinations(hints,4):
        center=[sum(q[k] for q,_ in group)/4 for k in (0,1)]
        group=sorted(group,key=lambda r:math.atan2(r[0][1]-center[1],r[0][0]-center[0]))
        try:
            polygon,scale,scales=course_polygon(runs,group)
        except ValueError:
            continue
        if abs(polygon.area/scale**2/parcel.area-1)>.07:
            continue
        q=list(polygon.exterior.coords)[:-1]
        lengths=[feet for _,feet in group]
        for order in (lot,lot[::-1]):
            for k in range(4):
                z=order[k:]+order[:k]
                if any(abs(math.dist(a,b)-feet)>LOT_LIMIT_FT for a,b,feet in zip(z[-1:]+z[:-1],z,lengths)):
                    continue
                try:
                    transform,error=register_parcel(q,z,scale)
                except ValueError:
                    continue
                boundary=Polygon([transform(p) for p in q]).boundary.hausdorff_distance(parcel.boundary)
                street_error=road.distance(Point(transform(labels[0])))
                if boundary<=LOT_LIMIT_FT and street_error<18:
                    audit=dict(method='filled boundary with OCR lengths and independent mapped street',
                               written_lengths_ft=lengths,length_label_centers_pt=[p for p,_ in group],
                               per_course_points_per_ft=scales,full_boundary_ft=round(boundary,4),
                               street_label_error_ft=round(street_error,4),bearings_verified=False)
                    found.append((error,transform,scale,q,4,audit))
    if not found:
        raise ValueError(f'No filled parcel matches four measured courses, GIS and mapped street ({len(hints)} length candidates)')
    found.sort(key=lambda r:r[0]); best=found[0]
    if any(math.dist(best[1](p),fit[1](p))>.5 for fit in found[1:] for p in best[3]):
        raise ValueError('Competing outlined parcel fits disagree')
    return best
