from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from public_render import ORIGIN, make_public
from public_still import still


class StillResult(unittest.TestCase):
    def test_result_marker_may_be_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            jobs = Path(folder) / 'jobs'
            jobs.mkdir()

            def laptop(command, data=None):
                if command.endswith('fixture-hash'):
                    return b'unchanged'
                return subprocess.run(['/bin/zsh', '-fc', command], input=data,
                                      capture_output=True, check=True, timeout=3).stdout

            def capture(_, **kwargs):
                job, = jobs.iterdir()
                (job / 'still.png').write_bytes(b'image-bytes')
                (job / 'status').write_text('ready')

            with (patch('public_still.JOBS', str(jobs)), patch('public_still.HASH', 'fixture-hash'),
                  patch('public_still.worker_ready', return_value=True), patch('public_still.ssh', side_effect=laptop),
                  patch('public_still.execute', side_effect=capture)):
                self.assertEqual(still(b'glb', dict(eye=[1, 0, 0], target=[0, 0, 0], fov=50, aspect=1)), b'image-bytes')
            self.assertEqual(list(jobs.iterdir()), [])


class StillReadiness(unittest.TestCase):
    def test_unavailable_worker_returns_offline(self):
        with make_public(0) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch('public_render.worker_status', return_value='offline'):
                    conn = HTTPConnection('127.0.0.1', server.server_port, timeout=6)
                    try:
                        conn.request('GET', '/house3d-api/health', headers={'Origin': ORIGIN})
                        reply = conn.getresponse()
                        data = json.loads(reply.read())
                        self.assertEqual(reply.status, 503)
                        self.assertEqual(data['status'], 'offline')
                    finally:
                        conn.close()
            finally:
                server.shutdown()
                thread.join()
