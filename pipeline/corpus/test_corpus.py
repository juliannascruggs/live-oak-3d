import unittest
from harvest_new_construction import address_key, join

class CorpusTest(unittest.TestCase):
    def test_normalization_preserves_unit(self):
        self.assertEqual(address_key('1006A Brickell Loop'), address_key('1006 BRICKELL LOOP #A'))
        self.assertNotEqual(address_key('1006A Brickell Loop'), address_key('1006 Brickell Loop'))
        self.assertEqual(address_key('908 Redd Street'), address_key('908 REDD ST*PRODUCTION BUILDER*'))

    def test_exact_match_is_not_gold_without_assets_and_rights(self):
        lead = {'address':'908 Redd Street','graphic_evidence':True}
        case = {'project_name':'908 REDD ST','folderrsn':'123','number_of_units':'1','status_current':'Approved'}
        row = join([lead],[case],{'123':{'sha256':'a','floor_pages':[2]}})[0]
        self.assertEqual(row['join_status'],'exact_single_case')
        self.assertFalse(row['training_eligible'])
        self.assertFalse(row['gold'])

    def test_multiple_permits_are_not_silently_resolved(self):
        lead = {'address':'908 Redd Street'}
        a = {'project_name':'908 REDD ST','folderrsn':'123','number_of_units':'1','status_current':'Approved'}
        self.assertEqual(join([lead],[a,{**a,'folderrsn':'456'}],{})[0]['join_status'],'ambiguous_case_or_unit')

    def test_base_address_never_matches_numbered_unit(self):
        self.assertEqual(join([{'address':'1006A Brickell Loop'}],[{'project_name':'1006 BRICKELL LOOP','folderrsn':'123'}],{})[0]['join_status'],'no_exact_case')
