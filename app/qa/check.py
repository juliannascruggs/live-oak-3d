"""Run from the project root: uv run --with playwright python app/qa/check.py."""
import functools
import json
import math
import os
import re
import struct
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
from plan_checks import check_plan

check_plan()

QA = Path(__file__).resolve().parent

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=QA.parent)) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        def local_three(route):
            base = Path(os.environ.get('QA_THREE', QA.parents[1] / 'build/node_modules/three'))
            if base.is_dir():
                route.fulfill(path=base / route.request.url.split('@0.169.0/', 1)[1], content_type='text/javascript')
            else:
                route.continue_()
        page = browser.new_page(viewport={'width': 1440, 'height': 960}, accept_downloads=True)
        page.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', local_three)
        errors = []
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('requestfailed', lambda r: print('Request failed:', r.url, r.failure, flush=True))
        page.set_default_timeout(12000)
        url = f'http://127.0.0.1:{server.server_port}/index.html'
        response = page.goto(url+'?qa')
        assert response.status == 200, f'Static editor missing (HTTP {response.status})'
        page.locator('[data-ready="true"]').wait_for()
        print('PASS load — HTTP 200, 1 initialized viewport', flush=True)
        def click(text):
            page.get_by_role('button', name=text, exact=True).click()
        def shot(name):
            if not os.environ.get('QA_NO_WRITE'):
                page.screenshot(path=QA / f'{name}.png', animations='disabled')
        def state():
            return page.evaluate('window.designView()')
        envelope = page.evaluate("import('./qa/envelope.js').then(m => m.check())")
        interior = page.evaluate("import('./qa/interior_checks.js').then(m => m.check())")
        # Compare the cold default editor, including its world transforms, to
        # raw DXF. The local-only flag exposes instrumentation, not a new model.
        from plan_overlay import run as run_overlay, overlay_checks
        overlay_page = browser.new_page()
        overlay_page.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', local_three)
        overlay_page.goto(url+'?qa')
        overlay_page.locator('[data-ready="true"]').wait_for()
        from scene_regressions import check as check_scene_regressions
        regressions = check_scene_regressions(overlay_page)
        for name, result in regressions.items():
            print(f'Geometry {name}: {json.dumps(result)}', flush=True)
        geometry_failures = [name for name, result in regressions.items() if not result['pass']]
        if geometry_failures:
            raise SystemExit(f'FAIL geometry regressions: {geometry_failures}')
        projection_blocker = None
        if '--release' in sys.argv:
            import subprocess
            projection = subprocess.run(['uv', 'run', '-q', '--script', str(QA/'projection_check.py')],
                                        capture_output=True, text=True, timeout=180)
            if projection.returncode:
                projection_blocker = 'FAIL R43 exterior registration/openings; see build/proj/report.json'
                print(projection_blocker, flush=True)
        from opening_inventory import check as check_photo_openings
        openings = check_photo_openings(overlay_page)
        from opening_widths import check as check_widths
        from plan_overlay import Source, CAPTURE
        plan_text = (QA.parent/'plan-data.js').read_text().split('export default ',1)[1]
        width_rows = overlay_page.evaluate(CAPTURE, {'bounds':[-10,-32,79,13], 'width':640, 'height':400})['rows']
        from fixture_scene import check as check_fixtures
        clearance = check_fixtures(width_rows)
        print(f'R68 rendered interior object clearance: {clearance}', flush=True)
        assert clearance['pass'], clearance
        photo_details = overlay_page.evaluate("import('./qa/photo_details.js').then(m => m.check(qaScene.children.find(o=>o.userData.sourceUnits==='feet')))")
        from permit_opening_evidence import load as load_permit_evidence
        permit_openings = load_permit_evidence(QA.parent, QA.parents[1]/'build/crosscheck/report.json')
        widths = check_widths(Source(), width_rows, json.loads(plan_text.strip().rstrip(';')), openings,
                              {'PHOTO-1-5-1':photo_details['cornerSlit']}, permit=permit_openings)
        print(f'R40 opening widths: {json.dumps(widths)}', flush=True)
        assert widths['pass_'], widths
        for key, result in openings.items():
            print(f'R38 {key}: {result}', flush=True)
        assert not any(r['status']=='FAIL' for r in openings.values()), openings
        owner_exterior = overlay_page.evaluate("import('./qa/owner_exterior.js').then(m => m.check(qaScene.children.find(o=>o.userData.sourceUnits==='feet')))")
        photo_facades = overlay_page.evaluate("import('./qa/photo_facades.js').then(m => m.check(qaScene.children.find(o=>o.userData.sourceUnits==='feet')))")
        for key, result in photo_facades.items():
            print(f'{key}: {result}', flush=True)
        assert all(r['pass'] for r in photo_facades.values()), photo_facades
        verified_permit_slits = [r['id'] for w in widths['walls'].values() for r in w['installed']
                                 if r['source'] == 'Permit plan']
        if verified_permit_slits:
            photo_details = overlay_page.evaluate(
                "ids => import('./qa/photo_details.js').then(m => m.check(qaScene.children.find(o=>o.userData.sourceUnits==='feet'), ids))",
                verified_permit_slits)
        for key, result in photo_details.items():
            print(f'{key}: {result}', flush=True)
        assert all(r['pass'] for r in photo_details.values()), photo_details
        if '--release' in sys.argv:
            from photo_views import VIEWS, capture
            overlay_page.set_viewport_size({'width': 1440, 'height': 960})
            for n, (_, eye, target, fov) in enumerate(VIEWS, 1):
                image = Image.open(BytesIO(capture(overlay_page, eye, target, fov))).convert('L')
                lo, hi = image.getextrema()
                assert min(image.size) >= 600 and hi-lo > 40, f'Blank or undersized owner-photo view {n}'
            print('PASS rendered owner-photo viewpoints — 4/4', flush=True)
        ground = overlay_page.evaluate("import('./qa/ground_contact.js').then(m => m.check(qaScene.children.find(o=>o.userData.sourceUnits==='feet')))")
        print('Ground contact:', {k:v for k,v in ground.items() if k!='facades'}, flush=True)
        assert ground['pass'], ground
        report, source, rows = run_overlay(overlay_page, save=not os.environ.get('QA_NO_WRITE'), with_rows=True)
        overlay = overlay_checks(report)
        from elevation_checks import check as check_elevation
        elevation = check_elevation(rows)
        from opening_plan_checks import check as check_opening_plan
        opening_plan = check_opening_plan(source, rows, widths)
        print('Mapped plan openings:', opening_plan, flush=True)
        for key, result in elevation.items():
            print(f'{key}: {result}', flush=True)
        from owner_interior import check as check_owner_interior
        owner_interior = check_owner_interior(source, rows, overlay)
        for key, result in {**owner_exterior, **owner_interior}.items():
            print(f'{key}: {result}', flush=True)
        overlay_page.close()
        for key, result in overlay.items():
            print(f'{key}: {result}', flush=True)
        assert all(r['pass'] for r in overlay.values()), overlay
        for rule, result in interior.items():
            print(f'{rule}: {result}', flush=True)
        assert all(r['pass'] for r in interior.values()), interior
        selected = None if '--release' in sys.argv else os.environ.get('QA_ENVELOPE')
        for key, result in envelope.items():
            print(f'{key}: {result}', flush=True)
            if not selected or key == selected:
                assert result['pass'], (key, result)
        if selected:
            raise SystemExit(0)
        initial_objects = len(state()['objects'])
        shot('overview-orbit')
        click('Walk around')
        assert math.isclose(state()['eyeHeight'], 5.5, abs_tol=1e-8)
        start = state()['camera']
        page.keyboard.down('w')
        page.wait_for_function('(x) => Math.hypot(...designView().camera.map((v,i) => v-x[i])) > .15', arg=start)
        page.keyboard.up('w')
        print('PASS walk — 5.5 ft eye height; W moved camera >0.15 ft', flush=True)
        shot('interior-walk')
        click('Orbit')
        click('Materials')
        page.locator('#finish').select_option('terrazzo')
        click('Apply material')
        page.wait_for_function("designView().finishes.floors.key === 'terrazzo'")
        assert state()['floorTexture'] == [12, 24]
        print('PASS material — terrazzo, 12 × 24 in tile', flush=True)
        click('Add')
        click('Add object')
        assert len([o for o in state()['objects'] if o['type'] == 'cabinet']) == 1
        print('PASS cabinet — 1 cabinet added', flush=True)
        click('Roof deck')
        click('Add flat deck')
        y = state()['deckCornersY']
        assert len(y) >= 4 and max(y) - min(y) < 1e-5
        assert state()['deckHeight'] == 12 and state()['railHeight'] == 42
        print('PASS deck — 12 in lift, 42 in rail, 0 in corner rise', flush=True)
        shot('roof-deck')
        click('Ground only')
        click('Measure')
        click('Front wall view')
        for name in ('Front wall west corner', 'Front wall east corner'):
            page.get_by_role('button', name=name, exact=True).click()
        raw = page.locator('#measure-result').inner_text()
        ft, inch = map(int, re.search(r'(\d+)′\s*(\d+)″', raw).groups())
        error = abs(ft * 12 + inch - 717)
        assert error <= 6, (raw, error)
        print(f'PASS measure — {raw}; {error} in error (limit 6 in)', flush=True)
        click('Measure')
        click('Files')
        with page.expect_download() as event:
            click('Download model (.glb)')
        payload = Path(event.value.path()).read_bytes()
        magic, version, size, chunk, tag = struct.unpack_from('<4sIII4s', payload)
        assert (magic, version, size, tag) == (b'glTF', 2, len(payload), b'JSON')
        model = json.loads(payload[20:20+chunk])
        assert model.get('meshes') and any(n.get('name') == 'Roof deck' for n in model['nodes'])
        if not os.environ.get('QA_NO_WRITE'):
            (QA / 'design-test.glb').write_bytes(payload)
        print(f'PASS GLB — {len(payload):,} bytes; {len(model["meshes"])} meshes; deck included from ground-only view', flush=True)
        roof_node = next(n for n in model['nodes'] if n.get('name') == 'Drainage roof')
        roof_mesh = model['meshes'][roof_node['mesh']]['primitives'][0]
        roof_bounds = model['accessors'][roof_mesh['attributes']['POSITION']]
        assert roof_bounds['max'][1] - roof_bounds['min'][1] > .9, roof_bounds
        click('Save here')
        click('Load saved design')
        page.wait_for_function("document.querySelector('#status').textContent === 'Design loaded.'")
        with page.expect_download() as event:
            click('Download design (.json)')
        backup = Path(event.value.path()).read_bytes()
        assert len(json.loads(backup)['objects']) == initial_objects + 2
        click('Yard')
        for label in ('Add a tree', 'Add a plant', 'Add fence run'):
            click(label)
        assert len(state()['objects']) == initial_objects + 5
        click('Rotate 90°')
        assert state()['objects'][-1]['turn'] == 1
        page.locator('#objects').get_by_role('button', name='Delete', exact=True).click()
        assert len(state()['objects']) == initial_objects + 4
        click('Roof deck')
        for label in ('Exterior stair', 'Outdoor kitchen', 'Hot tub'):
            click(label)
        assert [o['type'] for o in state()['objects'][-3:]] == ['extstairs', 'outdoor', 'tub']
        click('Files')
        with page.expect_file_chooser() as chooser:
            click('Import design (.json)')
        chooser.value.set_files({'name': 'design.json', 'mimeType': 'application/json', 'buffer': backup})
        page.wait_for_function('n => designView().objects.length === n', arg=initial_objects + 2)
        print('PASS extras — save/load and JSON import; 3 yard objects, rotate/delete; 3 deck accessories; sloped roof mesh', flush=True)
        assert not errors, errors
        print('PASS console — 0 console errors, 0 uncaught page errors', flush=True)
        touch = browser.new_context(**p.devices['iPad (gen 7)'])
        ipad = touch.new_page()
        ipad.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', local_three)
        ipad.goto(url)
        ipad.locator('[data-ready="true"]').wait_for()
        ipad.get_by_role('button', name='Walk around', exact=True).tap()
        pad = ipad.locator('#joystick')
        start = ipad.evaluate('designView().camera')
        b = pad.bounding_box()
        cdp = touch.new_cdp_session(ipad)
        cdp.send('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[{'x':b['x']+b['width']/2,'y':b['y']+15}]})
        ipad.wait_for_function('(x) => Math.hypot(...designView().camera.map((v,i) => v-x[i])) > .15', arg=start)
        cdp.send('Input.dispatchTouchEvent', {'type':'touchEnd','touchPoints':[]})
        assert ipad.evaluate('document.documentElement.scrollWidth === innerWidth')
        assert not errors, errors
        print('PASS iPad emulation — touch joystick moved camera >0.15 ft; 0 horizontal overflow', flush=True)
        if not os.environ.get('QA_NO_WRITE'):
            photo = browser.new_page(viewport={'width': 1440, 'height': 960})
            photo.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
            photo.on('pageerror', lambda e: errors.append(str(e)))
            photo.goto(url+'?qa')
            photo.locator('[data-ready="true"]').wait_for()
            for name, eye, target, fov in [
                ('001-img4-bouldin', [60,5.6,79], [59,5.5,0], 37),
                ('004-img1-live-oak-corner', [-64,4.3,38], [18,6.8,-7], 34),
                ('038-img39-courtyard', [-21.5,3.8,.5], [5,8.5,-10.2], 59),
            ]:
                photo.evaluate('([eye,target,fov]) => qaExteriorView(eye,target,fov)', [eye,target,fov])
                photo.locator('#viewport canvas').screenshot(path=QA/f'{name}.png', animations='disabled')
            print('PASS captures — 3 listing-photo viewpoints', flush=True)
        assert not errors, errors
        browser.close()

    # R21 applies to the rendered editor, not the legacy pipeline's substitute
    # meshes. Missing or manual-only evidence is not a publication pass.
    if '--release' in sys.argv:
        from release_checks import check_owner_corrections
        blockers = [f'FAIL mapped apertures against FPG: {opening_plan}'] if not opening_plan['pass'] else []
        if projection_blocker:
            blockers.append(projection_blocker)
        try:
            from photo_crosscheck import witnessed_item
            furniture_photo = witnessed_item(QA.parent, QA.parents[1]/'build/crosscheck/report.json', 'O22')
            check_owner_corrections({**envelope, **interior, **overlay, **owner_exterior, **owner_interior,
                                     'primaryFurniturePhoto': {'pass': furniture_photo},
                                     'gradedRoute': regressions['approach']})
        except SystemExit as exc:
            blockers.append(str(exc))
        if owner_exterior.get('flushUpperStucco', {}).get('pass') is not True:
            blockers.append('FAIL roof edge: unsupported projection on the upper white stucco')
        if failed := [key for key, result in elevation.items() if result.get('pass') is not True]:
            blockers.append(f'FAIL R23 permit elevation checks: {failed}')
        if partial := [key for key, row in openings.items() if row['status'] not in ('PASS', 'PLAN_ONLY')]:
            blockers.append(f'FAIL R38 incomplete exterior coverage: {partial}')
        if blockers:
            raise SystemExit('\n'.join(blockers))
