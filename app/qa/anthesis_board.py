"""4-up board of Anthesis ideas in the Live Oak model."""
from os import getenv
from playwright.sync_api import sync_playwright
from PIL import Image
from design_tool import open_editor
from design_tool_outdoor import serve, APP
from anthesis_tool import journey, st, OUT

with sync_playwright() as pw, serve(APP) as url:
    b = pw.chromium.launch(channel='chromium', executable_path=getenv('QA_CHROMIUM'), args=['--enable-unsafe-swiftshader'])
    ctx, page, errors = open_editor(b, url)
    journey(page, shots=False)
    page.locator('#cut').click(); page.locator('[data-tab=anthesis]').click()
    page.fill('#an-w', '60'); page.fill('#an-h', '84'); page.fill('#an-d', '34'); page.locator('#an-size-form button[type=submit]').click()
    tiles = []
    for i, (pal, style, up) in enumerate([('quartz','abundant',55),('seaglass','meadow',70),('orchid','ikebana',35),('ember','tropical',60)]):
        page.select_option('#an-palette', pal); page.select_option('#an-style', style)
        page.locator('#an-upright').fill(str(up)); page.locator('#an-upright').dispatch_event('input')
        page.wait_for_timeout(400)
        page.evaluate('''()=>{const s=qaAnthesis(),b=s.box,n=s.wall.n,u=s.wall.u,[hx,hy,hz]=s.handle;const cy=hy+3.2;
          qaEditView([hx+n[0]*11+u[0]*4,cy+1.2,hz+n[2]*11+u[2]*4],[hx-n[0]*1.2,cy,hz-n[2]*1.2]);}''')
        page.wait_for_timeout(700)
        p = OUT/f'anthesis-idea-{i}.png'; page.locator('#view').screenshot(path=p); tiles.append(p)
        print(i, pal, style, st(page)['sheet']['blooms'], 'flowers')
    page.screenshot(path=OUT/'anthesis-full.png')
    ims = [Image.open(t) for t in tiles]; w, h = ims[0].size
    board = Image.new('RGB', (w*2, h*2), 'white')
    for k, im in enumerate(ims): board.paste(im, ((k%2)*w, (k//2)*h))
    board.thumbnail((2000, 2000)); board.save(OUT/'anthesis-board.jpg', quality=88)
    assert not errors, errors
