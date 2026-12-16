from http.client import HTTPConnection
import threading
import unittest
from unittest.mock import patch

from public_render import make_public


class PublicPolicy(unittest.TestCase):
    def setUp(self):
        self.server = make_public(0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def req(self, method, path, origin=None, body=None, **headers):
        c = HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        if origin:
            headers['Origin'] = origin
        c.request(method, '/house3d-api'+path, body=body, headers=headers)
        r = c.getresponse(); r.read(); c.close()
        return r.status

    def test_origin_and_passwordless_health(self):
        self.assertEqual(self.req('GET', '/health'), 403)
        self.assertEqual(self.req('GET', '/health', 'https://example.com'), 403)
        with patch('public_render.worker_status', return_value='ready'):
            self.assertEqual(self.req('GET', '/health', 'https://designease.org'), 200)
        self.assertEqual(self.req('GET', '/render/'+'1'*32, 'https://designease.org'), 404)

    def test_wrong_origin_no_upload(self):
        self.assertEqual(self.req('POST', '/render', 'https://example.com', body=b'{}'), 403)
        self.assertEqual(self.req('POST', '/render', 'https://designease.org', body=b'{}'), 415)

    def test_render_admission_caps(self):
        policy = self.server.admit
        for _ in range(3):
            self.assertEqual(policy('a'), True)
        self.assertEqual(policy('a'), False)
        for i in range(7):
            self.assertEqual(policy(str(i)), True)
        self.assertEqual(policy('b'), False)


if __name__ == '__main__':
    unittest.main()
