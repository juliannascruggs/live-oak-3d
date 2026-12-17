from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4
import json
import unittest

from owner_ace import Queue
from owner_ace_http import Handler, ORIGIN, ROUTE


class AreaFeedbackTest(unittest.TestCase):
    def test_two_devices_share_feedback_and_ace_can_read_it(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
                server.origin = ORIGIN
                server.queue = lambda: Queue(root/'owner.sqlite3', b'x'*32, b'test-only')
                server.feedback_path = root/'runtime'/'area-feedback.jsonl'
                server.feedback_summary = root/'AREA-FEEDBACK.md'
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                def call(action, token='', origin=ORIGIN, **data):
                    req = Request(f'http://127.0.0.1:{server.server_port}{ROUTE}',
                                  json.dumps(dict(action=action, token=token, **data)).encode(),
                                  {'Origin': origin, 'Content-Type': 'application/json'})
                    try:
                        with urlopen(req) as reply:
                            return reply.status, json.load(reply)
                    except HTTPError as error:
                        return error.code, None
                try:
                    queue = server.queue()
                    a = queue.unlock('test-only', 'first')
                    b = queue.unlock('test-only', 'second')
                    queue.db.close()
                    data = dict(id=str(uuid4()), request='Dirty kitchen', concept='Prep wall',
                                note='Use white oak and open shelves', outcome='revised')
                    self.assertEqual(call('area-feedback-list')[0], 401)
                    self.assertEqual(call('area-feedback-save', a, origin='https://example.org', **data)[0], 403)
                    self.assertEqual(call('area-feedback-save', a, **data)[0], 200)
                    self.assertEqual(call('area-feedback-save', a, **data)[0], 200)
                    self.assertEqual(call('area-feedback-save', a, **{**data, 'note': 'different'})[0], 400)
                    self.assertEqual(call('area-feedback-save', a, **{**data, 'id': str(uuid4()), 'note': 'x'*301})[0], 400)
                    code, result = call('area-feedback-list', b)
                    self.assertEqual(code, 200)
                    self.assertEqual([r['note'] for r in result['entries']], [data['note']])
                    self.assertEqual(len(server.feedback_path.read_text().splitlines()), 1)
                    summary = server.feedback_summary.read_text()
                    self.assertIn(data['note'], summary)
                    self.assertNotIn(a, summary)
                    eval_id = str(uuid4())
                    scratch = {**data, 'id': str(uuid4()), 'note': 'Evaluation only'}
                    self.assertEqual(call('area-feedback-save', a, evaluation=eval_id, **scratch)[0], 200)
                    self.assertEqual([r['note'] for r in call('area-feedback-list', b, evaluation=eval_id)[1]['entries']], ['Evaluation only'])
                    self.assertEqual([r['note'] for r in call('area-feedback-list', b)[1]['entries']], [data['note']])
                    self.assertEqual(server.feedback_summary.read_text(), summary)
                    self.assertEqual(call('revoke', b)[0], 200)
                    self.assertEqual(call('area-feedback-list', b)[0], 401)
                finally:
                    server.shutdown()
                    thread.join()
