"""Capture the real render upload, without mutating the Unreal level."""
import json
import struct
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP


def check(glb):
    doc = json.loads(glb[20:20+struct.unpack_from('<I',glb,12)[0]])
    anchors = [n for n in doc['nodes'] if n.get('extras',{}).get('renderTree')]
    assert len(anchors) == 5, 'Expected five source tree anchors'
    assert all(any(doc['nodes'][c]['name']=='Textured broadleaf canopy' for c in n['children']) for n in anchors), 'Proxy trees exported'
    assert any(m.get('alphaMode')=='MASK' and 'leaves' in m.get('name','') for m in doc['materials']), 'No leaf cutout'
    panes = [m for m in doc['materials'] if m.get('alphaMode')=='BLEND' and (m['name'].startswith('Glazing') or m['name']=='Clear entry leaf')]
    assert panes and all(m['pbrMetallicRoughness']['baseColorFactor'][3] <= .12 for m in panes), 'Window tint obscures the view'
    oak = [m for m in doc['materials'] if m.get('extras',{}).get('renderFinish')=='white_oak_veneer']
    assert oak and all('normalTexture' in m and 'metallicRoughnessTexture' in m['pbrMetallicRoughness'] for m in oak), 'No photographed oak PBR'
    def node_finish(name):
        nodes = [n for n in doc['nodes'] if n.get('name') == name and 'mesh' in n]
        assert nodes, name
        return [doc['materials'][p['material']].get('extras',{}).get('renderFinish')
                for n in nodes for p in doc['meshes'][n['mesh']]['primitives']]
    perimeter = [n for n in doc['nodes'] if 'mesh' in n and n.get('extras', {}).get('renderFinishEvidence')]
    assert perimeter, 'Corroborated kitchen finishes did not reach the export'
    for n in perimeter:
        for prim in doc['meshes'][n['mesh']]['primitives']:
            mat = doc['materials'][prim['material']]
            assert mat.get('extras', {}).get('renderFinish') == 'paint-white', n.get('name')
            pbr = mat['pbrMetallicRoughness']
            assert 'baseColorTexture' not in pbr and min(pbr['baseColorFactor'][:3]) > .7, n.get('name')
    assert set(node_finish('Worktop around sink')) == {'white_island'}, 'Island worktop not white veined stone'
    assert set(node_finish('Island waterfall end')) == {'white_island'}, 'Waterfall has a different finish'
    assert set(node_finish('Diamond tile backsplash cooking wall')) == {'diamond_ceramic'}
    for name in ('Range hood canopy', 'Range hood chimney', 'Floating kitchen shelf 1', 'Floating kitchen shelf 2'):
        node_finish(name)
    assert len({tuple(n['extras']['lightingPhotos']) for n in doc['nodes']
                if n.get('extras', {}).get('bakeRoomLumens') and n['extras'].get('lightingPhotos')}) == 6
    assert set(node_finish('Bouldin Avenue')) == {'asphalt_track'}, 'Street retained flat preview material'
    assert set(node_finish('Neighbor lawn')) == {'grass_medium_01'}, 'Lawn retained flat preview material'
    assert set(node_finish('Front curb')) == {'concrete_floor_02'}, 'Curb retained flat preview material'
    curb = next(n for n in doc['nodes'] if n.get('name') == 'Front curb')
    assert doc['accessors'][doc['meshes'][curb['mesh']]['primitives'][0]['attributes']['POSITION']]['count'] > 24, 'Curb top is still a knife edge'
    assert all(n.get('extras', {}).get('renderLamp', 0) > 0 for n in doc['nodes'] if n.get('name') == 'Warm diffuser')
    assert sum(n.get('extras', {}).get('renderLamp', 0) > 0 for n in doc['nodes']) >= 2, 'Missing kitchen light emitters'
    for name in ('Ceramic bath shell', 'Stainless sink basin', 'Rain shower head', 'Gooseneck spout'):
        assert node_finish(name), f'Missing {name}'
    assert all('uri' not in im for im in doc['images']), 'Missing embedded asset'


def capture(out):
    with sync_playwright() as p, serve(APP) as url:
        browser=p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        _, page, errors = open_editor(browser,url)
        page.locator('[data-tab=files]').click()
        def save(route):
            sys.path.insert(0,str(APP.parent/'pipeline'))
            from render_service import parse_snapshot
            request=route.request
            design, camera, glb, quality = parse_snapshot(request.post_data_buffer,request.headers['content-type'])
            out.mkdir(parents=True,exist_ok=True)
            (out/'design.glb').write_bytes(glb)
            (out/'design.json').write_text(json.dumps(design))
            route.fulfill(status=503)
        page.route('**/house3d-api/render',save)
        page.locator('#render-baked').click()
        page.locator('#render-password').fill('local-fixture-only')
        with page.expect_response(lambda r:r.url.endswith('/house3d-api/render'),timeout=90000):
            page.locator('#render-auth button').click()
        assert not errors, errors
        check((out/'design.glb').read_bytes())
        print('PASS render upload: five textured trees, leaf cutout, embedded material maps')


if __name__=='__main__':
    capture(Path(sys.argv[1]))
