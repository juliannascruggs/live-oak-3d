"""Local raster floor-sheet evidence: OCR boxes and provisional ink-enclosed cells.
Coordinates are in the rendered, rotated PNG, not in building feet. The drawing
scale is a candidate only: a resized scan can invalidate the printed ratio.
"""
from collections import defaultdict
import csv
from io import StringIO
import json
import shutil
import subprocess

import cv2
import numpy as np
import pymupdf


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


def extract(page, sheet, out, tesseract=None, paired=False):
    from parse_plan_pdf import classify_room, SCALE_RE
    from fractions import Fraction
    pno = sheet['page']
    prefix = f'raster-p{pno}'
    tesseract = tesseract or shutil.which('tesseract')
    if not tesseract:
        return dict(page=pno, status='UNKNOWN', reason='Tesseract unavailable')
    rotation = sheet.get('ocr_rotation') or 0
    zoom = min(4, 3000 / max(page.rect.width,page.rect.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom).prerotate(rotation), colorspace=pymupdf.csGRAY)
    img = pix.tobytes('png')
    (out/f'{prefix}.png').write_bytes(img)
    try:
        text = subprocess.run([tesseract, 'stdin', 'stdout', '--psm', '11', 'tsv'], input=img,
                              capture_output=True, timeout=28, check=True).stdout.decode('utf8','replace')
    except (OSError, subprocess.SubprocessError) as exc:
        return dict(page=pno, status='UNKNOWN', reason=type(exc).__name__, image=f'{prefix}.png')
    lines = defaultdict(list)
    for r in csv.DictReader(StringIO(text), delimiter='\t'):
        if r.get('text','').strip() and float(r.get('conf','-1')) >= 45:
            lines[tuple(r[k] for k in ('block_num','par_num','line_num'))].append(r)
    gray = np.frombuffer(pix.samples, np.uint8).reshape(pix.height,pix.width)
    ink, ids, cells = ink_cells(gray)
    cell_index = dict(cells)
    overlay = cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    overlay[ink != 0] = (180, 130, 40)
    labels, scales = [], set()
    for words in lines.values():
        label = ' '.join(w['text'] for w in words).upper()
        for match in SCALE_RE.finditer(label):
            try:
                scale = 72 * sum(Fraction(part) for part in match[1].split('-'))
            except (ValueError, ZeroDivisionError):
                continue
            if 1 <= scale <= 144:
                scales.add(float(scale))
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
    from raster_plan import measure_floor, ocr, bars
    reading = [((' '.join(w['text'] for w in words)),
                [min(int(w['left']) for w in words),min(int(w['top']) for w in words),
                 max(int(w['left'])+int(w['width']) for w in words),
                 max(int(w['top'])+int(w['height']) for w in words)]) for words in lines.values()]
    try:
        if len(scales)==1:
            # Heavy connected ink can hide text from sparse page segmentation.
            cleaned = gray.copy()
            for x,y,w,h in bars(ink, max(20, round(2*zoom*next(iter(scales))))):
                if h > .18*zoom*next(iter(scales)):
                    cleaned[y:y+h,x:x+w] = 255
            extra = list(ocr(cleaned,tesseract))
            reading.extend((s,b) for s,b in extra if not any(s.casefold()==t.casefold() and
                           abs(b[0]-c[0])<12 and abs(b[1]-c[1])<12 for t,c in reading))
        calibration, floor = measure_floor(gray,reading,sorted(scales),zoom,tesseract,pno,(sheet.get('level') or 1)-1,paired)
    except (OSError, subprocess.SubprocessError) as exc:
        calibration, floor = dict(status='UNKNOWN',reason=type(exc).__name__), None
    if floor:
        (out/f'{prefix}-metric.json').write_text(json.dumps(floor,indent=2)+'\n')
    data = dict(page=pno, level=sheet.get('level'), status='READ' if labels or floor else 'UNKNOWN', zoom=zoom, rotation=rotation,
                size_px=[pix.width,pix.height], image=f'{prefix}.png', overlay=f'{prefix}-overlay.png',
                labels=labels, enclosed_candidate_cells={c:cell_index[c] for c in sorted({l['candidate_cell'] for l in labels}-{None})},
                linear_ink_pixels=int(np.count_nonzero(ink)), printed_scale_candidates_ppf=sorted(scales),
                scale_verified=calibration['status']=='PASS', scale_control=calibration,
                metric_floor=f'{prefix}-metric.json' if floor else None, note='OCR/ink overlap is provisional, not proof of room geometry or label recall.')
    (out/f'{prefix}.json').write_text(json.dumps(data,indent=2)+'\n')
    return data
