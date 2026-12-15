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

    def test_native_swing_reaches_metric_frame_on_rotated_sheet(self):
        from outlined_reader import native_swing_seals
        doc = fitz.open()
        page = doc.new_page(width=300, height=280)
        for x0, x1 in ((20,80),(107,165)):
            page.draw_rect((x0,100,x1,104), width=.75)
        shape = page.new_shape()
        shape.draw_bezier((107,100),(107,85.09),(94.91,73),(80,73))
        shape.finish(width=.3)
        shape.commit()
        page.draw_line((80,73),(80,100),width=.3)
        page.set_rotation(90)
        self.assertEqual(list(native_swing_seals(page,9,2)), [(1,160,214,356,8)])
        page.set_rotation(0)
        page.draw_rect((78,71,109,105), color=None, fill=(1,1,1), overlay=True)
        # A hidden swing or jamb should not survive the visible-ink filter.
        self.assertFalse(list(native_swing_seals(page,9,2)))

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
