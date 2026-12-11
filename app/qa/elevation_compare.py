"""Create private diagnostic side-by-sides (not registration evidence).

Run with the Playwright, Pillow, ezdxf and Shapely dependencies used by check.py.
The model camera is orthographic on the building axes; the permit crop retains
its sheet scale, with no attempt to register unmatched edges.
"""
import base64
import functools
import os
import threading
from io import BytesIO

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from plan_overlay import APP, OUT, ROOT, Handler, ThreadingHTTPServer, run

VIEWS = {
    'east': (12, (640, 1110, 2490, 1890), [0, 1], 82),
    'south': (12, (1510, 315, 2060, 802), [-1, 0], 31),
    'west': (13, (1070, 1100, 2640, 1900), [0, -1], 82),
    'north': (13, (1600, 315, 2130, 810), [1, 0], 31),
}

CAPTURE = """async ([axis, span]) => {
 const T=await import('three');
 const [dx,dz]=axis, long=dz!==0;
 const target=new T.Vector3(long?38:29,11,-9);
 const camera=new T.OrthographicCamera(-span/2,span/2,15,-15,.1,300);
 camera.position.copy(target).add(new T.Vector3(dx*110,0,dz*110)); camera.lookAt(target);
 const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
 renderer.setSize(Math.round(span*20),600); renderer.setPixelRatio(1);
 const context=qaScene.getObjectByName('Site · Lot 9');
 const was=context.visible;
 try {context.visible=false; renderer.render(qaScene,camera); return renderer.domElement.toDataURL();}
 finally {context.visible=was;renderer.dispose();renderer.forceContextLoss();}
}"""


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=APP)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page = browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
            page.locator('[data-ready=true]').wait_for()
            run(page, save=True)
            for side, (sheet, crop, axis, span) in VIEWS.items():
                encoded = page.evaluate(CAPTURE, [axis, span]).split(',', 1)[1]
                rendered = Image.open(BytesIO(base64.b64decode(encoded))).convert('RGB')
                with Image.open(ROOT/'source'/'pages'/f'plan_p{sheet}.png') as image:
                    permit = image.rotate(90, expand=True).crop(crop).convert('RGB')
                pair = Image.new('RGB', (1200, 570), 'white')
                for i, (label, image) in enumerate([(f'2013 permit: {side}', permit), ('Default editor: orthographic', rendered)]):
                    image.thumbnail((590, 525), Image.Resampling.LANCZOS)
                    pair.paste(image, (600*i+(600-image.width)//2, 40+(525-image.height)//2))
                    ImageDraw.Draw(pair).text((600*i+10, 12), label, fill='black')
                output = OUT/f'elev_{side}.jpg'
                pair.save(output, quality=92)
                print(output)
            browser.close()


if __name__ == '__main__':
    main()
