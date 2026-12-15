import unittest

import pymupdf as fitz

from outlined_plan import VectorInk, marked_dimensions, scale_from_controls


class OutlinedPlanTests(unittest.TestCase):
    def test_rotation_and_tick_stations_not_line_ends(self):
        doc = fitz.open()
        p = doc.new_page(width=300, height=300)
        p.set_rotation(90)
        for a,b in [((20,100),(20,204)), ((14,102),(29,102)), ((14,202),(29,202)),
                    ((18,100),(22,104)), ((18,200),(22,204))]:
            p.draw_line(a,b,width=.06)
        ink = VectorInk(p)
        rows = marked_dimensions(ink, [('10\'-0"', [140,9,156,17], 0)])
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]['pt_per_ft'], 10)
        self.assertEqual(rows[0]['axis'], 'x')

    def test_requires_both_axes_and_never_accepts_stretch(self):
        x = dict(axis='x', pt_per_ft=9., endpoints_pt=[[0,0],[90,0]])
        y = dict(axis='y', pt_per_ft=9., endpoints_pt=[[0,0],[0,90]])
        self.assertEqual(scale_from_controls([x,y],[9,18])['status'],'PASS')
        self.assertEqual(scale_from_controls([x],[9,18])['status'],'UNKNOWN')
        self.assertEqual(scale_from_controls([x,dict(y, pt_per_ft=9.2)],[9,18])['status'],'UNKNOWN')
        self.assertEqual(scale_from_controls([x,y],[18])['status'],'UNKNOWN')

    def test_pairs_preserve_native_faces_and_reject_short_glyphs(self):
        doc = fitz.open()
        p = doc.new_page(width=250,height=250)
        for y in (40,44,60):
            p.draw_line((20,y),(200,y),width=.78)
        for a,b in [((30,80),(35,80)), ((30,84),(35,84))]:
            p.draw_line(a,b,width=.78)
        self.assertEqual(VectorInk(p).wall_bands(9),[(0,20,200,42,4)])
