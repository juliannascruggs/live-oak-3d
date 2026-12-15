import unittest
from shapely.geometry import Polygon, LineString
import scene_registration as registration


class AddressControls(unittest.TestCase):
    def test_only_search_timeout_retries_once(self):
        import city_portal
        from unittest.mock import AsyncMock, patch
        timeout={'status':'portal_timeout','phase':'search'}
        good={'status':'downloaded'}
        for results, expected, calls in [([timeout,good],good,2),
                                         ([timeout,timeout],timeout,2),
                                         ([{'status':'portal_blocked','phase':'search'}],{'status':'portal_blocked','phase':'search'},1),
                                         ([{'status':'portal_timeout','phase':'attachments'}],{'status':'portal_timeout','phase':'attachments'},1)]:
            with patch.object(city_portal,'_fetch',AsyncMock(side_effect=results)) as fetch, patch('time.sleep'):
                self.assertEqual(city_portal.fetch_record_set({},None,None),expected)
                self.assertEqual(fetch.await_count,calls)

    def test_frontage_and_driveway_choose_one_of_two_identical_fit_scores(self):
        sheet = [(0,0),(200,0),(200,100),(0,100)]
        lot = Polygon([(0,0),(40,0),(40,-20),(0,-20)])
        road = LineString([(-20,10),(60,10)])
        drive = Polygon([(29,-3),(31,-3),(31,8),(29,8)])
        options = [(0, lambda p:(p[0]/5,-p[1]/5),5,sheet,4),
                   (0, lambda p:(40-p[0]/5,-20+p[1]/5),5,sheet,4)]
        judge = getattr(registration, 'frontage_options', lambda *a: options)
        self.assertEqual(judge(options,lot,road,(100,-50),(150,0),drive),options[:1])
        self.assertEqual(judge(options,lot,road,(100,-50),(20,0),drive),[])

    def test_right_of_way_on_second_pdf_block_keeps_road_control(self):
        import pymupdf
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((120, 150), '123 TEST ST')
            page.insert_text((129, 174), "(50' R.O.W.)")
            page.insert_text((420, 485), '123 TEST ST')  # title block copy
            frontage = {'name':'TEST ST','paths':[[(-100,0),(100,0)]]}
            road, mark = registration.right_of_way_control(page, frontage, '123 TEST ST')
            self.assertLess(mark.distance(registration.Point(150, 160)), 25)

    def test_curve_has_to_close_with_separate_straight_courses(self):
        import pymupdf
        with pymupdf.open() as d:
            p=d.new_page()
            c=[(100,150),(150,158),(200,161),(250,158),(300,150),(300,350),(100,350)]
            p.draw_polyline(c)
            split=getattr(registration,'curved_paths',lambda p: [])(p)
            self.assertIn(list(map(tuple,c[:5])),[list(line.coords) for line in split])
            self.assertNotIn(list(map(tuple,c)),[list(line.coords) for line in split])
