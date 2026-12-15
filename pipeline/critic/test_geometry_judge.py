import unittest
from geometry_judge import reconcile, score


class JudgeTests(unittest.TestCase):
    def test_geometry_overrides_both_reviewers_and_checks_scope(self):
        claim={'kind':'projection','zone':'upper','element':'desk','view':'1','location':[50,50]}
        other={**claim,'element':'parapet'}
        evidence=[{'element':'desk','status':'fail','coverage':{'1':[40,40,60,60]}},
                  {'element':'parapet','status':'pass','coverage':{'1':[40,40,60,60]}}]
        result=reconcile([claim,other],evidence)
        self.assertEqual(result['confirmed'],[claim])
        self.assertEqual(result['rejected'],[other])
        remote={**claim,'location':[12,12]}
        self.assertEqual(reconcile([remote],evidence)['unresolved'],[remote])

    def test_geometry_missing_does_not_clear_claim(self):
        claim={'element':'desk','view':'1','location':[50,50]}
        self.assertEqual(reconcile([claim],[])['unresolved'],[claim])

    def test_score_requires_object_at_correct_location_and_counts_control(self):
        claim={'element':'desk','view':'1','location':[50,50]}
        target={'element':'desk','coverage':{'1':[40,40,60,60]}}
        result=score({'a':target,'b':None},{'a':[claim,{**claim,'location':[10,10]}],'b':[claim]})
        self.assertEqual((result['tp'],result['fn'],result['control_alerts'],result['unmatched']), (1,0,1,2))
