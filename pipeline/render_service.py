"""Loopback-only Design Studio → Unreal render bridge. Run with uv and Pillow."""
import argparse
from collections import deque
from email import policy
from email.parser import BytesParser
import functools
import hashlib
import hmac
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import logging
import math
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
import uuid
import zipfile

from PIL import Image
from ue_sync import ROOT, sync, capture, with_editor_recovery, editor_lock, EditorUnavailable
from bake_bridge import bake

PREFIX = '/house3d-api'
STARTUP_MESSAGES = {
    'macbook_offline': 'The MacBook is unreachable. Wake it and check its network connection, then try again.',
    'wrong_project': 'Unreal has another project open. Save and close it, then try again.',
    'chooser_blocked': 'Unreal’s Project Browser could not close automatically. Close it, then try again.',
    'project_missing': 'The Live Oak project is missing from the MacBook.',
    'editor_unavailable': 'Unreal could not start the Live Oak project. Try again in a moment.',
}
ITEM = 'kktnubehmvicov7zefnndug2n4'
LIMIT = 64_000_000


def password_digest():
    password = subprocess.run([Path.home()/'.hermes/bin/op-cli', 'item', 'get', ITEM,
                               '--vault', 'Ace', '--fields', 'password', '--reveal'],
                              capture_output=True, check=True, timeout=60).stdout.strip()
    if not password:
        raise RuntimeError('Studio credential not available')
    return hashlib.sha256(password).digest()


def parse_snapshot(body, media):
    msg = BytesParser(policy=policy.default).parsebytes(b'Content-Type: '+media.encode('ascii')+b'\r\n\r\n'+body)
    parts = list(msg.iter_parts())
    if len(parts) != 2 or msg.defects:
        raise ValueError('Expected snapshot and model')
    files = {p.get_param('name', header='content-disposition'): p.get_payload(decode=True) for p in parts}
    meta, glb = files['snapshot'], files['model']
    if not isinstance(meta, bytes) or not isinstance(glb, bytes) or len(meta)>1_000_000 or len(glb)<20 or not glb.startswith(b'glTF\x02\0\0\0') or int.from_bytes(glb[8:12],'little') != len(glb):
        raise ValueError('Invalid snapshot')
    end = 20 + int.from_bytes(glb[12:16], 'little')
    if glb[16:20] != b'JSON' or end > len(glb):
        raise ValueError('Invalid GLB document')
    document = json.loads(glb[20:end])
    if any('uri' in resource for key in ('images','buffers') for resource in document.get(key, [])):
        raise ValueError('Render snapshots must embed their resources')
    snapshot = json.loads(meta)
    design, camera = snapshot['design'], snapshot['camera']
    if design.get('version') != 1 or not re.fullmatch(r'\d{1,10}', str(design.get('house'))):
        raise ValueError('Invalid design')
    design.pop('requests', None)
    for key in ('eye','target'):
        v = camera[key]
        if not isinstance(v,list) or len(v)!=3 or not all(isinstance(x,(int,float)) and -1000<=x<=1000 for x in v):
            raise ValueError('Invalid camera point')
    if math.dist(camera['eye'],camera['target'])<0.001 or not 10<=camera['fov']<=100 or not .25<=camera['aspect']<=5:
        raise ValueError('Invalid lens')
    quality = snapshot.get('quality')
    if quality not in ('high', 'baked'):
        raise ValueError('Unsupported quality')
    return design, camera, glb, quality


class RenderJob:
    def __init__(self):
        self.id = uuid.uuid4().hex
        self.status = 'rendering'
        self.finished = 0
        self.result = b''
        self.media = 'image/jpeg'
        self.report = {}
        self.failure_code = None

    def render(self, payload):
        try:
            design, camera, glb, quality = payload
            if quality == 'baked':
                self.result = bake(design, glb)
                self.media = 'model/gltf-binary'
                self.status = 'ready'
                return
            with tempfile.TemporaryDirectory(prefix='studio-render-') as temp:
                package, png = Path(temp)/'snapshot.zip', Path(temp)/'unreal.png'
                with zipfile.ZipFile(package,'w') as z:
                    z.writestr('design.json', json.dumps(design)); z.writestr('design.glb',glb)
                def render_once():
                    report = sync(package, render=True)
                    capture(png, camera['eye'], camera['target'], fov=camera['fov'], aspect=camera['aspect'])
                    return report
                with editor_lock():
                    report = with_editor_recovery(render_once)
                with Image.open(png) as image:
                    out = BytesIO(); image.convert('RGB').save(out,'JPEG',quality=94,subsampling=0)
                    self.result = out.getvalue()
                self.report = {**report, 'camera':camera}
                logging.info('Still job %s ready (mode=%s, bytes=%d)', self.id, report.get('mode'), len(self.result))
            self.status = 'ready'
        except EditorUnavailable as exc:
            self.failure_code = str(exc)
            self.status = 'failed'
            logging.warning('Unreal startup: %s', self.failure_code)
        except Exception:
            logging.exception('Unreal render failed')
            self.status = 'failed'
        finally:
            self.finished = time.monotonic()


class Handler(SimpleHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, *_):
        pass

    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        origin = self.headers.get('Origin')
        if origin in self.server.allowed_origins:
            self.send_header('Access-Control-Allow-Origin',origin)
            self.send_header('Vary','Origin')
        super().end_headers()

    def reply(self, code, value, media=None):
        if isinstance(value,bytes):
            data, media = value, media or 'image/jpeg'
        else:
            data, media = json.dumps(value).encode(), 'application/json'
        self.send_response(code)
        self.send_header('Content-Type',media)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def valid_origin(self):
        origin = self.headers.get('Origin')
        return origin is None or origin in self.server.allowed_origins

    def authorized(self):
        if not self.valid_origin():
            self.reply(403,{'error':'Origin refused'}); return False
        raw = self.headers.get('Authorization','')
        if raw.startswith('Bearer ') and hmac.compare_digest(hashlib.sha256(raw[7:].encode()).digest(),self.server.digest):
            return True
        with self.server.lock:
            now = time.monotonic()
            attempts = self.server.unauthorized
            while attempts and now-attempts[0]>60:
                attempts.popleft()
            code = 429 if len(attempts)>=12 else 401
            if code == 401:
                attempts.append(now)
        self.reply(code,{'error':'Studio password required'}); return False

    def do_OPTIONS(self):
        if not (self.path in (PREFIX+'/render', PREFIX+'/health') or re.fullmatch(PREFIX+r'/render/[a-f0-9]{32}', self.path)) or not self.valid_origin():
            return self.reply(403,{'error':'Origin refused'})
        self.send_response(204)
        self.send_header('Access-Control-Allow-Methods','GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers','Authorization, Content-Type')
        self.end_headers()

    def do_POST(self):
        if self.path != PREFIX+'/render':
            return self.reply(404,{'error':'Not found'})
        if not self.authorized():
            return
        lengths = self.headers.get_all('Content-Length') or []
        if len(lengths)!=1 or not re.fullmatch(r'\d{1,9}',lengths[0]) or self.headers.get('Transfer-Encoding'):
            return self.reply(400,{'error':'Invalid upload length'})
        length = int(lengths[0]); media = self.headers.get('Content-Type','')
        if length>LIMIT:
            return self.reply(413,{'error':'Design too large'})
        if not media.startswith('multipart/form-data;') or len(media)>256:
            return self.reply(415,{'error':'Expected design upload'})
        now = time.monotonic()
        with self.server.lock:
            active = self.server.job
            if active and not active.finished:
                return self.reply(409,{'error':'Render in progress'})
            if now-self.server.last_start<3:
                return self.reply(429,{'error':'Wait before starting another render'})
            job = self.server.job = RenderJob(); self.server.last_start = now
        try:
            raw = self.rfile.read(length)
            if len(raw)!=length:
                raise ValueError('Incomplete upload')
            payload = parse_snapshot(raw,media)
        except (ValueError,TypeError,KeyError,AttributeError,OSError,RecursionError):
            job.status = 'failed'; job.finished = time.monotonic()
            return self.reply(422,{'error':'Invalid design or camera'})
        threading.Thread(target=job.render,args=(payload,),daemon=True).start()
        self.reply(202,{'id':job.id})

    def do_GET(self):
        if self.path == PREFIX+'/health':
            if self.authorized():
                return self.reply(200, {'status':'ready'})
            return
        match = re.fullmatch(PREFIX+r'/render/([a-f0-9]{32})',self.path)
        if not match:
            if self.server.serve_editor and not self.path.startswith(PREFIX):
                return super().do_GET()
            return self.reply(404,{'error':'Not found'})
        if not self.authorized():
            return
        job = self.server.job
        if not job or job.id!=match[1] or (job.finished and time.monotonic()-job.finished>900):
            return self.reply(404,{'error':'Render expired'})
        if job.status=='ready':
            return self.reply(200,job.result,job.media)
        if job.status=='failed':
            return self.reply(200, {'status':'failed', 'message':STARTUP_MESSAGES.get(job.failure_code, 'Unreal could not render this design. Try again in a moment.')})
        self.reply(200,{'status':job.status})

    def do_HEAD(self):
        if self.server.serve_editor and not self.path.startswith(PREFIX):
            return super().do_HEAD()
        self.send_response(404); self.end_headers()


def maintain_idle(server):
    """Run the queued cleanup only once the bridge has been idle for a minute."""
    import runpy
    last_job = None
    while not server.maintenance_stop.wait(15):
        try:
            with editor_lock(blocking=False):
                with server.lock:
                    job = server.job
                    if not job or job is last_job or not job.finished or time.monotonic()-job.finished < 60:
                        continue
                    if not job.report.get('revision'):
                        continue
                path = ROOT/'unreal/remote/run_stability_maintenance.py'
                report = runpy.run_path(str(path))['maintain']()
                if not report.get('deferred'):
                    last_job = job
                if report.get('archived') or report.get('expired'):
                    logging.info('Unreal mirror maintenance: %s', report)
        except BlockingIOError:
            continue
        except Exception:
            logging.exception('Unreal mirror maintenance deferred')


class RenderServer(ThreadingHTTPServer):
    def server_close(self):
        self.maintenance_stop.set()
        super().server_close()


def make_server(port, digest, *, origins=(), serve_editor=False, maintenance=False):
    server = RenderServer(('127.0.0.1',port),functools.partial(Handler,directory=ROOT/'app'))
    server.maintenance_stop = threading.Event()
    server.digest = digest; server.serve_editor = serve_editor
    server.allowed_origins = set(origins) | {f'http://127.0.0.1:{server.server_port}'}
    server.lock = threading.Lock(); server.job = None
    server.last_start = float('-inf'); server.unauthorized = deque()
    if maintenance:
        threading.Thread(target=maintain_idle, args=(server,), daemon=True).start()
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=3342)
    parser.add_argument('--origin',action='append',default=[])
    parser.add_argument('--serve-editor',action='store_true',help='Serve development editor on loopback only')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    with make_server(args.port,password_digest(),origins=args.origin,serve_editor=args.serve_editor,maintenance=args.serve_editor) as server:
        print(f'Render bridge listening at http://127.0.0.1:{server.server_port}',flush=True)
        server.serve_forever()


if __name__=='__main__':
    main()
