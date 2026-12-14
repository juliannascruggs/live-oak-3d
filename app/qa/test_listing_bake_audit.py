import unittest
from pathlib import Path


class ListingBakeAudit(unittest.TestCase):
    def test_listing_inventory_contains_one_row_per_on_disk_image(self):
        from listing_bake_audit import listing_inventory, ROOT
        photos = listing_inventory()
        self.assertEqual({ROOT / p['file'] for p in photos}, set((ROOT / 'photos/mls').glob('*.jpg')))
        self.assertEqual(len(photos), len({p['id'] for p in photos}))

    def test_photographic_views_keep_ceilings_and_roof_visible(self):
        from listing_bake_audit import photo_floor
        self.assertEqual(photo_floor({'type': 'interior'}), 'both')
        self.assertEqual(photo_floor({'type': 'exterior'}), 'both')

    def test_unverified_or_stale_cameras_never_render_as_matches(self):
        from listing_bake_audit import matched_camera
        photo = {'id': 'P10', 'sha256': 'current'}
        row = {'sha256': 'current', 'validated': True, 'size_px': [1000, 667],
               'intrinsics': [[800, 0, 500], [0, 790, 320], [0, 0, 1]],
               'rotation': [0, 0, 0], 'eye_ft': [0, 5, 0],
               'controls': [{'role': 'holdout', 'error_px': v} for v in [2, 4, 5]]}
        self.assertIsNotNone(matched_camera(photo, row, (1000, 667)))
        for bad in (dict(row, sha256='old'), dict(row, validated=False),
                    dict(row, controls=[]), dict(row, controls=[{'role':'holdout','error_px':99}])):
            self.assertIsNone(matched_camera(photo, bad, (1000, 667)))
        self.assertIsNone(matched_camera(photo, row, (1000, 666)))

    def test_overlay_rejects_offset_and_accepts_aligned_edges(self):
        import numpy as np
        from listing_bake_audit import edge_distance
        model = np.zeros((100, 200), dtype=bool)
        model[20:80, 50] = True
        photo = np.roll(model, 3, axis=1)
        self.assertAlmostEqual(edge_distance(model, photo), .015)
        self.assertGreaterEqual(edge_distance(model, np.roll(model, 4, axis=1)), .02)
        self.assertEqual(edge_distance(model, np.zeros_like(model)), float('inf'))

    def test_real_line_evidence_does_not_promote_precise_anchor_fits(self):
        import json
        from listing_bake_audit import listing_inventory, matched_camera, ROOT
        from listing_line_cameras import solve_listing
        photos = listing_inventory()
        recipes = json.loads((ROOT/'pipeline/cameras/liveoak-lines.json').read_text())
        rows = solve_listing(ROOT, photos, recipes)
        self.assertEqual(set(rows), {'P12', 'P26'})
        for id, row in rows.items():
            photo = next(p for p in photos if p['id'] == id)
            self.assertLess(row['fit_max_px'], 1)
            self.assertGreater(max(c['error_px'] for c in row['controls']), 5)
            self.assertIsNone(matched_camera(photo, row, (1000, 667)))

    def test_unvalidated_solve_is_not_reported_as_same_camera(self):
        from listing_bake_audit import camera_status
        self.assertEqual(camera_status({'validated': False}), 'Estimated angle')
        self.assertEqual(camera_status(None), 'Estimated angle')
        self.assertEqual(camera_status({'validated': True}), 'Validated angle')
