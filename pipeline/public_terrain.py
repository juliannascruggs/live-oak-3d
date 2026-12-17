#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pillow", "shapely"]
# ///
"""Terrain-only public lookup. No permits, design state, disk cache or credentials."""
import argparse
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
from threading import Lock
from time import monotonic

from scene_pipeline import GIS, SR, address, frontage, lidar, locate, query

ORIGIN = 'https://designease.org'
ROUTE = '/house3d-api/scene'
TTL = 1800
LIMIT = 6
MESSAGES = {
    'invalid': 'Enter an Austin street number and name, such as 1504 Princeton Ave.',
    'outside': 'This lot is outside Austin city limits. Try an address inside Austin.',
    'missing': 'We couldn’t match that address to one Austin lot. Check the street number and name.',
    'coverage': 'We found the lot, but couldn’t verify ground elevations for the entire parcel.',
    'offline': 'Lot data is temporarily unavailable. Try again in a minute.',
    'timeout': 'The lot took too long to load. Try again in a minute.',
    'busy': 'Another lot is loading right now. Try again in a moment.',
    'rate': 'Too many searches. Wait a few minutes before trying again.',
    'expired': 'This search expired. Enter the address again.',
}

class Unavailable(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def normalize_address(value):
    if not isinstance(value,str) or len(value)>120 or not re.fullmatch(r"[A-Za-z0-9 ,.\-'#]+",value):
        raise ValueError('invalid')
    norm = address(value)
    if not re.fullmatch(r'[0-9]{1,7} [A-Z0-9][A-Z0-9 -]+',norm):
        raise ValueError('invalid')
    return norm


def relief(ring, dem):
    # On each mesh triangle height is affine. Its extrema on the clipped
    # parcel occur at interior grid vertices or along a parcel edge at a
    # grid/diagonal crossing (including the edge ends).
    from math import ceil, floor
    from shapely import points, covers, Polygon
    v=dem['vertices']; w,h=dem['grid_size']; dx,dy=dem['cell_ft']; x0,y0=v[0][:2]
    mask=covers(Polygon(ring),points([(x,y) for x,y,_ in v]))
    values=[p[2] for p,inside in zip(v,mask) if inside]
    def uv(point):
        return (point[0]-x0)/dx,(y0-point[1])/dy
    for k,p in enumerate(ring):
        a,b=uv(p); c,d=uv(ring[(k+1)%len(ring)])
        ts=[0.,1.]
        for lo,hi in ((a,c),(b,d),(a+b,c+d)):
            if lo!=hi:
                ts.extend((n-lo)/(hi-lo) for n in range(ceil(min(lo,hi)),floor(max(lo,hi))+1))
        for t in ts:
            u=a+(c-a)*t; s=b+(d-b)*t
            j=min(w-2,max(0,floor(u))); i=min(h-2,max(0,floor(s)))
            f=u-j; g=s-i; k=i*w+j
            z0,z1,z2,z3=(v[n][2] for n in (k,k+1,k+w,k+w+1))
            values.append(z0+f*(z1-z0)+g*(z2-z0) if f+g<=1 else z3+(1-f)*(z2-z3)+(1-g)*(z1-z3))
    return max(values)-min(values)


def build(wanted, report=lambda _: None):
    from shapely.geometry import LineString, Point, Polygon
    try:
        (x,y), ring, _, _, _, attrs = locate(wanted)
    except ValueError as e:
        if str(e).startswith(('Expected one exact','Parcel is missing','Invalid parcel','Address number')):
            raise Unavailable('missing') from None
        raise
    bounds,_=query(f'{GIS}/JurisdictionsFill/MapServer/0/query', where="CITY_NAME='CITY OF AUSTIN' AND JURISDICTION_TYPE IN ('FULL','LTD')",
                   geometry=f'{x},{y}', geometryType='esriGeometryPoint', inSR=SR,
                   spatialRel='esriSpatialRelIntersects',returnGeometry='false',outFields='OBJECTID')
    if not bounds:
        raise Unavailable('outside')
    report('elevation')
    try:
        dem=lidar(ring,(x,y))
    except ValueError as e:
        if str(e).startswith('Incomplete GIS response'): raise
        raise Unavailable('coverage') from None
    lot=[[e-x,n-y] for e,n in ring]
    label=attrs['FULL_STREET_NAME'].title()+', Austin, TX'
    street_point=None
    try:
        road=frontage(attrs,(x,y))
        if road:
            origin=Point(0,0)
            lines=[LineString(path) for path in road['paths'] if len(path)>=2]
            if lines:
                nearest=min(lines,key=lambda line:line.distance(origin))
                street_point=list(nearest.interpolate(nearest.project(origin)).coords[0])
    except (ValueError, KeyError, OSError):
        pass  # A terrain preview still works when frontage cannot be verified.
    raw_date=dem['dataset'].get('EndDate')
    year=None
    if isinstance(raw_date,(int,float)):
        year=datetime.fromtimestamp(raw_date/1000,timezone.utc).year
    elif isinstance(raw_date,str) and re.match(r'^20\d\d',raw_date):
        year=int(raw_date[:4])
    return {'state':'ready','bundle':{'house':None,'facades':{},'site':{
        'address':label,'streetPoint':street_point,'lot':lot,'lot_area_sqft':round(Polygon(lot).area),
        'relief_ft':round(relief(lot,dem),1),'year':year,
        'terrain':{k:dem[k] for k in ('vertices','triangles','grid_size','cell_ft')},
    }}}


class Jobs:
    def __init__(self):
        self.active=None
        self.cache=OrderedDict()
        self.clients=OrderedDict()
        self.records={}
        self.lock=Lock()

    def admit(self,ip,addr,now):
        with self.lock:
            while self.clients and next(iter(self.clients.values()))[-1]<=now-600:
                self.clients.popitem(last=False)
            events=[t for t in self.clients.get(ip,[]) if t>now-600]
            if len(events)>=LIMIT or (ip not in self.clients and len(self.clients)>=2048): return None,'rate'
            self.clients[ip]=events+[now]; self.clients.move_to_end(ip)
            while self.cache and next(iter(self.cache.values()))[1]<=now:
                self.records.pop(self.cache.popitem(last=False)[1][0],None)
            if addr in self.cache: return self.cache[addr][0],False
            if self.active:
                return (self.active[0],False) if self.active[1]==addr else (None,'busy')
            token=secrets.token_hex(16)
            self.active=(token,addr)
            self.records[token]={'state':'finding'}
            return token,True

    def finish(self,token,result,now):
        with self.lock:
            assert self.active and self.active[0]==token
            addr=self.active[1]
            if len(self.cache)>=12: self.records.pop(self.cache.popitem(last=False)[1][0],None)
            self.cache[addr]=(token,now+(TTL if result['state']=='ready' else 10))
            self.records[token]=result
            self.active=None

    def get(self,token,now):
        with self.lock:
            if self.active and self.active[0]==token: return self.records[token]
            if any(key==token and until>now for key,until in self.cache.values()): return self.records[token]
            return None


def error(code):
    return {'state':'failed','message':MESSAGES[code]}


def work(jobs,token,addr):
    from selectors import DefaultSelector, EVENT_READ
    deadline=monotonic()+60
    result=error('offline')
    # The worker pipes only a progress line and bounded JSON to the service.
    from io import BytesIO
    from os import killpg
    from signal import SIGKILL
    with subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--lookup',addr],
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True) as proc:
        assert proc.stdout is not None
        try:
            output=BytesIO()
            with DefaultSelector() as sel:
                sel.register(proc.stdout,EVENT_READ)
                while True:
                    if monotonic()>=deadline or not sel.select(max(0,deadline-monotonic())): raise TimeoutError
                    chunk=proc.stdout.read1(65536)
                    if not chunk: break
                    output.write(chunk)
                    if output.tell()>14_000_000: raise ValueError('result size')
                    if output.tell()>=10 and output.getbuffer()[:10]==b'elevation\n':
                        with jobs.lock: jobs.records[token]={'state':'elevation'}
            payload=output.getvalue().removeprefix(b'elevation\n')
            if proc.wait(timeout=max(.01,deadline-monotonic()))==0: result=json.loads(payload)
        except (TimeoutError,subprocess.TimeoutExpired):
            result=error('timeout')
        except (ValueError,OSError): pass
        finally:
            if proc.poll() is None: killpg(proc.pid,SIGKILL)
    jobs.finish(token,result,monotonic())


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def log_message(self,*_): pass

    def reply(self,status,value=None):
        body=json.dumps(value,separators=(',',':')).encode() if value is not None else b''
        self.send_response(status)
        if self.headers.get('Origin')==ORIGIN:
            self.send_header('Access-Control-Allow-Origin',ORIGIN)
            self.send_header('Access-Control-Allow-Methods','POST, GET, OPTIONS')
            self.send_header('Access-Control-Allow-Headers','Content-Type')
        self.send_header('Vary','Origin')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type','application/json')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        if body: self.wfile.write(body)

    def allowed(self):
        if self.headers.get('Origin')==ORIGIN: return True
        self.reply(403,error('offline')); return False

    def do_OPTIONS(self):
        if self.allowed():
            self.reply(204 if self.path==ROUTE or re.fullmatch(ROUTE+r'/[a-f0-9]{32}',self.path) else 404)

    def do_GET(self):
        if not self.allowed(): return
        if not re.fullmatch(ROUTE+r'/[a-f0-9]{32}',self.path): return self.reply(404,error('expired'))
        result=self.server.jobs.get(self.path.rsplit('/',1)[-1],monotonic())
        self.reply(200 if result else 404,result or error('expired'))

    def do_POST(self):
        if not self.allowed(): return
        if self.path!=ROUTE: return self.reply(404,error('expired'))
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 1<=length<=512 or self.headers.get_content_type()!='application/json': raise ValueError
            ip=str(ipaddress.ip_address(self.headers.get('X-DesignEase-Client','')))
            data=json.loads(self.rfile.read(length))
            if not isinstance(data,dict) or set(data)!={'address'}: raise ValueError
            addr=normalize_address(data['address'])
        except (ValueError,OSError): return self.reply(400,error('invalid'))
        token,start=self.server.jobs.admit(ip,addr,monotonic())
        if not token: return self.reply(429 if start=='rate' else 503,error(start))
        if start:
            def run():
                try: work(self.server.jobs,token,addr)
                except Exception: self.server.jobs.finish(token,error('offline'),monotonic())
            self.server.executor.submit(run)
        self.reply(202,{'lookup':token})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=3345)
    parser.add_argument('--lookup')
    args=parser.parse_args()
    if args.lookup:
        try: result=build(normalize_address(args.lookup),lambda stage: print(stage,flush=True))
        except Unavailable as exc: result=error(exc.code)
        except Exception: result=error('offline')
        print(json.dumps(result,separators=(',',':'),allow_nan=False),flush=True)
    else:
        with HTTPServer(('127.0.0.1',args.port),Handler) as server, ThreadPoolExecutor(max_workers=1) as pool:
            server.jobs=Jobs(); server.executor=pool
            server.serve_forever()
