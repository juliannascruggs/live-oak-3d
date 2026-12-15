import math
import unittest

import pymupdf
from shapely.geometry import Polygon

from scene_registration import site_footprints, fit_floor_walls, dimension_scale_control


class RegistrationTest(unittest.TestCase):
    def test_adjacent_fill_tiles_not_pool_or_porch(self):
        doc = pymupdf.open()
        p = doc.new_page(width=500, height=500)
        for (rect, gray) in [((60,60,240,150),.8),((60,150,180,250),.8),((180,150,240,210),.9),((250,150,310,250),.8)]:
            p.draw_rect(rect, color=None, fill=(gray,)*3)
        p.insert_text((80,95),'FFE: 667.5')
        p.insert_text((360,200),'1ST FLOOR'); p.insert_text((360,213),'282 SF')
        [(_, outline)] = site_footprints(p, [(0,0),(340,0),(340,300),(0,300)],10)
        self.assertAlmostEqual(outline.area/100, 282, places=2)

    def test_walls_register_even_when_envelope_includes_other_ink(self):
        outline=[(0,0),(24,0),(24,9),(17,9),(17,16),(0,16)]
        a=.63
        tr=lambda p:(42+math.cos(a)*p[0]-math.sin(a)*p[1],-5+math.sin(a)*p[0]+math.cos(a)*p[1])
        target=Polygon(list(map(tr,outline)))
        walls=[dict(a=p,b=q,t=.5) for p,q in zip(outline,outline[1:]+outline[:1])]
        walls.append(dict(a=(0,-8),b=(30,-8),t=.5))
        fit, audit = fit_floor_walls(walls,target)
        self.assertLess(math.dist(fit(outline[3]),tr(outline[3])),.5)
        self.assertGreater(audit['wall_supported_fraction'],.94)
        with self.assertRaises(ValueError):
            fit_floor_walls(walls[:2]+walls[-1:],target)

    def test_dimension_scale_needs_two_axes(self):
        doc=pymupdf.open(); p=doc.new_page(); s=p.new_shape()
        for a,b in [((50,50),(230,50)),((50,43),(50,57)),((230,43),(230,57)),((250,80),(250,350)),((243,80),(257,80)),((243,350),(257,350))]: s.draw_line(a,b)
        s.finish(width=.4); s.commit()
        p.insert_text((126,48),'''10'-0"''',fontsize=8)
        self.assertIsNone(dimension_scale_control(p,18))
        p.insert_text((247,230),'''15'-0"''',fontsize=8,rotate=90)
        self.assertEqual(len(dimension_scale_control(p,18)),2)
