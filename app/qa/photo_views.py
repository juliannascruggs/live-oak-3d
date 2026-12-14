"""Owner-photo order: photo 1–4 maps to site_img4, 6, 3, 1."""

VIEWS = [
    (4, [58, 4.3, 70], [57, 6.5, -1], 34),
    (6, [87, 4.1, 47], [45, 8.4, -.5], 40),
    (3, [24, 4.4, 58], [26, 8.4, 0], 35),
    (1, [-60, 4.2, 38], [10, 7.5, -6], 37),
]


# Street/carport view: from the far-left measured sash to the carport edge.
STREET_LANDMARKS = [[18.83333333, 15, 1.16666667], [82.25, 8, 2.5]]


def capture(page, eye, target, fov):
    landmarks = STREET_LANDMARKS if eye == VIEWS[0][1] and target == VIEWS[0][2] else []
    page.evaluate('([eye,target,fov,landmarks]) => { '
                  'document.querySelector("#viewport").style.cssText="position:fixed;inset:0;width:100vw;height:100vh;z-index:10000";'
                  'qaExteriorView(eye,target,fov,landmarks); }', [eye, target, fov, landmarks])
    page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
    return page.locator('#viewport canvas').screenshot()


def capture_calibrated(page, camera):
    # Wait for ResizeObserver to update the drawing buffer first; it would
    # otherwise overwrite the calibrated projection with a centered one.
    page.evaluate('''async camera=>{
      document.querySelector('#viewport').style.cssText='position:fixed;inset:0;width:100vw;height:100vh;z-index:10000';
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      qaListingCamera(camera);
      await new Promise(r=>requestAnimationFrame(r));
    }''', camera)
    return page.locator('#viewport canvas').screenshot()
