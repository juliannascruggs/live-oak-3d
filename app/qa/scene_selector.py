"""S1 cold journey: uv run --with playwright==1.66.0 python app/qa/scene_selector.py."""
import argparse
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from design_tool import ROOT
from design_tool_outdoor import serve, APP

OUT = ROOT/'build/quick'


def routes(context):
    three = Path(os.getenv('QA_THREE', ROOT/'build/node_modules/three'))
    if three.is_dir():
        context.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r: r.fulfill(
            path=three/r.request.url.split('@0.169.0/', 1)[1], content_type='text/javascript'))


def job_journey(page, url, address):
    page.goto(url)
    page.get_by_label('Austin street address').fill(address)
    page.get_by_role('button',name='Create scene').click()
    expect(page.locator('#scene-stages li')).to_have_count(6, timeout=10000)
    expect(page.locator('#scene-status')).not_to_have_text('New addresses need the scene service. You can still open saved scenes.')


def journey(page, url):
    page.goto(url)
    expect(page.get_by_role('heading', name='New scene from address')).to_be_visible()
    live = page.get_by_role('link', name='900 W Live Oak St, Austin, TX')
    hank = page.get_by_role('link', name='4513 Hank Ave, Austin, TX')
    expect(hank).to_be_visible()
    live.click()
    expect(page.locator('body')).to_have_attribute('data-ready','true', timeout=25000)
    page.get_by_role('button', name='Scenes', exact=True).click()
    hank.click()
    expect(page.locator('body')).to_have_attribute('data-ready','true', timeout=25000)
    expect(page.locator('h1')).to_contain_text('4513 Hank Ave')
    tabs=page.locator('nav [data-tab]:visible')
    for tab in tabs.all():
        panel=tab.get_attribute('data-tab')
        tab.click()
        expect(page.locator(f'.panel[id="{panel}"]')).to_be_visible()
    page.locator('[data-tab=bloom]').click()
    page.locator('#bl-draw').click()
    expect(page.locator('#bl-draw')).to_have_attribute('aria-pressed','true')
    expect(page.locator('#bl-step')).to_contain_text('Drag on the floor')
    page.get_by_role('button', name='Files', exact=True).click()
    page.get_by_text('Camera bookmarks', exact=True).click()
    page.get_by_label('Bookmark name').fill('Entry')
    page.get_by_role('button', name='Save view').click()
    page.reload()
    expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=25000)
    page.get_by_role('button', name='Files', exact=True).click()
    page.get_by_text('Camera bookmarks', exact=True).click()
    expect(page.get_by_role('button', name='Entry', exact=True)).to_be_visible()
    page.get_by_role('button', name='Entry', exact=True).click()
    page.get_by_role('button', name='Scenes', exact=True).click()
    row = page.locator('#scene-list li').filter(has=hank)
    row.get_by_role('button', name='Rename').click()
    page.get_by_label('Scene name').fill('Hank concept')
    page.get_by_role('button', name='Save name').click()
    expect(page.get_by_role('link', name='Hank concept')).to_be_visible()
    page.reload()
    renamed = page.get_by_role('link', name='Hank concept')
    expect(renamed).to_be_visible()
    row = page.locator('#scene-list li').filter(has=renamed)
    row.get_by_role('button', name='Delete').click()
    page.get_by_role('button', name='Cancel').click()
    expect(renamed).to_be_visible()
    row.get_by_role('button', name='Delete').click()
    page.get_by_role('button', name='Delete scene', exact=True).click()
    expect(renamed).to_have_count(0)
    expect(live).to_be_visible()


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--service',help='Local scene service URL')
    parser.add_argument('--address',default='803 Herndon Ln, Austin, TX')
    args=parser.parse_args()
    with sync_playwright() as p, serve(APP) as qa_url:
        browser = p.chromium.launch(channel='chromium', executable_path=os.getenv('QA_CHROMIUM'), args=['--enable-unsafe-swiftshader'])
        context = browser.new_context(viewport={'width':1280,'height':800})
        routes(context)
        page = context.new_page()
        errors = []; page.on('pageerror', lambda e: errors.append(str(e)))
        journey(page, qa_url.split('?')[0])
        assert not errors, errors
        print('Static selector: cold open, two houses, bookmarks, rename, reload, cancel and confirm delete')
        if args.service:
            job_journey(page,args.service,args.address)
            expect(page.locator('#scene-status')).to_contain_text('Preview saved',timeout=900000)
            page.get_by_role('link',name=args.address).click()
            expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=25000)
            assert not errors,errors
            print(f'Address job: built and opened {args.address}')
