"""Cold Live Oak regression against independently measured ground wall 15/16.

Run with Playwright, Pillow and ezdxf. An optional --app selects a historical
source tree (the measured DXF remains the same).
"""
import argparse
from io import BytesIO
from pathlib import Path

import ezdxf
from PIL import Image
from playwright.sync_api import sync_playwright

from design_tool_outdoor import APP, editor, serve
from photo_views import capture


def probe(page):
    return page.evaluate('''async () => {
      const T=await import('three');
      const stair=qaScene.getObjectByName('Two-flight stair');
      const wall=qaScene.getObjectByName('Ground floor').getObjectByName('Facade 7');
      qaScene.updateMatrixWorld(true);
      const landing=stair.getObjectByName('Landing');
      const bounds=o=>{const b=new T.Box3().setFromObject(o,true);return [b.min.toArray(),b.max.toArray()];};
      return {landing:bounds(landing), stairs:stair.children.filter(o=>o.userData.stairTread).map(o=>[o.userData.src,bounds(o)]),
              wall:bounds(wall.children.find(o=>o.userData.wallSolid)),source:landing.userData.src};
    }''')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',type=Path,default=APP)
    parser.add_argument('--image',type=Path)
    parser.add_argument('--interior',type=Path)
    args=parser.parse_args()
    source,=APP.parent.glob('source/*013877WithDimensions.dxf')
    doc=ezdxf.readfile(source).entitydb
    scale=717/doc['5B9'].dxf.start.distance(doc['5B9'].dxf.end)/12
    y0=doc['2'].dxf.start.y
    inside, outside=[(y0-doc[h].dxf.start.y)*scale for h in ('15','16')]
    with sync_playwright() as p, serve(args.app) as url:
        with p.chromium.launch(channel='chromium',args=['--enable-unsafe-swiftshader']) as browser, editor(browser,url) as page:
            report=probe(page)
            outer=report['landing'][0][2]
            print(f'{args.app}: landing={report["landing"]}, wall={report["wall"]}, source={report["source"]}\n'
                  f'DXF inner={inside:.5f} ft, outer={outside:.5f} ft; '
                  f'beyond facade (in): landing={(outside-outer)*12:.5f}; '
                  f'tread max={(outside-min(b[0][2] for _,b in report["stairs"]))*12:.5f}\n'
                  f'Protruding treads: {[(src, b) for src, b in report["stairs"] if b[0][2]<outside-1/240]}')
            if args.image:
                Image.open(BytesIO(capture(page,[46,7,-36],[39,6,-14],39))).save(args.image)
            if args.interior:
                Image.open(BytesIO(capture(page,[41,7.65,-9.4],[38.3,6.6,-14.15],72))).save(args.interior)
    assert abs(report['wall'][0][2]-outside)<1/240, 'rendered facade does not agree with raw DXF'
    assert abs(outer-inside)<1/240, f'landing back face does not meet inside wall: {(inside-outer)*12:.3f} in past'


if __name__=='__main__':
    main()
