"""R66: run the owner’s request against real model geometry, not a mocked parser."""
from os import getenv
from playwright.sync_api import expect, sync_playwright
from design_tool import open_editor, tell
from design_tool_outdoor import serve, APP

REQUEST = "There's a random cabinet floating through the exterior wall under one of the windows in the primary bedroom. Get rid of it."


FOLLOWUP = 'the cabinet is under the primary bedroom window - on the south facing wall'
SPATIAL = [REQUEST, 'Remove the cupboard sticking through the south wall in the master bedroom',
           'Please delete the cabinet beneath the south-facing window in the main bedroom',
           'Could you take out the cabinet below the primary bedroom window on the south wall?',
           'Get rid of the boxy cabinet poking through the exterior wall upstairs']


def journey(page):
    def visible(*names):
        return page.evaluate('names=>names.every(n=>qaScene.getObjectByName(n).visible)', names)
    page.evaluate('qaFloor("cut");qaEditView([3,17,-14],[1,13,-7])')
    camera = page.evaluate('qaCamera()')
    assert visible('Desk top','Desk base','Blocky built-in')
    tell(page, FOLLOWUP, 'That matches Primary bedroom · desk')
    assert not page.evaluate('qaDesign().directEdits')
    for text in SPATIAL:
        tell(page, text, 'Removed Primary bedroom · desk')
        assert all(not visible(part) for part in ['Desk top','Desk base']) and visible('Blocky built-in')
        assert page.evaluate('qaCamera()') == camera and not page.evaluate('qaDesign().requests')
        page.locator('#ace-undo').click()
        assert visible('Desk top','Desk base','Blocky built-in') and page.evaluate('qaCamera()') == camera
    tell(page, REQUEST, 'Removed Primary bedroom · desk')
    page.reload()
    page.locator('[data-ready=true]').wait_for()
    assert not visible('Desk top') and not visible('Desk base') and visible('Blocky built-in')
    page.locator('[data-tab=history-panel]').click()
    expect(page.locator('#history-list [aria-current=step]')).to_contain_text('Removed Primary bedroom · desk')
    page.get_by_role('button',name='Starting design',exact=True).click()
    assert visible('Desk top','Desk base')


def phrasing(page):
    page.locator('[data-tab=add]').click()
    page.locator('#object-label').fill('Test cabinet')
    page.locator('#object-form button[type=submit], #object-form button:not([type])').first.click()
    obj = lambda: page.evaluate('qaDesign().objects.find(o=>o.label==="Test cabinet")')
    assert obj()
    for text, delta in [
        ('Move the test cabinet 6 inches east',[6,0,0]),
        ('Could you shift the test cabinet 1 foot west?',[-12,0,0]),
        ('Please slide the test cabinet 2 in north',[0,0,-2]),
        ('Move the test cabinet 4 inches south',[0,0,4]),
    ]:
        tell(page,text,'Moved')
        assert page.evaluate('qaDesign().directEdits.at(-1).delta')==delta
    for text, key, expected in [
        ('Make the test cabinet 20 inches deep','d',20),
        ('Could you make the test cabinet 2 inches deeper?','d',22),
        ('Resize the test cabinet to 30 inches tall','h',30),
        ('Make the test cabinet 4 inches shorter','h',26),
        ('Paint the test cabinet navy','color','#000080'),
        ('Change the test cabinet to #123456','color','#123456'),
    ]:
        tell(page,text,'Updated')
        assert obj()[key]==expected, (text,obj())
    tell(page,'Please take out the test cabinet','Removed')
    assert not obj()


if __name__ == '__main__':
    with sync_playwright() as pw, serve(APP) as url:
        browser = pw.chromium.launch(executable_path=getenv('QA_CHROMIUM'), args=['--enable-unsafe-swiftshader'])
        context, page, errors = open_editor(browser,url)
        # Reproduce the old fixture position using the working editor and the whole assembly.
        def prior_model(route):
            source=(APP/'interior.js').read_text()
            old='fitFixture(primary.poly,2.4+dx,-9.2+dz,4.5,2)'
            assert source.count(old)==1
            route.fulfill(body=source.replace(old,'[2.4+dx,-9.2+dz]'),content_type='text/javascript')
        page.route('**/interior.js',prior_model)
        page.reload()
        page.locator('[data-ready=true]').wait_for()
        journey(page)
        assert not errors, errors
        context.close()
        print('PASS exact owner request, model deletion, Undo, reload and History', flush=True)
        for suffix in ('', '&gen=1'):
            context, page, errors = open_editor(browser, url+suffix)
            phrasing(page)
            assert not errors, errors
            context.close()
            print(f'PASS 11 edit phrasings on {"generated house" if suffix else "Live Oak"}', flush=True)
