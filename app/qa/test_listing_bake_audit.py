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

    def test_unvalidated_solve_is_not_reported_as_same_camera(self):
        from listing_bake_audit import camera_status
        self.assertEqual(camera_status({'validated': False}), 'Estimated angle')
        self.assertEqual(camera_status(None), 'Estimated angle')
        self.assertEqual(camera_status({'validated': True}), 'Validated angle')
