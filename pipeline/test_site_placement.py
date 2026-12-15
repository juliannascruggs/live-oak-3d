import math
import unittest

import pymupdf
from shapely.geometry import Polygon

from scene_registration import site_footprints, fit_floor_walls, dimension_scale_control


class RegistrationTest(unittest.TestCase):
    def test_dimensioned_exploded_dash_boundary(self):
        from scene_registration import lot_on_sheet
        doc = pymupdf.open(); page = doc.new_page(width=650, height=850)
        corners = [(100,100),(370,100),(370,775),(100,775)]
        for (a,b),label,pos in zip(zip(corners,corners[1:]+corners[:1]),
                ["N 90°00'00\"E 40.00'", "S 0°00'00\"E 100.00'", "N 90°00'00\"W 40.00'", "N 0°00'00\"E 100.00'"],
                [(200,95),(376,400),(200,789),(105,400)]):
            distance=math.dist(a,b); n=math.ceil(distance/30)
            for j in range(n):
                start=j/n; end=(j+(.55 if j<n-1 else 1))/n
                page.draw_line(tuple(x+(y-x)*start for x,y in zip(a,b)), tuple(x+(y-x)*end for x,y in zip(a,b)))
            # Degree glyph must be real PDF text, not OCR.
            page.insert_text(pos,label,fontsize=8,rotate=90 if a[0]==b[0] else 0)
        page.insert_text((168,130), 'TEST ST (50\' R.O.W.)')
        lot=[(0,100),(40,100),(40,0),(0,0)]
        err, _, scale, _, _ = lot_on_sheet(page,lot,{'name':'TEST ST','paths':[[(-10,95),(55,95)]]},'100 TEST ST')
        self.assertLess(err,.01)
        self.assertAlmostEqual(scale,6.75,places=2)
        lot[2]=(45,0)
        with self.assertRaises(ValueError):
            lot_on_sheet(page,lot)
    def test_survey_course_length_can_precede_bearing(self):
        from scene_registration import survey_edges
        doc = pymupdf.open(); page = doc.new_page()
        for y, label in [(100, "54.81'  N 29° 29' 04\" E"),
                         (250, "143.09'  S 60° 10' 13\" E"),
                         (400, "54.82'  S 29° 52' 38\" W")]:
            page.draw_line((50,y),(350,y))
            page.insert_text((150,y-5),label)
        self.assertEqual([f for f,_,_ in survey_edges(page)], [54.81,143.09,54.82])

    def test_duplicate_site_artwork_does_not_hide_a_distinct_layout(self):
        from scene_permits import distinct_site_views
        doc = pymupdf.open()
        for x in (75, 75, 90):
            page = doc.new_page(width=400, height=300)
            page.insert_text((60, 190), 'SITE PLAN')
            page.draw_rect((x, 40, x+110, 112))
        def row(i):
            return ('unknown', dict(site_page=i, permit_sha256='same',
                                    sheet_to_local=[[0,0],[1,0],[0,1]], structures=[]), doc[i-1])
        # Reopen to verify that export/storage does not change equivalence.
        doc = pymupdf.open(stream=doc.tobytes(), filetype='pdf')
        result = distinct_site_views([row(i) for i in (1,2,3)])
        self.assertEqual([r['site_page'] for _,r in result], [1,3])
        self.assertEqual(result[0][1]['duplicate_site_pages'], [2])

    def test_numbered_house_loops_require_their_own_ground_area(self):
        from scene_registration import numbered_house_footprints
        doc = pymupdf.open()
        site = doc.new_page(width=700,height=600)
        site.draw_rect((40,40,160,190), width=2)
        site.draw_rect((200,40,300,140), width=2)
        site.draw_rect((400,40,500,140), width=2)
        for n,x in enumerate((65,225,425),1):
            site.insert_text((x,85), f'HOUSE-{n}')
            site.insert_text((x,99), f"F.F.E.- {99+n:.2f}'")
        cover = doc.new_page(width=700,height=600)
        cover.insert_text((50,70),'SQUARE FOOTAGE TABLE (HOUSE-1)\nLOWER LEVEL\n140 S.F.\n1 CAR GARAGE\n40 S.F.')
        cover.insert_text((50,200),'SQUARE FOOTAGE TABLE (HOUSE-2 & 3)\nLOWER LEVEL\n100 S.F.')
        lot = Polygon([(0,0),(620,0),(620,500),(0,500)])
        rows = numbered_house_footprints(doc,doc[0],lot,10)
        self.assertEqual([(r['label'],r['area_sqft'],r['ffe']) for r in rows],
                         [('HOUSE-1',180,100),('HOUSE-2',100,101),('HOUSE-3',100,102)])
        # Missing architectural footprint: do not silently emit an incomplete group.
        self.assertFalse(numbered_house_footprints(doc,doc[0],lot.intersection(Polygon([(0,0),(350,0),(350,500),(0,500)])),10))

    def test_floor_offset_uses_permit_freeboard_on_terrain(self):
        from scene_registration import terrain_floor
        dem = dict(grid_size=[3,3],cell_ft=[10,10],origin_elevation_ft=700,vertical_datum="NAVD88",
                   vertices=[[10*j,-10*i,j+i] for i in range(3) for j in range(3)])
        ring=[(1,-1),(9,-1),(9,-9),(1,-9)]
        floor, audit = terrain_floor(dem,ring,709.5,None,1.0,.5)
        self.assertAlmostEqual(floor,701.8+.5)
        self.assertTrue(audit['estimated'])
        self.assertAlmostEqual(audit['min_clearance_ft'],.5)
        self.assertEqual(terrain_floor(dem,ring,705,'NAVD88 US survey feet',None,None)[0],705)
        self.assertIsNone(terrain_floor(dem,ring,705,None,None,None)[0])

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
