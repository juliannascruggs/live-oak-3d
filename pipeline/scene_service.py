#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pillow", "shapely", "pymupdf", "playwright==1.66.0", "curl-cffi", "numpy"]
# ///
"""Serve the studio and its address jobs on loopback, with no cross-origin writes."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import sys
from threading import Lock, Thread
from urllib.parse import urlsplit

from city_plans import address, write_json
from scene_pipeline import ROOT, run_topo, run_site_plan, run_placement, run_photo_finishes
from scene_bundle import editor_bundle

STAGES = ('LiDAR topography', 'Permit site plan', 'Floor plans and elevations',
          'Placement on lot', 'Photo finishes', 'Photo camera matching')
ID = r'[a-z0-9]+(?:-[a-z0-9]+)*'


class Jobs:
    def __init__(self, directory, photo_root=None):
        self.directory = directory
        self.photo_root = photo_root
        self.lock = Lock()
        self.active = None

    def status(self, key):
        try:
            result = json.loads((self.directory/key/'job.json').read_text())
        except (OSError, ValueError):
            return None
        if result['state']=='running' and self.active!=key:
            return {**result, 'state':'failed', 'message':'Build interrupted. Submit the address again to retry.'}
        return result

    def start(self, value):
        if not isinstance(value, str) or not 3 <= len(value.strip()) <= 150:
            raise ValueError('Enter an Austin street number and name.')
        normalized = address(value)
        key = re.sub(r'[^a-z0-9]+', '-', normalized.lower()).strip('-')
        with self.lock:
            job = self.status(key)
            if job and job['state'] in ('running','ready'):
                return job
            if self.active:
                raise RuntimeError('One scene is already building. Try again when it finishes.')
            directory = self.directory/key
            directory.mkdir(parents=True, exist_ok=True)
            job = dict(id=key, address=normalized.title()+', Austin, TX', state='running',
                       stages=[dict(label=name,status='Waiting' if i<3 else 'Not available yet') for i,name in enumerate(STAGES)])
            self.active = key
            try:
                write_json(directory/'job.json',job)
                Thread(target=self.build,args=(directory,job),daemon=True).start()
            except Exception:
                self.active=None
                raise
            return {'id':key}

    def build(self, directory, job):
        def stage(i, text):
            job['stages'][i]['status'] = text
            write_json(directory/'job.json',job)
        def run(script, args, timeout):
            with (directory/f'{script}.log').open('w') as log:
                try:
                    subprocess.run([sys.executable,str(ROOT/'pipeline'/f'{script}.py'),*args],
                                   stdout=log,stderr=subprocess.STDOUT,timeout=timeout, check=False)
                except subprocess.TimeoutExpired:
                    log.write('\nStage timed out.\n')
        try:
            stage(0,'Finding parcel and terrain')
            topo=run_topo(job['address'],root=self.directory)
            terrain=topo['status']=='ready'
            stage(0,'LiDAR terrain retrieved' if terrain else 'Terrain not verified')
            city=directory/'city';stage(1,'Looking for permit drawings');stage(2,'Looking for permit drawings')
            site=run_site_plan(job['address'],root=self.directory) if terrain else {}
            if not terrain:
                run('city_plans',[job['address'],'--out',str(city),'--refresh'],720)
            report=json.loads((city/'report.json').read_text()) if (city/'report.json').is_file() else {}
            counts=report.get('counts',{})
            stage(1, 'City building outline matched; permit site not verified'
                  if site.get('placement_route')=='city_building_outline' else
                  'Permit site registered to parcel' if site.get('status')=='ready' else 'Site not verified on parcel')
            parsed=report.get('parser',{}).get('status')=='provisional'
            stage(2,('Permit preview built'+(' with elevation sheets' if counts.get('elevations') else '; no elevation sheets confirmed')) if parsed else 'No editable plan could be verified')
            stage(3,'Checking permit placement')
            placement=run_placement(job['address'],root=self.directory) if site.get('status')=='ready' else {}
            aligned=editor_bundle(topo,site,placement)
            stage(3,aligned['site']['placement']['label'] if aligned else 'Not placed — site alignment not verified')
            if aligned:
                stage(2,'Permit floor plans built')
            elif not parsed:
                job.update(state='failed',message=placement.get('reason') or 'No editable permit model was generated for this address. No scene was added.')
                return
            else:
                house=json.loads((city/'house.json').read_text());house['name']=job['address']
            for name,data in (aligned or dict(house=house,facades={},site={})).items():
                write_json(directory/f'{name}.json',data)
            photo_dir=self.photo_root/job['id'] if self.photo_root else None
            photos=sorted(p for p in photo_dir.iterdir() if p.is_file() and p.suffix.lower() in {'.jpg','.jpeg','.png','.webp'}) if photo_dir and photo_dir.is_dir() else []
            stage(4,'Reading supplied photos' if photos else 'No supplied photos')
            finish=run_photo_finishes(job['address'],photos,root=self.directory)
            if photos:
                stage(4,f"{finish['applied']} finish matches" if finish['status']=='ready' else 'Photo review incomplete')
            write_json(directory/'sources.json',dict(address=job['address'],permit=report.get('selected'),sheets=counts,
                       terrain='Attached to placed model' if aligned else 'Retrieved, not registered' if terrain else 'Unverified'))
            message=('Model and lot saved. Check the placement status for limitations.' if aligned else
                     'Permit model saved without lot placement; the site could not be verified.')
            job.update(state='ready',message=message)
        except Exception as error:
            print(f'Scene {job["id"]}: {error}',file=sys.stderr)
            job.update(state='failed',message='Could not finish building this scene. No scene was added.')
        finally:
            try:
                write_json(directory/'job.json',job)
            finally:
                with self.lock:
                    self.active=None


def handler_for(jobs, app_root):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,directory=app_root,**kwargs)

        def respond(self, code, data):
            body=json.dumps(data).encode()
            self.send_response(code);self.send_header('Content-Type','application/json')
            self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)

        def local(self):
            return self.headers.get('Host','').split(':',1)[0] in ('127.0.0.1','localhost')

        def do_POST(self):
            host=self.headers.get('Host','')
            if not self.local() or self.headers.get('Origin')!=f'http://{host}':
                return self.respond(403,{'error':'Open the local studio to start a scene.'})
            if urlsplit(self.path).path!='/api/scene':
                return self.respond(404,{'error':'Unknown studio action.'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=1024 or self.headers.get_content_type()!='application/json':
                    raise ValueError('Enter an Austin street number and name.')
                request=json.loads(self.rfile.read(length));value=request.get('address') if isinstance(request,dict) else None
                return self.respond(202,{'id':jobs.start(value)['id']})
            except (ValueError,TypeError):
                return self.respond(400,{'error':'Enter an Austin street number and name.'})
            except RuntimeError as error:
                return self.respond(409,{'error':str(error)})

        def do_GET(self):
            if not self.local():
                return self.respond(403,{'error':'Local studio only.'})
            path=urlsplit(self.path).path
            if not path.startswith('/api/'):
                return super().do_GET()
            match=re.fullmatch(rf'/api/scene/({ID})(?:/(house|site|facades|finishes)\.json)?',path)
            if match and (job:=jobs.status(match[1])):
                if not match[2]:
                    return self.respond(200,job)
                if job['state']=='ready':
                    file=jobs.directory/match[1]/f'{match[2]}.json'
                    if file.is_file():
                        return self.respond(200,json.loads(file.read_text()))
            return self.respond(404,{'error':'This scene is unavailable.'})
    return Handler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--jobs',type=Path,default=ROOT/'build/scene-library')
    p.add_argument('--photo-root',type=Path,help='Authorized local galleries in subdirectories named by exact scene ID')
    args=p.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',args.port),handler_for(Jobs(args.jobs,args.photo_root),ROOT/'app')) as server:
        print(f'Studio running on http://127.0.0.1:{server.server_port}/',flush=True)
        server.serve_forever()


if __name__=='__main__':
    main()
