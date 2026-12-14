import unittest
import pymupdf
from parse_plan_pdf import apply_story_datums


class StoryDatumTest(unittest.TestCase):
    def test_printed_relative_datums_override_legacy_story_defaults(self):
        with pymupdf.open() as doc:
            p = doc.new_page()
            for y, text in [(250,'2ND FL F.F.E. = 679\' (11\'-6\")'),
                            (290,'TOP PLATE = 677.5\' (10\'-0\")'),
                            (90,'TOP PLATE = 688\' (20\'-6\")')]:
                p.insert_text((50,y), text)
            floors = [dict(z=0,ceiling=9),dict(z=9.5,ceiling=9)]
            apply_story_datums(doc,floors,[1])
            self.assertEqual([(f['z'],f['ceiling']) for f in floors],[(0,10),(11.5,9)])
            self.assertIn('p1',floors[1]['datum_src'])

    def test_conflicting_upper_datums_do_not_change_the_model(self):
        with pymupdf.open() as doc:
            p = doc.new_page()
            p.insert_text((50,250),'2ND FL F.F.E. = 679\' (11\'-6\")')
            p.insert_text((50,290),'2ND FL F.F.E. = 678\' (10\'-6\")')
            floors = [dict(z=0,ceiling=9),dict(z=9.5,ceiling=9)]
            apply_story_datums(doc,floors,[1])
            self.assertEqual(floors[1]['z'],9.5)

    def test_parallel_floor_labels_use_scaled_vertical_separation(self):
        with pymupdf.open() as doc:
            for _ in range(2):
                p = doc.new_page()
                for y, text in [(400,'FFE 689.0'), (190,'2nd fin. flr.'), (216,'plate ht'), (28,'plate ht'),(460,'1/4"=1\'-0"')]:
                    p.insert_text((100,y),text)
            floors = [dict(z=0,ceiling=9),dict(z=9.5,ceiling=9)]
            apply_story_datums(doc,floors,[1,2])
            self.assertAlmostEqual(floors[1]['z'],210/18,places=3)
            self.assertAlmostEqual(floors[0]['ceiling'],184/18,places=3)
            self.assertEqual(floors[1]['ceiling'],9)  # variable or uncited upper plate stays provisional
