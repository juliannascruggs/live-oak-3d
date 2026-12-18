"""Bounded, in-memory concept image edits; no editor or project file access."""
import base64
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import threading
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
import uuid

from PIL import Image, ImageFilter, ImageOps
from reference_style import photo_style, read_style, provider as vision_provider

PATH = '/house3d-api/photo'
LIMIT = 2_000_000
REFERENCE_LIMIT = 12_000_000
TTL = 600
THRESHOLD = .8
STYLES = dict.fromkeys(('modern', 'stack', 'court', 'porch', 'kinney-split'),
                       'Respect the currently visible roof form and proposed finishes.')
PROMPT = ('Edit this exact 3D architecture image into a photoreal editorial architectural concept rendering. '
          'Preserve pixel framing, lens, viewpoint, slope, street and path routing. Preserve the exact building silhouette, '
          'rooflines, floor count, openings (every window and entry), fenestration rhythm and relative proportions. '
          'On the proposed house only improve visible materials, lighting and reflections. Do not alter the proposed house or its openings. '
          'Turn only the mapped neighbor masses into understated existing Austin homes, softly out of focus, '
          'with believable siding, glazing and roof finishes. Preserve their visible envelope, position, size and roof silhouette; '
          'do not leave featureless gray boxes. They are illustrative surroundings, not surveyed facade details. '
          'No new buildings, windows on the proposal, cars, people or text. '
          'Do not crop, zoom or change perspective.')

class Limit(Exception): pass


def parse_image(raw, formats=('PNG',)):
    upload = formats == ('PNG',)
    if not 0 < len(raw) <= (LIMIT if upload else 9_000_000):
        raise ValueError('Image size')
    # The editor upload stays bounded at 2048 per side. The image provider can
    # return wider aspect-matched frames; cap both edge and total decode cost.
    side_limit = 2048 if upload else 4096
    try:
        with Image.open(BytesIO(raw), formats=formats) as im:
            if not (256 <= im.width <= side_limit and 256 <= im.height <= side_limit
                    and im.width * im.height <= 2048**2 and not getattr(im, 'is_animated', False)):
                raise ValueError('Image dimensions')
            return im.convert('RGB')
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('Image decode') from exc


def geometry(source, result):
    if abs((result.width/result.height)/(source.width/source.height)-1) > .08: return 0
    size = (600, round(600 * source.height / source.width))
    def edges(im):
        gray = im.resize(size, Image.Resampling.LANCZOS).convert('L')
        edge = gray.filter(ImageFilter.FIND_EDGES)
        # Omit the synthetic border of FIND_EDGES.
        return ImageOps.autocontrast(edge.crop((4, 4, size[0]-4, size[1]-4))).point(lambda v: 255 if v > 60 else 0)
    expected = edges(source)
    observed = edges(result).filter(ImageFilter.MaxFilter(7))
    match = total = 0
    for a, b in zip(expected.tobytes(), observed.tobytes()):
        if a:
            total += 1
            match += bool(b)
    return match/total if total >= 100 else 0


def finish(source, edit, threshold=THRESHOLD):
    deadline = time.monotonic()+120
    best, score = None, -1
    # Give a retry a chance without extending the total render budget.
    for retry in (False, True):
        if retry and deadline-time.monotonic() < 15:
            break
        try:
            image = edit(source, deadline, retry)
        except Exception:
            if best is None: raise
            break
        s = geometry(source, image)
        if s > score: best, score = image, s
        if score >= threshold: break
    if best is None: raise TimeoutError()
    out = BytesIO(); best.save(out, 'JPEG', quality=92, optimize=True)
    return out.getvalue(), round(score, 4), score < threshold


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None


def key():
    value = os.environ.get('OMNIROUTE_KEY')
    if value: return value
    with (Path.home()/'.hermes/.env').open() as f:
        for row in f:
            if row.startswith('OMNIROUTE_KEY='):
                return row.split('=',1)[1].strip().strip('\"\'')
    raise RuntimeError('Photo provider unavailable')


def provider(source, deadline, retry, style='modern'):
    bound = uuid.uuid4().hex
    packet = BytesIO(); source.save(packet,'PNG')
    prompt = PROMPT + ' ' + photo_style(style) + (' Retain all architectural edges precisely at the original image coordinates.' if retry else '')
    body = bytearray()
    for name, value in [('model','codex/gpt-image-2'), ('size','1536x1024'), ('prompt',prompt)]:
        body.extend(f'--{bound}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    body.extend(f'--{bound}\r\nContent-Disposition: form-data; name="image"; filename="concept.png"\r\nContent-Type: image/png\r\n\r\n'.encode())
    body.extend(packet.getvalue()); body.extend(f'\r\n--{bound}--\r\n'.encode())
    req = Request('https://omniroute.technick.ai/v1/images/edits', data=bytes(body), headers={
        'Authorization': 'Bearer '+key(), 'Content-Type': 'multipart/form-data; boundary='+bound})
    left = min(75, deadline-time.monotonic())
    if left <= 0: raise TimeoutError()
    with build_opener(NoRedirect()).open(req, timeout=left) as response:
        payload = bytearray()
        while len(payload) <= 12_000_000:
            if time.monotonic() >= deadline: raise TimeoutError()
            chunk = response.read1(65536)
            if not chunk: break
            payload.extend(chunk)
    if len(payload)>12_000_000: raise ValueError('Provider response size')
    return parse_image(base64.b64decode(json.loads(payload)['data'][0]['b64_json'],validate=True), ('PNG','JPEG','WEBP'))


class Jobs:
    def __init__(self, edit=None):
        self.edit = edit
        self.lock = threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='photo')
        self.jobs = {}
        self.keys = {}
        self.history = deque()

    def admit(self, ip):
        now = time.monotonic()
        while self.history and now-self.history[0][0] >= 3600: self.history.popleft()
        if len(self.history) >= 24 or sum(a==ip for _,a in self.history) >= 6: raise Limit()
        self.history.append((now,ip))

    def sweep(self):
        now = time.monotonic()
        for job,(digest,expiry,state,_) in list(self.jobs.items()):
            if state not in ('rendering','reading') and expiry <= now:
                self.jobs.pop(job)
                if self.keys.get(digest)==job: self.keys.pop(digest)

    def read(self, job):
        with self.lock:
            self.sweep()
            return self.jobs[job][2:] if job in self.jobs else ('expired',None)

    def submit(self, raw, ip, style='modern'):
        source = parse_image(raw)
        digest = hashlib.sha256(raw+b'\0'+style.encode()).digest()
        with self.lock:
            self.sweep()
            if digest in self.keys: return self.keys[digest]
            if sum(j[2] in ('rendering','reading') for j in self.jobs.values()) >= 2: raise Limit()
            self.admit(ip)
            job = uuid.uuid4().hex
            self.keys[digest] = job
            self.jobs[job] = digest, 0, 'rendering', None
            self.pool.submit(self.run, job, digest, source, style)
            return job

    def submit_reference(self, raw, ip):
        items = json.loads(raw)
        if not isinstance(items,list) or not 1 <= len(items) <= 3: raise ValueError('Reference count')
        with self.lock:
            self.sweep()
            if any(j[2]=='reading' for j in self.jobs.values()) or sum(j[2] in ('rendering','reading') for j in self.jobs.values()) >= 2: raise Limit()
            self.admit(ip)
            job=uuid.uuid4().hex
            self.jobs[job]=None,0,'reading',None
            self.pool.submit(self.run_reference,job,items)
            return job

    def run_reference(self,job,items):
        try: state,result='reference',read_style(items,vision_provider)
        except (ValueError,OSError): state,result='reference_failed',None
        except Exception as exc:
            logging.warning('Reference read unavailable (%s)',type(exc).__name__)
            state,result='reference_failed',None
        finally: items.clear()
        with self.lock: self.jobs[job]=None,time.monotonic()+300,state,result

    def run(self, job, digest, source, style):
        try:
            result = finish(source, self.edit or (lambda im,d,r: provider(im,d,r,style)), .85 if "~" in style else THRESHOLD)
            state = 'ready'
            logging.info('Photo concept ready: edge overlap %.3f; warning=%s', result[1], result[2])
        except Exception as exc:
            logging.warning('Photo concept unavailable (%s)', type(exc).__name__)
            state, result = 'failed', None
        with self.lock:
            self.jobs[job] = digest, time.monotonic()+(TTL if state=='ready' else 10), state, result


def is_job(path): return re.fullmatch(PATH+r'/([a-f0-9]{32})',path)


class PhotoHandler:
    """Only /photo and its opaque job URLs; other routes stay with the still service."""
    def do_OPTIONS(self):
        if self.path != PATH and not is_job(self.path): return super().do_OPTIONS()
        if not self.authorized(): return
        self.send_response(204)
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Concept-Style')
        self.end_headers()

    def do_POST(self):
        if self.path != PATH: return super().do_POST()
        if not self.authorized(): return
        sizes = self.headers.get_all('Content-Length') or []
        if len(sizes)!=1 or not re.fullmatch(r'[0-9]{1,8}',sizes[0]) or self.headers.get('Transfer-Encoding'):
            return self.reply(400, {'error':'Invalid image upload'})
        size = int(sizes[0])
        media=self.headers.get('Content-Type')
        if media not in ('image/png','application/json'): return self.reply(415, {'error':'Expected a PNG snapshot or reference request'})
        if not 0 < size <= (REFERENCE_LIMIT if media=='application/json' else LIMIT): return self.reply(413, {'error':'Image is too large'})
        style = self.headers.get('X-Concept-Style','modern')
        if media=='image/png':
            try: photo_style(style)
            except ValueError: return self.reply(422, {'error':'Invalid concept style'})
        # Trust only the last address appended by the public CDN, never the visitor's prefix.
        ip = self.headers.get('X-DesignEase-Client', '').split(',')[-1].strip()
        import ipaddress
        try: ip = str(ipaddress.ip_address(ip))
        except ValueError: ip = self.client_address[0]
        try:
            deadline = time.monotonic()+10
            data = bytearray()
            while len(data)<size:
                remaining = deadline-time.monotonic()
                if remaining<=0: raise TimeoutError()
                self.connection.settimeout(remaining)
                chunk = self.rfile.read1(min(size-len(data),65536))
                if not chunk: raise ValueError()
                data.extend(chunk)
            job = (self.server.photo_jobs.submit_reference(bytes(data),ip) if media=='application/json' else self.server.photo_jobs.submit(bytes(data),ip,style))
        except (ValueError, OSError): return self.reply(422, {'error':'Could not read this image request'})
        except Limit: return self.reply(429, {'error':'Photo view is busy or at its limit. Try again later.'})
        return self.reply(202, {'id':job})

    def do_GET(self):
        match = is_job(self.path)
        if not match: return super().do_GET()
        if not self.authorized(): return
        status, result = self.server.photo_jobs.read(match[1])
        if status=='expired': return self.reply(404, {'status':status})
        if status=='reference': return self.reply(200, {'status':status,'look':result})
        if status=='ready':
            image, score, warning = result
            return self.reply(200, {'status':status, 'image':base64.b64encode(image).decode(), 'score':score, 'warning':warning})
        return self.reply(200, {'status':status})
