"""Check editor control hit areas in compact viewports."""
from design_tool_outdoor import APP, serve, sync_playwright
from design_tool import open_editor, OUT


def journey(browser, url, touch, width, height):
    ctx, page, errors = open_editor(browser, url, touch)
    page.set_viewport_size({'width': width, 'height': height})
    page.locator('#baked-view').evaluate('(el) => el.hidden = false')
    page.locator('#ground').click()
    page.locator('#view').scroll_into_view_if_needed()
    page.evaluate('qaEditView([19.2,8,-7],[19.2,2.5,-14])')
    point = page.evaluate('qaProject(19.2,3.05,-14)')
    (page.touchscreen.tap if touch else page.mouse.click)(*point)
    page.wait_for_function('document.querySelector("#selection-tools:not([hidden])")?.style.top !== "" && !!document.querySelector("#selection-tools:not([hidden])")')
    check = page.evaluate('''([x,y]) => {
      const rect = s => document.querySelector(s).getBoundingClientRect();
      const view=rect('#view'), top=rect('.viewtop'), bottom=rect('.viewbottom'), tool=rect('#selection-tools');
      return {topFits:top.right<=view.right, below:tool.top>=top.bottom,
        above:tool.bottom<=bottom.top, outside:!(x>=tool.left&&x<=tool.right&&y>=tool.top&&y<=tool.bottom),
        modeFits:rect('#baked-view').right<=view.right};
    }''', point)
    assert all(check.values()), check
    page.locator('[data-tab=add]').click()
    run=page.locator('#cabinet-add-run')
    assert run.bounding_box()['width'] >= page.locator('#cabinet-add-form').bounding_box()['width'] * .8
    page.locator('[data-tab=estimate]').click()
    page.locator('#estimate-csv').scroll_into_view_if_needed()
    assert page.locator('#estimate-csv').evaluate('''b=>{const r=b.getBoundingClientRect();return b===document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);}''')
    if touch and width==1180:
        page.screenshot(path=OUT/'estimate2.png')
    assert not errors, errors
    ctx.close()


if __name__ == '__main__':
    with sync_playwright() as p, serve(APP) as url:
        browser=p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for touch,w,h in [(False,1440,900),(True,1180,820),(True,390,844)]:
            journey(browser,url,touch,w,h)
            print(f'PASS editor layout {w}×{h}',flush=True)
        browser.close()
