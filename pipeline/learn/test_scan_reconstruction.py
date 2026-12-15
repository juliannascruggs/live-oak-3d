import unittest

import cv2
import numpy as np

from raster_plan import dimension_hits


class ScanReconstruction(unittest.TestCase):
    def test_partial_swing_seals_room_without_filling_opening(self):
        from raster_house import assemble
        gray = np.full((700, 700), 255, np.uint8)
        runs = [(0,100,600,100,14),(0,100,600,600,14),
                (1,100,600,100,14),(1,100,600,600,14),
                (0,100,290,350,14),(0,410,600,350,14)]
        cv2.line(gray, (290,350), (375,435), 0, 2)
        cv2.ellipse(gray,(290,350),(120,120),0,0,45,0,2)
        result = assemble(gray,runs,40,[],allow_swing=True,scan_repairs=True)
        self.assertEqual(len(result['cells']), 2)
        self.assertEqual(len(result['bridges']), 1)
        gray.fill(255)
        self.assertEqual(len(assemble(gray,runs,40,[],allow_swing=True,scan_repairs=True)['cells']), 1)

    def test_crossing_wall_swing_splits_private_rooms_but_not_open_plan_labels(self):
        from raster_house import assemble, split_scan_rooms
        gray = np.full((700,700),255,np.uint8)
        runs = [(0,100,600,100,14),(0,100,600,600,14),
                (1,100,600,100,14),(1,100,600,600,14),(0,220,600,350,14)]
        labels = [dict(text='BEDROOM 1',name='bedroom',at=(350,220)),
                  dict(text='BEDROOM 2',name='bedroom',at=(350,480))]
        cv2.line(gray,(100,350),(185,435),0,2)
        cv2.ellipse(gray,(100,350),(120,120),0,0,45,0,2)
        one = assemble(gray,runs,40,[],allow_swing=True,scan_repairs=True)
        self.assertEqual(len(one['cells']),1)
        two = split_scan_rooms(one,gray,runs,40,labels)
        self.assertEqual(len(two['cells']),2)
        self.assertTrue(two['shell'].equals(one['shell']))
        open_plan = [dict(l,name='living') for l in labels]
        self.assertEqual(len(split_scan_rooms(one,gray,runs,40,open_plan)['cells']),1)
        gray.fill(255)
        self.assertEqual(len(split_scan_rooms(one,gray,runs,40,labels)['cells']),1)

    def test_scan_names_keep_number_and_drop_fixture_label(self):
        from scan_answer_key import room_labels, reconcile_scan_labels
        a = room_labels([('BEDRM3', (0,0,80,20)), ('SHOWER', (0,60,80,80)),
                         ('GARAGE', (0,100,80,120))])
        b = room_labels([('BEDROOM 3',(1,2,88,22)), ('BEDROOM 3',(200,2,288,22))])
        labels = reconcile_scan_labels(a+b,40)
        self.assertEqual([(l['display_name'], l['name']) for l in labels],
                         [('Bedroom 3','bedroom'),('Garage','carport'),('Bedroom 3','bedroom')])

    def test_white_core_wall_recovery_requires_two_faces_and_a_junction(self):
        from raster_house import recover_clear_scan_bands
        gray=np.full((300,400),255,np.uint8)
        runs=[(0,40,360,60,18)]
        partition=(1,65,250,100,18)
        floating=(1,130,250,200,18)
        for _,a,b,m,t in (partition,floating):
            for x in (m-t//2,m+t//2):
                cv2.line(gray,(x,a),(x,b),0,2)
        self.assertEqual(recover_clear_scan_bands(gray,runs,[partition,floating],40),[partition])
        gray[:,108:112]=255
        self.assertEqual(recover_clear_scan_bands(gray,runs,[partition,floating],40),[])

    def test_unsupported_thick_band_does_not_become_a_wall(self):
        from raster_house import prune_scan_artifacts
        isolated = (0,100,260,220,32)
        carrier = (0,100,430,100,32)
        junction = (1,99,380,430,18)
        self.assertEqual(prune_scan_artifacts([isolated,carrier,junction],40), [carrier,junction])

    def test_scan_partition_retry_requires_ink_and_does_not_move_shell(self):
        from raster_house import assemble, recover_scan_partition
        g=np.full((700,700),255,np.uint8)
        runs=[(0,100,600,100,16),(0,100,600,600,16),
              (1,100,600,100,16),(1,100,600,600,16)]
        labels=[dict(text=f'BEDRM {i}', name='bedroom', at=(350,y)) for i,y in enumerate((250,450),1)]
        original=assemble(g,runs,40,[],allow_swing=True,scan_repairs=True)
        self.assertEqual(recover_scan_partition(original,g,runs,40,labels)[1],runs)
        cv2.line(g,(100,343),(600,343),225,2)
        cv2.line(g,(100,357),(600,357),225,2)
        result,repaired=recover_scan_partition(original,g,runs,40,labels)
        self.assertEqual(len(repaired),5)
        self.assertTrue(result['shell'].equals(original['shell']))
        self.assertEqual(len(result['cells']),2)
        cv2.line(g,(100,357),(600,357),255,3)
        self.assertEqual(recover_scan_partition(original,g,runs,40,labels)[1],runs)

    def test_wall_core_filter_rejects_empty_dimension_pair(self):
        from raster_house import scan_bands
        gray = np.full((300, 400), 255, np.uint8)
        good = (0,50,350,80,18)
        fake = (0,50,350,160,18)
        cv2.rectangle(gray,(50,71),(350,89),0,-1)
        for y in (151,169):
            cv2.line(gray,(50,y),(350,y),0,2)
        self.assertEqual(scan_bands(gray,[good,fake]), [good])

    def test_two_axis_consistency_cannot_override_printed_scale(self):
        from raster_plan import metric_scale
        ink = np.zeros((400, 400), np.uint8)
        cv2.line(ink,(27,75),(349,75),255,4)
        cv2.line(ink,(350,27),(350,349),255,4)
        for k in (38,338):
            cv2.line(ink,(k,59),(k,91),255,2)
            cv2.line(ink,(334,k),(365,k),255,2)
        text = [("12'-6°",[166,54,207,73])]
        vertical = ([("12'-6°",[167,330,207,349])],[])
        true = metric_scale(255-ink,ink,text,[24],1,None,vertical_readings=vertical,scanned=True)
        self.assertEqual(true['status'],'PASS',true)
        wrong = metric_scale(255-ink,ink,text,[24.6],1,None,vertical_readings=vertical,scanned=True)
        self.assertEqual(wrong['status'],'UNKNOWN',wrong)
        self.assertIsNone(wrong['px_per_ft'])

    def test_uniform_resize_requires_all_distinct_controls_and_both_floors(self):
        from raster_plan import confirm_scan_resize

        def scale(ratio, *, outlier=0, duplicate=False):
            controls = [dict(axis=ax, length_ft=10+i, px_per_ft=40*ratio*(1+outlier if i==2 and ax=='x' else 1),
                             endpoints_px=[[i*10,0], [i*10+400+i*40,0]] if ax=='x' else
                                          [[0,i*10], [0,i*10+400+i*40]])
                        for ax in 'xy' for i in range(3)]
            if duplicate:
                controls[2] = dict(controls[1], length_ft=12)
            return dict(status='UNKNOWN', nominal_px_per_ft=40, px_per_ft=None, controls=controls)

        lower, upper = scale(.976), scale(.977)
        accepted = confirm_scan_resize([lower, upper])
        self.assertEqual([s['status'] for s in accepted], ['PASS', 'PASS'])
        self.assertAlmostEqual(accepted[0]['px_per_ft'], 39.04)
        self.assertIn('sheet resized', accepted[0]['scale_source'])
        for bad in ([lower], [lower, scale(.950)], [lower, scale(.976,outlier=.02)],
                    [lower, scale(.976,duplicate=True)], [scale(.8), scale(.8)],
                    [scale(1.024), scale(1.024)]):
            self.assertTrue(all(s['status']=='UNKNOWN' for s in confirm_scan_resize(bad)))

    def test_heavy_baseline_with_witnesses_and_ocr_box_overlap(self):
        ink = np.zeros((130, 420), np.uint8)
        cv2.line(ink, (16, 75), (350, 75), 255, 5)
        for x in (24, 336):
            cv2.line(ink, (x, 60), (x, 92), 255, 2)
        text = [('13\'-0°', [165, 55, 195, 74])]
        hits = dimension_hits(ink, text, 24, scanned=True)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0]['px_per_ft'], 24, delta=.1)
        ink[:, 330:] = 0
        self.assertFalse(dimension_hits(ink, text, 24, scanned=True))
