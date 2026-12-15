"""Local raster floor-sheet evidence: OCR boxes and provisional ink-enclosed cells.
Coordinates are in the rendered, rotated PNG, not in building feet. The drawing
scale is a candidate only: a resized scan can invalidate the printed ratio.
"""
from collections import defaultdict
import csv
from io import StringIO
import json
import os
import shutil
import subprocess

import cv2
import numpy as np
import pymupdf


def deskew(gray):
    """Estimate small drawing tilt from long near-orthogonal strokes, not page borders."""
    h, w = gray.shape
    ratio = min(1, 2400/max(h,w))
    reduced = cv2.resize(gray, None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA)
    found = cv2.createLineSegmentDetector().detect(reduced)[0]
    if found is None:
        return gray, 0
    segments = found.reshape(-1,4)
    dx, dy = (segments[:,2:] - segments[:,:2]).T
    lengths = np.hypot(dx,dy)
    slopes = (np.degrees(np.arctan2(dy,dx))+45)%90-45
    good = (lengths > .028*max(reduced.shape)) & (lengths < .32*max(reduced.shape)) & (abs(slopes)<4)
    if min(np.sum(good & (abs(dx)>abs(dy))), np.sum(good & (abs(dy)>abs(dx)))) < 4:
        return gray, 0
    order = np.argsort(slopes[good])
    weights = np.cumsum(lengths[good][order])
    angle = float(slopes[good][order][np.searchsorted(weights, weights[-1]/2)])
    if abs(angle) < .18:
        return gray, 0
    affine = cv2.getRotationMatrix2D((w/2,h/2),angle,1)
    return cv2.warpAffine(gray,affine,(w,h),borderValue=255), angle


def ink_cells(gray):
    # Long near-axis strokes suppress lettering and short fixture marks. Do not
    # close door gaps or hallucinate rooms: open/unbounded regions stay unknown.
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    n = max(16, round(max(gray.shape) * .009))
    hv = [cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones(shape, np.uint8)) for shape in [(1,n), (n,1)]]
    mask = cv2.bitwise_or(*hv)
    n, ids, stats, _ = cv2.connectedComponentsWithStats(cv2.bitwise_not(mask), connectivity=4)
    h, w = gray.shape
    cells = []
    for i, (x,y,dx,dy,area) in enumerate(stats[1:], 1):
        if x == 0 or y == 0 or x+dx == w or y+dy == h:
            continue
        if area < w*h*.00012 or area > w*h*.35 or min(dx,dy) < max(w,h)*.009:
            continue
        cells.append((i, [int(v) for v in (x,y,x+dx,y+dy,area)]))
    return mask, ids, cells


def extract(page, sheet, out, tesseract=None, paired=False, *, unscaled_diagnostics=False, correct_tilt=True):
    from parse_plan_pdf import classify_room
    from raster_plan import bars, dimension_tokens, measure_floor, ocr, printed_scales
    pno = sheet['page']
    prefix = f'raster-p{pno}'
    tesseract = tesseract or shutil.which('tesseract')
    if not tesseract:
        return dict(page=pno, status='UNKNOWN', reason='Tesseract unavailable')
    rotation = sheet.get('ocr_rotation') or 0
    long_edge = max(page.rect.width,page.rect.height)
    zoom = min(4, 3000/long_edge) if long_edge <= 720 else min(300/72, 5500/long_edge)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom).prerotate(rotation), colorspace=pymupdf.csGRAY)
    gray = np.frombuffer(pix.samples, np.uint8).reshape(pix.height,pix.width)
    deskew_angle = 0
    if correct_tilt and max(((page.rect & pymupdf.Rect(i['bbox'])).get_area()/page.rect.get_area()
            for i in page.get_image_info()), default=0) >= .9:
        gray, deskew_angle = deskew(gray)
    img = cv2.imencode('.png', gray)[1].tobytes()
    (out/f'{prefix}.png').write_bytes(img)
    try:
        text = subprocess.run([tesseract, 'stdin', 'stdout', '--psm', '11', 'tsv'], input=img,
                              env=os.environ | {'OMP_THREAD_LIMIT':'1'},
                              capture_output=True, timeout=28, check=True).stdout.decode('utf8','replace')
    except (OSError, subprocess.SubprocessError) as exc:
        return dict(page=pno, status='UNKNOWN', reason=type(exc).__name__, image=f'{prefix}.png')
    lines = defaultdict(list)
    for r in csv.DictReader(StringIO(text), delimiter='\t', quoting=csv.QUOTE_NONE):
        if r.get('text','').strip() and float(r.get('conf','-1')) >= 45:
            lines[tuple(r[k] for k in ('block_num','par_num','line_num'))].append(r)
    ink, ids, cells = ink_cells(gray)
    cell_index = dict(cells)
    overlay = cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    overlay[ink != 0] = (180, 130, 40)
    labels = []
    for words in lines.values():
        label = ' '.join(w['text'] for w in words).upper()
        kind = classify_room(label)
        if not kind or not label[0].isalpha():
            continue
        boxes = [(int(w['left']),int(w['top']),int(w['width']),int(w['height'])) for w in words]
        x0,y0,x1,y1 = min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[0]+b[2] for b in boxes),max(b[1]+b[3] for b in boxes)
        region = ids[y0:y1, x0:x1]
        values, counts = np.unique(region, return_counts=True)
        # Enclosed counters in large glyphs can survive the line filter.
        # Require one candidate to dominate the OCR box, not merely touch it.
        cell = next((int(v) for v,c in zip(values,counts)
                     if int(v) in cell_index and c > .65 * region.size), None)
        labels.append(dict(text=label, kind=kind, bbox_px=[x0,y0,x1,y1], candidate_cell=cell,
                           confidence=min(float(w['conf']) for w in words)))
        cv2.rectangle(overlay,(x0,y0),(x1,y1),(0,140,0) if cell else (0,0,220),2)
    for cell in {l['candidate_cell'] for l in labels}-{None}:
        x0,y0,x1,y1,_ = cell_index[cell]
        cv2.rectangle(overlay,(x0,y0),(x1,y1),(180,0,180),2)
    cv2.imwrite(str(out/f'{prefix}-overlay.png'),overlay)
    reading = [((' '.join(w['text'] for w in words)),
                [min(int(w['left']) for w in words),min(int(w['top']) for w in words),
                 max(int(w['left'])+int(w['width']) for w in words),
                 max(int(w['top'])+int(w['height']) for w in words)]) for words in lines.values()]
    scales = []
    wall_evidence = []
    partial_floor = {}
    try:
        if sheet.get('scale_text'):
            reading.append((sheet['scale_text'], [0,0,0,0]))
        if not printed_scales(reading, (page.rect.width/72,page.rect.height/72)) or any(
                'SCALE' in s.upper() for s,_ in reading):
            # A thin bottom band has fewer competing lines than full-page OCR.
            top = round(gray.shape[0]*.88)
            reading.extend((s,[a,b+top,c,d+top]) for s,(a,b,c,d) in
                           ocr(gray[top:],tesseract,min_conf=20) if 'SCALE' in s.upper())
        for s,(a,b,c,d) in list(reading):
            if not s.upper().startswith('SCALE') or d<=b:
                continue
            # Re-read the entire printed scale line, including words dropped
            # by sparse segmentation (especially the alternate paper size).
            pad=max(3,(d-b)//3)
            left,top=max(0,a-pad),max(0,b-pad)
            right=min(gray.shape[1],max(c+pad,a+43*(d-b)))
            crop=gray[top:d+pad,left:right]
            for text,_ in ocr(cv2.resize(crop,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC),
                              tesseract,psm=7,min_conf=0):
                reading.append((text,[left,top,right,d+pad]))
        scales = printed_scales(reading, (page.rect.width/72,page.rect.height/72))
        if len(scales)==1:
            from raster_plan import bars
            cleaned = gray.copy()
            for x,y,w,h in bars(ink, max(20, round(2*zoom*scales[0]))):
                if h > .18*zoom*scales[0]:
                    cleaned[y:y+h,x:x+w] = 255
            reading.extend((s,b) for s,b in ocr(cleaned,tesseract) if not any(
                s.casefold()==t.casefold() and abs(b[0]-c[0])<12 and abs(b[1]-c[1])<12 for t,c in reading))
        calibration, floor = measure_floor(gray,reading,scales,zoom,tesseract,pno,
                                           (sheet.get('level') or 1)-1,paired,
                                           wall_evidence=wall_evidence, partial_floor=partial_floor)
    except (OSError, subprocess.SubprocessError) as exc:
        calibration, floor = dict(status='UNKNOWN',reason=type(exc).__name__), None
    wall_file = None
    if wall_evidence:
        wall_file = f'{prefix}-walls.json'
        (out/wall_file).write_text(json.dumps(dict(status='CANDIDATES', scale_control=calibration,
                                                  walls=wall_evidence),indent=2)+'\n')
        wall_overlay = cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
        for wall in wall_evidence:
            a,b,c,d = map(round,wall['band_px'])
            cv2.rectangle(wall_overlay,(a,b),(c,d),(220,100,0),1)
        cv2.imwrite(str(out/f'{prefix}-walls.png'),wall_overlay)
    if floor:
        (out/f'{prefix}-metric.json').write_text(json.dumps(floor,indent=2)+'\n')
    partial_file = None
    if paired and partial_floor and not floor:
        partial_file = f'{prefix}-partial.json'
        (out/partial_file).write_text(json.dumps(partial_floor,indent=2)+'\n')
    diagnostic_file = None
    if unscaled_diagnostics:
        from raster_plan import read_wall_runs
        # A detection prior only, never measured scale or metric geometry.
        prior = scales[0] if len(scales) == 1 else 9
        runs = read_wall_runs(gray, prior*zoom)
        diagnostic_file = f'{prefix}-pixel-runs.json'
        (out/diagnostic_file).write_text(json.dumps(dict(runs=runs, detector_prior_pt_per_ft=prior)))
    data = dict(page=pno, diagnostics=diagnostic_file, level=sheet.get('level'), status='READ' if labels or floor else 'UNKNOWN', zoom=zoom, rotation=rotation,
                deskew_deg=deskew_angle, size_px=[pix.width,pix.height], image=f'{prefix}.png', overlay=f'{prefix}-overlay.png',
                labels=labels, enclosed_candidate_cells={c:cell_index[c] for c in sorted({l['candidate_cell'] for l in labels}-{None})},
                linear_ink_pixels=int(np.count_nonzero(ink)), printed_scale_candidates_ppf=sorted(scales),
                scale_verified=calibration['status']=='PASS', scale_control=calibration,
                wall_candidates=wall_file, wall_candidate_count=len(wall_evidence),
                metric_floor=f'{prefix}-metric.json' if floor else None, partial_floor=partial_file, note='OCR/ink overlap is provisional, not proof of room geometry or label recall.')
    (out/f'{prefix}.json').write_text(json.dumps(data,indent=2)+'\n')
    return data
