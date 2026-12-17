import tempfile
from pathlib import Path
import unittest
from uuid import uuid4
from owner_ace import Queue, validate_plan

class OwnerAce(unittest.TestCase):
    def test_owner_only_dedup_and_result(self):
        with tempfile.TemporaryDirectory() as d:
            q = Queue(Path(d)/'jobs.db', b'x'*32, b'owner-pass')
            with self.assertRaises(PermissionError): q.unlock('wrong', 'client')
            token = q.unlock('owner-pass','client')
            principal = q.verify(token)
            self.assertEqual(q.verify(token), principal)
            with self.assertRaises(PermissionError): q.verify('')
            ident = str(uuid4())
            context = {'text':'Call this the Pantry Bench','selection':[{'id':'object:bench','name':'Bench','kind':'bench','bbox':[0,0,0,1,1,1],'dims':[12,12,12],'finish':'oak'}],'nearby':[]}
            data = dict(id=ident, scene='900-w-live-oak-st', context=context)
            self.assertEqual(q.submit(principal,data)['status'],'queued')
            self.assertEqual(q.submit(principal,data)['status'],'queued')
            second = q.verify(q.unlock('owner-pass','client'))
            with self.assertRaises(LookupError): q.status(second, ident)
            with self.assertRaises(LookupError): q.submit(second, data)
            def run(c): return {'op':'rename_object','id':'object:bench','label':'Pantry Bench'}
            self.assertTrue(q.work(run))
            self.assertFalse(q.work(run))
            self.assertEqual(q.status(principal,ident)['status'],'ready')
            q.ack(principal,ident)
            self.assertEqual(q.status(principal,ident)['status'],'done')
            q.revoke(principal)
            with self.assertRaises(PermissionError): q.verify(token)

    def test_output_rejects_other_targets_and_extra_fields(self):
        context = {'selection':[{'id':'object:bench'}]}
        for p in [{'op':'rename_object','id':'object:other','label':'Bench'}, {'op':'shell','id':'object:bench','label':'Bench'}, {'op':'rename_object','id':'object:bench','label':'Bench','command':'x'}]:
            with self.assertRaises(ValueError): validate_plan(p,context)
