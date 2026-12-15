"""Private vector-to-image wall benchmark; no vector geometry enters detection."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import cv2
import numpy as np
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from raster_plan import read_wall_runs


def samples(source, target, ppf):
    distances, weights = [], []
    for axis, lo, hi, mid, _ in source:
        n = max(1, int(np.ceil((hi-lo)/ppf*12)))
        points = lo+(np.arange(n)+.5)*(hi-lo)/n
        d = np.full(n, np.inf)
        for other, a, b, m, _ in target:
            if other == axis:
                np.minimum(d, np.hypot(np.maximum(0, np.maximum(a-points, points-b)), m-mid), out=d)
        distances.extend(d*12/ppf)
        weights.extend([(hi-lo)/n]*n)
    return np.array(distances), np.array(weights)


def score(reference, predicted, ppf):
    def direction(a, b):
        d, w = samples(a, b, ppf)
        match = d <= 2
        finite = np.isfinite(d)
        return dict(within_2in=float(w[match].sum()/w.sum()) if len(w) else 0,
                    rms_in=float(np.sqrt(np.average(d**2, weights=w))) if len(w) and finite.all() else None,
                    within_2in_rms=float(np.sqrt(np.average(d[match]**2,weights=w[match]))) if match.any() else None)
    return dict(recall=direction(reference,predicted), precision=direction(predicted,reference))


def passes(scores):
    """Require 90% length recall and ≤2 in RMS in both directions."""
    return scores['recall']['within_2in'] >= .9 and all(
        scores[key]['rms_in'] is not None and scores[key]['rms_in'] <= 2
        for key in ('recall', 'precision'))


def replay(row, sheet, out, dpi):
    from parse_plan_pdf import parse_sheet, sheet_info, garage_schedule, unit_title
    pdf = Path(row['path'])
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != row['sha256']:
        raise ValueError(f'Source PDF hash changed: {pdf.name}')
    index = sheet['page']-1
    with pymupdf.open(pdf) as doc:
        page = doc[index]
        info = sheet_info(page)
        vector_ppf = info['scale'] or 18.
        level = sheet['level']-1
        unit = unit_title(page)
        truth = parse_sheet(page,index,vector_ppf,level,[d for d in garage_schedule(doc) if level==0 or d.get('kind')=='door'],unit=unit[0] if unit else None)
        pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        image = pix.tobytes('png')
        rotation = page.rotation_matrix
    # The render itself provides the controlled scale, independent of OCR.
    gray = cv2.imdecode(np.frombuffer(image,np.uint8),cv2.IMREAD_GRAYSCALE)
    ppf = vector_ppf * dpi/72
    ref = []
    excluded = []
    for w in truth['walls']:
        if w['src'].split(':')[-1] not in ('pairs','fill'):
            excluded.append(w['id'])
            continue  # opening carriers are not wall linework
        a,b = [(pymupdf.Point(x*ppf,-y*ppf) * pymupdf.Matrix(72/dpi,72/dpi) * rotation) * pymupdf.Matrix(dpi/72,dpi/72) for x,y in (w['a'],w['b'])]
        axis = int(abs(a.x-b.x)<abs(a.y-b.y))
        ref.append((axis,*sorted([a[axis],b[axis]]),(a[1-axis]+b[1-axis])/2,w['t']*ppf))
    metadata = dict(excluded_non_wall_sources=excluded, px_per_ft=ppf, dpi=dpi, page=sheet['page'],
                    source_sha256=row['sha256'], raster_sha256=hashlib.sha256(image).hexdigest(),
                    scale_source='vector sheet scale (controlled rasterization)', scale_assumed=not bool(info['scale']))
    return evaluate(gray, image, ref, metadata, out)


def frozen_replay(row, sheet, prior, out):
    record = json.loads((prior/'runs.json').read_text())
    meta = record['result']
    image = (prior/'image.png').read_bytes()
    if (meta['source_sha256'] != row['sha256'] or meta['page'] != sheet['page'] or
            hashlib.sha256(Path(row['path']).read_bytes()).hexdigest() != row['sha256'] or
            hashlib.sha256(image).hexdigest() != meta['raster_sha256']):
        raise ValueError('Frozen benchmark inputs do not match the corpus')
    gray = cv2.imdecode(np.frombuffer(image,np.uint8),cv2.IMREAD_GRAYSCALE)
    return evaluate(gray, image, record['reference'], meta, out)


def evaluate(gray, image, ref, metadata, out):
    ppf = metadata['px_per_ft']
    found = read_wall_runs(gray,ppf)
    scores = score(ref,found,ppf)
    result = dict(metadata, **scores, passes=passes(scores), reference=len(ref), predicted=len(found))
    out.mkdir(parents=True,exist_ok=True)
    (out/'image.png').write_bytes(image)
    (out/'runs.json').write_text(json.dumps(dict(result=result,reference=ref,predicted=found),indent=2))
    draw_overlay(gray, ref, found, out/'walls.png')
    return result


def draw_overlay(gray, reference, predicted, path):
    overlay = cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    for runs, color in [(reference,(10,20,235)),(predicted,(220,100,0))]:
        for axis,a,b,m,_ in runs:
            u,v = ((m,a),(m,b)) if axis else ((a,m),(b,m))
            cv2.line(overlay,tuple(map(round,u)),tuple(map(round,v)),color,2)
    cv2.imwrite(str(path),overlay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('corpus',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--dpi',type=int,default=200)
    parser.add_argument('--require-pass',action='store_true',help='Exit nonzero unless all four controls pass')
    parser.add_argument('--frozen-reference',type=Path,
                        help='Rescore against a prior benchmark’s exact raster and vector reference')
    args=parser.parse_args()
    results = []
    for row in json.loads(args.corpus.read_text())['accepted']:
        if row['house'] not in ('4513-hank-ave','4700-banister-ln'):
            continue
        for sheet in row['pages']:
            if sheet['kind']=='floor_plan' and sheet['vector']:
                subdir = Path(row['house'])/str(sheet['page'])
                if args.frozen_reference:
                    result = frozen_replay(row,sheet,args.frozen_reference/subdir,args.out/subdir)
                else:
                    result = replay(row,sheet,args.out/subdir,args.dpi)
                results.append((row['house'], sheet['page'], result))
                print(row['house'], sheet['page'], result['recall'], result['precision'],
                      'PASS' if result['passes'] else 'FAIL', flush=True)
    expected = {('4513-hank-ave',3),('4513-hank-ave',4),('4700-banister-ln',5),('4700-banister-ln',6)}
    if len(results) != len(expected) or {(name,p) for name,p,_ in results} != expected:
        raise SystemExit('Incomplete or duplicate raster benchmark cohort')
    if args.require_pass and not all(r['passes'] for _,_,r in results):
        raise SystemExit(1)


if __name__=='__main__':
    main()
