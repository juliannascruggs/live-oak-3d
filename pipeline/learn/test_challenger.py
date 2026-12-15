import json
import unittest

from challenger import evidence_packet, validate_reply


class ChallengerTests(unittest.TestCase):
    def test_scope_and_allowlist(self):
        label = dict(page='8', level=1, kind='uncovered', polygon_hits=0, outline_contains=True,
                     wall_ink_contains=False, nearest_room_ft=1.25, label_type='bath', text='do not send')
        result = dict(split='shadow', measurement={'room_label_audit':{'labels':[label]}})
        packet = evidence_packet({'private address': result, 'sealed address': result | {'split':'sealed'}})
        self.assertEqual(list(packet), ['H1-L1'])
        self.assertFalse({'text', 'at'} & set(packet['H1-L1']))
        self.assertNotIn('address', json.dumps(packet))

    def test_fabricated_citation_rejected(self):
        reply = dict(claim='One measured observation', falsifier='Run a mutation test',
                     limitation='No independent geometry', evidence_ids=['imaginary'])
        with self.assertRaisesRegex(ValueError,'citation'):
            validate_reply(json.dumps(reply), {'H1-L1':{}})
        reply['evidence_ids']=['H1-L1']
        self.assertEqual(validate_reply('```json\n'+json.dumps(reply)+'\n```', {'H1-L1':{}}), reply)
