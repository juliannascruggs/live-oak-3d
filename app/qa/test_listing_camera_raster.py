"""Exercise the actual listing-camera RGB raster against OpenCV in Chromium."""
import os
import unittest
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

from design_tool_outdoor import APP, editor, serve
from photo_views import capture_calibrated
from render_localization import decode, lift


class ListingCameraRaster(unittest.TestCase):
    def test_native_pixels_on_high_dpi_with_off_center_intrinsics_and_roll(self):
        w, h = 823, 547
        k = np.array([[733., 17, 359], [0, 707, 173], [0, 0, 1]])
        eye = np.array([52., 21., 60.])
        r = np.array([2.89, -.24, .58])
        R = cv2.Rodrigues(r)[0]
        points = eye + np.array([[-2, -1, 11], [3, -.7, 12], [.5, 3, 14]]) @ R
        expected = ((points-eye) @ R.T) @ k.T
        expected = expected[:, :2] / expected[:, 2:]
        colors = [0xff0000, 0x00ff00, 0x0000ff]
        with sync_playwright() as pw, serve(APP) as url:
            with pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),
                                    args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--force-device-scale-factor=2']) as browser:
                with editor(browser, url) as page:
                    page.set_viewport_size(dict(width=w, height=h))
                    page.evaluate('''async ([points, colors, rotation]) => {
                        const T = await import('three');
                        const baked=new T.Group(), layer=new T.Group();
                        baked.userData.bakedSnapshot=true;layer.userData.bakedLayer='ground';
                        qaScene.add(baked);baked.add(layer);
                        const axis=new T.Vector3(...rotation);
                        const angle=axis.length();axis.normalize();
                        for (let i=0;i<points.length;i++) {
                            const m=new T.Mesh(new T.PlaneGeometry(.28,.28), new T.MeshBasicMaterial({color:colors[i],toneMapped:false,fog:false,side:T.DoubleSide}));
                            m.position.set(...points[i]);m.rotateOnAxis(axis,-angle);layer.add(m);
                        }
                    }''', [points.tolist(), colors, r.tolist()])
                    row = dict(eye=eye.tolist(), rotation=r.tolist(), intrinsics=k.tolist(), size=[w,h])
                    img = Image.open(BytesIO(capture_calibrated(page, row)))
                    self.assertEqual(img.size, (w,h), 'Raster must use native photo pixels, not CSS/device pixels')
                    rgb = np.asarray(img.convert('RGB'))
                    for i, xy in enumerate(expected):
                        marked = (rgb[:,:,i]>246) & (np.max(np.delete(rgb,i,axis=2),axis=2)<8)
                        y,x = np.nonzero(marked)
                        self.assertGreater(len(y), 20)
                        self.assertLess(np.linalg.norm([x.mean()+.5-xy[0], y.mean()+.5-xy[1]]), 1, (i,xy))
                    script = Path(__file__).with_name('render_localization.mjs').read_text()
                    page.evaluate("async () => {const T=await import('three');"+script+"}")
                    _, depth, ids = map(decode, page.evaluate('row=>qaLocalization([row],true)[0]', row))
                    mesh_ids = ids[:,:,:3].astype(int) @ [65536,256,1]
                    for i, xy in enumerate(expected):
                        y,x = np.nonzero(mesh_ids==i+1)
                        self.assertGreater(len(y), 20)
                        pixel = np.array([x.mean(), y.mean()])
                        self.assertLess(np.linalg.norm(pixel+.5-xy), 1, (i,xy))
                        world, keep = lift(depth, [pixel], row)
                        self.assertTrue(keep[0])
                        np.testing.assert_allclose(world[0], points[i], atol=.015)
