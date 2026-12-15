"""Private two-command scan benchmark: build sees PDF only, score sees reference later."""
import argparse
from pathlib import Path
import sys
import time

import cv2
import numpy as np
import pymupdf
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from city_plans import index_pdf
from raster import extract
from raster_benchmark import score as wall_score, draw_overlay, passes
from raster_house import assemble
from raster_plan import dominant_plan_runs, ocr
from round import dump, read, sha


def build(pdf, out, pages, baseline):
    start = time.monotonic()
    out.mkdir(mode=0o700, parents=True)
    if not pages:
        pages = [s for s in index_pdf(pdf, ocr=True) if s['kind']=='floor_plan']
    sheets = []
    with pymupdf.open(pdf) as doc:
        for sheet in pages:
            page = doc[sheet['page']-1]
            if max(((page.rect & pymupdf.Rect(i['bbox'])).get_area()/page.rect.get_area()
                    for i in page.get_image_info()), default=0) < .9:
                raise ValueError('Not a page-dominant scan')
            meta = extract(page, sheet, out, paired=True, unscaled_diagnostics=True,
                           correct_tilt=not baseline)
            if not meta.get('diagnostics'):
                sheets.append(meta)
                continue
            evidence = read(out/meta['diagnostics'])
            runs = evidence['runs']
            gray = cv2.imread(str(out/meta['image']), cv2.IMREAD_GRAYSCALE)
            ppf = evidence['detector_prior_pt_per_ft']*meta['zoom']
            if not baseline:
                runs = dominant_plan_runs(runs, ppf)
            proposal = assemble(gray, runs, ppf, [])
            from reviewed_raster import room_lines
            from parse_plan_pdf import classify_room
            labels = []
            for text, (a,b,c,d) in room_lines(list(ocr(gray,'tesseract',min_conf=24))):
                text = text.upper().rstrip('.').replace('BATH2','BATH 2')
                if (classify_room(text) or text=="OWNER'S RETREAT") and len(text)<=16:
                    labels.append(dict(text=text, at=[(a+c)/2,(b+d)/2]))
            def ring(poly):
                return list(poly.exterior.coords)[:-1]
            pixel_model = dict(runs=runs, outline=ring(proposal['shell']) if proposal else [],
                               cells=[dict(poly=ring(p), holes=[list(h.coords) for h in p.interiors],
                                           labels=[l['text'] for l in labels if p.covers(Point(l['at']))])
                                      for p in proposal['cells']] if proposal else [], labels=labels)
            name = f'page-{sheet["page"]}-pixel-model.json'
            dump(out/name, pixel_model)
            sheets.append(meta | dict(pixel_model=name, pixel_model_sha256=sha(out/name), page_rect=list(page.rect)))
    dump(out/'automatic.json', dict(provenance='automatic (scan only)', source_sha256=sha(pdf), sheets=sheets,
                                   baseline_without_scan_fixes=baseline, elapsed_s=round(time.monotonic()-start,2),
                                   release_ready=False))


def frame(shape, angle):
    w,h = shape
    return cv2.getRotationMatrix2D((w/2,h/2),angle,1)


def compare(out, guide, checks, reference, result):
    from shapely.geometry import Polygon
    manifest, key, control, ref = map(read, (out/'automatic.json', guide, checks, reference))
    digest = manifest['source_sha256']
    if not (key['sha256']==control['sha256']==ref['source_sha256']==digest and ref.get('reviewed_scan')
            and manifest['provenance']=='automatic (scan only)'):
        raise ValueError('Provenance or PDF mismatch')
    from reviewed_raster import calibrate, register_spans
    ppf = calibrate(key['ground_controls'])
    factor,_,_ = register_spans(key['fit_corners'],ppf)
    result.mkdir(mode=0o700, parents=True)
    sheets={s['page']:s for s in manifest['sheets']}
    rows=[]
    for level, spec in enumerate(key['floors']):
        page=spec['page']; meta=sheets.get(page,{})
        r = dict(page=page, scale_verified=meta.get('scale_verified',False), passed=False,
                 reference_rooms=len(ref['floors'][level]['rooms']), automatic_rooms=0,
                 exterior_closed=False, labels=[])
        manual_ppf=ppf/(factor if level else 1)
        truth=spec['shell_bands']+spec['interior_bands']
        if not meta.get('pixel_model'):
            rows.append(r | wall_score(truth,[],manual_ppf)); continue
        path=out/meta['pixel_model']
        if sha(path)!=meta['pixel_model_sha256']:
            raise ValueError('Automatic output changed after build')
        auto=read(path)
        # Undo our pixel normalization and replay the original reference image
        # transform. This is frame conversion, never fit against wall geometry.
        z=meta['zoom']; rz=spec['dpi']/72
        clip=pymupdf.Rect(spec['clip'])*pymupdf.Matrix(rz,rz)
        ci=clip.irect
        bounds=pymupdf.Rect(meta['page_rect'])*pymupdf.Matrix(z,z).prerotate(meta['rotation'])
        offset=np.array([bounds.irect.x0,bounds.irect.y0]); transform=pymupdf.Matrix(z,z).prerotate(meta['rotation'])
        a=cv2.invertAffineTransform(frame(meta['size_px'],meta['deskew_deg']))
        b=frame([ci.width,ci.height],spec['deskew'])
        def to_ref(xy):
            raw=pymupdf.Point(*(a@[*xy,1]+offset))*~transform
            x,y=b@[raw.x*rz-ci.x0,raw.y*rz-ci.y0,1]
            return (ci.height-1-y,x)
        found=[]
        for axis,l,h,m,t in auto['runs']:
            ends=[to_ref((m,v) if axis else (v,m)) for v in (l,h)]
            ax=1-axis if meta['rotation']%180==0 else axis
            found.append((ax,*sorted(v[ax] for v in ends),sum(v[1-ax] for v in ends)/2,t*rz/z))
        metrics=wall_score(truth,found,manual_ppf)
        draw_overlay(cv2.imread(str(out/meta['image']),0), [], auto['runs'], result/f'p{page}-walls.png')
        cells=[Polygon([to_ref(p) for p in c['poly']],[[to_ref(p) for p in h] for h in c['holes']]) for c in auto['cells']]
        for mark in (c for c in control['rooms'] if c['level']==level):
            hit=[i for i,p in enumerate(cells) if p.covers(Point(mark['at']))]
            seen=any(l['text']==mark['label'] and Point(to_ref(l['at'])).distance(Point(mark['at']))<=2*manual_ppf
                     for l in auto['labels'])
            r['labels'].append(dict(label=mark['label'], ocr_near_anchor=seen,
                                    assigned=len(hit)==1 and mark['label'] in auto['cells'][hit[0]]['labels']))
        shell=Polygon([to_ref(p) for p in auto['outline']])
        # Pixel footprint IoU against the hand-traced topology model.
        origin=np.asarray(key['fit_corners'][0][0]); off=np.asarray(register_spans(key['fit_corners'],ppf)[1]) if level else 0
        fac=factor if level else 1
        ref_shell=Polygon([(np.asarray([x,-y])*ppf*fac+origin-off)/fac for x,y in ref['floors'][level]['outline']])
        iou=shell.intersection(ref_shell).area/shell.union(ref_shell).area if shell.is_valid else 0
        rows.append(r | metrics | dict(exterior_closed=bool(auto['outline']), footprint_iou=iou,
                    automatic_rooms=len(cells), predicted_bands=len(found), reference_bands=len(truth),
                    passed=bool(meta.get('scale_verified') and passes(metrics) and iou>=.90 and cells and
                                r['labels'] and all(m['assigned'] for m in r['labels']))))
    dump(result/'score.json',dict(provenance='automatic (scan only)', reference_provenance='reference (hand-traced)',
                                 source_sha256=digest, output_sha256=sha(out/'automatic.json'),
                                 reference_sha256=sha(reference), guide_sha256=sha(guide), controls_sha256=sha(checks),
                                 automatic_house_pass=False, sheets=rows, elapsed_s=manifest['elapsed_s']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    b=commands.add_parser('build'); b.add_argument('pdf',type=Path); b.add_argument('out',type=Path)
    b.add_argument('--pages',nargs='+',type=int,help='Sheet numbers only; omit for source-only discovery')
    b.add_argument('--baseline',action='store_true',help='Same pixel diagnostics with deskew disabled')
    s=commands.add_parser('score')
    for arg in ('out','guide','checks','reference','result'):
        s.add_argument(arg,type=Path)
    a=parser.parse_args()
    if a.command=='build':
        build(a.pdf,a.out,[dict(page=n,level=i) for i,n in enumerate(a.pages,1)] if a.pages else [],a.baseline)
    else:
        compare(a.out,a.guide,a.checks,a.reference,a.result)


if __name__=='__main__':
    main()
