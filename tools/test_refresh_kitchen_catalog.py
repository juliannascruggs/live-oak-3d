import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from refresh_kitchen_catalog import Fetcher, inspect, observe


class Store(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/robots.txt':
            body = b'User-agent: *\nDisallow: /private\n'
        elif self.path == '/item':
            body = b'''<script type="application/ld+json">
            {"@type":"Product","sku":"A-1","offers":{"@type":"Offer","price":"25.10","priceCurrency":"USD"}}
            </script>'''
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


class RefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Store)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.root = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def check(self, path, sku='A-1'):
        row = {'url': self.root + path, 'sku': sku, 'old': 20, 'basis': 'listed_unit'}
        return observe(row, inspect(Fetcher(delay=0), row['url']))

    def test_real_http_price_change(self):
        result = self.check('/item')
        self.assertEqual((result['status'], result['new']), ('changed', 25.10))

    def test_real_http_dead_page(self):
        result = self.check('/missing')
        self.assertEqual((result['status'], result['new']), ('dead', None))

    def test_wrong_sku_never_uses_page_price(self):
        self.assertIsNone(self.check('/item', 'B-2')['new'])

    def test_robots_denial_is_not_a_dead_page(self):
        self.assertEqual(self.check('/private')['status'], 'unreadable')
