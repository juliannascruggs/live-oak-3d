import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from owner_ace import Queue, validate_plan

ROW = dict(id='object:bench',name='Bench',kind='furniture',bbox=[0,0,0,4,2,2],dims=[48,24,24],finish='oak')
CONTEXT = dict(text='Paint this bench navy and lift it 6 inches.',selection=[ROW],nearby=[])
PLAN = {'ops':[dict(op='set_finish',id=ROW['id'],color='#223344'),dict(op='move',id=ROW['id'],delta_in=[0,6,0])]}

class DesignFallback(unittest.TestCase):
    def test_worker_returns_one_compound_plan_and_preserves_geometry_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            q=Queue(Path(tmp)/'test.db',b'x'*32,b'test')
            device=q.verify(q.unlock('test','local'))
            ident=str(uuid4())
            q.submit(device,dict(id=ident,scene='900-w-live-oak-st',context=CONTEXT))
            def run(context):
                self.assertEqual(context,CONTEXT)
                return PLAN
            self.assertTrue(q.work(run))
            self.assertEqual(q.status(device,ident),dict(id=ident,status='ready',plan=PLAN))
            q.db.close()

    def test_rejects_unadmitted_target_invalid_values_and_partial_reply(self):
        for bad in [dict(op='move',id='object:elsewhere',delta_in=[0,1,0]),dict(op='resize',id=ROW['id'],w=0,h=24,d=24),dict(op='move',id=ROW['id'],delta_in=[True,1,0]),dict(op='move',id=ROW['id'],delta_in=[0,1,0],command='not an editor field'),dict(op='reply',text='cannot do it')]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                validate_plan({'ops':[PLAN['ops'][0],bad]},CONTEXT)

    def test_owner_can_skip_eval_backlog_and_run_while_eval_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            q=Queue(Path(tmp)/'test.db',b'x'*32,b'test')
            device=q.verify(q.unlock('test','local'))
            def submit(lane):
                ident=str(uuid4())
                q.submit(device,dict(id=ident,scene='900-w-live-oak-st',context=CONTEXT),lane=lane)
                return ident
            eval_id=submit('eval')
            owner_id=submit('owner')
            # Evaluation does not start while an owner request is waiting.
            self.assertFalse(q.work(lambda _: PLAN,lane='eval'))
            self.assertTrue(q.work(lambda _: PLAN,lane='owner'))
            self.assertEqual(q.status(device,owner_id)['status'],'ready')
            self.assertEqual(q.status(device,eval_id)['status'],'queued')
            owner_id=submit('owner')
            # Temporarily start the eval, then submit work while it is running.
            q.cancel(device,owner_id)
            def overlap(_):
                new=submit('owner')
                self.assertTrue(q.work(lambda _: PLAN,lane='owner'))
                self.assertEqual(q.status(device,new)['status'],'ready')
                return PLAN
            self.assertTrue(q.work(overlap,lane='eval'))
            q.db.close()

    def test_room_and_original_position_are_scoped(self):
        area = {**CONTEXT,'area':{'polygon':[[0,0],[1,0],[0,1]]}}
        room = {'op':'correct_room','id':'area','action':'open','label':''}
        self.assertEqual(validate_plan({'ops':[room]},area),{'ops':[room]})
        island = {'op':'restore_position','id':'0:cabinet:island'}
        self.assertEqual(validate_plan({'ops':[island]}, {**CONTEXT,'selection':[{'id':island['id']}]}),{'ops':[island]})
        for op, ctx in [(room,CONTEXT),(island,CONTEXT),({**room,'action':'delete'},area),({**room,'label':'kitchen'},area)]:
            with self.assertRaises(ValueError): validate_plan({'ops':[op]},ctx)
        with self.assertRaises(ValueError): validate_plan({'ops':[room,room]},area)

    def test_unsupported_request_has_a_follow_up_state_and_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            q=Queue(Path(tmp)/'test.db',b'x'*32,b'test')
            device=q.verify(q.unlock('test','local'))
            ident=str(uuid4())
            q.submit(device,dict(id=ident,scene='900-w-live-oak-st',context=CONTEXT))
            q.work(lambda _: {'needs':'scope'})
            self.assertEqual(q.status(device,ident),{'id':ident,'status':'needs_review','reason':'scope'})
            q.cancel(device,ident)
            self.assertEqual(q.status(device,ident)['status'],'needs_review')
            q.db.close()
