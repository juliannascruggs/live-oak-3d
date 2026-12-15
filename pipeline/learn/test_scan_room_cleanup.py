import cv2
import numpy as np
import unittest

from shapely.geometry import Point, box
from raster_house import assemble, split_scan_rooms, prune_scan_artifacts
from scan_answer_key import metric_floor


class ScanRoomCleanup(unittest.TestCase):
    def test_small_shelved_compartment_requires_ink_enclosure(self):
        from raster_house import recover_scan_compartments
        g=np.full((700,700),255,np.uint8)
        runs=[(0,100,600,100,16),(0,100,600,600,16),(1,100,600,100,16),(1,100,600,600,16)]
        walls=[(0,100,245,200,16),(1,100,200,245,16)]
        for axis,a,b,m,t in walls:
            for face in (round(m-t/2),round(m+t/2)):
                u,v=((face,a),(face,b)) if axis else ((a,face),(b,face))
                cv2.line(g,u,v,0,2)
        original=assemble(g,runs,40,[])
        marker=dict(text='1R1S',name='closet',at=[164,140])
        result,used=recover_scan_compartments(original,g,runs,walls,40,[marker])
        self.assertEqual(len(result['cells']),2)
        self.assertEqual(len(used),6)
        g.fill(255)
        result,used=recover_scan_compartments(original,g,runs,walls,40,[marker])
        self.assertEqual(len(result['cells']),1)
        self.assertEqual(used,runs)
    def test_staggered_swings_leave_unlabelled_hall_outside_bedroom(self):
        g = np.full((650, 700), 255, np.uint8)
        runs = [(0,100,600,100,16),(0,100,600,550,16),
                (1,100,550,100,16),(1,100,550,600,16),
                (0,100,600,365,16), (1,100,205,465,20), (1,330,365,488,20)]
        cv2.line(g,(475,323),(402,250),0,2)
        cv2.ellipse(g,(475,323),(103,103),0,225,270,0,2)
        bedroom = dict(text='BEDROOM 1', name='bedroom', at=(320,200))
        original = assemble(g,runs,40,[bedroom['at']],allow_swing=True,scan_repairs=True)
        self.assertEqual(len(original['cells']),2)
        separated = split_scan_rooms(original,g,runs,40,[bedroom],circulation=True)
        cell = next(c for c in separated['cells'] if c.covers(Point(bedroom['at'])))
        self.assertFalse(cell.covers(Point(535,240)))
        self.assertTrue(any(c.covers(Point(535,240)) for c in separated['circulation']))
        self.assertEqual(len(split_scan_rooms(original,g,runs,40,[dict(bedroom,name='living')],circulation=True)['cells']),2)
        g.fill(255)
        self.assertEqual(len(split_scan_rooms(original,g,runs,40,[bedroom],circulation=True)['cells']),2)

    def test_witnessed_door_bridges_floor_seam_without_changing_room_cells(self):
        model = dict(runs=[], outline=[[0,0],[400,0],[400,500],[0,500]],
                     cells=[dict(poly=[[5,5],[395,5],[395,230],[5,230]],holes=[],labels=[]),
                            dict(poly=[[5,270],[395,270],[395,495],[5,495]],holes=[],labels=[])],
                     labels=[], native_swing_seals=[(0,100,220,250,12)])
        meta = dict(page=1,scale_control=dict(status='PASS',px_per_ft=40))
        result = metric_floor(model, meta)
        self.assertEqual(len(result['openings']), 1)
        self.assertGreaterEqual(result['openings'][0]['threshold_extension_ft'], .7)
        no_swing = metric_floor(dict(model,native_swing_seals=[]), meta)
        self.assertEqual(no_swing['openings'], [])
        self.assertEqual(no_swing['rooms'], result['rooms'])
        solid = metric_floor(dict(model,runs=[(0,10,390,250,12)]), meta)
        self.assertEqual(solid['openings'], [])
        obstruction = metric_floor(dict(model,runs=[(0,10,390,262,6)]), meta)
        self.assertEqual(obstruction['openings'], [])

    def test_open_plan_is_one_region_with_multiple_functions(self):
        model = dict(runs=[],outline=[[0,0],[400,0],[400,500],[0,500]],
                     cells=[dict(poly=[[5,5],[395,5],[395,495],[5,495]],holes=[],labels=['KITCHEN','DINING'])],
                     labels=[dict(text='KITCHEN',name='kitchen',at=[100,100]),dict(text='DINING',name='living',at=[200,200])])
        floor = metric_floor(model,dict(page=1,scale_control=dict(status='PASS',px_per_ft=40)))
        self.assertEqual(len(floor['rooms']),1)
        self.assertEqual(floor['rooms'][0]['name'],'living')
        self.assertEqual(floor['rooms'][0]['uses'],['kitchen','living'])

    def test_paired_partition_survives_when_one_end_meets_a_witnessed_return(self):
        shell=box(90,90,610,560)
        wall=(0,100,225,250,14)
        return_wall=(1,200,300,137,18)
        seal=(0,225,350,250,14)
        topology=dict(shell=shell,cells=[box(110,110,590,540)],bridges=[seal])
        self.assertIn(wall,prune_scan_artifacts([wall,return_wall],40,topology=topology))
        self.assertNotIn(wall,prune_scan_artifacts([wall,return_wall],40,topology=dict(topology,bridges=[])))

    def test_useless_interior_ink_does_not_export_as_walls(self):
        shell = box(90,90,610,560)
        cells = [box(110,110,590,242),box(110,258,590,540)]
        wall = (0,100,600,250,16)
        fixture = (0,135,350,330,14)
        stairs = [(1,300,415,x,12) for x in range(420,541,30)]
        retained = prune_scan_artifacts([wall,fixture,*stairs],40, topology=dict(shell=shell,cells=cells))
        self.assertEqual(retained,[wall])
