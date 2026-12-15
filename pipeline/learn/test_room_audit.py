import unittest

from room_audit import audit_labels


def rect(x0, x1):
    return [[x0, 0], [x1, 0], [x1, 5], [x0, 5]]


class RoomAuditTests(unittest.TestCase):
    def test_scoring_separates_outdoor_labels_and_is_independent_of_room_ids(self):
        floor = dict(level=0, outline=rect(0, 10), rooms=[dict(id='different-id', poly=rect(0, 8), labels=['BEDROOM'])], walls=[], labels=[
            dict(text='BEDROOM', name='bedroom', at=[3, 2]),
            dict(text='COVERED PORCH', name='other', at=[9, 2])])
        verdict, detail = audit_labels([floor])
        self.assertEqual(verdict, 'PASS')
        self.assertEqual(detail['legacy_matched'], 1)
        self.assertEqual(detail['counts'], {'matched': 1, 'outdoor_scope': 1})
        floor['labels'][0]['at'] = [9, 3]
        verdict, detail = audit_labels([floor])
        self.assertEqual(verdict, 'FAIL')
        self.assertEqual(detail['counts']['uncovered'], 1)

    def test_repeat_names_do_not_credit_wrong_polygon_or_stair_hole(self):
        floor = dict(level=1, outline=rect(0, 10), walls=[], rooms=[
            dict(id='a', poly=rect(0, 5), holes=[[[2, 1], [3, 1], [3, 4], [2, 4]]], labels=['BATH']),
            dict(id='b', poly=rect(5, 10), labels=[])], labels=[
            dict(text='BATH', name='bath', at=[2.5, 2]), dict(text='BATH', name='bath', at=[7, 2])])
        verdict, detail = audit_labels([floor])
        self.assertEqual(verdict, 'FAIL')
        self.assertEqual(detail['counts'], {'uncovered': 1, 'text_not_assigned': 1})
