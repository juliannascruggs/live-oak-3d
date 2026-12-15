import unittest
import pymupdf
from parse_plan_pdf import classify_room, parse_sheet


class PortalTest(unittest.TestCase):
    def test_swing_with_short_wall_returns_uses_raw_jambs(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                      (69,150,83,157),(137,150,151,157)]:
                page.draw_rect(r, color=(0,0,0), width=.8)
            page.draw_bezier((83,211),(113,211),(137,187),(137,157),color=(0,0,0),width=.5)
            result = parse_sheet(page, 0, 18, 0, None)
            door, = [o for o in result['openings'] if o['kind'] == 'door']
            wall = next(w for w in result['walls'] if w['id'] == door['wall'])
            self.assertAlmostEqual(wall['a'][0], 83/18)
            self.assertAlmostEqual(wall['a'][1], -153.5/18)
            self.assertAlmostEqual(door['width'], 3)

    def test_short_drawn_returns_close_room_boundary_beside_door(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                      (69,145,83,152),(137,145,151,152),(151,145,291,152)]:
                page.draw_rect(r, width=.8)
            page.draw_bezier((83,206),(113,206),(137,181),(137,152),width=.5)
            page.insert_text((120,115), 'BEDROOM', fontsize=8)
            page.insert_text((120,225), 'LIVING', fontsize=8)
            floor = parse_sheet(page, 0, 18, 0, ())
            self.assertCountEqual([r['labels'] for r in floor['rooms']], [['BEDROOM'], ['LIVING']])
            self.assertEqual(len([o for o in floor['openings'] if o['kind']=='door']), 1)

    def test_wide_single_entry_swing_requires_measured_jambs(self):
        for has_jamb in (True, False):
            with self.subTest(has_jamb=has_jamb), pymupdf.open() as pdf:
                page = pdf.new_page(width=480, height=400)
                for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                          (69,150,116,160)]:
                    page.draw_rect(r, width=.8)
                if has_jamb:
                    page.draw_rect((197,150,291,160), width=.8)
                page.draw_bezier((116,241),(161,241),(197,205),(197,160),width=.5)
                floor = parse_sheet(page, 0, 18, 0, ())
                doors = [o for o in floor['openings'] if o['kind']=='door']
                self.assertEqual([o['width'] for o in doors], [4.5] if has_jamb else [])

    def test_tagged_door_without_swing_cuts_only_its_measured_jambs(self):
        for width in (2.5, 3):
            with self.subTest(width=width), pymupdf.open() as pdf:
                page = pdf.new_page(width=480, height=400)
                for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                          (69,150,156,157),(201,150,291,157)]:
                    page.draw_rect(r, width=1.44)
                page.draw_rect((156,151,201,152), width=.4)
                page.draw_rect((156,156,201,162), width=.4)
                page.insert_text((175,144), '18', fontsize=7)
                sheet = pdf.new_page(width=480, height=400)
                sheet.insert_text((70,80), 'DOOR SCHEDULE', fontsize=8)
                sheet.insert_text((70,100), f'18       {int(width)}\'{round(width%1*12)}"X8\'0"       INT     BARN DOOR', fontsize=8)
                from parse_plan_pdf import garage_schedule
                floor = parse_sheet(pdf[0], 0, 18, 0, garage_schedule(pdf))
                doors = [o for o in floor['openings'] if 'door-schedule' in o['src']]
                self.assertEqual([o['width'] for o in doors], [2.5] if width==2.5 else [])

    def test_bypass_uses_rough_jamb_width_instead_of_thin_leaf(self):
        for jamb in (True, False):
            with pymupdf.open() as pdf:
                page = pdf.new_page(width=480, height=400)
                for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                          (69,150,110,157)]:
                    page.draw_rect(r, width=1.44)
                if jamb:
                    page.draw_rect((185,150,291,157), width=1.44)
                page.draw_line((110,153),(185,153),width=.3)
                page.insert_text((120,145), '4080 BYPASS', fontsize=8)
                page.insert_text((70,295), 'CALLOUTS ARE IN FEET/INCHES', fontsize=8)
                floor = parse_sheet(page, 0, 18, 0, ())
                cuts = [o['width'] for o in floor['openings'] if o.get('door_style') == 'bypass']
                self.assertEqual(cuts, [4.1667] if jamb else [])

    def test_schedule_and_partial_swing_restore_short_jambs(self):
        for partial_swing in (True, False):
            with pymupdf.open() as pdf:
                page = pdf.new_page(width=480, height=400)
                for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                          (69,150,140,157),(182,150,291,157)]:
                    page.draw_rect(r, width=1.44)
                if partial_swing:
                    page.draw_bezier((182,157),(182,164),(180,171),(176,178),width=.6)
                    page.draw_quad(pymupdf.Quad((140,157),(176,178),(142,155),(178,176)),width=.6)
                page.insert_text((159,155), '9', fontsize=8)
                page.insert_text((90,103), 'OFFICE', fontsize=8)
                page.insert_text((90,195), 'BATH RM', fontsize=8)
                p2 = pdf.new_page(width=480, height=400)
                p2.insert_text((50,70), 'DOOR SCHEDULE', fontsize=8)
                p2.insert_text((50,90), '9      2\'6"X8\'0"      INT', fontsize=8)
                from parse_plan_pdf import garage_schedule
                floor = parse_sheet(pdf[0], 0, 18, 0, garage_schedule(pdf))
                doors = [o for o in floor['openings'] if 'partial-swing' in o['src']]
                self.assertEqual([o['width'] for o in doors], [2.3333] if partial_swing else [])
                if partial_swing:
                    self.assertCountEqual([r['labels'] for r in floor['rooms']], [['OFFICE'], ['BATH RM']])

    def test_fire_rated_callout_with_partial_swing_uses_structural_frame(self):
        for curve in (True, False):
            with self.subTest(curve=curve), pymupdf.open() as pdf:
                page = pdf.new_page(width=480, height=400)
                for rect in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                             (69,150,140,158),(197,150,291,158)]:
                    page.draw_rect(rect, width=1.42)
                page.draw_line((141.5,150),(141.5,158),width=.26)
                if curve:
                    page.draw_bezier((141.5,158),(142,173),(147,186),(156,194),width=.26)
                page.insert_text((150,146), '3080 FRSC', fontsize=8)
                page.insert_text((70,295), 'CALLOUTS ARE IN FEET/INCHES', fontsize=8)
                floor = parse_sheet(page, 0, 18, 0, ())
                frame = [o['width'] for o in floor['openings'] if o.get('door_style')=='frsc']
                self.assertEqual(frame, [3.1667] if curve else [])

    def test_entry_door_annotation_is_not_a_room(self):
        self.assertIsNone(classify_room('4\'6" ENTRY DOOR'))
        self.assertEqual(classify_room('ENTRY'), 'hall')

    def test_cased_opening_uses_jamb_span_not_neighboring_wall(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                      (69,150,156,157),(210,150,291,157)]:
                page.draw_rect(r, color=(0,0,0), width=.8)
            result = parse_sheet(page, 0, 18, 0, None)
            opening, = [o for o in result['openings'] if o['src'].endswith('gap+jambs')]
            carrier = next(w for w in result['walls'] if w['id'] == opening['wall'])
            self.assertAlmostEqual(carrier['a'][0], 156/18)
            self.assertAlmostEqual(carrier['b'][0], 210/18)
            self.assertEqual(opening['at'], 0)
            self.assertEqual(opening['width'], 3)

    def test_arch_note_binds_to_two_drawn_jambs_not_nearby_wall(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                      (69,150,156,157),(210,150,291,157)]:
                page.draw_rect(r, color=(0,0,0), width=.8)
            page.insert_text((170,142), '3080', fontsize=7)
            page.insert_text((170,148), 'ARCH SRO', fontsize=6)
            result = parse_sheet(page, 0, 18, 0, None)
            arches = [o for o in result['openings'] if o.get('head_shape') == 'arch']
            self.assertEqual(len(arches), 1)
            o = arches[0]
            w = next(w for w in result['walls'] if w['id'] == o['wall'])
            self.assertAlmostEqual(w['a'][0]+o['at'],156/18,places=2)
            self.assertAlmostEqual(o['width'],3,places=2)
            self.assertEqual(o['head'],8)
            self.assertEqual(o['profile_status'], 'unmeasured')

    def test_garage_schedule_and_tag_cut_the_measured_bay(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),
                      (291,69,300,100),(291,244,300,270)]:
                page.draw_rect(r, color=(0,0,0), width=.8)
            page.insert_text((275,172), '1', fontsize=7)
            schedule = dict(tag='1', width=8, head=8, src='pdf:p2:garage-schedule')
            result = parse_sheet(page, 0, 18, 0, [schedule])
            garages = [o for o in result['openings'] if o['kind'] == 'garage']
            self.assertEqual(len(garages), 1)
            self.assertEqual(garages[0]['width'], 8)
            self.assertEqual(garages[0]['head'], 8)
            self.assertIn('p2', garages[0]['src'])

    def test_swing_locates_both_jambs_across_split_wall(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                      (69,150,156,157),(210,150,291,157)]:
                page.draw_rect(r, color=(0,0,0), width=.5)
            page.draw_bezier((156,211),(186,211),(210,187),(210,157),color=(0,0,0),width=.5)
            result = parse_sheet(page, 0, 18, 0, None)
            doors = [o for o in result['openings'] if o['kind'] == 'door']
            self.assertEqual(len(doors), 1)
            d = doors[0]
            w = next(w for w in result['walls'] if w['id'] == d['wall'])
            self.assertAlmostEqual(w['a'][0]+d['at'],156/18,places=2)
            self.assertAlmostEqual(d['width'],3,places=2)
            self.assertGreaterEqual(w['b'][0],210/18)
