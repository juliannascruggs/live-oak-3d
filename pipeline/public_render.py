"""No-password stills only. Never uses the owner editor or baking code paths."""
import argparse
from collections import deque
from io import BytesIO
import ipaddress
import logging
import threading
import time

from PIL import Image
from public_still import still
from render_service import Handler, PREFIX, RenderJob, RenderServer, parse_snapshot

ORIGIN = 'https://designease.org'


class Admission:
    def __init__(self):
        self.history = deque()

    def __call__(self, address):
        now = time.monotonic()
        while self.history and now-self.history[0][0] >= 3600:
            self.history.popleft()
        if len(self.history) >= 10 or sum(ip == address and now-ts < 600 for ts, ip in self.history) >= 3:
            return False
        self.history.append((now,address))
        return True


class StillJob(RenderJob):
    def render(self, payload):
        try:
            _, camera, glb, _ = payload
            with Image.open(BytesIO(still(glb, camera))) as im:
                out = BytesIO()
                im.convert('RGB').save(out, 'JPEG', quality=94)
                self.result = out.getvalue()
            self.status = 'ready'
        except Exception:
            logging.exception('Scratch still failed')
            self.status = 'failed'
        finally:
            self.finished = time.monotonic()


class PublicHandler(Handler):
    def valid_origin(self):
        return self.headers.get_all('Origin') == [ORIGIN]

    def authorized(self):
        if self.valid_origin():
            return True
        self.reply(403, {'error':'Origin refused'})
        return False

    def do_POST(self):
        if self.path != PREFIX+'/render':
            return self.reply(404, {'error':'Not found'})
        if not self.authorized():
            return
        sizes = self.headers.get_all('Content-Length', [])
        if len(sizes) != 1 or not sizes[0].isascii() or not sizes[0].isdigit() or len(sizes[0]) > 8 or self.headers.get('Transfer-Encoding'):
            return self.reply(400, {'error':'Invalid upload length'})
        size = int(sizes[0])
        if not 0 < size <= 16_000_000:
            return self.reply(413, {'error':'Design too large'})
        media = self.headers.get('Content-Type','')
        if not media.startswith('multipart/form-data;') or len(media) > 256:
            return self.reply(415, {'error':'Expected design upload'})
        try:
            addr = str(ipaddress.ip_address(self.headers.get('X-DesignEase-Client','')))
        except ValueError:
            addr = self.client_address[0]
        with self.server.lock:
            if self.server.busy:
                return self.reply(409, {'error':'Render in progress'})
            if not self.server.admit(addr):
                return self.reply(429, {'error':'Render limit reached'})
            self.server.busy = True
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError('Incomplete upload')
            payload = parse_snapshot(raw, media)
            if payload[3] != 'high':
                raise ValueError('Stills only')
        except (ValueError, TypeError, KeyError, AttributeError, OSError, RecursionError):
            with self.server.lock:
                self.server.busy = False
            return self.reply(422, {'error':'Invalid still snapshot'})
        job = self.server.job = StillJob()

        def run():
            try:
                job.render(payload)
            finally:
                with self.server.lock:
                    self.server.busy = False

        threading.Thread(target=run, daemon=True).start()
        self.reply(202, {'id':job.id})


def make_public(port):
    server = RenderServer(('127.0.0.1',port), PublicHandler)
    server.allowed_origins = {ORIGIN}
    server.maintenance_stop = threading.Event()
    server.lock = threading.Lock()
    server.admit = Admission()
    server.busy = False
    server.job = None
    server.serve_editor = False
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=3343)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with make_public(args.port) as server:
        server.serve_forever()
