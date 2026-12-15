import unittest

import pymupdf
from shapely.geometry import Point, Polygon

from parse_plan_pdf import apply_room_controls, parse_sheet, reject_incomplete_stairs


class PermitRoomsTest(unittest.TestCase):
    def test_abbreviated_storage_label_is_bound_without_guessing_from_shape(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for rect in [(60,60,360,69),(60,300,360,309),(60,69,69,300),(351,69,360,300)]:
                page.draw_rect(rect, width=.8)
            page.insert_text((95,120), 'STG.', fontsize=8)
            page.insert_text((95,140), 'STG. ABOVE', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        self.assertEqual([r['labels'] for r in floor['rooms']], [['STG.']])

    def test_open_plan_is_one_physical_room_with_multiple_labels(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),(351,69,360,300)]:
                page.draw_rect(r, width=.8)
            page.insert_text((95,120), 'KITCHEN', fontsize=8)
            page.insert_text((200,150), 'DINING', fontsize=8)
            page.insert_text((230,230), 'LIVING', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        self.assertEqual([r['labels'] for r in floor['rooms']], [['KITCHEN','DINING','LIVING']])
        for label in floor['labels']:
            self.assertTrue(Polygon(floor['rooms'][0]['poly']).covers(Point(label['at'])))

    def test_room_area_reference_needs_explicit_room_binding(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),(351,69,360,300)]:
                page.draw_rect(r, width=.8)
            page.insert_text((120,120), 'BEDROOM', fontsize=8)
            page.insert_text((120,135), 'BEDROOM 15\' x 12\'', fontsize=8)
            page.insert_text((310,235), '12\'x8\'', fontsize=8)  # slider note, not a room
            floor = parse_sheet(page, 0, 18, 0, ())
        self.assertEqual([d['area'] for d in floor['dims_key']], [180])
        self.assertEqual(floor['rooms'][0]['key_area_sf'], 180)

    def test_independent_control_scores_only_the_matching_room(self):
        control = dict(page=5, label='BED 3', anchor_pt=[180,180], ppf=18,
                       face_rects_pt=[[90,90,270,180],[90,180,180,270]])
        room = dict(id='r1_0', labels=['BED 3'], area_sf=80, poly=[[0,0],[10,0],[10,10],[0,10]])
        floor = dict(_page=4, _ppf=18, _org=(5,-15), rooms=[room], dims_key=[])
        apply_room_controls(floor, [control])
        check, = floor['room_size_checks']
        self.assertEqual((check['area'], check['model_area_sf'], check['area_error']), (75,80,.0667))
        self.assertEqual(check['room_id'], 'r1_0')
        room['labels'].append('CLOSET')
        floor['dims_key'].clear()
        floor['room_size_checks'].clear()
        apply_room_controls(floor, [control])
        self.assertIsNone(floor['room_size_checks'][0]['room_id'])
        self.assertEqual(floor['dims_key'], [])

    def test_ceiling_height_suffix_is_not_part_of_room_name(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),(351,69,360,300)]:
                page.draw_rect(r, width=.8)
            page.insert_text((95,120), "DINING 10'-0\" CLG", fontsize=8)
            page.insert_text((120,200), 'VERIFY KITCHEN CLG', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        self.assertEqual([l['text'] for l in floor['labels']], ['DINING'])
        self.assertEqual(floor['rooms'][0]['labels'], ['DINING'])

    def test_bay_and_wide_door_gaps_do_not_discard_adjacent_room_walls(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=900, height=450)
            # 3.7-ft opening: the two ends are outside the 1.2-ft cluster
            # radius and 1.7-ft mask repair, but the swing joins the jambs.
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),
                      (351,69,360,151),(351,217,360,300)]:
                page.draw_rect(r, width=.8)
            page.draw_bezier((351,151),(314.55,151),(285,180.55),(285,217),width=.8)
            page.insert_text((200,172), 'GARAGE', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        door, = [o for o in floor['openings'] if o['kind']=='door']
        wall = next(w for w in floor['walls'] if w['id']==door['wall'])
        self.assertTrue(wall['exterior'])
        self.assertIn('GARAGE',[s for r in floor['rooms'] for s in r['labels']])

    def test_wide_unresolved_gap_does_not_erase_garage_with_scheduled_bay(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=900, height=450)
            for r in [(60,60,142,69),(186,60,360,69),(60,300,360,309),(60,69,69,300),
                      (351,69,360,100),(351,244,360,300)]:
                page.draw_rect(r, width=.8)
            page.insert_text((200,172), 'GARAGE', fontsize=8)
            page.insert_text((333,174), '1', fontsize=8)
            scheduled = [dict(tag='1', width=8, head=8, src='pdf:p2:garage-schedule')]
            floor = parse_sheet(page, 0, 18, 0, scheduled)
        self.assertEqual([r['labels'] for r in floor['rooms']], [['GARAGE']])
        self.assertEqual([o['kind'] for o in floor['openings'] if o['kind'] != 'window'], ['garage'])

    def test_up_marker_on_high_pdf_x_end_makes_stairs_rise_toward_low_x(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),(351,69,360,300)]:
                page.draw_rect(r, width=.8)
            for x in range(120, 226, 15):
                page.draw_line((x,150),(x,210),width=.5)
            page.insert_text((230,183), 'UP', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        stair, = floor['stairs']
        self.assertEqual(stair['run_dir'], [-1,0])
        self.assertIn('UP', stair['src'])

    def test_full_tread_count_without_direction_is_not_buildable(self):
        stairs = [dict(id='s0', treads=18, up_to=1, src='pdf:p1:treads')]
        floors = [dict(level=0, z=0, stairs=stairs), dict(level=1, z=11, stairs=[])]
        reject_incomplete_stairs(floors)
        self.assertEqual(floors[0]['stairs'], [])
        self.assertEqual(floors[0]['stair_unresolved'][0]['reason'], 'stair direction unverified')

    def test_private_rooms_separate_at_short_broken_wall_junction(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),
                      (351,69,360,300),(69,180,339,189)]:
                page.draw_rect(r, width=.8)
            page.insert_text((205,120), 'BEDROOM', fontsize=8)
            page.insert_text((205,240), 'BATH', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        self.assertCountEqual([r['labels'] for r in floor['rooms']], [['BEDROOM'],['BATH']])
        self.assertTrue(any(r.get('boundary_status') for r in floor['rooms']))
        self.assertFalse(any(o['kind'] in ('door', 'opening') for o in floor['openings']))

    def test_shared_label_uses_the_enclosed_faces_not_their_bbox(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=600, height=400)
            for r in [(60,60,360,69),(60,300,360,309),(60,69,69,300),(351,69,360,300),(69,180,351,189)]:
                page.draw_rect(r, width=.8)
            page.insert_text((220,120), 'BEDROOM', fontsize=8)
            page.insert_text((230,240), 'GARAGE', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
        self.assertCountEqual([r['labels'] for r in floor['rooms']], [['BEDROOM'],['GARAGE']])
