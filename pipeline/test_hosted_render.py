import hashlib
from http.client import HTTPConnection
import json
import threading
from unittest import TestCase
from unittest.mock import patch

from render_service import RenderJob, make_server
from ue_sync import repair_editor, EditorUnavailable

ORIGIN = 'https://designease.org'


class HostedRenderTest(TestCase):
    def test_health_requires_studio_password_and_allows_studio_cors(self):
        with make_server(0, hashlib.sha256(b'test-only').digest(), origins=[ORIGIN]) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                conn = HTTPConnection('127.0.0.1', server.server_port, timeout=4)
                for method, origin, bearer, status in [
                    ('OPTIONS', ORIGIN, None, 204), ('GET', ORIGIN, None, 401),
                    ('GET', ORIGIN, 'Bearer bogus', 401),
                    ('GET', 'https://other.invalid', 'Bearer test-only', 403),
                    ('GET', ORIGIN, 'Bearer test-only', 200),
                ]:
                    headers = {'Origin': origin}
                    if bearer:
                        headers['Authorization'] = bearer
                    conn.request(method, '/house3d-api/health', headers=headers)
                    reply = conn.getresponse()
                    self.assertEqual(reply.status, status)
                    self.assertEqual(reply.getheader('Access-Control-Allow-Origin'), ORIGIN if origin == ORIGIN else None)
                    if status == 200:
                        self.assertEqual(json.loads(reply.read()), {'status': 'ready'})
                    else:
                        reply.read()
                conn.close()
            finally:
                server.shutdown()
                thread.join()

    def test_startup_failure_is_actionable(self):
        job = RenderJob()
        with patch('render_service.with_editor_recovery', side_effect=EditorUnavailable('macbook_offline')):
            job.render(({}, {}, b'', 'high'))
        self.assertEqual(job.status, 'failed')
        self.assertEqual(job.failure_code, 'macbook_offline')

    def test_wrong_project_refuses_start_without_touching_editor(self):
        with patch('ue_sync.ssh', return_value=b'wrong_project\n'), patch('ue_sync.execute') as execute:
            with self.assertRaisesRegex(EditorUnavailable, 'wrong_project'):
                repair_editor()
        execute.assert_not_called()
