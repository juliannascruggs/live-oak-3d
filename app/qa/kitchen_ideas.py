"""Run: uv run --with playwright --with pillow python app/qa/kitchen_ideas.py"""
import csv
import io
import json
import os
import sys
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

from design_tool import open_tab
from studios_tool import cs, drag, floor_pair, open_editor, serve, APP


def plan(page):
    with page.expect_download() as event:
        page.locator('#cs-plan').click()
    with ZipFile(event.value.path()) as z:
        return (json.loads(z.read('cabinet-plan.json')),
                list(csv.DictReader(io.StringIO(z.read('cabinet-shopping-list.csv').decode()))),
                z.read('cabinet-plan.html').decode())


def journey(browser, url, phone=False, shots=None):
    ctx, page, errors = open_editor(browser, url)
    page.set_default_timeout(30000)
    page.set_viewport_size({'width':390 if phone else 1440,'height':844 if phone else 900})
    # Deny external calls in the flow; price/spec data must work from the bundle.
    ctx.route('**/*', lambda r: r.fallback() if r.request.url.startswith(('http://127.0.0.1:', 'https://cdn.jsdelivr.net/npm/three@0.169.0/')) else r.abort())
    device = 'phone-size-webkit' if phone else 'desktop-chromium'
    open_tab(page, 'cabinets')
    page.locator('#ki-form button[type=submit]').click()
    assert page.locator('#ki-strip button').count() == 14
    assert page.locator('#ki-apply').is_disabled()
    page.locator('#ki-next').click()
    assert 'curved stone' in page.locator('#ki-name').inner_text().lower()
    page.locator('#ki-prev').click()
    assert 'Two kitchens' in page.locator('#ki-name').inner_text()
    if shots:
        page.locator('#ki-strip').scroll_into_view_if_needed()
        page.screenshot(path=shots/f'{device}-ideas.png')
    page.locator('summary', has_text='References & design notes').click()
    assert page.locator('#ki-references a').count() >= 4
    page.locator('summary', has_text='References & design notes').click()
    page.locator('#ki-catalog > summary').click()
    page.fill('#ki-search','walnut slab')
    page.locator('#ki-products summary').first.click()
    page.locator('#ki-products .ki-size-list li').nth(10).wait_for(state='attached')
    assert page.locator('#ki-products .ki-size-list li').count() > 10
    sizes = page.locator('#ki-products .ki-size-list').inner_text(); assert 'Seen' in sizes or 'Price checked' in sizes, sizes[:300]
    page.locator('#ki-catalog > summary').click()
    page.locator('#ki-ideas > summary').click()
    page.locator('#ground').click()
    page.evaluate('qaEditView([10,25,5],[18,0,-15])')
    page.locator('#cs-draw').click()
    page.locator('#viewport canvas').scroll_into_view_if_needed()
    f = floor_pair(page, .25)
    assert f, 'No floor to draw on'
    drag(page, f[:2], f[2:])
    assert len(cs(page)['sections']) == 1, (f, cs(page), page.locator('#cs-step').inner_text())
    page.select_option('#ki-section-kind', 'island')
    before = cs(page)['sections'][0]
    page.locator('#ki-ideas > summary').click()
    page.fill('#ki-text','warm moody walnut and steel')
    page.locator('#ki-form button[type=submit]').click()
    assert 'Warm stainless' in page.locator('#ki-name').inner_text()
    page.locator('#ki-apply').click()
    after = cs(page)['sections'][0]
    assert after['idea'] == 'warm-stainless'
    assert after['line'].startswith('trend-') and 'walnut' in after['line']
    assert after['meshColors'][0] != before['meshColors'][0], (after,before)
    assert after['meshColors'][-1] != before['meshColors'][-1]
    data, rows, html = plan(page)
    assert data[0]['island'] and data[0]['idea'] == 'warm-stainless'
    assert any(r['Group']=='Fronts' and r['Seller']=='Semihandmade' and r['SKU'] and r['Each USD'] and r['Seen'] for r in rows)
    assert any(r['Group']=='Island' and 'steel' in r['Item'].lower() and not r['Each USD'] for r in rows)
    assert any(r['SKU']=='4WCSC-1835DM-2' and r['Order qty']=='1' and r['Each USD']=='449.99' and r['Trade application'] for r in rows), rows
    assert 'Trade program:' in html
    open_tab(page, 'estimate')
    assert any('Cabinets'==r['category'] and 'Walnut' in r['item'] and r['price'] for r in page.evaluate('qaEstimate()'))
    open_tab(page, 'cabinets')
    if shots:
        page.locator('#ki-apply').scroll_into_view_if_needed()
        page.screenshot(path=shots/f'{device}-applied.png')
    page.locator('#ki-undo').click()
    assert cs(page)['sections'][0] == before
    page.locator('#ki-apply').click()
    page.reload()
    page.wait_for_function('window.qaCabStudio?.().sections[0]?.idea === "warm-stainless"')
    assert not errors, errors
    ctx.close()
    print(f'{device}: trends, cycling, catalog, real drag, scoped apply, meshes, export, trade, estimate, undo, reload PASS', flush=True)


if __name__ == '__main__':
    out = os.environ.get('QA_SHOTS')
    shots = Path(out) if out else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with serve(APP) as url, sync_playwright() as p:
        if '--phone-only' not in sys.argv:
            browser = p.chromium.launch(channel='chromium', args=['--enable-webgl'])
            journey(browser,url,shots=shots)
            browser.close()
        if '--desktop-only' not in sys.argv:
            browser = p.webkit.launch()
            journey(browser,url,phone=True,shots=shots)
            browser.close()
