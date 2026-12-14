"""Run with uv run --with playwright --with pillow --with openpyxl python app/qa/cabinets_estimate.py."""
import functools
import io
import threading
from decimal import Decimal, ROUND_HALF_UP
from zipfile import ZipFile
from http.server import ThreadingHTTPServer
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright
from design_tool import ROOT, OUT, Handler, open_editor, download, tell


def journey(browser, url, touch=False):
    ctx, page, errors = open_editor(browser, url, touch)
    act = lambda selector: page.locator(selector).tap() if touch else page.locator(selector).click()
    assert page.locator('#cabinet-add-form').count() == 1, 'Add cabinet form missing'
    act('#ground')
    modules = page.evaluate('qaCabinetModules()')
    assert sum(m['run'].endswith('Back base cabinets') for m in modules) >= 4
    first = next(m for m in modules if m['run'].endswith('Back base cabinets'))
    x, y, z = first['front']
    page.locator('canvas').scroll_into_view_if_needed()
    page.evaluate('([x,y,z])=>qaEditView([x,y+1,z+5],[x,y,z])', [x,y,z])
    xy = page.evaluate('p=>qaProject(...p)', [x,y,z])
    (page.touchscreen.tap if touch else page.mouse.click)(*xy)
    assert 'Module' in page.locator('#selection-label').inner_text()
    camera = page.evaluate('qaCamera()')
    if touch:
        act('#selection-tools [data-key=Delete]')
    else:
        page.keyboard.press('Delete')
    remaining = page.evaluate('qaCabinetModules()')
    assert len(remaining) == len(modules)-1 and first['id'] not in {m['id'] for m in remaining}
    assert sum(m['top'] for m in remaining) < sum(m['top'] for m in modules)
    act('[data-tab=estimate]')
    assert 'Remove' in page.locator('#estimate-table tbody').inner_text()
    act('[data-tab=add]')
    page.locator('#cabinet-add-run').select_option(first['run'])
    page.locator('#cabinet-add-width').select_option('18')
    for _ in range(2):
        act('#cabinet-add-form button[type=submit]')
    placed = page.evaluate('qaDesign().objects.filter(o=>o.module)')
    assert len(placed) == 2 and all(o['w']==18 for o in placed), page.locator('#status').inner_text()
    top_widths = page.evaluate('''ids => {
        const widths = {};
        qaScene.traverse(o => {
            if (o.name === 'Worktop' && ids.includes(o.parent.userData.objectId))
                widths[o.parent.userData.objectId] = o.geometry.parameters.width * 12;
        });
        return widths;
    }''', [o['id'] for o in placed])
    assert top_widths == {o['id']: 18 for o in placed}
    assert page.evaluate('qaCamera()') == camera
    page.screenshot(path=OUT/'cabinets.png')
    act('[data-tab=estimate]')
    assert page.locator('#estimate-table tbody tr[data-line]').count() == 3
    page.locator('#estimate-table input[data-cost=price]').first.fill('100')
    page.locator('#estimate-table input[data-cost=price]').first.press('Tab')
    assert '$100.00' in page.locator('#estimate-totals').inner_text()
    _, data = download(page, '#estimate-xlsx')
    wb = load_workbook(io.BytesIO(data), data_only=True)
    ws = wb['Estimate']
    assert any(100 in row for row in ws.values)
    with ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
    formulas = load_workbook(io.BytesIO(data))['Estimate']
    cents = lambda v: v.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    dec = lambda v: Decimal(str(v or 0))
    subtotal = Decimal(0)
    for n in range(2, ws.max_row):
        row = lambda c: ws[f'{c}{n}'].value
        materials = cents(dec(row('G')) * dec(row('I')))
        labor = cents(dec(row('M')) * dec(row('O')))
        tax = cents(materials * dec(row('V')) / 100)
        assert dec(row('L')) == materials and dec(row('R')) == labor and dec(row('S')) == tax
        if row('I') is None:
            assert row('L') is None and row('S') is None and row('U') == 'Needs pricing'
            assert formulas[f'L{n}'].value.startswith('=IF(ISNUMBER(')
        assert formulas[f'T{n}'].data_type == 'f' and dec(row('T')) == materials + labor + tax
        subtotal += dec(row('T'))
    assert dec(ws[f'T{ws.max_row}'].value) == subtotal
    assert download(page, '#estimate-csv')[1].startswith(b'\xef\xbb\xbf')
    page.screenshot(path=OUT/'estimate.png')
    act('[data-tab=history-panel]')
    page.locator('#history-list button', has_text='Deleted').last.click()
    act('[data-tab=estimate]')
    assert page.locator('#estimate-table tbody tr[data-line]').count() == 1
    assert not errors, errors
    ctx.close()


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(ROOT/'app'))) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/?qa'
        browser = p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for touch in (False, True):
            journey(browser, url, touch)
            print(f'PASS cabinets and estimate ({"iPad-size touch" if touch else "desktop"})', flush=True)
        browser.close()
