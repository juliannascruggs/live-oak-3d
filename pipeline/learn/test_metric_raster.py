import math
from pathlib import Path
import tempfile
import unittest

import pymupdf

from round import PIPE, build, challenge, read, sha
import sys

sys.path.insert(0, str(PIPE))


def scan(root, stretch=1, label_scale=True, reverse=False, open_outline=False, plan_title=False):
    with pymupdf.open() as source, pymupdf.open() as target:
        p = source.new_page(width=576, height=504)
        top = [(90,90,360,9)] if not open_outline else [(90,90,72,9),(360,90,90,9)]
        for x,y,w,h in top+[(90,351,360,9),(90,90,9,270),(441,90,9,270),(261,90,9,270)]:
            p.draw_rect(pymupdf.Rect(x,y,x+w,y+h), color=None, fill=(0,0,0))
        p.insert_text((132,210),'BEDROOM',fontsize=13)
        p.insert_text((313,210),'LIVING',fontsize=13)
        if plan_title:
            p.insert_text((115,455),'FIRST FLOOR PLAN',fontsize=17)
        if label_scale:
            p.insert_text((96,414),'''SCALE 1/4" = 1'-0"''',fontsize=15)
        for x,y,axis,length,text in [(90,62,0,360,"20'-0\""),(480,90,1,270,"15'-0\"")]:
            a,b = (x,y), (x+length,y) if axis==0 else (x,y+length)
            p.draw_line(a,b,width=.8)
            for u,v in (a,b):
                p.draw_line((u-4,v+4),(u+4,v-4),width=1)
            if axis==0:
                p.insert_text((x+length/2-19,y+(17 if reverse else -6)),text,fontsize=14)
            elif reverse:
                p.insert_text((x+17,y+length/2-18),text,fontsize=14,rotate=270)
            else:
                p.insert_text((x-6,y+length/2+18),text,fontsize=14,rotate=90)
        q=target.new_page(width=576*stretch,height=504)
        q.insert_image(q.rect,pixmap=p.get_pixmap(dpi=180),keep_proportion=False)
        pdf=root/'scan.pdf'; target.save(pdf)
    return dict(path=str(pdf),sha256=sha(pdf),expected_levels=1,pages=[dict(page=1,kind='floor_plan',method='ocr',vector=False,level=1)])


class MetricRaster(unittest.TestCase):
    def test_image_only_plan_scores_verified_scale_walls_and_rooms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); row=scan(root); out=root/'out'
            result=build(row,out); checks,detail=challenge(row,result,out)
            self.assertEqual((checks['geometry'],checks['dimensions'],checks['closed_rooms']),('PASS',)*3, detail)
            self.assertEqual(checks['reachability_proxy'],'UNKNOWN')
            f=read(out/'house.json')['floors'][0]
            self.assertEqual({r['name'] for r in f['rooms']},{'living','bedroom'})
            self.assertAlmostEqual(max(math.dist(w['a'],w['b']) for w in f['walls']),20,delta=2/12)
            self.assertAlmostEqual(f['walls'][0]['t'],.5,delta=1/12)

    def test_reads_labels_on_either_side_and_vertical_direction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); row=scan(root,reverse=True); out=root/'out'
            result=build(row,out)
            self.assertTrue(result['raster'][0]['scale_verified'], result)

    def test_paper_size_selects_printed_ratio_not_first_ratio(self):
        from raster_plan import printed_scales
        line = [('''SCALE |/4"=|'-O" (22"X34") - |/8"=|'-O" (II"XIT")''', [])]
        self.assertEqual(printed_scales(line, (17,11)), [9.0])
        self.assertEqual(printed_scales(line, (34,22)), [18.0])
        self.assertEqual(printed_scales(line, (8.5,11)), [9.0,18.0])

    def test_chain_uses_adjacent_witness_lines_not_overall_width(self):
        import cv2
        import numpy as np
        from raster_plan import dimension_hits
        ink = np.zeros((110,640), np.uint8)
        cv2.line(ink, (20,70), (620,70), 255, 1)
        for x in (20,220,620):
            cv2.line(ink, (x,58), (x,84), 255, 1)
        hits = dimension_hits(ink, [('10\'-0"', [98,52,142,65])], 20)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['endpoints_px'], [[20,70],[220,70]])
        self.assertEqual(hits[0]['px_per_ft'], 20)
        ink[:,220] = 0
        self.assertFalse(dimension_hits(ink, [('10\'-0"', [98,52,142,65])], 20))

    def test_open_plan_exports_candidates_not_a_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); row=scan(root,open_outline=True); out=root/'out'
            result=build(row,out,paired=True)
            page=result['raster'][0]
            self.assertTrue(page['scale_verified'])
            self.assertGreater(page['wall_candidate_count'], 0)
            self.assertIsNone(page['metric_floor'])
            self.assertEqual(read(out/page['wall_candidates'])['status'],'CANDIDATES')
            self.assertFalse((out/'house.json').exists())
            preview = root/'preview'
            built = build(row, preview, paired=True, partial_raster=True)
            checks, _ = challenge(row, built, preview)
            self.assertEqual(built['status'], 'PARTIAL')
            self.assertEqual(checks['geometry'], 'UNKNOWN')
            self.assertEqual(checks['closed_rooms'], 'UNKNOWN')
            f = read(preview/'house.json')['floors'][0]
            self.assertTrue(f['walls'])
            self.assertFalse(f['rooms'] or f['openings'] or f['outline'])
            self.assertIsNone(f['ceiling'])

    def test_stretched_scan_does_not_get_metric_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); row=scan(root,stretch=1.08); out=root/'out'
            built=build(row,out,paired=True)
            checks,_=challenge(row,built,out)
            self.assertEqual(checks['geometry'],'UNKNOWN')
            self.assertFalse(built['raster'][0]['scale_verified'])
            self.assertIsNone(built['raster'][0]['wall_candidates'])
            self.assertFalse((out/'house.json').exists())
