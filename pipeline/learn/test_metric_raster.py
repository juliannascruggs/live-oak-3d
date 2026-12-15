import math
from pathlib import Path
import tempfile
import unittest

import pymupdf

from round import build, challenge, read, sha


def scan(root, stretch=1, label_scale=True):
    with pymupdf.open() as source, pymupdf.open() as target:
        p = source.new_page(width=576, height=504)
        for x,y,w,h in [(90,90,360,9),(90,351,360,9),(90,90,9,270),(441,90,9,270),(261,90,9,270)]:
            p.draw_rect(pymupdf.Rect(x,y,x+w,y+h), color=None, fill=(0,0,0))
        p.insert_text((132,210),'BEDROOM',fontsize=13)
        p.insert_text((313,210),'LIVING',fontsize=13)
        if label_scale:
            p.insert_text((96,414),'''SCALE 1/4" = 1'-0"''',fontsize=15)
        for x,y,axis,length,text in [(90,62,0,360,"20'-0\""),(480,90,1,270,"15'-0\"")]:
            a,b = (x,y), (x+length,y) if axis==0 else (x,y+length)
            p.draw_line(a,b,width=.8)
            for u,v in (a,b):
                p.draw_line((u-4,v+4),(u+4,v-4),width=1)
            if axis==0:
                p.insert_text((x+length/2-19,y-6),text,fontsize=14)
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

    def test_stretched_scan_does_not_get_metric_credit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); row=scan(root,stretch=1.08); out=root/'out'
            checks,_=challenge(row,build(row,out),out)
            self.assertEqual(checks['geometry'],'UNKNOWN')
            self.assertFalse((out/'house.json').exists())
