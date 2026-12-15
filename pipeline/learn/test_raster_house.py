import unittest
import numpy as np
import cv2
from raster_house import assemble, register
from reviewed_raster import calibrate, room_lines, register_spans


class ReviewedScan(unittest.TestCase):
    def test_stacked_label_requires_alignment_and_unique_match(self):
        top = ("OWNER'S", [100,100,181,120])
        bottom = ('RETREAT', [101,129,182,149])
        self.assertEqual(list(room_lines([top,bottom]))[-1][0], "OWNER'S RETREAT")
        self.assertEqual(list(room_lines([top,top,bottom]))[-1], bottom)
        self.assertEqual(list(room_lines([top,('RETREAT',[181,129,262,149])]))[-1][0], 'RETREAT')

    def test_marked_dimensions_reject_stretched_ground(self):
        dimensions = [dict(axis=0,ft=10,ticks=[1,401]),dict(axis=1,ft=20,ticks=[10,810])]
        self.assertEqual(calibrate(dimensions),40)
        dimensions[1]['ticks'][1] += 30
        with self.assertRaisesRegex(ValueError,'disagree'):
            calibrate(dimensions)

    def test_reviewed_fit_requires_three_noncollinear_corners(self):
        with self.assertRaisesRegex(ValueError,'rejected'):
            register_spans([([x,0],[x,0]) for x in (0,100,300)],40)


class RasterHouse(unittest.TestCase):
    def test_shell_requires_ink_in_opening(self):
        gray = np.full((700, 700), 255, np.uint8)
        runs = [(0,100,280,100,15),(0,400,600,100,15),
                (0,100,600,600,15),(1,100,600,100,15),(1,100,600,600,15),
                (1,100,600,350,15)]
        for axis,a,b,m,t in runs:
            p,q = ((m,a),(m,b)) if axis else ((a,m),(b,m))
            cv2.line(gray,p,q,0,t)
        self.assertIsNone(assemble(gray,runs,40,[(200,300),(450,300)]))
        for y in (95,100,105):
            cv2.line(gray,(280,y),(400,y),0,1)
        result = assemble(gray,runs,40,[(200,300),(450,300)])
        self.assertEqual(len(result['cells']),2)
        self.assertEqual(len(result['bridges']),1)

    def test_registration_requires_a_separate_corner(self):
        src = [(0,0),(400,0),(400,400),(0,400)]
        target = [(a*1.01+25,b*1.01+30) for a,b in src]
        self.assertAlmostEqual(register(target,src,40)['factor'],1.01)
        self.assertIsNone(register(target[:3],src[:3],40))
        self.assertIsNone(register(target,[(x,y*1.05) for x,y in src],40))
