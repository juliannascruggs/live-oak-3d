"""Real-input Shop acceptance. Run with uv run --with playwright --with pillow python app/qa/shop_products.py."""
import math
import os
import re
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import open_editor
from design_tool_outdoor import APP, serve

OUT = APP.parent / 'build/quick'

def main():
    OUT.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as p, serve(APP) as url:
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for touch in (False, True):
            ctx, page, errors = open_editor(browser, url, touch, height=820 if touch else 900)
            act = lambda sel: (page.locator(sel).tap() if touch else page.locator(sel).click())
            assert page.locator('[data-tab=shop]').count() == 1, 'Shop tab is missing'
            act('[data-tab=ace]')
            page.locator('#ace-request').fill('add a 36 inch Wolf range')
            act('#ace-submit')
            expect(page.locator('#shop')).to_be_visible()
            page.locator('#shop-query').fill('Wolf 36 inch dual fuel range')
            act('#shop-submit')
            expect(page.locator('#shop-results article')).to_have_count(3)
            for card in page.locator('#shop-results article').all():
                assert '$' in card.inner_text() and '35.875' in card.inner_text()
            camera = page.evaluate('qaCamera()')
            act('#shop-results article:first-child button')
            expect(page.locator('#shop-action')).to_contain_text('hood')
            assert page.evaluate('qaCamera()') == camera
            data = page.evaluate('qaShop()')
            assert all(abs(x-y)<.01 for x,y in zip(data['range'], [35.875,36.5,29.5])), data
            assert data['openingIn'] == 36 and data['counterOpeningIn'] == 36, data
            mesh = page.evaluate('''() => {
                const id=qaDesign().objects.find(o=>o.shopId).id;
                let range;qaScene.traverse(n=>{if(n.userData.objectId===id)range=n;});
                let triangles=0;const names=[];range.traverse(n=>{
                    if(n.isMesh){triangles+=(n.geometry.index?.count??n.geometry.attributes.position.count)/3;names.push(n.name);}
                });return {triangles,names};
            }''')
            assert mesh['triangles'] < 5000 and mesh['names'].count('Sealed burner cap') == 6, mesh
            assert 'Tubular oven handle' in mesh['names'] and 'Brushed stainless oven door' in mesh['names'], mesh
            assert 'Cast-iron grate' not in mesh['names'], 'Solid blocks are not grates'
            page.evaluate('qaShopView()')
            if touch:
                page.locator('#viewport').screenshot(path=OUT/'shop-wolf2.png')
            act('[data-tab=history-panel]')
            act('#history-list li:first-child button')
            data = page.evaluate('qaShop()')
            assert not data['range'] and data['openingIn'] is None
            act('#history-list li:last-child button')
            act('[data-tab=shop]')
            page.evaluate('qaShopView()')
            if touch:
                page.locator('#shop-results article:first-child').scroll_into_view_if_needed()
                page.wait_for_function('document.querySelector("#shop-results article img")?.naturalWidth > 0')
                page.screenshot(path=OUT/'shop-wolf.png')
            page.locator('#shop-query').fill('white oak wide plank floors under $10/sq ft')
            act('#shop-submit')
            expect(page.locator('#shop-results article').first).to_be_visible()
            room = page.locator('#shop-rooms label').filter(has_text=re.compile('^kitchen ·', re.I))
            area = page.evaluate('qaShop().kitchenArea')
            plan_file = APP.parent / 'pipeline/out/liveoak/house.json'
            if plan_file.exists():
                rooms = json.loads(plan_file.read_text())['floors'][0]['rooms']
                poly = next(r['poly'] for r in rooms if r['name']=='kitchen')
                source_area = abs(sum(x*v-u*y for (x,y),(u,v) in zip(poly,poly[1:]+poly[:1])))/2
                assert math.isclose(area,source_area,rel_tol=.01), (area,source_area)
            room.locator('input').check()
            act('#shop-results article:first-child button')
            expect(page.locator('#shop-action')).to_contain_text('10% waste', timeout=12000)
            data = page.evaluate('qaShop()')
            line = data['floors'][0]
            estimate = next(x for x in page.evaluate('qaEstimate()') if x['category']=='Flooring')
            assert estimate['buyQty']==line['boxes'] and estimate['material']==line['cost'], (estimate,line)
            assert abs(line['area']-area)<=area*.01 and math.ceil(area*1.1/line['coverage'])==line['boxes'], data
            assert math.isclose(line['boxes']*line['casePrice'],line['cost'],abs_tol=.001), data
            assert abs(data['plankWidth']-7.48)<.01, data
            act('#shop-scale')
            expect(page.locator('#scale-label')).to_contain_text('7.48')
            if touch: page.screenshot(path=OUT/'floor-product.png')
            page.reload()
            expect(page.locator('[data-ready=true]')).to_be_visible(timeout=20000)
            page.wait_for_function('qaShop().plankWidth > 0')
            assert not errors, errors
            print(f'PASS {"iPad touch" if touch else "desktop"}: ranges, geometry, cabinet/counter opening, undo/redo, room area {area:.2f} ft², {line["boxes"]} cases, ${line["cost"]:.2f}, plank width, reload')
            ctx.close()
        browser.close()

if __name__ == '__main__': main()
