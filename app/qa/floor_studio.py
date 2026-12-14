"""Real-input floor studio acceptance: uv run --with playwright --with pillow python app/qa/floor_studio.py."""
import math
import os
from playwright.sync_api import expect, sync_playwright
from design_tool import open_editor, OUT
from design_tool_outdoor import APP, serve


def journey(browser, url, touch):
    ctx, page, errors = open_editor(browser, url, touch)
    page.set_default_timeout(20000)
    def act(sel):
        el = page.locator(sel)
        el.tap() if touch else el.click()

    act('[data-tab=floor-studio]')
    expect(page.locator('#floor-studio')).to_be_visible()
    act('#ground')
    page.locator('#viewport').scroll_into_view_if_needed()
    scene = '[[12,42,-7.9],[12,0,-8]]' if 'gen=1' in url else '[[28,88,-10.9],[28,0,-11]]'
    page.evaluate(f'qaEditView(...{scene})')
    points = page.evaluate('qaFloorPoints()')
    assert len(points) >= 2, points
    def tap(point, shift=False):
        _, x, y = point
        if touch:
            page.touchscreen.tap(x, y)
        else:
            if shift: page.keyboard.down('Shift')
            try: page.mouse.click(x, y)
            finally:
                if shift: page.keyboard.up('Shift')
    tap(points[0])
    expect(page.locator('#floor-selection')).to_contain_text('1 room')
    if touch: act('#floor-add')
    tap(points[1], shift=True)
    expect(page.locator('#floor-selection')).to_contain_text('2 rooms')
    page.locator('#floor-query').fill('show me light white oak 7-in plank under $8/sq ft')
    act('#floor-send')
    expect(page.locator('#floor-query')).to_have_value('')
    card = page.locator('#floor-results article').first
    expect(card).to_contain_text('Lyon Valley')
    expect(card).to_contain_text('case')
    page.locator('#floor-pattern').select_option('herringbone')
    expect(card).to_contain_text('15% waste')
    camera = page.evaluate('qaCamera()')
    act('#floor-results article:first-child button')
    expect(page.locator('#floor-reply')).to_contain_text('Applied', timeout=25000)
    assert camera == page.evaluate('qaCamera()')
    data = page.evaluate('qaDesign()')
    keys = {f'floors/{r[0]}' for r in points[:2]}
    assert set(data['scoped']) == keys, data['scoped']
    assert all(f['pattern']=='herringbone' for f in data['scoped'].values())
    line = page.evaluate('qaShop().floors[0]')
    row = next(x for x in page.evaluate('qaEstimate()') if x['category']=='Flooring')
    assert line['waste']==.15 and math.isclose(row['qty'], line['area'])
    assert row['buyQty']==math.ceil(line['area']*1.15/line['coverage']) and row['material']==line['cost'], (row,line)
    assert page.evaluate('qaFloorFinishCheck()'), 'No patterned top surface with verified UV repeat'
    act('#floor-undo')
    assert not page.evaluate('Object.keys(qaDesign().scoped).length')
    assert not page.evaluate('qaShop().floors.length')
    act('[data-tab=history-panel]')
    page.locator('#history-list button').filter(has_text='Applied').last.click()
    assert page.evaluate('qaFloorFinishCheck()')
    page.reload()
    expect(page.locator('[data-ready=true]')).to_be_visible(timeout=30000)
    assert page.evaluate('qaFloorFinishCheck()')
    if 'gen=1' in url:
        act('[data-tab=floor-studio]')
        act('#floor-clear')
        expect(page.locator('#floor-selection')).to_contain_text('Select one')
        page.locator('#floor-room-list').select_option(points[0][0])
        page.locator('#floor-query').fill('show me graphite matte porcelain under $6/sq ft')
        act('#floor-send')
        expect(page.locator('#floor-results article').first).to_contain_text('Graphite')
        page.locator('#floor-pattern').select_option('grid')
        act('#floor-results article:first-child button')
        expect(page.locator('#floor-reply')).to_contain_text('Applied', timeout=25000)
        assert page.evaluate('qaFloorFinishCheck()')
        line_tile = next(x for x in page.evaluate('qaShop().floors') if x['id']=='NDIMGRA1224')
        row_tile = next(x for x in page.evaluate('qaEstimate()') if 'Graphite' in x['item'])
        assert row_tile['buyQty']==line_tile['boxes']==max(13, math.ceil(line_tile['area']*1.1/16)), (row_tile,line_tile)
        assert row_tile['material']==line_tile['cost']
        print('PASS tile: real product image, grid scale, seller minimum and estimate', flush=True)
    assert not errors, errors
    if not touch and 'gen=1' not in url:
        page.evaluate('qaFloorRoomView()')
        OUT.mkdir(exist_ok=True,parents=True)
        page.locator('#viewport').screenshot(path=OUT/'floor-studio.png',timeout=30000)
    print(f'PASS {"touch" if touch else "mouse"}: {line["area"]:.2f} sq ft, {line["boxes"]} cases, ${line["cost"]:.2f}; pattern, Undo, History, reload')
    ctx.close()


if __name__ == '__main__':
    with sync_playwright() as p, serve(APP) as url:
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        journey(browser, url, False)
        journey(browser, url, True)
        journey(browser, url+'&gen=1', False)
        browser.close()
