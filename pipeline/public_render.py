"""No-password stills only. Uses only the existing editor; no baking or saves."""
import argparse
from collections import deque
from io import BytesIO
import ipaddress
import logging
import threading
import time

from PIL import Image
from public_still import still, worker_status, EditorBusy, EditorOffline

OFFLINE = 'Unreal rendering is offline right now.'
BUSY = 'Unreal is busy — try again in a minute.'
from render_service import Handler, PREFIX, RenderJob, RenderServer
from public_input import LIMIT, parse_public
from photo_view import Jobs, PhotoHandler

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
            glb, camera = payload
            with Image.open(BytesIO(still(glb, camera)), formats=['PNG']) as im:
                if not (400 <= im.width <= 1600 and 320 <= im.height <= 1600):
                    raise ValueError('Unexpected render size')
                out = BytesIO()
                im.convert('RGB').save(out, 'JPEG', quality=94)
                self.result = out.getvalue()
            self.status = 'ready'
        except (EditorBusy, BlockingIOError):
            self.failure_code = 'busy'
            self.status = 'failed'
        except EditorOffline:
            self.failure_code = 'offline'
            self.status = 'failed'
        except Exception:
            logging.exception('Temporary still failed')
            self.status = 'failed'
        finally:
            self.finished = time.monotonic()


class StillHandler(Handler):
    server: 'PublicServer'  # pyright: ignore[reportIncompatibleVariableOverride]

    def valid_origin(self):
        return self.headers.get_all('Origin') == [ORIGIN]

    def authorized(self):
        if self.valid_origin():
            return True
        self.reply(403, {'error':'Origin refused'})
        return False

    def check_ready(self):
        state = self.server.check_worker()
        if state == 'ready':
            return True
        self.reply(503, {'status': state, 'error': BUSY if state == 'busy' else OFFLINE})
        return False

    def do_GET(self):
        if self.path != PREFIX+'/health':
            job = self.server.job
            if job and job.finished and self.path == PREFIX+'/render/'+job.id and job.failure_code in ('busy', 'offline') and time.monotonic()-job.finished < 900:
                if self.authorized():
                    return self.reply(503, {'status':job.failure_code, 'error':BUSY if job.failure_code == 'busy' else OFFLINE})
                return
            return super().do_GET()
        if not self.authorized():
            return
        if self.server.busy:
            return self.reply(503, {'status':'busy', 'error':BUSY})
        if self.check_ready():
            return self.reply(200, {'status':'ready'})

    def do_POST(self):
        if self.path != PREFIX+'/render':
            return self.reply(404, {'error':'Not found'})
        if not self.authorized():
            return
        sizes = self.headers.get_all('Content-Length', [])
        if len(sizes) != 1 or not sizes[0].isascii() or not sizes[0].isdigit() or len(sizes[0]) > 8 or self.headers.get('Transfer-Encoding'):
            return self.reply(400, {'error':'Invalid upload length'})
        size = int(sizes[0])
        if not 0 < size <= LIMIT:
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
            deadline = time.monotonic() + 25
            raw = bytearray()
            while len(raw) < size:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError('Upload deadline exceeded')
                self.connection.settimeout(left)
                chunk = self.rfile.read1(min(size-len(raw), 128*1024))
                if not chunk:
                    raise ValueError('Incomplete upload')
                raw.extend(chunk)
            self.connection.settimeout(10)
            payload = parse_public(bytes(raw), media)
        except (ValueError, TypeError, KeyError, AttributeError, OSError, RecursionError, OverflowError, Image.DecompressionBombError):
            with self.server.lock:
                self.server.busy = False
            return self.reply(422, {'error':'Invalid still snapshot'})
        if not self.check_ready():
            with self.server.lock:
                self.server.busy = False
            return
        job = self.server.job = StillJob()

        def run():
            try:
                job.render(payload)
            finally:
                with self.server.lock:
                    self.server.busy = False

        threading.Thread(target=run, daemon=True).start()
        self.reply(202, {'id':job.id})


class PublicHandler(PhotoHandler, StillHandler):
    pass


class PublicServer(RenderServer):
    def __init__(self, port):
        super().__init__(('127.0.0.1', port), PublicHandler)
        self.probe_lock = threading.Lock()
        self.probe_at = float('-inf')
        self.probe_result = 'offline'
        self.allowed_origins = {ORIGIN}
        self.maintenance_stop = threading.Event()
        self.lock = threading.Lock()
        self.admit = Admission()
        self.photo_jobs = Jobs()
        self.busy = False
        self.job: StillJob | None = None
        self.serve_editor = False

    def check_worker(self):
        # Never fan out public health traffic into concurrent laptop SSH calls.
        if not self.probe_lock.acquire(blocking=False):
            return self.probe_result
        try:
            if time.monotonic() - self.probe_at >= 10:
                self.probe_result = worker_status()
                self.probe_at = time.monotonic()
            return self.probe_result
        finally:
            self.probe_lock.release()


def make_public(port):
    return PublicServer(port)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=3343)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with make_public(args.port) as server:
        server.serve_forever()
