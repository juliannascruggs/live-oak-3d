"""Bloom studio (B1-B8) real-input journey.
uv run --with playwright --with pillow python app/qa/bloom_tool.py"""
import sys, zipfile, io, struct
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP

OUT = APP.parent / 'build/quick'

def st(page): return page.evaluate('qaBloom()')

def find(page, want):
    """Scan the canvas for a pixel hitting a floor (normal up) or a wall (horizontal normal)."""
    return page.evaluate('''want=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      for(let fy=.35;fy<=.85;fy+=.04)for(let fx=.3;fx<=.7;fx+=.04){const x=c.x+c.width*fx,y=c.y+c.height*fy,h=qaHit(x,y);
        if(!h)continue; if(want==='floor'?h.normal[1]>.9:Math.abs(h.normal[1])<.15)return [x,y,h.name,h.point];}
      return null;}''', want)

def drag(page, a, b, steps=10):
    page.mouse.move(*a); page.mouse.down(); page.mouse.move((a[0]+b[0])/2, (a[1]+b[1])/2, steps=steps); page.mouse.move(*b, steps=steps); page.mouse.up()

def wait_ideas(page, n, t=240000):
    page.wait_for_function(f'qaBloom().ideas.filter(x=>x.state==="done").length>={n}', timeout=t)

def corners_on_screen(page):
    return page.evaluate('''async()=>{const T=await import('three');const s=qaBloom(),b=s.box,m=new T.Matrix4().fromArray(s.frameMatrix);let ok=0;
      const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      for(const x of [0,b.W])for(const y of [0,b.H])for(const z of [0,b.D]){const p=new T.Vector3(x,y,z).applyMatrix4(m),q=qaProject(p.x,p.y,p.z);
        if(q[0]>=c.x&&q[0]<=c.right&&q[1]>=c.y&&q[1]<=c.bottom)ok++;}return ok;}''')

def journey(page, shots=True):
    page.locator('#ground').click()
    page.locator('[data-tab=bloom]').click()
    assert page.locator('#bl-draw').is_visible()
    page.evaluate('qaEditView([10,25,5],[18,0,-15])'); page.wait_for_timeout(300)
    # B1: draw a footprint on the floor with a real drag.
    page.locator('#bl-draw').click()
    f = page.evaluate('''()=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      for(let fy=.45;fy<=.8;fy+=.03)for(let fx=.35;fx<=.6;fx+=.03){const x=c.x+c.width*fx,y=c.y+c.height*fy,ok=(X,Y)=>{const h=qaHit(X,Y);return h&&h.normal[1]>.9&&h.name==='Floor slab'};
        if(ok(x,y)&&ok(x+c.width*.12,y+c.height*.07))return [x,y];}return null;}'''); assert f, 'no floor in view'
    c = page.locator('#viewport canvas').bounding_box()
    b = (f[0] + c['width'] * .12, f[1] + c['height'] * .07)
    drag(page, (f[0], f[1]), b); page.wait_for_timeout(300)
    s = st(page); assert s['step'] == 'ready', s['step']; bx = s['box']
    print('B1 floor box W/D ft', round(bx['W'], 2), round(bx['D'], 2), 'auto H', round(bx['H'], 2)); assert bx['floorDrawn'] and bx['W'] > 1 and bx['D'] > .9
    # B2: purple outline + tint only on faces touching the house.
    touch = s['box']['touch']; print('B2 tinted faces', touch); assert 'bottom' in touch, touch
    assert page.locator('#bl-go').is_visible() and page.evaluate('!qaBloomPiece()')
    # Height handle: drag the purple dot up.
    hp = page.evaluate('p=>qaProject(...p)', s['handle']); before = bx['H']
    top = page.evaluate('''()=>{const s=qaBloom(),[x,y,z]=s.handle;return qaProject(x,y+3,z);}''')
    drag(page, hp, top, 8); page.wait_for_timeout(200)
    after = st(page)['box']['H']; print('B1 height', round(before, 2), '->', round(after, 2)); assert after > before + 1, (before, after)
    if shots: page.screenshot(path=OUT / 'bloom-1-box.png')
    # B3: Bloom it frames the whole box.
    page.locator('#bl-go').click(); page.wait_for_timeout(400)
    seen = corners_on_screen(page); print('B3 corners in view', seen, '/ 8'); assert seen == 8, seen
    # B4: fuzzy preview first, then sequential thumbnails.
    early = st(page); fuzzy = page.evaluate("()=>!!document.querySelector('.bl-fuzz')")
    print('B4 at start', [x['state'] for x in early['ideas']], 'fuzzy thumb', fuzzy); assert fuzzy
    wait_ideas(page, 1); s1 = st(page); print('B4 first done; states', [x['state'] for x in s1['ideas']])
    wait_ideas(page, 3); s3 = st(page); print('B4 ideas', [x['state'] for x in s3['ideas']], 'styles', [x['s']['style'] for x in s3['ideas']])
    assert len({x['s']['style'] for x in s3['ideas'][:3]}) == 3, 'styles should rotate'
    assert page.locator('.bl-thumb img').count() >= 3
    sig = lambda: page.evaluate('()=>{let n=0;qaBloomPiece().traverse(o=>{if(o.isMesh)n+=o.position.x*7+o.position.y*3;});return n;}')
    first = sig(); page.locator('.bl-thumb').nth(1).click(); page.wait_for_timeout(300)
    assert st(page)['cur'] == 1 and sig() != first, 'thumbnail 2 did not swap'
    inside = page.evaluate('''async()=>{const T=await import('three');const p=qaBloomPiece(),s=qaBloom(),b=s.box,inv=new T.Matrix4().fromArray(s.frameInverse);
      let worst=0;p.updateMatrixWorld(true);p.traverse(o=>{if(!o.isMesh||o.parent?.name==='Light positions')return;const bb=new T.Box3(),v=new T.Vector3(),pa=o.geometry.attributes.position,m=inv.clone().multiply(o.matrixWorld);for(let k=0;k<pa.count;k++)bb.expandByPoint(v.fromBufferAttribute(pa,k).applyMatrix4(m));
       const ov=Math.max(-bb.min.x,bb.max.x-b.W,-bb.min.y,bb.max.y-b.H,-bb.min.z,bb.max.z-b.D);if(ov>worst){worst=ov;window._who=o.name+' '+[bb.min.x,bb.min.y,bb.min.z,bb.max.x,bb.max.y,bb.max.z].map(v=>v.toFixed(2))+' box '+[b.W,b.H,b.D].map(v=>v.toFixed(2));}});return worst;}''')
    print('B4 worst piece', page.evaluate('window._who'))
    print('B4 worst overshoot ft', round(inside, 3)); assert inside < .35, inside
    # B5: per-idea settings persist across switching.
    page.locator('.bl-thumb').nth(0).click(); page.wait_for_timeout(300)
    page.locator('#bl-palette').select_option('seaglass'); page.wait_for_timeout(200)
    page.evaluate("()=>{const e=document.querySelector('#bl-fade-at');e.value=30;e.dispatchEvent(new Event('input'))}")
    n = st(page)['flowers']; want = max(1, n // 3)
    page.evaluate(f"()=>{{const e=document.querySelector('#bl-lights');e.value={want};e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))}}")
    page.wait_for_timeout(200); lit = st(page)['lit']; print('B5 light counter', want, '-> lit', lit); assert lit == want, lit
    page.locator('#bl-more-up').click(); up = st(page)['ideas'][0]['s']['upright']
    page.locator('.bl-thumb').nth(1).click(); page.wait_for_timeout(200)
    page.locator('.bl-thumb').nth(0).click(); page.wait_for_timeout(200)
    s0 = st(page)['ideas'][0]['s']; print('B5 restored', s0['palette'], s0['fadeAt'], s0['lights'], s0['upright'])
    assert s0['palette'] == 'seaglass' and abs(s0['fadeAt'] - .3) < .01 and s0['lights'] == want and abs(s0['upright'] - up) < 1e-6
    milk = page.evaluate('''()=>{let lo=[0,0],hi=[0,0];qaBloomPiece().traverse(o=>{const a=o.geometry?.attributes;if(o.name.startsWith('Stem ')&&a?.milk){for(let k=0;k<a.milk.count;k++){const t=a.path.getX(k);if(t<.1){lo[0]+=a.milk.getX(k);lo[1]++}if(t>.7&&t<=.8){hi[0]+=a.milk.getX(k);hi[1]++}}}});return [lo[0]/lo[1],hi[0]/hi[1]];}''')
    print('B5 milkiness near planter vs near flower', [round(x, 2) for x in milk]); assert milk[0] > .9 and milk[1] < .1, milk
    # B6: paint select with real mouse, Shift adds, Command removes, Esc clears.
    pts = page.evaluate('''()=>{const p=qaBloomPiece(),P=p.userData.bloom.plan;p.updateMatrixWorld(true);
      return P.blooms.map((b,i)=>{const w=b.p.clone().applyMatrix4(p.parent.matrixWorld);return [i,...qaProject(w.x,w.y,w.z)];});}''')
    c = page.locator('#viewport canvas').bounding_box()
    pts = [p for p in pts if c['x'] + 30 < p[1] < c['x'] + c['width'] - 30 and c['y'] + 30 < p[2] < c['y'] + c['height'] - 120]
    assert len(pts) >= 6, len(pts)
    def stroke(a, b, mods=()):
        for m in mods: page.keyboard.down(m)
        drag(page, a, b, 6)
        for m in mods: page.keyboard.up(m)
        page.wait_for_timeout(150); return set(st(page)['sel'])
    p0 = pts[0]; p1 = min(pts[1:], key=lambda p: (p[1] - p0[1]) ** 2 + (p[2] - p0[2]) ** 2)
    s_a = stroke(p0[1:], p1[1:]); print('B6 paint', sorted(s_a)); assert len(s_a) >= 2, s_a
    far = max(pts, key=lambda p: (p[1] - p0[1]) ** 2 + (p[2] - p0[2]) ** 2)
    s_b = stroke(far[1:], (far[1] + 3, far[2] + 3), ('Shift',)); print('B6 shift add', sorted(s_b)); assert s_a < s_b, (s_a, s_b)
    s_c = stroke(p0[1:], (p0[1] + 2, p0[2] + 2), ('Meta',)); print('B6 cmd remove', sorted(s_c)); assert p0[0] not in s_c and len(s_c) < len(s_b)
    assert page.locator('#bl-scope').text_content().endswith('selected')
    page.evaluate("()=>{const e=document.querySelector('#bl-fade-at');e.value=90;e.dispatchEvent(new Event('input'))}")
    fl = st(page)['ideas'][0]['s']['flowers']; assert all(abs(fl[str(i)]['fadeAt'] - .9) < .01 for i in s_c), fl
    if shots: page.screenshot(path=OUT / 'bloom-2-select.png')
    page.keyboard.press('Escape'); page.wait_for_timeout(100); assert st(page)['sel'] == [] and page.locator('#bl-scope').text_content() == 'Whole bloom'
    # B7: black steel base = full box footprint; owner types its height in inches.
    page.locator('#bl-planter-h').fill('24'); page.locator('#bl-planter-h').dispatch_event('change'); page.wait_for_timeout(400)
    assert st(page)['ideas'][0]['s']['planter'] == {'heightIn': 24}
    base = page.evaluate('''async()=>{const T=await import('three');const s=qaBloom(),inv=new T.Matrix4().fromArray(s.frameInverse);let b=null;qaBloomPiece().updateMatrixWorld(true);
      qaBloomPiece().traverse(o=>{if(o.name==='Black steel base'){const bb=new T.Box3(),v=new T.Vector3(),pa=o.geometry.attributes.position,m=inv.clone().multiply(o.matrixWorld);for(let k=0;k<pa.count;k++)bb.expandByPoint(v.fromBufferAttribute(pa,k).applyMatrix4(m));b={min:bb.min.toArray(),max:bb.max.toArray(),color:'#'+o.material.color.getHexString()};}});return {b,box:s.box};}''')
    bb, bx = base['b'], base['box']; print('B7 base', [round(v, 2) for v in bb['min']], [round(v, 2) for v in bb['max']], bb['color'], 'box', round(bx['W'], 2), round(bx['D'], 2))
    assert abs(bb['min'][0]) < .02 and abs(bb['max'][0] - bx['W']) < .02 and abs(bb['min'][2]) < .02 and abs(bb['max'][2] - bx['D']) < .02, 'base must fill the box footprint'
    assert abs(bb['min'][1]) < .02 and abs(bb['max'][1] - 2) < .02, 'base must be 24 in tall from the floor'
    assert bb['color'] in ('#161617',), bb['color']
    assert page.evaluate("()=>{let n=0;qaBloomPiece().traverse(o=>{if(o.name==='Planter')n++});return n}") == 0, 'no vase/planter left'
    # B8: Generate model → zip of pieces + build sheet.
    assert page.locator('#bl-made').is_hidden()
    with page.expect_download(timeout=90000) as dl: page.locator('#bl-generate').click()
    z = zipfile.ZipFile(io.BytesIO(open(dl.value.path(), 'rb').read())); names = z.namelist()
    made = st(page)['made']; kinds = {k: sum(n.startswith(f'pieces/{k}') for n in names) for k in ('stem', 'flower', 'leaf')}
    print('B8 files', len(names), kinds, 'lights', made['shop']['lights'], 'parts $', round(made['shop']['total'], 2))
    for r in made['shop']['rows']: print('   ', r['qty'], '×', r['name'])
    assert all(kinds[k] > 0 for k in ('stem', 'flower')) and 'build-sheet.html' in names and 'steel-base.txt' in names
    print('B8 base', z.read('steel-base.txt').decode()[:120])
    too_big = [r for r in made['rows'] if not r['fits']]; print('B8 pieces over 240 mm:', len(too_big), [(r['name'], r['mm']) for r in too_big][:6]); assert not too_big
    stl = z.read(next(n for n in names if n.startswith('pieces/stem'))); tri = struct.unpack('<I', stl[80:84])[0]; assert tri > 50 and len(stl) == 84 + tri * 50
    assert made['shop']['lights'] == st(page)['lit']
    sheet = z.read('build-sheet.html').decode(); assert 'adafruit.com/product/4776' in sheet and 'PolyJet' in sheet
    (OUT / 'bloom-build-sheet.html').write_text(sheet); (OUT / 'bloom-pieces.zip').write_bytes(open(dl.value.path(), 'rb').read())
    if shots: page.screenshot(path=OUT / 'bloom-3-made.png')
    page.reload(); page.locator('[data-ready=true]').wait_for(timeout=20000); page.locator('[data-tab=bloom]').click(); page.wait_for_timeout(500)
    r = st(page); print('restore', r['step'], len(r['ideas']), r['ideas'][0]['s']['palette']); assert r['step'] == 'studio' and r['ideas'][0]['s']['palette'] == 'seaglass'
    return page

def wall_journey(page):
    """Drawing on a wall gives a W×H box with the back face tinted."""
    if page.locator('#bl-clear').is_visible(): page.locator('#bl-clear').click()
    for view in ([10, 25, 5], [18, 0, -15]), ([30, 26, 8], [30, 0, -14]), ([24, 22, 0], [30, 0, -18]):
        page.evaluate('v=>qaEditView(...v)', list(view)); page.wait_for_timeout(400)
        # Two screen points on the same wall, at least 2.5 ft apart both across and up.
        pair = page.evaluate('''()=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
          for(let fy=.25;fy<=.6;fy+=.03)for(let fx=.2;fx<=.6;fx+=.03){const x=c.x+c.width*fx,y=c.y+c.height*fy,a=qaHit(x,y);if(!a||Math.abs(a.normal[1])>.1)continue;
            for(const d of [260,200,150,110]){const b=qaHit(x+d,y+d*1.1);if(!b||b.name!==a.name)continue;const dy=Math.abs(a.point[1]-b.point[1]),dx=Math.hypot(a.point[0]-b.point[0],a.point[2]-b.point[2]);
              if(dx>2.5&&dy>2.5&&Math.abs(b.normal[1])<.1)return [x,y,x+d,y+d*1.1,a.name];}}return null;}''')
        if pair: break
    assert pair, 'no wall big enough in view'
    page.locator('#bl-draw').click()
    drag(page, pair[:2], pair[2:4]); page.wait_for_timeout(300)
    s = st(page); b = s['box']; assert b, page.locator('#bl-step').text_content()
    print('B1 wall box on', pair[4], 'W/H', round(b['W'], 2), round(b['H'], 2), 'D', round(b['D'], 2), 'touch', b['touch'])
    assert s['step'] == 'ready' and not b['floorDrawn'] and 'back' in b['touch'], b['touch']
    page.screenshot(path=OUT / 'bloom-0-wall.png')

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with serve(APP) as url, sync_playwright() as p:
        browser = p.chromium.launch(args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader'])
        ctx, page, errors = open_editor(browser, url)
        page.set_default_timeout(90000)
        page.evaluate('localStorage.removeItem("bloom-v1")')
        journey(page)
        wall_journey(page)
        assert not errors, errors
        print('BLOOM OK')
