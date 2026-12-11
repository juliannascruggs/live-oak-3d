"""Owner-photo order: photo 1–4 maps to site_img4, 6, 3, 1."""

VIEWS = [
    (4, [58, 4.3, 70], [57, 6.5, -1], 34),
    (6, [87, 4.1, 47], [45, 8.4, -.5], 40),
    (3, [24, 4.4, 58], [26, 8.4, 0], 35),
    (1, [-60, 4.2, 38], [10, 7.5, -6], 37),
]


def capture(page, eye, target, fov):
    page.evaluate('([eye,target,fov]) => { '
                  'document.querySelector("#viewport").style.cssText="position:fixed;inset:0;width:100vw;height:100vh;z-index:10000";'
                  'qaExteriorView(eye,target,fov); }', [eye, target, fov])
    page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
    return page.locator('#viewport canvas').screenshot()
