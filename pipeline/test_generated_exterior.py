import unittest
from generated_exterior import rigid, compile_finishes, compile_site


class EvidenceTests(unittest.TestCase):
    def test_rigid_holds_out_and_rejects_wrong_epoch(self):
        pairs = [([0, 0], [10, 20]), ([10, 0], [10, 30]), ([0, 8], [2, 20]), ([8, 8], [2, 28])]
        transform, error = rigid(pairs[:3], pairs[3:], .1)
        self.assertLess(error, .0001)
        self.assertEqual(transform([0, 4]), [6, 20])
        with self.assertRaises(ValueError):
            rigid(pairs[:3], [([8, 8], [1, 28])], .1)

    def test_one_photo_or_duplicate_is_not_a_vote(self):
        def read(name, h):
            return {'_name': name, '_hash': h, 'kind': 'exterior', 'views': [{'confidence': .8, 'floors': {'0': {'zones': [{'material': 'stucco_white', 'note': 'smooth stucco with black-framed windows'}]}}}]}
        a, b, c = read('A', '1'), read('B', '1'), read('C', '2')
        self.assertEqual(compile_finishes([a,b])['walls'], {})
        self.assertEqual(compile_finishes([a,b,c])['walls']['0']['photos'], ['A','C'])

    def test_old_aerial_can_register_parcel_but_not_features(self):
        pairs = [([0,0],[0,0]),([12,0],[12,0]),([0,12],[0,12]),([12,12],[12,12])]
        raw = {'lot': [a for a,_ in pairs], 'driveway': [[0,0],[1,0],[0,1]],
               'trees': [{'at':[3,3]}], 'meta': {'sources': {'lot':'TCAD'}}}
        config = {'grade': {'ft':-1,'src':'permit'}, 'ground': {'material':'grass','src':'photo'},
                  'registration': {'controls':pairs[:3], 'holdouts':pairs[3:], 'tolerance_ft':.1,
                                   'src':'permit','aerial_epoch':'unconfirmed'}}
        site = compile_site(raw,config)
        self.assertEqual(site['lot'],raw['lot'])
        self.assertNotIn('driveway',site)
        self.assertNotIn('trees',site)
        with self.assertRaisesRegex(ValueError, 'control missing'):
            compile_site({**raw, 'lot': [[x+2,y] for x,y in raw['lot']]},config)
