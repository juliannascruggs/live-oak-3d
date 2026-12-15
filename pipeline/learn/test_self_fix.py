import unittest

from self_fix import decide, propose
from evidence_metrics import score_controls


class IndependentControls(unittest.TestCase):
    def test_missing_room_is_counted_and_extra_wall_costs_wall_score(self):
        walls = [dict(a=[0,0],b=[10,0]),dict(a=[0,5],b=[10,5])]
        source = {'floors':{'1':{'walls':[[[0,0],[10,0]]],
                                'rooms':[dict(label='BEDROOM',anchor=[4,4],area_sf=100)]}}}
        result = score_controls({'floors':[dict(level=0,raster_page=1,walls=walls,rooms=[])]},source)
        self.assertAlmostEqual(result['wall_recall'],2/3)
        self.assertEqual(result['room_label_recall'],0)
        self.assertEqual(result['room_area_error'],1)
        self.assertNotIn('reach',result)

    def test_proposer_cannot_use_sealed_failures(self):
        row = dict(split='sealed',measurement={'raster':[{'scale_verified':True}]})
        self.assertIsNone(propose({'x':row}))
        self.assertEqual(propose({'x':row | {'split':'train'}})['rule'],'paired-wall-faces')


def row(walls=.8, area=.12, digest='base'):
    return dict(source='same', geometry=digest, checks={'geometry':'PASS','stairs':'UNKNOWN'},
                metrics={'wall_recall':walls,'room_label_recall':.9,'room_area_error':area,'reach':.9},
                controls={'wall_recall':'w','room_label_recall':'l','room_area_error':'a','reach':'r'})


class Ratchet(unittest.TestCase):
    def test_gain_cannot_hide_other_house_regression(self):
        a={'hank':row(), 'banister':row()}
        b={'hank':row(.94,digest='new'), 'banister':row(.8,.1201,'new')}
        verdict=decide(a,b)
        self.assertEqual(verdict['status'],'reverted')
        self.assertIn('banister: room_area_error regressed',verdict['blockers'])

    def test_keeps_only_scored_gain_without_loss(self):
        verdict=decide({'a':row(), 'b':row()}, {'a':row(.91,digest='new'), 'b':row()})
        self.assertEqual(verdict['status'],'kept_in_shadow')

    def test_lost_or_shifted_evidence_blocks(self):
        before={'a':row(),'b':row()}
        v=row(.91,None,'new'); v['controls']['wall_recall']='changed oracle'
        verdict=decide(before,{'a':v})
        self.assertEqual(verdict['status'],'reverted')
        self.assertIn('House cohort changed',verdict['blockers'])
        self.assertIn('a: measurement controls changed',verdict['blockers'])

    def test_changed_geometry_with_unscored_area_is_not_safe(self):
        self.assertEqual(decide({'a':row(.8,None)},{'a':row(.91,None,'new')})['status'],'reverted')

    def test_equal_no_change_is_not_a_win(self):
        self.assertEqual(decide({'a':row()},{'a':row()})['status'],'reverted')
