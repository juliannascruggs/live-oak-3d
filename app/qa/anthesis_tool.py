"""Anthesis (D24-D30) real-input journey. uv run --with playwright --with pillow python app/qa/anthesis_tool.py"""
import sys
from os import getenv
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP

OUT = APP.parent / 'build/quick'

def st(page): return page.evaluate('qaAnthesis()')

def find_wall(page):
    """Scan the canvas for a pixel that hits a tall vertical interior-facing surface."""
    return page.evaluate('''()=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      let best=null;
      for(let fy=.3;fy<=.7;fy+=.05)for(let fx=.25;fx<=.75;fx+=.05){const x=c.x+c.width*fx,y=c.y+c.height*fy,h=qaHit(x,y);
        if(h&&Math.abs(h.normal[1])<.2){best=[x,y,h.name];return best;}}
      return best;}''')

def journey(page, shots=True):
    page.locator('#cut').click()
    page.locator('[data-tab=anthesis]').click()
    assert page.locator('#an-pick').is_visible()
    # Look into the living area from above-ish so a wall is visible.
    page.evaluate('qaEditView([20,14,14],[20,5,-12])')
    page.wait_for_timeout(300)
    page.locator('#an-pick').click()
    w = find_wall(page); assert w, 'no wall in view'
    page.mouse.click(w[0], w[1]); page.wait_for_timeout(400)
    s = st(page); assert s['step']=='draw', s
    n = s['wall']['n']; d = s['camDir']
    dot = -(n[0]*d[0]+n[1]*d[1]+n[2]*d[2]); print('D24 camera faces wall, dot', round(dot,3)); assert dot>.9, dot
    # D25: draw a box with a real drag
    c = page.locator('#viewport canvas').bounding_box()
    x0,y0,x1,y1 = c['x']+c['width']*.35, c['y']+c['height']*.25, c['x']+c['width']*.65, c['y']+c['height']*.8
    page.mouse.move(x0,y0); page.mouse.down(); page.mouse.move((x0+x1)/2,(y0+y1)/2, steps=6); page.mouse.move(x1,y1, steps=6); page.mouse.up()
    page.wait_for_timeout(300)
    s = st(page); assert s['step']=='depth', s; b = s['box']
    print('D25 box W/H ft', round(b['W'],2), round(b['H'],2), 'D', round(b['D'],2)); assert b['W']>1 and b['H']>1
    if shots: page.screenshot(path=OUT/'anthesis-1-size.png')
    # D26: rotate camera to a side angle, drag the handle outward
    page.evaluate('''()=>{const s=qaAnthesis(),[hx,hy,hz]=s.handle,n=s.wall.n,u=s.wall.u;
       const eye=[hx+u[0]*9+n[0]*7,hy+3,hz+u[2]*9+n[2]*7];qaEditView(eye,[hx,hy,hz]);}''')
    page.wait_for_timeout(300)
    before = st(page)['box']['D']
    hp = page.evaluate('p=>qaProject(...p)', st(page)['handle'])
    far = page.evaluate('''()=>{const s=qaAnthesis(),[hx,hy,hz]=s.handle,n=s.wall.n;return qaProject(hx+n[0]*1.5,hy,hz+n[2]*1.5);}''')
    page.mouse.move(*hp); page.mouse.down(); page.mouse.move((hp[0]+far[0])/2,(hp[1]+far[1])/2,steps=5); page.mouse.move(*far,steps=5); page.mouse.up()
    after = st(page)['box']['D']; print('D26 depth', round(before,2), '->', round(after,2)); assert after > before + .5, (before, after)
    # D27 imagine + containment
    page.locator('#an-imagine').click(); page.wait_for_timeout(500)
    inside = page.evaluate('''async()=>{const T=await import('three');const p=qaAnthesisPiece(),s=qaAnthesis(),b=s.box,inv=new T.Matrix4().fromArray(s.frameInverse);
      let worst=0;p.updateMatrixWorld(true);p.traverse(o=>{if(!o.isMesh||o.parent?.name==='Light positions')return;const bb=new T.Box3().setFromObject(o,true).applyMatrix4(inv);
       worst=Math.max(worst,b.x-bb.min.x,bb.max.x-(b.x+b.W),b.y-bb.min.y,bb.max.y-(b.y+b.H),-bb.min.z,bb.max.z-b.D);});return worst;}''')
    print('D27 worst overshoot ft', round(inside,3)); assert inside < .35, inside
    sig = lambda: page.evaluate('()=>{let n=0;qaAnthesisPiece().traverse(o=>{if(o.isMesh)n+=o.position.x*7+o.position.y*3;});return n;}')
    a = sig(); page.locator('#an-next').click(); page.wait_for_timeout(300); assert sig()!=a, 'Next idea did not change'
    meanY = lambda: page.evaluate('()=>{const b=qaAnthesisPiece().userData.anthesis.plan.blooms;return b.reduce((s,x)=>s+x.p.y,0)/b.length;}')
    page.locator('#an-more-down').click(); page.locator('#an-more-down').click(); low = meanY()
    page.locator('#an-more-up').click(); page.locator('#an-more-up').click(); page.locator('#an-more-up').click(); high = meanY()
    print('D27 mean bloom height cascade/upright', round(low,2), round(high,2)); assert high > low
    page.select_option('#an-palette', 'seaglass'); page.wait_for_timeout(200)
    # D28 lights toggle + sheet
    vis = lambda: page.evaluate("()=>qaAnthesisPiece().getObjectByName('Light positions').visible")
    assert vis(); page.locator('#an-lights').uncheck(); assert not vis(); page.locator('#an-lights').check(); assert vis()
    sheet = st(page)['sheet']; print('D28 sheet', {k: sheet[k] for k in ('blooms','pieces','leds','watts','connectors')})
    assert sheet['leds']==sheet['lit']
    # D29 tap a flower flips just that one
    page.evaluate('''()=>{const s=qaAnthesis(),b=s.box,n=s.wall.n;const p=qaAnthesisPiece();}''')
    bloom = page.evaluate('''async()=>{const T=await import('three');const p=qaAnthesisPiece();let r=null;p.traverse(o=>{if(!r&&o.isMesh&&o.parent?.userData.anthesis?.role==='bloom'){const v=new T.Box3().setFromObject(o).getCenter(new T.Vector3());const xy=qaProject(...v.toArray());const h=document.elementFromPoint(...xy);if(h?.tagName==='CANVAS')r={xy,i:o.userData.anthesis.bloom};}});return r;}''')
    assert bloom, 'no tappable bloom'
    page.mouse.click(*bloom['xy']); page.wait_for_timeout(300)
    ov = st(page)['params']['overrides']; print('D29 overrides', ov); assert len(ov)==1 and list(ov.values())[0].get('plastic') in ('clear','cloudy')
    # D30 segments + downloads
    assert sheet['maxPieceIn'] <= 10
    with page.expect_download() as dl: page.locator('#an-glb').click()
    size = (dl.value.path()).stat().st_size; print('D30 glb bytes', size); assert size > 20000
    with page.expect_download() as dl: page.locator('#an-sheet-dl').click()
    txt = open(dl.value.path()).read(); assert 'Repair:' in txt and 'LEDs:' in txt
    page.locator('#an-keep').click(); assert page.locator('#an-kept li').count()==1
    if shots:
        page.evaluate('''()=>{const s=qaAnthesis(),[hx,hy,hz]=s.handle,n=s.wall.n,u=s.wall.u;qaEditView([hx+n[0]*14+u[0]*5,hy+1.5,hz+n[2]*14+u[2]*5],[hx,hy,hz-n[2]*0]);}''')
        page.wait_for_timeout(600); page.screenshot(path=OUT/'anthesis-2-design.png')
    # Persistence
    page.reload(); page.locator('[data-ready=true]').wait_for(timeout=30000)
    s2 = st(page); assert s2['step']=='design' and s2['sheet'], s2['step']
    print('D30 restored after reload')

if __name__ == '__main__':
    with sync_playwright() as pw, serve(APP) as url:
        browser = pw.chromium.launch(channel='chromium', executable_path=getenv('QA_CHROMIUM'), args=['--enable-unsafe-swiftshader'])
        ctx, page, errors = open_editor(browser, url)
        journey(page)
        assert not errors, errors
        ctx.close()
        print('ANTHESIS OK')
