# /// script
# dependencies = ["pillow", "playwright", "opencv-python-headless", "scipy"]
# ///
"""R43: project the measured plan and installed scene, then audit held-out jambs.

uv run --with pillow --with playwright --with opencv-python-headless --with scipy \
    python app/qa/projection_check.py
"""
import functools
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'pipeline/cameras/liveoak-controls.json'

SCENE = '''() => {
 const root=qaScene.children.find(o=>o.userData.sourceUnits==='feet'), rows={};
 root.updateMatrixWorld(true);
 root.traverseVisible(o=>{
   if (!o.isMesh || o.name!=='Glazing' || !/^Facade \\d+$/.test(o.parent.parent?.name ?? '')) return;
   const {openingId}=o.parent.userData, {width,height,depth}=o.geometry.parameters;
   rows[openingId]=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,y])=>
     o.localToWorld(o.position.clone().set(x*width/2,y*height/2,depth/2)).toArray());
 });
 return rows;
}'''


def audit(scene, output=None, registration_report=None):
    import numpy as np
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(ROOT/'pipeline'))
    from camera_solve import solve_camera, solve_projective, compare_jambs, exif_intrinsics
    from measure_landmarks import measure
    from floor_registration import summarize
    from registration_audit import audit_registration
    import cv2

    seeds = json.loads(DATA.with_name('liveoak-landmarks.json').read_text())
    registration = {}
    metadata = {}
    from photo_facts import load_plan

    data = json.loads(DATA.read_text())
    photos = json.loads((ROOT/'pipeline/photo_index.json').read_text())
    plan_data = load_plan(ROOT/'app/plan-data.js')
    floors = plan_data['floors']
    plan = {}
    for floor, layer in enumerate(floors):
        for wall, openings in layer['openings'].items():
            outline = layer['outline']; a = outline[int(wall)]; b = outline[(int(wall)+1)%len(outline)]
            start = np.array([a[0],0,a[1]]); end = np.array([b[0],0,b[1]])
            unit = (end-start)/np.linalg.norm(end-start)
            for o in openings:
                span = np.array([o['startIn'],o['startIn']+o['widthIn']])/12
                low, high = (floor*142+o['sillIn'])/12, (floor*142+o['headIn'])/12
                polygon = [start+unit*s+[0,y,0] for s,y in ((span[0],low),(span[1],low),(span[1],high),(span[0],high))]
                plan[o['id']] = (start,end,unit,span,polygon)
    if output:
        output.mkdir(parents=True, exist_ok=True)
    report = {}
    for p in photos:
        if p['type'] != 'exterior':
            continue
        key = p['id']; path = ROOT / p['file']; spec = data.get(key)
        source_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if source_hash == p['sha256']:
            with Image.open(path) as im:
                tags = im.getexif()
                metadata[key] = {**exif_intrinsics(im.size, tags, tags.get_ifd(34665), im.info.get('xmp')),
                                 'sha256': source_hash, 'size_px': list(im.size)}
        if spec and spec.get('not_applicable') and not p['mapped_features'] and p['sha256'] == spec.get('sha256') == source_hash:
            report[key] = {'status':'NOT_APPLICABLE','reason':spec['not_applicable']}
            continue
        if not spec:
            report[key] = {'status':'UNVERIFIED','reason':'no registered camera controls'}
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != p['sha256'] or p['sha256'] != spec.get('sha256'):
            report[key] = {'status':'UNVERIFIED','reason':'camera controls belong to different source bytes'}
            continue
        if 'resized_from' in spec:
            parent = spec['resized_from']
            report[key] = {'status':'UNVERIFIED','reason':f'Resized copy of {parent}; not independent camera evidence'}
            continue
        with Image.open(path) as im:
            image = im.convert('RGB')
        draw = ImageDraw.Draw(image)
        if key not in seeds:
            report[key] = {'status':'UNVERIFIED','reason':'no native-image landmark measurement spec'}
            continue
        angles = seeds[key]['angles']
        gray = cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY)
        controls = []
        misses = []
        for i, (c, directions) in enumerate(zip(spec['controls'],angles,strict=True)):
            try:
                measured = measure(gray,c['pixel'],directions,12)
            except ValueError as exc:
                misses.append({'id':c['id'],'seed':c['pixel'],'reason':str(exc),'holdout':c.get('holdout',False)})
                continue
            controls.append({**c, **measured, 'index':i, 'seed':c['pixel']})
            for segment in measured['segments']:
                draw.line([tuple(p) for p in segment],fill='#16ffff',width=2)
            x,y = measured['pixel']
            draw.ellipse((x-3,y-3,x+3,y+3),outline='yellow',width=2)
        exif = metadata[key]
        edited = spec.get('edited_export', False) or exif['edited']
        matrix = None if edited else exif['matrix']
        registration[key] = audit_registration(key,controls,seeds[key]['ground'],image.size,
                                               edited, matrix=matrix,
                                               missing_holdout=any(c['holdout'] for c in misses))
        evidence = {'sha256':spec['sha256'], 'exif':exif, 'landmarks':controls,'missing_landmarks':misses,
                    'ground_registration':registration[key]}
        if output:
            image.save(output/f'{key}-landmarks.jpg',quality=95)
        fitting = [i for i,c in enumerate(controls) if not c.get('holdout')]
        rows = [(controls[i]['world'],controls[i]['pixel']) for i in fitting]
        mode = 'projective' if edited else 'exif-fixed' if matrix is not None else 'pinhole'
        diagnostic = False
        try:
            try:
                solver = solve_projective if mode == 'projective' else solve_camera
                camera = solver(*zip(*rows), image.size, spec.get('threshold_px',5),
                                **({'matrix': matrix} if not edited else {}))
            except ValueError:
                if mode != 'projective':
                    raise
                camera = solve_camera(*zip(*rows), image.size, spec.get('threshold_px',5))
                diagnostic = True
                mode = 'pinhole diagnostic only (edited export did not calibrate)'
        except ValueError as exc:
            report[key] = {**evidence, 'status':'UNVERIFIED','reason':str(exc)}
            continue
        fit, depths = camera.project([c['world'] for c in controls])
        residuals = np.linalg.norm(fit-np.array([c['pixel'] for c in controls]),axis=1)
        inliers = {fitting[i] for i in camera.inliers}
        holdouts = [i for i,c in enumerate(controls) if c.get('holdout')]
        validated = (bool(holdouts) and max(residuals[holdouts]) <= 5 and min(depths)>0
                     and not diagnostic and not any(c['holdout'] for c in misses))
        entry = report[key] = {**evidence,'status':'UNVERIFIED','camera_model':mode,'rms_px':camera.rms_px, 'eye_ft':camera.eye.tolist(),
            'rotation':camera.rotation.tolist(), 'translation_ft':camera.translation.tolist(), 'intrinsics':camera.matrix.tolist(),
            'validated':bool(validated), 'size_px':list(image.size), 'controls':[
                {'id':c['id'],'role':'holdout' if i in holdouts else 'inlier' if i in inliers else 'rejected',
                 'error_px':round(float(residuals[i]),2)} for i,c in enumerate(controls)], 'openings':{}}
        for i,c in enumerate(controls):
            x,y = c['pixel']; color = '#7fff00' if i in inliers else '#ff4444'
            draw.ellipse((x-5,y-5,x+5,y+5),outline=color,width=2); draw.line([(x,y),tuple(fit[i])],fill=color,width=2)
        for layer,color in (({k:v[-1] for k,v in plan.items()},'#00dcff'),(scene,'#ffbe36')):
            for polygon in layer.values():
                pixels, depths = camera.project(polygon)
                if np.min(depths) <= 0 or np.any(np.abs(pixels)>1e6):
                    continue  # no projection across the camera plane
                draw.line([tuple(point) for point in [*pixels,pixels[0]]], fill=color, width=2)
        for oid, obs in spec['observations'].items():
            start,end,unit,span,_ = plan[oid]
            if oid not in scene:
                entry['openings'][oid] = {'status':'FAIL','reason':'no installed glazing for observed plan ID'}
                continue
            stations = (np.asarray(scene[oid])-start) @ unit
            pix = obs['candidate_jambs']
            try:
                result = compare_jambs(camera,pix,start,end,span,[float(min(stations)),float(max(stations))])
            except ValueError as exc:
                entry['openings'][oid]={'status':'UNVERIFIED','reason':str(exc)}
                continue
            result['status'] = ('PASS' if result['pass'] else 'FAIL') if obs['confirmed'] and validated else 'UNVERIFIED'
            entry['openings'][oid] = {**result,'note':obs['note']}
            for x,y in pix:
                draw.line((x-6,y,x+6,y),fill='white',width=2); draw.line((x,y-6,x,y+6),fill='white',width=2)
        expected = (set(p['mapped_features']) & set(plan)) | set(spec['observations'])
        entry['unmeasured_opening_ids'] = sorted(expected - entry['openings'].keys())
        if any(row['status']=='FAIL' for row in entry['openings'].values()):
            entry['status']='FAIL'
        elif expected and expected <= {oid for oid,row in entry['openings'].items() if row['status']=='PASS'}:
            entry['status']='PASS'
        if output:
            draw.rectangle((0,0,620,28),fill='#222222')
            draw.text((8,6),f'{key} {entry["status"]} | cyan: plan; gold: scene; white: candidate jambs | fit RMS {camera.rms_px:.1f} px',fill='white')
            image.save(output/f'{key}.jpg',quality=94)
    for key,row in report.items():
        parent = data.get(key,{}).get('resized_from')
        if not parent or not row.get('reason','').startswith('Resized copy'):
            continue
        expected = set(next(p for p in photos if p['id']==key)['mapped_features']) & set(plan)
        verified = {oid for oid,opening in report.get(parent,{}).get('openings',{}).items()
                    if opening['status']=='PASS'}
        if expected and expected <= verified and report[parent]['status']=='PASS':
            row['status'] = 'PASS'
    if registration_report is not None:
        # Permit evidence is not a guessed XY pair: currently only the east
        # enclosed edge provides a confirmed single-axis check (see elevation_checks).
        registration_report.update(summary=summarize(registration.values(),None), views=registration, exif=metadata,
            current_plan_shift_in=plan_data['registration']['applied']['shiftIn'],
            permit_reference={'east_enclosed_edge':{'dx_in':0,'source':'p12 east; p10/p11 FPG faces 18/664'},
                              'full_translation':None})
    return report


def main():
    from playwright.sync_api import sync_playwright
    output = ROOT/'build/proj'
    handler = functools.partial(SimpleHTTPRequestHandler,directory=ROOT/'app')
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        page = browser.new_page()
        page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
        page.locator('[data-ready=true]').wait_for()
        registration = {}
        report = audit(page.evaluate(SCENE),output,registration)
        browser.close()
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    (output/'registration.json').write_text(json.dumps(registration,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    # Permit registration is already gated by the independent scene/elevation
    # check; this command gates the exterior photo and opening evidence.
    return int(not any(row['status']=='PASS' for row in report.values()) or
               any(row['status'] not in {'PASS','NOT_APPLICABLE'} for row in report.values()))


if __name__ == '__main__':
    raise SystemExit(main())
