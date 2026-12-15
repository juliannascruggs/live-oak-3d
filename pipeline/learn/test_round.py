import unittest
from round import eligibility, judge


class Gates(unittest.TestCase):
    def setUp(self):
        self.case = dict(folderrsn='9', permit_number='2025-1 PR', project_name='1 TEST RD')
        self.report = dict(status='plan_set', source_type='austin_build_connect', normalized='1 TEST RD',
                           selected={**self.case, 'match':'exact_street', 'number_of_units':'1'},
                           portal={'inventory_complete':True}, attachment={'name':'Record Set.pdf'})

    def test_exact_case_only(self):
        self.assertIsNone(eligibility(self.report, self.case))
        self.report['selected']['number_of_units']='2'
        self.assertIsNotNone(eligibility(self.report, self.case))

    def test_wrong_address(self):
        self.report['normalized']='2 TEST RD'
        self.assertIsNotNone(eligibility(self.report, self.case))

    def test_empty_and_unknown_do_not_pass(self):
        self.assertEqual(judge({})['pass'], 0)
        self.assertEqual(judge({'stairs':'UNKNOWN','floor_count':'FAIL'})['pass'], 0)
        self.assertEqual(judge({'stairs':'UNKNOWN','floor_count':'PASS'})['total'], 2)


if __name__ == '__main__':
    unittest.main()
