import json
import unittest
from pathlib import Path

from city_plans import address, match_cases, classify, attachment_rank


class CityPlansTest(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).with_name('fixtures') / 'city_permits.json'
        self.data = json.loads(fixture.read_text())

    def test_parent_full_street_boundary_and_demolition(self):
        candidates = match_cases(address('819 Johnny Limon Way, Austin, TX 78721'),
                                 self.data['reviews'], self.data['issued'])
        self.assertEqual([(c['permit_number'], c['match']) for c in candidates],
                         [('2025-000170 PR', 'issued_bp_master')])

    def test_reject_non_austin_mailing_city(self):
        with self.assertRaises(ValueError):
            address('819 Johnny Limon Way, Dallas, TX')

    def test_lower_and_upper_level_floor_sheet_titles(self):
        for story, level in [('LOWER', 1), ('UPPER', 2)]:
            text = f'{story} LEVEL FLOOR PLAN\nKITCHEN\nGARAGE\nSCALE: 1/4"=1\'-0"'
            sheet = classify(text, True)
            self.assertEqual((sheet['kind'], sheet['level'], sheet['drawing_labels']), ('floor_plan', level, 2))
            self.assertNotEqual(classify(text + '\nELECTRICAL PLAN', True)['kind'], 'floor_plan')

    def test_floor_title_and_scale(self):
        sheet = classify('KITCHEN\nLEVEL 2 - FLOOR PLAN\n1/4" = 1\'-0"', True)
        self.assertEqual((sheet['kind'], sheet['level'], sheet['scale_text']),
                         ('floor_plan', 2, '1/4" = 1\'-0"'))

    def test_dimension_sheet_and_roof_are_distinct(self):
        sheet = classify('A- DIMENSIONS PLAN- LEVEL 2\nKITCHEN\nBEDROOM', True)
        self.assertEqual((sheet['kind'], sheet['level']), ('floor_plan', 2))
        self.assertEqual(classify('EXTERIOR\nELEVATIONS', True)['kind'], 'elevations')

    def test_live_oak_bp_without_review_does_not_invent_a_case(self):
        self.assertEqual(match_cases(address('900 West Live Oak Street'), [], self.data['issued']), [])

    def test_stamp_only_is_not_vector_floor_plan(self):
        self.assertEqual(classify('REVIEWED FOR CODE COMPLIANCE', False)['kind'], 'unclassified')

    def test_sheet_index_and_electrical_are_not_floor_plans(self):
        for text in ('SHEET INDEX\n1ST FLOOR PLAN\n2ND FLOOR PLAN', '2ND FLOOR PLAN\nELECTRICAL PLAN'):
            self.assertNotEqual(classify(text, True)['kind'], 'floor_plan')

    def test_record_set_ranks_above_initial_app_and_excludes_support(self):
        self.assertGreater(attachment_rank('RS RV2 - Revision.pdf'), attachment_rank('Record Set.pdf'))
        self.assertGreater(attachment_rank('Record Set.pdf'), attachment_rank('Initial App.pdf'))
        self.assertEqual(attachment_rank('Supporting Documents Record Set.pdf'), 0)
